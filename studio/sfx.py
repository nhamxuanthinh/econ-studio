"""Hiệu ứng âm thanh (SFX) dưới giọng đọc - luật biên tập cố định, giống chuyển cảnh: mỗi loại khoảnh khắc luôn
một âm (không ngẫu nhiên), chỉ đặt ở chỗ có nghĩa, thưa (khán giả 60+ không thích video ồn).

Kho âm: studio/sounds/*.mp3 (chủ kênh tự làm, nằm trong git; xem studio/sounds/README.md).
Mỗi âm vang lên đúng lúc câu bắt đầu, tức lúc thẻ của câu hiện ra.
beats.json ghi đè cho từng câu: "sfx": "none" | "<tên âm>" | ["<tên âm>", ...].
package.json "sfx": "none" để tắt cả video.
Dùng chung cho MỌI ngôn ngữ (ko, ja, ngôn ngữ thêm sau): luật chỉ đọc loại thẻ / loại đoạn / ký hiệu, không đọc chữ.
Không thêm luật dựa vào từ ngữ của một thứ tiếng; ký hiệu thì nhận cả bản toàn khổ (? ？, ↑)."""
from __future__ import annotations

import subprocess
import wave
from pathlib import Path

import numpy as np

from . import project

SOUNDS_DIR = Path(__file__).parent / "sounds"
SR = 44100
BELOW_VOICE_DB = 12.0   # khoảnh khắc to nhất của âm nằm dưới độ lớn trung bình của giọng bao nhiêu dB
MIN_GAP = 9.0           # giây tối thiểu giữa hai âm, trừ âm ưu tiên 1 (focus, cú lật, câu cuối)

# (ưu tiên, âm, lý do) - ưu tiên 1 luôn được đặt; 2-3 phải cách âm trước >= MIN_GAP; cùng câu lấy ưu tiên cao nhất
RULES = {
    "focus":     (1, "reveal",     "thẻ focus: câu chốt hiện ra"),
    "twist":     (1, "whoosh",     "vào cú lật (zoomin)"),
    "outro":     (1, "shimmer_up", "câu cuối video"),
    "open":      (2, "sparkle",    "câu đầu video"),
    "term":      (2, "ding_up",    "thẻ term: thuật ngữ cần nhớ"),
    "question":  (2, "hmm",        "thẻ question: câu hỏi A/B"),
    "evidence":  (2, "whoosh",     "thẻ clip (bằng chứng thật) trượt vào"),
    "tips":      (2, "success",    "vào phần mẹo: tin tốt, việc làm được"),
    "big_ask":   (3, "hmm",        "thẻ big có dấu hỏi"),
    "big":       (3, "ding",       "thẻ big mở phần: thứ nhất/thứ hai, xếp hạng"),
    "up":        (3, "rise",       "số liệu có mũi tên ↑"),
    "checklist": (3, "pop",        "thẻ checklist"),
    "character": (3, "plunk",      "nhân vật xuất hiện"),
    "drop":      (3, "pop",        "ảnh/sticker đầu tiên của một phần"),
}
DATA_CARDS = {"stat", "vs", "bars", "donut", "gauge", "timeline"}
ASK = ("?", "？")           # dấu hỏi thường và toàn khổ (tiếng Nhật)


def names() -> list[str]:
    return sorted(p.stem for p in SOUNDS_DIR.glob("*.mp3"))


def _why(i: int, n: int, cards: list[dict], kind: str, sec_start: bool, new_clip: bool, new_char: bool) -> list[str]:
    """Mọi lý do hợp với câu thứ i (chưa xét ưu tiên / khoảng cách)."""
    types = {c.get("type") for c in cards}
    out = []
    if "focus" in types:
        out.append("focus")
    if sec_start and kind == "twist":
        out.append("twist")
    if i == 0:
        out.append("open")
    if i == n - 1:
        out.append("outro")
    if "term" in types:
        out.append("term")
    if "question" in types:
        out.append("question")
    if new_clip:
        out.append("evidence")
    if sec_start and kind == "tips":
        out.append("tips")
    for c in cards:
        if c.get("type") == "big" and any(q in str(c.get("text", "")) for q in ASK):
            out.append("big_ask")
        elif c.get("type") == "big" and sec_start:       # chỉ thẻ big mở phần (thứ nhất/thứ hai/hạng 7, mọi ngôn ngữ)
            out.append("big")
    if any(c.get("type") in DATA_CARDS and "↑" in str(c) for c in cards):
        out.append("up")
    if "checklist" in types:
        out.append("checklist")
    if new_char:
        out.append("character")
    if sec_start and types & {"sticker", "polaroid"}:
        out.append("drop")
    return out


def plan(slug: str, specs: list[dict]) -> list[dict]:
    """[{at, line, sound, why}] cho video; specs là frames/frames.json (start = giây trên dòng thời gian video)."""
    if project.load(slug, "package.json", {}).get("sfx") == "none":
        return []
    sc = project.load(slug, "script.json", {"sections": []})
    sec_of = {ln["id"]: sec for sec in sc["sections"] for ln in sec["lines"]}
    beats = {b.get("line"): b for b in project.load(slug, "beats.json", {"beats": []}).get("beats", [])}
    have = set(names())
    out, last, prev_sec, prev_clip, prev_char = [], -1e9, None, "", ""
    for i, sp in enumerate(specs):
        sec = sec_of.get(sp["line"], {})
        cards = sp.get("beat", {}).get("cards") or []
        chars = [c.get("src", "") for c in cards if c.get("type") == "character"]
        char = chars[0] if chars else ""
        whys = _why(i, len(specs), cards, sec.get("kind", ""), sec.get("id") != prev_sec,
                    bool(sp.get("clip")) and sp.get("clip") != prev_clip, bool(char) and char != prev_char)
        prev_sec, prev_clip, prev_char = sec.get("id"), sp.get("clip", ""), char or prev_char
        o = beats.get(sp["line"], {}).get("sfx")
        if o:                                            # đạo diễn hình ghi đè cho đúng câu này
            if o == "none":
                continue
            for k, s in enumerate([o] if isinstance(o, str) else list(o)):
                if s not in have:
                    raise ValueError(f"{sp['line']}: không có âm '{s}' trong {SOUNDS_DIR} (có: {', '.join(sorted(have))})")
                out.append({"at": round(sp["start"] + 0.25 * k, 3), "line": sp["line"], "sound": s, "why": "beats"})
            last = sp["start"]
            continue
        if not whys:
            continue
        best = min(whys, key=lambda w: RULES[w][0])
        pri, sound, why = RULES[best]
        if pri > 1 and sp["start"] - last < MIN_GAP:
            continue
        out.append({"at": round(sp["start"], 3), "line": sp["line"], "sound": sound, "why": why})
        last = sp["start"]
    return out


def _pcm(path: Path) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


def _level_db(x: np.ndarray, peak: bool = False) -> float:
    """Độ lớn trung bình phần có tiếng (khung 50 ms, bỏ khung nhỏ hơn đỉnh 30 dB); peak=True: khung to nhất."""
    n = SR // 20
    fr = x[: max(n, len(x) // n * n)]
    fr = np.pad(fr, (0, (-len(fr)) % n)).reshape(-1, n)
    db = 20 * np.log10(np.sqrt((fr ** 2).mean(1)) + 1e-9)
    if peak:
        return float(db.max())
    loud = db[db > db.max() - 30]
    return float(loud.mean()) if len(loud) else -90.0


def mix(slug: str, specs: list[dict], narration: Path) -> Path | None:
    """Ghép SFX vào bản sao giọng đọc (audio/narration_sfx.wav) và ghi frames/sfx.json. None = không có âm nào."""
    events = plan(slug, specs)
    project.save(slug, "frames/sfx.json", events)
    if not events:
        return None
    voice = _pcm(narration)
    voice_db = _level_db(voice[: SR * 180])
    cache: dict[str, np.ndarray] = {}
    for e in events:
        if e["sound"] not in cache:
            s = _pcm(SOUNDS_DIR / f"{e['sound']}.mp3")
            cache[e["sound"]] = s * 10 ** ((voice_db - BELOW_VOICE_DB - _level_db(s, peak=True)) / 20)
    end = max(len(voice), max(int(e["at"] * SR) + len(cache[e["sound"]]) for e in events))
    y = np.zeros(end, dtype=np.float32)
    y[: len(voice)] = voice
    for e in events:
        s, k = cache[e["sound"]], int(e["at"] * SR)
        y[k: k + len(s)] += s
    a = np.abs(y)                                        # nén mềm phần vượt 0.9 (hiếm: âm đã nhỏ hơn giọng nhiều)
    y = np.where(a > 0.9, np.sign(y) * (0.9 + 0.1 * np.tanh((a - 0.9) / 0.1)), y)
    out = narration.with_name("narration_sfx.wav")
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(y, -1, 1) * 32767).astype("<i2").tobytes())
    return out
