"""Phân tích video mẫu từ link YouTube -> data/analysis/<yid>/.

Chạy:  .venv\\Scripts\\python tools\\analyze_extract.py <link hoặc id> [...] [--jobs 3]
Video được tải bản 480p vào data/ref/<yid>.mp4 (chỉ để cắt khung hình phân tích).
Mỗi video:
  meta.json        metadata YouTube (mô tả, tag, lượt xem/thích/bình luận, chapter, heatmap "most replayed", kênh)
  comments.json    top bình luận (sắp theo nổi bật)
  thumbnail.jpg    thumbnail gốc
  transcript.txt   lời thoại có mốc thời gian [mm:ss] (phụ đề YouTube; không có -> faster-whisper)
  scenes.json      các điểm chuyển cảnh (ffmpeg scene score) + thống kê nhịp dựng
  sheet_XX.jpg     ảnh ghép 4x4, 1 khung / 15 giây (cả video)
  hook.jpg         ảnh ghép 6x4, 1 khung / 2,5 giây (60 giây đầu)
  audio.json       độ to (LUFS), số khoảng lặng
  stats.json       tóm tắt số liệu (để agent đọc nhanh)
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT = DATA / "analysis"


def sh(args: list[str], timeout: int = 3600) -> subprocess.CompletedProcess:
    return subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)


def fmt(t: float) -> str:
    t = int(t)
    return f"{t // 60:02d}:{t % 60:02d}"


# ------------------------------------------------------------------ YouTube
def fetch_meta(yid: str, d: Path) -> dict:
    import yt_dlp
    if (d / "meta.json").exists():
        cached = json.loads((d / "meta.json").read_text(encoding="utf-8"))
        if not cached.get("error"):
            return cached
    # chỉ phụ đề tiếng Hàn (thêm ngôn ngữ = thêm request -> dễ bị 429), nghỉ giữa các request
    opts = {"quiet": True, "no_warnings": True, "skip_download": True, "getcomments": True,
            "sleep_interval_requests": 2, "sleep_interval_subtitles": 3, "ignoreerrors": False,
            "writesubtitles": True, "writeautomaticsub": True, "subtitleslangs": ["ko"],
            "subtitlesformat": "vtt", "outtmpl": str(d / "sub.%(ext)s"),
            "extractor_args": {"youtube": {"max_comments": ["40", "40", "0", "0"], "comment_sort": ["top"]}},
            "js_runtimes": {"node": {}}}
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(f"https://www.youtube.com/watch?v={yid}", download=True)
    keep = ["id", "title", "description", "tags", "categories", "upload_date", "duration", "view_count",
            "like_count", "comment_count", "channel", "channel_id", "channel_follower_count", "chapters",
            "heatmap", "language", "thumbnail", "age_limit", "availability", "is_live", "width", "height", "fps"]
    meta = {k: info.get(k) for k in keep}
    meta["automatic_captions_langs"] = sorted((info.get("automatic_captions") or {}).keys())[:10]
    meta["subtitles_langs"] = sorted((info.get("subtitles") or {}).keys())
    comments = [{"text": c.get("text"), "likes": c.get("like_count"), "author_is_uploader": c.get("author_is_uploader"),
                 "pinned": c.get("is_pinned"), "parent": c.get("parent")} for c in (info.get("comments") or [])]
    (d / "comments.json").write_text(json.dumps(comments, ensure_ascii=False, indent=1), encoding="utf-8")
    (d / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    thumb = meta.get("thumbnail")
    if thumb:
        for url in (f"https://i.ytimg.com/vi/{yid}/maxresdefault.jpg", thumb):
            try:
                (d / "thumbnail.jpg").write_bytes(urllib.request.urlopen(url, timeout=30).read())
                break
            except Exception:
                continue
    return meta


def vtt_to_transcript(vtt: Path) -> list[tuple[float, str]]:
    """VTT (kể cả phụ đề tự động kiểu cuộn) -> [(giây, câu)] không lặp."""
    lines, out, last = vtt.read_text(encoding="utf-8").splitlines(), [], ""
    t = 0.0
    for ln in lines:
        m = re.match(r"(\d+):(\d+):(\d+)\.(\d+) -->", ln)
        if m:
            h, mi, s, _ = map(int, m.groups())
            t = h * 3600 + mi * 60 + s
            continue
        if not ln.strip() or ln.startswith(("WEBVTT", "Kind:", "Language:", "NOTE")) or "-->" in ln:
            continue
        text = re.sub(r"<[^>]+>", "", ln).strip()
        if text and text != last and not (out and text in out[-1][1]):
            out.append((t, text))
            last = text
    return out


def transcript(yid: str, d: Path, video: Path) -> str:
    dst = d / "transcript.txt"
    if dst.exists():
        return "cached"
    subs = sorted(d.glob("sub.*.vtt"), key=lambda p: (".ko." not in p.name, "orig" in p.name))
    if subs:
        rows = vtt_to_transcript(subs[0])
        src = subs[0].name
    else:  # không có phụ đề: faster-whisper (python hệ thống có sẵn), GPU
        wav = d / "audio16k.wav"
        sh(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-ac", "1", "-ar", "16000", str(wav)])
        code = ("import sys,json; from faster_whisper import WhisperModel;"
                "m=WhisperModel('large-v3',device='cuda',compute_type='float16');"
                "seg,_=m.transcribe(sys.argv[1],language='ko',vad_filter=True);"
                "print(json.dumps([(s.start,s.text.strip()) for s in seg],ensure_ascii=False))")
        r = sh(["python", "-I", "-c", code, str(wav)], timeout=7200)
        rows = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else []
        wav.unlink(missing_ok=True)
        src = "faster-whisper large-v3" if rows else f"LỖI whisper: {r.stderr[-300:]}"
    body = "\n".join(f"[{fmt(t)}] {x}" for t, x in rows)
    dst.write_text(f"# nguồn: {src}\n{body}\n", encoding="utf-8")
    return src


# ------------------------------------------------------------------ hình / tiếng
FONT = "fontfile='C\\:/Windows/Fonts/arial.ttf'"
# Kênh dựng kiểu "nền stock tối + đồ hoạ dán chồng": đổi đồ hoạ cho điểm scene ~0.05–0.15, đổi nền / cắt cảnh
# rõ ~0.2+. Đo cả hai: "beat" (mọi thay đổi hình >= 0.05, cách nhau >= 0.8 s) và "cut" (>= 0.2).
BEAT, CUT, MIN_GAP = 0.05, 0.20, 0.8


def scenes(video: Path, d: Path, duration: float) -> dict:
    if (d / "scenes.json").exists():
        return json.loads((d / "scenes.json").read_text(encoding="utf-8"))
    r = sh(["ffmpeg", "-hide_banner", "-hwaccel", "cuda", "-i", str(video), "-an",
            "-vf", f"fps=6,scale=320:-2,select='gt(scene,0.03)',metadata=print:key=lavfi.scene_score",
            "-f", "null", "-"])
    pairs = re.findall(r"pts_time:([\d.]+)[^\n]*\n[^\n]*lavfi\.scene_score=([\d.]+)", r.stderr)
    if not pairs:  # GPU không giải mã được: CPU
        r = sh(["ffmpeg", "-hide_banner", "-i", str(video), "-an",
                "-vf", f"fps=6,scale=320:-2,select='gt(scene,0.03)',metadata=print:key=lavfi.scene_score",
                "-f", "null", "-"])
        pairs = re.findall(r"pts_time:([\d.]+)[^\n]*\n[^\n]*lavfi\.scene_score=([\d.]+)", r.stderr)
    pts = [(float(t), float(s)) for t, s in pairs]

    def events(th: float) -> list[float]:
        out = []
        for t, s in pts:
            if s >= th and (not out or t - out[-1] >= MIN_GAP):
                out.append(t)
        return out

    beats, cuts = events(BEAT), events(CUT)

    def seg_stats(ev: list[float]) -> dict:
        bounds = [0.0] + ev + [duration]
        segs = [b - a for a, b in zip(bounds, bounds[1:]) if b > a]
        per_min = [0] * (int(duration // 60) + 1)
        for c in ev:
            per_min[min(int(c // 60), len(per_min) - 1)] += 1
        return {"count": len(ev), "avg_gap_sec": round(sum(segs) / len(segs), 2) if segs else None,
                "median_gap_sec": round(sorted(segs)[len(segs) // 2], 2) if segs else None,
                "first_60s": sum(c < 60 for c in ev), "per_minute": per_min,
                "longest_static": sorted(((round(s, 1), fmt(a)) for a, s in zip(bounds, segs)), reverse=True)[:5]}

    res = {"method": f"ffmpeg scene score @6fps; beat>={BEAT}, cut>={CUT}, gap>={MIN_GAP}s",
           "beats": seg_stats(beats), "cuts": seg_stats(cuts),
           "beat_times": [round(b, 1) for b in beats], "cut_times": [round(c, 1) for c in cuts],
           "score_hist": {f">={th}": sum(s >= th for _, s in pts) for th in (0.03, 0.05, 0.1, 0.2, 0.3, 0.5)}}
    (d / "scenes.json").write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    return res


def sheets(video: Path, d: Path) -> None:
    stamp = f"drawtext={FONT}:text='%{{pts\\:hms}}':x=6:y=6:fontsize=20:fontcolor=yellow:box=1:boxcolor=black@0.7"
    if not list(d.glob("sheet_*.jpg")):  # cả video: 1 khung / 15 s, 16 khung một ảnh (= 4 phút)
        r = sh(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-vf",
                f"fps=1/15,scale=480:-2,{stamp},tile=4x4", "-q:v", "4", str(d / "sheet_%02d.jpg")])
        if r.returncode:
            print(f"sheet lỗi {video.name}: {r.stderr[-300:]}", flush=True)
    if not (d / "hook.jpg").exists():  # 60 giây đầu: 1 khung / 2,5 s
        sh(["ffmpeg", "-y", "-v", "error", "-t", "60", "-i", str(video), "-vf",
            f"fps=1/2.5,scale=400:-2,{stamp},tile=6x4", "-frames:v", "1", "-q:v", "4", str(d / "hook.jpg")])


def beat_frames(video: Path, d: Path) -> int:
    """Một khung tại MỖI lần hình đổi (beat, lấy sau beat 0,7 s để đồ hoạ hiện xong) -> beats_XX.jpg (ảnh ghép 5x4,
    có mốc giờ). Đủ mọi màn đồ hoạ khác nhau của video, không lặp khung tĩnh."""
    if list(d.glob("beats_*.jpg")):
        return len(list(d.glob("beats_*.jpg")))
    sc = json.loads((d / "scenes.json").read_text(encoding="utf-8"))
    times = [0.0] + sc["beat_times"]
    if not times:
        return 0
    # select theo các mốc: between(t, x+0.7, x+0.7+1/6) -> đúng 1 khung mỗi mốc (sau fps=6)
    expr = "+".join(f"between(t,{t + 0.7:.2f},{t + 0.7 + 0.166:.3f})" for t in times)
    script = d / "_beats.txt"  # biểu thức dài: đưa qua file filter script
    stamp = f"drawtext={FONT}:text='%{{pts\\:hms}}':x=6:y=6:fontsize=18:fontcolor=yellow:box=1:boxcolor=black@0.7"
    script.write_text(f"fps=6,select='{expr}',scale=384:-2,{stamp},tile=5x4", encoding="utf-8")
    r = sh(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-filter_script:v", str(script), "-fps_mode", "passthrough",
            "-q:v", "4", str(d / "beats_%02d.jpg")])
    script.unlink(missing_ok=True)
    if r.returncode:
        print(f"beat frames lỗi {video.name}: {r.stderr[-300:]}", flush=True)
    return len(list(d.glob("beats_*.jpg")))


def audio(video: Path, d: Path) -> dict:
    if (d / "audio.json").exists():
        return json.loads((d / "audio.json").read_text(encoding="utf-8"))
    r = sh(["ffmpeg", "-hide_banner", "-i", str(video), "-vn", "-af",
            "ebur128=framelog=quiet,silencedetect=n=-40dB:d=0.6", "-f", "null", "-"])
    lufs = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
    sil = re.findall(r"silence_duration: ([\d.]+)", r.stderr)
    res = {"integrated_lufs": float(lufs[-1]) if lufs else None, "silences_over_0_6s": len(sil),
           "silence_total_sec": round(sum(map(float, sil)), 1)}
    (d / "audio.json").write_text(json.dumps(res), encoding="utf-8")
    return res


# ------------------------------------------------------------------ link -> bản 480p
def yid_of(link: str) -> str:
    m = re.search(r"(?:v=|youtu\.be/|shorts/|live/)([\w-]{11})", link)
    if m:
        return m.group(1)
    if re.fullmatch(r"[\w-]{11}", link):
        return link
    raise SystemExit(f"không nhận ra link YouTube: {link}")


def fetch_ref(link: str) -> dict:
    """Tải bản 480p (đủ để cắt khung hình) vào data/ref/<yid>.mp4 nếu chưa có."""
    import yt_dlp
    yid = yid_of(link)
    ref = DATA / "ref"
    ref.mkdir(parents=True, exist_ok=True)
    out = ref / f"{yid}.mp4"
    title = yid
    if not out.exists():
        opts = {"format": "bv*[height<=480][ext=mp4]+ba[ext=m4a]/b[height<=480]/b", "merge_output_format": "mp4",
                "outtmpl": str(ref / f"{yid}.%(ext)s"), "quiet": True, "no_warnings": True, "noprogress": True,
                "js_runtimes": {"node": {}}}  # thiếu JS runtime thì YouTube trả 403 khi tải
        with yt_dlp.YoutubeDL(opts) as y:
            info = y.extract_info(f"https://www.youtube.com/watch?v={yid}", download=True)
            title = info.get("title") or yid
        print(f"tải {yid}: {title}", flush=True)
    return {"yid": yid, "id": yid, "title": title, "status": "done"}


# ------------------------------------------------------------------ một video
def one(job: dict) -> str:
    yid = job["yid"]
    d = OUT / yid
    d.mkdir(parents=True, exist_ok=True)
    video = next(iter(sorted((DATA / "ref").glob(f"{yid}.*"))), None) or \
        next(iter(sorted((DATA / "downloads").glob(f"{job['id']}.*"))), None)
    if video is None:
        return f"{yid}: KHÔNG thấy file"
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))  # đã lấy ở bước tuần tự (main)
    dur = float(meta.get("duration") or job.get("duration") or 0)
    src = transcript(yid, d, video)
    sc = scenes(video, d, dur)
    sheets(video, d)
    beat_frames(video, d)
    au = audio(video, d)
    text = (d / "transcript.txt").read_text(encoding="utf-8")
    chars = len(re.sub(r"\[\d+:\d+\]|\s|^#.*$", "", text, flags=re.M))
    hm = meta.get("heatmap") or []
    peaks = sorted(hm, key=lambda h: -h.get("value", 0))[:5]
    stats = {"yid": yid, "file": video.name, "title": meta.get("title"), "duration_min": round(dur / 60, 1),
             "upload_date": meta.get("upload_date"), "views": meta.get("view_count"), "likes": meta.get("like_count"),
             "comments": meta.get("comment_count"), "subscribers": meta.get("channel_follower_count"),
             "like_per_1k_views": round(1000 * (meta.get("like_count") or 0) / max(1, meta.get("view_count") or 1), 1),
             "chapters": [(fmt(c["start_time"]), c["title"]) for c in meta.get("chapters") or []],
             "most_replayed_peaks": [(fmt(p["start_time"]), round(p["value"], 2)) for p in peaks],
             "transcript_source": src, "speech_chars_per_min": round(chars / max(dur / 60, 1)),
             "visual_beats": sc["beats"]["count"], "beat_avg_gap_sec": sc["beats"]["avg_gap_sec"],
             "beats_first_60s": sc["beats"]["first_60s"], "hard_cuts": sc["cuts"]["count"],
             "cut_avg_gap_sec": sc["cuts"]["avg_gap_sec"], **au,
             "sheets": sorted(p.name for p in d.glob("sheet_*.jpg")),
             "beat_sheets": sorted(p.name for p in d.glob("beats_*.jpg"))}
    (d / "stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")
    return (f"{yid}: ok ({src}, {sc['beats']['count']} beat / {sc['cuts']['count']} cut, "
            f"{len(stats['sheets'])} sheet, views={meta.get('view_count')})")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("links", nargs="*", help="link YouTube hoặc id video")
    ap.add_argument("--only", nargs="*", help="chỉ phân tích lại các id đã có")
    ap.add_argument("--jobs", type=int, default=3)
    a = ap.parse_args()
    jobs = [fetch_ref(x) for x in a.links]
    if not a.links:   # không có link: phân tích lại các video đã tải trong data/ref (và data/jobs.json cũ nếu có)
        old = DATA / "jobs.json"
        jobs = [j for j in json.loads(old.read_text(encoding="utf-8")) if j["status"] == "done"] if old.exists() else []
        known = {j["yid"] for j in jobs}
        jobs += [{"yid": v.stem, "id": v.stem, "title": v.stem} for v in sorted((DATA / "ref").glob("*.mp4"))
                 if v.stem not in known]
    if a.only:
        jobs = [j for j in jobs if j["yid"] in a.only]
    OUT.mkdir(parents=True, exist_ok=True)
    # metadata + bình luận + phụ đề: TUẦN TỰ, nghỉ giữa video (YouTube chặn 429 nếu dồn request)
    import time
    for j in jobs:
        d = OUT / j["yid"]
        d.mkdir(parents=True, exist_ok=True)
        cached = (d / "meta.json").exists() and not json.loads((d / "meta.json").read_text(encoding="utf-8")).get("error")
        for attempt in range(4):  # 429: chờ 2, 4, 8 phút rồi thử lại
            try:
                m = fetch_meta(j["yid"], d)
                print(f"meta {j['yid']}: views={m.get('view_count')} comments={m.get('comment_count')}", flush=True)
                break
            except Exception as exc:
                msg = str(exc)
                if "429" in msg and attempt < 3:
                    wait = 120 * 2 ** attempt
                    print(f"meta {j['yid']}: 429 — chờ {wait // 60} phút rồi thử lại", flush=True)
                    time.sleep(wait)
                    continue
                print(f"meta {j['yid']}: LỖI {msg[:200]}", flush=True)
                (d / "meta.json").write_text(json.dumps({"title": j["title"], "duration": j.get("duration"),
                                                         "error": msg[:300]}, ensure_ascii=False), encoding="utf-8")
                break
        if not cached:
            time.sleep(20)  # tải từ từ giữa các video: tránh 429
    with cf.ThreadPoolExecutor(a.jobs) as ex:
        for msg in ex.map(one, jobs):
            print(msg, flush=True)


if __name__ == "__main__":
    sys.exit(main())
