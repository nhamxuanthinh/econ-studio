"""Đo độ chính xác canh mốc câu (studio/align.py) trên giọng thật có mốc chuẩn biết trước.

Dữ liệu: mỗi câu đọc thành một wav riêng (tools/make_align_lines.ps1, giọng SAPI của Windows),
nối lại với khoảng ngắt tự nhiên thay đổi (0.2–0.75 s) -> biết chính xác câu bắt đầu lúc nào,
còn tốc độ đọc từng câu là tốc độ thật. Có thêm bản nhiễu nền (như audio nén / phòng thu).

  python tools/eval_align.py <thư mục có lines/ và sections.json>
"""
from __future__ import annotations

import json
import re
import sys
import wave
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from studio import align, tts  # noqa: E402

PAUSES = [0.42, 0.28, 0.6, 0.35, 0.75, 0.22, 0.5, 0.31, 0.66, 0.4]
HARD = [0.18, 0.15, 0.3, 0.16, 0.22, 0.15, 0.2, 0.17]          # ngắt cuối câu ngắn, có khi ngắn hơn dấu phẩy


def read(p: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(p)) as w:
        sr = w.getframerate()
        a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    return a, sr


def trim(a: np.ndarray, sr: int, thr: float = 0.01) -> np.ndarray:
    idx = np.where(np.abs(a) > thr)[0]
    return a[max(idx[0] - int(0.02 * sr), 0): idx[-1] + int(0.05 * sr)] if len(idx) else a


def build(lines: list[Path], out: Path, noise: float, shift: int, pauses: list[float] = PAUSES) -> list[float]:
    parts, starts, t, sr = [], [], 0.0, None
    for i, p in enumerate(lines):
        a, sr = read(p)
        a = trim(a, sr)
        if i:
            pause = np.zeros(int(pauses[(i + shift) % len(pauses)] * sr), np.float32)
            parts.append(pause)
            t += len(pause) / sr
        else:
            parts.append(np.zeros(int(0.12 * sr), np.float32))
            t += 0.12
        starts.append(t)
        parts.append(a)
        t += len(a) / sr
    parts.append(np.zeros(int(0.35 * sr), np.float32))
    a = np.concatenate(parts)
    if noise:
        a = a + np.random.default_rng(shift).normal(0, noise, len(a)).astype(np.float32)
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((np.clip(a, -1, 1) * 32767).astype(np.int16).tobytes())
    return starts


def main(d: Path) -> dict:
    secs = json.loads((d / "sections.json").read_text(encoding="utf-8"))
    groups = defaultdict(list)
    for p in sorted((d / "lines").glob("*.wav")):
        g, k = p.stem.rsplit("_", 1)
        groups[g].append((int(k), p))
    # bộ thử: từng đoạn (ngắt thường), từng đoạn (ngắt ngắn), và đoạn DÀI = nối mọi đoạn cùng giọng/tốc độ
    cases = []
    for g, items in sorted(groups.items()):
        lang, si = g.split("_")[0], int(g.split("_")[1])
        files = [p for _, p in sorted(items)]
        cases.append((g, secs[lang][si - 1], files, PAUSES))
        cases.append((g + "_hard", secs[lang][si - 1], files, HARD))
    longs = defaultdict(lambda: ([], []))
    for g, items in sorted(groups.items()):
        lang, si, voice, rate = g.split("_")
        t, f = longs[(lang, voice, rate)]
        t += secs[lang][int(si) - 1]
        f += [p for _, p in sorted(items)]
    for (lang, voice, rate), (t, f) in longs.items():
        cases.append((f"long_{lang}_{voice}_{rate}", t, f, PAUSES))
        cases.append((f"long_{lang}_{voice}_{rate}_hard", t, f, HARD))
    res = defaultdict(list)
    worst = []
    for n, (name, texts, files, pauses) in enumerate(cases):
        kind = ("long" if name.startswith("long") else "section") + ("_hard" if name.endswith("hard") else "")
        for noise in (0.0, 0.004):
            out = d / f"mix_{name}_{int(noise * 1000)}.wav"
            truth = build(files, out, noise, n, pauses)
            dur = tts.duration(out)
            w = [align.weight(t) for t in texts]
            cum = np.cumsum(w)[:-1] / sum(w)
            old = [0.0] + list(dur * cum)
            new, info = align.boundaries(dur, texts, align.silences(out))
            for meth, pred in (("old", old), ("new", new)):
                errs = [abs(a - b) for a, b in zip(pred[1:], truth[1:])]
                res[f"{meth}/{kind}"] += errs
                if meth == "new":
                    worst.append((round(max(errs), 3), out.name, info))
    rep = {k: {"n": len(v), "mean": round(float(np.mean(v)), 3), "p95": round(float(np.percentile(v, 95)), 3),
               "max": round(float(np.max(v)), 3), "over_0.3s": int(sum(e > 0.3 for e in v))} for k, v in sorted(res.items())}
    rep["worst"] = sorted(worst, reverse=True)[:5]
    return rep


if __name__ == "__main__":
    print(json.dumps(main(Path(sys.argv[1])), ensure_ascii=False, indent=1))
