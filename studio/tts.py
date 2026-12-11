"""Giọng đọc qua ai33.pro (cùng hợp đồng API với yt_pipeline).

  POST {base}/v3/text-to-speech  multipart: voice_id (có prefix), text, speed, with_transcript
      -> {success, task_id}  (bất đồng bộ)
  GET  {base}/v1/task/{id}     -> {status: doing|done|error, metadata: {audio_url}, credit_cost}
  GET  {base}/v3/voices?provider=&language=&gender=

Mỗi ĐOẠN (section) của kịch bản là một task. Task đã gửi được ghi vào audio/tasks.json theo băm
nội dung -> chạy lại chỉ chờ tiếp, không tốn credit lần hai. Mốc thời gian từng câu chia theo tỉ lệ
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

from . import langs, project
from .config import S

PREFIXES = ("elevenlabs_", "minimax_", "clone_", "edge_", "kokoro_", "vbee_", "fishaudio_")


def _headers() -> dict:
    if not S.ai33_api_key:
        raise RuntimeError("Thiếu AI33_API_KEY trong v-claude/.env")
    return {S.ai33_auth_header: S.ai33_api_key}


def _req(method: str, url: str, **kw) -> httpx.Response:
    delay = 3.0
    for _ in range(8):
        try:
            r = httpx.request(method, url, timeout=120, **kw)
        except httpx.TransportError:
            time.sleep(delay)
            delay = min(delay * 2, 60)
            continue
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
            "with_transcript": "false"}
    body = _req("POST", S.ai33_base_url + S.ai33_tts_path, headers=_headers(), data=data).json()
    if not body.get("success") or not body.get("task_id"):
        raise RuntimeError(f"ai33 không trả task_id: {body}")
    return body["task_id"]


def _poll(task_id: str) -> dict:
    end = time.time() + S.poll_timeout
    while time.time() < end:
        p = _req("GET", f"{S.ai33_base_url}/v1/task/{task_id}", headers=_headers()).json()
        st = (p.get("status") or "").lower()
        meta = p.get("metadata") or {}
        if st == "done" or (st == "doing" and meta.get("audio_url")):   # audio xong là đủ
            return p
        if st in ("error", "failed", "cancelled"):
            raise RuntimeError(f"ai33 task {task_id} lỗi: {p.get('error_message')}")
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
    """Trọng số thời lượng: ký tự không tính khoảng trắng + nghỉ ở dấu câu."""
    w = len(re.sub(r"\s", "", text))
    w += 3 * len(re.findall(r"[.?!…]", text)) + 1.5 * len(re.findall(r"[,·]", text))
    return max(w, 1)


def synthesize(slug: str, dry: bool = False) -> dict:
    """Sinh audio từng đoạn -> audio/narration.wav + audio/timeline.json.
    dry=True: không gọi ai33, tạo khoảng lặng đúng độ dài ước tính (để thử render)."""
    script = project.load(slug, "script.json")
    lang = langs.of(slug)
    voice = "dry" if dry else lang.voice_id
    adir = project.pdir(slug) / "audio"
    adir.mkdir(parents=True, exist_ok=True)
    tasks_f = adir / "tasks.json"
    tasks = json.loads(tasks_f.read_text(encoding="utf-8")) if tasks_f.is_file() else {}
    gap = adir / "gap.wav"
    _silence(gap, S.section_gap)

    timeline, parts, t, credits = [], [], 0.0, 0.0
    for sec in script["sections"]:
        text = "\n".join(line_tts(ln) for ln in sec["lines"])
        key = hashlib.sha1(f"{voice}|{S.tts_speed}|{dry}|{text}".encode()).hexdigest()[:16]
        wav = adir / f"{sec['id']}.{key}.wav"
        if not wav.is_file():
            if dry:
                _silence(wav, sum(_weight(line_tts(ln)) for ln in sec["lines"]) / (lang.cpm / 60))
            else:
                rec = tasks.get(key)
                if not rec:
                    rec = {"task_id": _create(text, voice, lang.code), "section": sec["id"], "created": time.time()}
                    tasks[key] = rec
                    tasks_f.write_text(json.dumps(tasks, indent=1), encoding="utf-8")
                payload = _poll(rec["task_id"])
                url = (payload.get("metadata") or {}).get("audio_url")
                if not url:
                    raise RuntimeError(f"task {rec['task_id']} thiếu audio_url")
                raw = adir / f"{sec['id']}.{key}.src"
                raw.write_bytes(_req("GET", url).content)
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw),
                                "-ac", "1", "-ar", "44100", str(wav)], check=True)
                raw.unlink()
                rec["credit_cost"] = payload.get("credit_cost")
                tasks_f.write_text(json.dumps(tasks, indent=1), encoding="utf-8")
            credits += float((tasks.get(key) or {}).get("credit_cost") or 0)
        d = duration(wav)
        weights = [_weight(line_tts(ln)) for ln in sec["lines"]]
        total = sum(weights)
        cur = t
        for ln, w in zip(sec["lines"], weights):
            seg = d * w / total
            timeline.append({"line": ln["id"], "section": sec["id"], "start": round(cur, 3),
                             "end": round(cur + seg, 3)})
            cur += seg
        parts += [wav, gap]
        t += d + S.section_gap

    lst = adir / "concat.txt"
    lst.write_text("".join(f"file '{p.name}'\n" for p in parts), encoding="utf-8")
    narration = adir / "narration.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
                    "-i", str(lst), "-af", "loudnorm=I=-16:TP=-1.5:LRA=7", "-ar", "44100",
                    str(narration)], check=True)
    info = {"duration": round(t, 2), "lines": timeline, "dry": dry, "credits": credits}
    project.save(slug, "audio/timeline.json", info)
    return info
