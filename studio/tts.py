"""Giọng đọc qua ai33.pro (cùng hợp đồng API với yt_pipeline).

  POST {base}/v3/text-to-speech  multipart: voice_id (có prefix), text, speed, with_transcript
      -> {success, task_id}  (bất đồng bộ)
  GET  {base}/v1/task/{id}     -> {status: doing|done|error, metadata: {audio_url}, credit_cost}
  GET  {base}/v3/voices?provider=&language=&gender=

Mỗi ĐOẠN (section) của kịch bản là một task. Gửi HẾT các task trước (ai33 xử lý song song), rồi chờ
và tải về song song. Task đã gửi được ghi vào audio/tasks.json theo băm nội dung -> chạy lại chỉ chờ
tiếp, không tốn credit lần hai; task ai33 báo lỗi thì bỏ và gửi lại (một lần). Mốc thời gian từng câu chia theo tỉ lệ
số ký tự trong đoạn (đoạn ngắn, sai lệch nhỏ hơn một nhịp hình).
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import time
from pathlib import Path

import httpx

from . import align, langs, project
from .config import S

PREFIXES = ("elevenlabs_", "minimax_", "clone_", "edge_", "kokoro_", "vbee_", "fishaudio_")


def _headers() -> dict:
    if not S.ai33_api_key:
        raise RuntimeError("Thiếu AI33_API_KEY trong econ-studio/.env")
    return {S.ai33_auth_header: S.ai33_api_key}


class QueueFull(RuntimeError):
    """ai33 báo hàng đợi đầy (tối đa N task đang chạy): chờ task cũ xong rồi gửi tiếp."""


def _req(method: str, url: str, **kw) -> httpx.Response:
    delay = 3.0
    for _ in range(8):
        try:
            r = httpx.request(method, url, timeout=120, **kw)
        except httpx.TransportError:
            time.sleep(delay)
            delay = min(delay * 2, 60)
            continue
        if r.status_code == 429 and "queue_limit" in r.text:
            raise QueueFull(r.text[:200])
        if r.status_code in (429, 503):
            time.sleep(float(r.headers.get("Retry-After") or delay))
            delay = min(delay * 2, 120)
            continue
        r.raise_for_status()
        return r
    raise RuntimeError(f"ai33: hết lượt thử {method} {url}")


def voices(language: str = "Korean", provider: str = "elevenlabs", gender: str = "") -> list[dict]:
    params = {"provider": provider, "language": language}
    if gender:
        params["gender"] = gender
    r = _req("GET", f"{S.ai33_base_url}/v3/voices", headers=_headers(), params=params)
    return r.json().get("data", [])


def _create(text: str, voice_id: str, code: str) -> str:
    if not voice_id.startswith(PREFIXES):
        raise RuntimeError(f"STUDIO_VOICE_ID_{code.upper()} chưa đặt hoặc thiếu prefix (elevenlabs_...). "
                           f"Tra bằng: python -m studio voices --lang {code}")
    data = {"voice_id": voice_id, "text": text, "speed": str(min(max(S.tts_speed, .5), 1.5)),
            "with_transcript": "true"}
    body = _req("POST", S.ai33_base_url + S.ai33_tts_path, headers=_headers(), data=data).json()
    if not body.get("success") or not body.get("task_id"):
        raise RuntimeError(f"ai33 không trả task_id: {body}")
    return body["task_id"]


class TaskFailed(RuntimeError):
    """ai33 báo task lỗi: task đó không dùng lại được, phải gửi task mới."""


def _download(url: str) -> bytes:
    """Tải audio từ CDN (không cần auth): theo redirect, thử lại khi mạng/SSL đứt."""
    delay = 2.0
    for _ in range(6):
        try:
            r = httpx.get(url, timeout=300, follow_redirects=True)
            r.raise_for_status()
            return r.content
        except httpx.HTTPStatusError:
            raise
        except httpx.HTTPError:
            time.sleep(delay)
            delay = min(delay * 2, 60)
    raise RuntimeError(f"ai33: tải audio thất bại {url}")


_TRANSCRIPT_KEYS = ("transcript", "srt", "subtitle", "transcript_url", "srt_url", "subtitle_url", "vtt_url")


def _poll(task_id: str) -> dict:
    """Chờ audio, rồi chờ thêm transcript tối đa S.transcript_wait giây (như yt_pipeline: ai33 có lúc
    kẹt ở bước transcript rất lâu -> hết hạn thì dùng audio, canh câu chỉ bằng chỗ ngắt)."""
    end = time.time() + S.poll_timeout
    audio_since = None
    while time.time() < end:
        p = _req("GET", f"{S.ai33_base_url}/v1/task/{task_id}", headers=_headers()).json()
        st = (p.get("status") or "").lower()
        meta = p.get("metadata") or {}
        if st == "done" or (meta.get("audio_url") and any(meta.get(k) for k in _TRANSCRIPT_KEYS)):
            return p
        if meta.get("audio_url"):
            audio_since = audio_since or time.time()
            if time.time() - audio_since >= S.transcript_wait:
                return {**p, "transcript_stuck": True}
        if st in ("error", "failed", "cancelled"):
            raise TaskFailed(f"ai33 task {task_id} lỗi: {p.get('error_message')}")
        time.sleep(S.poll_interval)
    raise TimeoutError(f"ai33 task {task_id} quá {S.poll_timeout:.0f}s")


def duration(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", str(path)], capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


def _silence(path: Path, seconds: float) -> None:
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                    "anullsrc=r=44100:cl=mono", "-t", f"{seconds:.3f}", str(path)], check=True)


def line_tts(line: dict) -> str:
    return (line.get("tts") or line["text"]).strip()


def _weight(text: str) -> float:
    return align.weight(text)


def _cues(meta: dict) -> list[list]:
    """Mốc transcript ai33 trả kèm (nếu có): [[start, end, text]] — dùng làm mốc tin cậy khi canh câu.
    Tên trường chưa chốt trong tài liệu ai33 (giống yt_pipeline): thử SRT dạng chữ rồi dạng URL."""
    def srt(text: str) -> list[list]:
        out = []
        for block in re.split(r"\n\s*\n", text.strip()):
            rows = [r for r in block.splitlines() if r.strip()]
            i = next((k for k, r in enumerate(rows) if "-->" in r), None)
            if i is None:
                continue
            a, b = (x.strip().replace(",", ".") for x in rows[i].split("-->"))
            sec = lambda x: sum(float(p) * m for p, m in zip(reversed(x.split(":")), (1, 60, 3600)))
            out.append([sec(a), sec(b), " ".join(rows[i + 1:]).strip()])
        return out
    for k in ("transcript", "srt", "subtitle"):
        v = meta.get(k)
        if isinstance(v, str) and "-->" in v:
            return srt(v)
    for k in ("transcript_url", "srt_url", "subtitle_url", "vtt_url"):
        v = meta.get(k)
        if isinstance(v, str) and v.startswith("http"):
            try:
                return srt(_download(v).decode("utf-8", "ignore"))
            except Exception:  # noqa: BLE001 - transcript chỉ là phụ
                return []
    return []


def _sections(slug: str, dry: bool) -> list[tuple[dict, str, str]]:
    """[(section, text, key)] — key băm theo giọng + tốc độ + chữ, đổi chữ là đổi file."""
    voice = "dry" if dry else langs.of(slug).voice_id
    out = []
    for sec in project.load(slug, "script.json")["sections"]:
        text = "\n".join(line_tts(ln) for ln in sec["lines"])
        out.append((sec, text, hashlib.sha1(f"{voice}|{S.tts_speed}|{dry}|{text}".encode()).hexdigest()[:16]))
    return out


def submit(slug: str) -> int:
    """Gửi task ai33 cho mọi đoạn chưa có audio (không chờ). Trả số task mới gửi."""
    lang = langs.of(slug)
    adir = project.pdir(slug) / "audio"
    adir.mkdir(parents=True, exist_ok=True)
    tasks_f = adir / "tasks.json"
    tasks = json.loads(tasks_f.read_text(encoding="utf-8")) if tasks_f.is_file() else {}
    n = 0
    for sec, text, key in _sections(slug, False):
        if (adir / f"{sec['id']}.{key}.wav").is_file() or key in tasks:
            continue
        try:
            tid = _create(text, lang.voice_id, lang.code)
        except QueueFull:
            break                            # hàng đợi ai33 đầy: gửi phần còn lại sau khi task cũ xong
        tasks[key] = {"task_id": tid, "section": sec["id"], "created": time.time()}
        tasks_f.write_text(json.dumps(tasks, indent=1), encoding="utf-8")
        n += 1
    return n


def _fetch(slug: str, sec: dict, text: str, key: str, lock) -> None:
    lang = langs.of(slug)
    adir = project.pdir(slug) / "audio"
    tasks_f = adir / "tasks.json"
    wav = adir / f"{sec['id']}.{key}.wav"
    for attempt in range(2):
        with lock:
            tasks = json.loads(tasks_f.read_text(encoding="utf-8"))
            rec = tasks[key]
        try:
            payload = _poll(rec["task_id"])
            break
        except TaskFailed:
            if attempt:
                raise
            with lock:                       # task hỏng: gửi lại một lần
                tasks = json.loads(tasks_f.read_text(encoding="utf-8"))
                tasks[key] = {"task_id": _create(text, lang.voice_id, lang.code), "section": sec["id"],
                              "created": time.time(), "retry_of": rec["task_id"]}
                tasks_f.write_text(json.dumps(tasks, indent=1), encoding="utf-8")
    url = (payload.get("metadata") or {}).get("audio_url")
    if not url:
        raise RuntimeError(f"task {rec['task_id']} thiếu audio_url")
    raw = adir / f"{sec['id']}.{key}.src"
    raw.write_bytes(_download(url))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-ac", "1", "-ar", "44100", str(wav)], check=True)
    raw.unlink()
    cues = _cues(payload.get("metadata") or {})
    if cues:
        (adir / f"{sec['id']}.{key}.cues.json").write_text(json.dumps(cues, ensure_ascii=False), encoding="utf-8")
    with lock:
        tasks = json.loads(tasks_f.read_text(encoding="utf-8"))
        tasks[key]["credit_cost"] = payload.get("credit_cost")
        tasks_f.write_text(json.dumps(tasks, indent=1), encoding="utf-8")


def synthesize(slug: str, dry: bool = False, workers: int = 6) -> dict:
    """Sinh audio từng đoạn -> audio/narration.wav + audio/timeline.json.
    dry=True: không gọi ai33, tạo khoảng lặng đúng độ dài ước tính (để thử render)."""
    import threading
    from concurrent.futures import ThreadPoolExecutor

    lang = langs.of(slug)
    adir = project.pdir(slug) / "audio"
    adir.mkdir(parents=True, exist_ok=True)
    secs = _sections(slug, dry)
    if dry:
        for sec, _, key in secs:
            wav = adir / f"{sec['id']}.{key}.wav"
            if not wav.is_file():
                _silence(wav, sum(_weight(line_tts(ln)) for ln in sec["lines"]) / (lang.cpm / 60))
    else:
        lock = threading.Lock()
        while True:                          # hàng đợi ai33 có hạn: gửi tối đa được, lấy về, gửi tiếp
            submit(slug)
            tasks_f = adir / "tasks.json"
            sent = json.loads(tasks_f.read_text(encoding="utf-8")) if tasks_f.is_file() else {}
            todo = [x for x in secs if not (adir / f"{x[0]['id']}.{x[2]}.wav").is_file()]
            if not todo:
                break
            ready = [x for x in todo if x[2] in sent]
            if not ready:
                raise RuntimeError("ai33: hàng đợi đầy mà không có task nào của video này đang chạy")
            with ThreadPoolExecutor(max_workers=workers) as ex:
                for f in [ex.submit(_fetch, slug, sec, text, key, lock) for sec, text, key in ready]:
                    f.result()
    tasks_f = adir / "tasks.json"
    tasks = json.loads(tasks_f.read_text(encoding="utf-8")) if tasks_f.is_file() else {}
    gap = adir / "gap.wav"
    _silence(gap, S.section_gap)

    timeline, parts, t, credits, stats = [], [], 0.0, 0.0, []
    for sec, _, key in secs:
        wav = adir / f"{sec['id']}.{key}.wav"
        if not dry:
            credits += float((tasks.get(key) or {}).get("credit_cost") or 0)
        d = duration(wav)
        texts = [line_tts(ln) for ln in sec["lines"]]
        if dry:                                     # khoảng lặng: chia theo chữ
            w = [_weight(x) for x in texts]
            starts = [d * sum(w[:i]) / sum(w) for i in range(len(w))]
        else:                                       # giọng thật: canh theo chỗ ngắt trong audio
            cf = adir / f"{sec['id']}.{key}.cues.json"
            cues = json.loads(cf.read_text(encoding="utf-8")) if cf.is_file() else []
            pred, unspoken = align.script_starts(cues, texts) if cues else (None, [])
            # transcript khớp được kịch bản -> mốc từng câu; không thì chỉ dùng đầu mỗi cue
            starts, st = align.boundaries(d, texts, align.silences(wav),
                                          None if pred else ([c[0] for c in cues] or None), line_anchors=pred)
            stats.append({"section": sec["id"], **st, "transcript": bool(cues), "matched": pred is not None,
                          "unspoken": [sec["lines"][i]["id"] for i in unspoken]})
        for i, ln in enumerate(sec["lines"]):
            end = starts[i + 1] if i + 1 < len(starts) else d
            timeline.append({"line": ln["id"], "section": sec["id"], "start": round(t + starts[i], 3),
                             "end": round(t + end, 3)})
        parts += [wav, gap]
        t += d + S.section_gap

    lst = adir / "concat.txt"
    lst.write_text("".join(f"file '{p.name}'\n" for p in parts), encoding="utf-8")
    narration = adir / "narration.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
                    "-i", str(lst), "-af", "loudnorm=I=-16:TP=-1.5:LRA=7", "-ar", "44100",
                    str(narration)], check=True)
    info = {"duration": round(t, 2), "lines": timeline, "dry": dry, "credits": credits}
    if stats:
        info["align"] = {"boundaries": sum(x["snapped"] + x["unsnapped"] for x in stats),
                         "on_pause": sum(x["snapped"] for x in stats),
                         "guessed": [x["section"] for x in stats if x["unsnapped"]],
                         "transcript": sum(x["matched"] for x in stats),
                         "unspoken": [u for x in stats for u in x["unspoken"]], "sections": stats}
    project.save(slug, "audio/timeline.json", info)
    return info
