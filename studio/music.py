"""Nhạc nền: nhẹ, chỉ đi kèm giọng đọc.

Kho nhạc: data/music/ - chủ kênh tải từ YouTube Studio > Thư viện âm thanh (mp3/wav/m4a) rồi thả vào đây.
Nếu trang thư viện ghi "cần ghi nguồn", lưu dòng ghi nguồn vào <tên file>.txt cạnh file nhạc: dòng đó tự vào mô tả video.

Máy tự nghe (phân tích) từng bài: độ dồn nhịp (onset/giây), độ sáng (tâm phổ), độ biến động âm lượng, rồi chấm
điểm "êm". Mỗi video lấy một danh sách các bài êm nhất, xoay vòng theo số video để hai video liền nhau không cùng
nhạc, nối các bài bằng crossfade đủ dài cho video. Khi trộn: nhạc thấp hơn giọng ~24 dB, tự hạ thêm khi có tiếng
nói (sidechain), mở đầu fade-in, cuối fade-out.
package.json "music": "none" để tắt, hoặc "<tên file>" / ["a.mp3", "b.mp3"] để chọn tay."""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np

from . import config, project

MUSIC_DIR = config.ROOT / "data" / "music"
EXTS = {".mp3", ".wav", ".m4a", ".ogg", ".flac", ".aac"}
SR = 11025
BELOW_VOICE_DB = 24.0      # nhạc nằm dưới giọng bao nhiêu dB (trước khi bị hạ thêm lúc có tiếng nói)
XFADE = 4.0                # giây crossfade giữa hai bài


def _pcm(path: Path, sr: int = SR, seconds: float | None = None) -> np.ndarray:
    cmd = ["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(sr)]
    if seconds:
        cmd += ["-t", str(seconds)]
    out = subprocess.run([*cmd, "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(out, dtype=np.float32)


def _rms_db(x: np.ndarray, sr: int = SR) -> float:
    """Độ lớn trung bình của phần có tiếng (bỏ khoảng lặng)."""
    n = sr // 10
    fr = x[: len(x) // n * n].reshape(-1, n)
    db = 20 * np.log10(np.sqrt((fr ** 2).mean(1)) + 1e-9)
    loud = db[db > db.max() - 30] if len(db) else db
    return float(loud.mean()) if len(loud) else -90.0


def features(path: Path) -> dict:
    """Nghe một bài: thời lượng, độ lớn, onset/giây, tâm phổ (Hz), độ biến động âm lượng (dB)."""
    x = _pcm(path)
    dur = len(x) / SR
    win, hop = 1024, 512
    if len(x) < win * 4:
        return {"dur": dur, "rms": -90.0, "onsets": 0.0, "centroid": 0.0, "var": 0.0}
    idx = np.arange(0, len(x) - win, hop)
    frames = np.stack([x[i:i + win] for i in idx]) * np.hanning(win)
    mag = np.abs(np.fft.rfft(frames, axis=1))
    freqs = np.fft.rfftfreq(win, 1 / SR)
    energy = mag.sum(1) + 1e-9
    centroid = float(np.median((mag * freqs).sum(1) / energy))
    flux = np.maximum(np.diff(mag, axis=0), 0).sum(1)
    thr = np.median(flux) + 2.5 * flux.std()
    peaks = (flux[1:-1] > thr) & (flux[1:-1] >= flux[:-2]) & (flux[1:-1] >= flux[2:])
    onsets = float(peaks.sum() / dur)
    sec = SR
    secs = x[: len(x) // sec * sec].reshape(-1, sec)
    sdb = 20 * np.log10(np.sqrt((secs ** 2).mean(1)) + 1e-9)
    sdb = sdb[sdb > sdb.max() - 35] if len(sdb) else sdb
    return {"dur": round(dur, 2), "rms": round(_rms_db(x), 2), "onsets": round(onsets, 3),
            "centroid": round(centroid, 1), "var": round(float(sdb.std()) if len(sdb) else 0.0, 2)}


def calm_score(f: dict) -> float:
    """Càng thấp càng êm: ít nhịp dồn, âm trầm ấm, âm lượng đều."""
    return round(f["onsets"] / 1.5 + f["centroid"] / 1500 + f["var"] / 4, 3)


def tracks() -> list[dict]:
    """Mọi bài trong kho kèm đặc trưng (cache theo tên + cỡ + giờ sửa) và điểm êm, êm nhất trước."""
    if not MUSIC_DIR.is_dir():
        return []
    cache_f = MUSIC_DIR / "_analysis.json"
    cache = json.loads(cache_f.read_text(encoding="utf-8")) if cache_f.is_file() else {}
    out, changed = [], False
    for p in sorted(MUSIC_DIR.iterdir()):
        if p.suffix.lower() not in EXTS:
            continue
        st = p.stat()
        key = f"{p.name}|{st.st_size}|{int(st.st_mtime)}"
        if key not in cache:
            try:
                cache[key] = features(p)
            except Exception as e:                # file hỏng / định dạng lạ: bỏ qua bài này, không dừng dựng
                print(f"nhạc nền: bỏ qua {p.name} ({type(e).__name__})")
                cache[key] = {"dur": 0.0, "rms": -90.0, "onsets": 0.0, "centroid": 0.0, "var": 0.0}
            changed = True
        f = dict(cache[key])
        credit = p.with_suffix(".txt")
        out.append({"name": p.name, "path": p, **f, "calm": calm_score(f),
                    "credit": credit.read_text(encoding="utf-8").strip().splitlines()[0] if credit.is_file()
                    and credit.read_text(encoding="utf-8").strip() else ""})
    if changed:
        live = {f"{t['name']}|{t['path'].stat().st_size}|{int(t['path'].stat().st_mtime)}" for t in out}
        cache_f.write_text(json.dumps({k: v for k, v in cache.items() if k in live}, ensure_ascii=False, indent=1),
                           encoding="utf-8")
    return sorted(out, key=lambda t: t["calm"])


def plan(slug: str, need: float) -> list[dict]:
    """Danh sách bài cho video dài need giây (đã tính crossfade). [] = không nhạc."""
    choice = project.load(slug, "package.json", {}).get("music")
    if choice == "none":
        return []
    lib = [t for t in tracks() if t["dur"] >= 30]
    if not lib:
        return []
    if choice:
        want = [choice] if isinstance(choice, str) else list(choice)
        lib = [t for n in want for t in lib if t["name"] == n] or lib
        pool = lib
    else:
        pool = lib[: max(1, (len(lib) + 1) // 2)]     # nửa êm nhất của kho
        # xoay vòng theo video: video liền nhau mở đầu bằng bài khác nhau
        k = int(hashlib.sha1(slug.encode()).hexdigest(), 16) % len(pool)
        pool = pool[k:] + pool[:k]
    seq, total, i = [], 0.0, 0
    while total < need + 1:
        t = pool[i % len(pool)]
        seq.append(t)
        total += t["dur"] - (XFADE if seq[1:] else 0)
        i += 1
    return seq


def mix_args(slug: str, narration: Path, dur: float, first_input: int) -> tuple[list[str], str, list[dict]] | None:
    """(input args, filter_complex lấy [a] từ giọng ở input 1, danh sách bài) để ghép nhạc nền; None = không nhạc.
    Giọng là input 1 của lệnh ghép cuối; các bài nhạc là input first_input trở đi."""
    seq = plan(slug, dur)
    if not seq:
        return None
    voice_db = _rms_db(_pcm(narration, seconds=180))
    inputs, chains = [], []
    for j, t in enumerate(seq):
        inputs += ["-i", str(t["path"])]
        g = voice_db - BELOW_VOICE_DB - t["rms"]
        chains.append(f"[{first_input + j}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
                      f"volume={g:.2f}dB[m{j}]")
    cur = "m0"
    for j in range(1, len(seq)):
        chains.append(f"[{cur}][m{j}]acrossfade=d={XFADE}:c1=tri:c2=tri[x{j}]")
        cur = f"x{j}"
    chains.append(f"[{cur}]atrim=0:{dur:.3f},afade=t=in:d=3,afade=t=out:st={max(0.0, dur - 6):.3f}:d=6[mus]")
    chains.append("[1:a]aresample=48000,aformat=sample_fmts=fltp,pan=stereo|c0=c0|c1=c0,asplit[voice][sc]")   # giọng giữ nguyên độ lớn
    # có tiếng nói thì nhạc tự hạ thêm (~6-8 dB), ngắt câu thì nhạc nhẹ nhàng lên lại
    chains.append("[mus][sc]sidechaincompress=threshold=0.03:ratio=5:attack=40:release=900:makeup=1[duck]")
    chains.append("[voice][duck]amix=inputs=2:normalize=0:duration=first,alimiter=limit=0.95[a]")
    return inputs, ";".join(chains), seq


def credits(slug: str) -> list[str]:
    """Dòng ghi nguồn nhạc cho mô tả (chỉ bài nào có file .txt ghi nguồn)."""
    rec = project.load(slug, "frames/music.json", {})
    return [c for c in dict.fromkeys(t.get("credit", "") for t in rec.get("tracks", [])) if c]
