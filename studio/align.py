"""Canh mốc từng câu trong một đoạn audio đọc liền (một task TTS = một đoạn nhiều câu).

Ước tính theo số ký tự (tts._weight) sai dần ở giữa đoạn vì giọng đọc nhanh chậm không đều. Giọng đọc
ngắt ở cuối mỗi câu, nên ranh giới thật nằm trong một khoảng lặng. Ở đây:

  1. dò khoảng lặng bằng ffmpeg silencedetect (bỏ khoảng lặng đầu/cuối đoạn);
  2. ước tính ranh giới theo trọng số chữ, trải trên phần CÓ TIẾNG (không tính lặng đầu/cuối);
  3. ghép các ranh giới (theo thứ tự) với các khoảng lặng (theo thứ tự) bằng quy hoạch động:
     gần ước tính thì rẻ, khoảng lặng dài (cuối câu) thì rẻ hơn khoảng ngắn (dấu phẩy), bỏ qua
     khoảng lặng thì miễn phí, để một ranh giới không ghép thì phạt;
  4. ranh giới đã ghép = cuối khoảng lặng (lúc câu sau bắt đầu nói), lùi nhẹ cho phụ đề hiện kịp;
     ranh giới không ghép nội suy giữa hai mốc đã ghép.

Nếu TTS trả mốc thật (transcript), đưa vào `anchors`: chúng được coi như khoảng lặng rất tin cậy.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

LEAD = 0.08            # câu mới hiện sớm hơn tiếng nói một chút
SIG = 0.28             # độ lệch tốc độ đọc cho phép giữa các câu (log)
CAP = 0.6              # khoảng lặng dài hơn mức này không được thưởng thêm
BONUS = 2.0            # thưởng cho ranh giới rơi vào khoảng lặng dài
COMMA_PEN = 0.9        # phạt mỗi chỗ ngắt dài trong câu lệch với số dấu phẩy của câu
LONG = 0.2             # khoảng lặng từ mức này là "chỗ ngắt dài"
NOISE = "-32dB"
MIN_SIL = 0.10


def silences(path: Path, noise: str = NOISE, min_len: float = MIN_SIL) -> list[tuple[float, float]]:
    out = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af",
                          f"silencedetect=noise={noise}:d={min_len}", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", out)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", out)]
    if len(ends) < len(starts):                      # lặng tới hết file
        ends.append(float("inf"))
    return list(zip(starts, ends))


COMMA = re.compile(r"[,，、;；:：…·]")


def weight(text: str) -> float:
    """Trọng số thời lượng: ký tự không tính khoảng trắng + nghỉ ở dấu câu."""
    w = len(re.sub(r"\s", "", text))
    w += 3 * len(re.findall(r"[.?!…。？！]", text)) + 1.5 * len(COMMA.findall(text))
    return max(w, 1)


def boundaries(duration: float, texts: list[str], sil: list[tuple[float, float]],
               anchors: list[float] | None = None,
               line_anchors: list[float | None] | None = None) -> tuple[list[float], dict]:
    """Mốc bắt đầu của từng câu (câu đầu = 0) và thống kê {snapped, unsnapped, max_shift}.

    Chọn cho mỗi ranh giới một chỗ ngắt (khoảng lặng, mốc transcript, hoặc mốc ước tính nếu không
    có lặng) sao cho THỜI LƯỢNG mỗi câu tỉ lệ với số chữ của nó (sai số theo tỉ lệ, không theo vị
    trí tuyệt đối nên không cộng dồn) và ranh giới rơi vào khoảng lặng dài (cuối câu) hơn là ngắn
    (dấu phẩy). Quy hoạch động trên (câu, chỗ ngắt)."""
    import math

    n = len(texts)
    if n <= 1:
        return [0.0], {"snapped": 0, "unsnapped": 0, "max_shift": 0.0}
    raw = sorted((max(s, 0.0), min(e, duration)) for s, e in sil if min(e, duration) > max(s, 0.0))
    sil = []
    for s_, e_ in raw:                                     # một tiếng động nhỏ chia đôi khoảng lặng -> gộp
        if sil and s_ - sil[-1][1] < 0.06:
            sil[-1] = (sil[-1][0], e_)
        else:
            sil.append((s_, e_))
    speech0 = sil[0][1] if sil and sil[0][0] <= 0.05 else 0.0
    speech1 = sil[-1][0] if sil and sil[-1][1] >= duration - 0.05 else duration
    span = max(speech1 - speech0, 1e-6)
    w = [weight(t) for t in texts]
    total = sum(w)
    rate = span / total                                   # giây cho một đơn vị trọng số
    est, acc = [], 0.0
    for x in w[:-1]:
        acc += x
        est.append(speech0 + span * acc / total)

    # chỗ ngắt: (lúc câu sau bắt đầu nói, độ dài lặng, loại) — loại 0 lặng, 1 transcript, 2 ước tính
    cands = [(e, e - s, 0) for s, e in sil if s > speech0 + 0.05 and e < speech1 - 0.05]
    cands += [(a, 0.6, 1) for a in anchors or [] if speech0 < a < speech1]
    cands += [(t, 0.0, 2) for t in est]
    cands.sort()
    C = [(speech0, 0.0, 0)] + cands + [(speech1, 0.0, 0)]   # đầu và cuối cố định
    M = len(C)

    inner = sorted(e - s for s, e in sil if s > speech0 + 0.05 and e < speech1 - 0.05)
    pause = inner[len(inner) // 2] if inner else 0.35   # câu cuối không có ngắt theo sau: cộng bù

    import bisect
    long_ends = sorted(e for s, e in sil if e - s >= LONG and s > speech0 + 0.05 and e < speech1 - 0.05)
    commas = [len([m for m in COMMA.finditer(t.rstrip()) if m.end() < len(t.rstrip())]) for t in texts]

    def seg(i: int, a: int, b: int) -> float:
        d = C[b][0] - C[a][0] + (pause if b == M - 1 else 0.0)
        inside = bisect.bisect_left(long_ends, C[b][0] - 1e-6) - bisect.bisect_right(long_ends, C[a][0] + 1e-6)
        comma_cost = COMMA_PEN * abs(inside - commas[i])
        exp = rate * w[i]
        if d <= 0.15 or d < 0.3 * exp or d > 3.0 * exp:
            return math.inf
        return (math.log(d / exp) / SIG) ** 2 + comma_cost

    def bcost(j: int) -> float:
        t, ln, kind = C[j]
        if kind == 2:
            return 2.0                                     # không có lặng ở đó: phạt
        if kind == 1:
            return -1.5
        return -BONUS * min(ln, CAP) / CAP + 0.3 * BONUS   # lặng ngắn (phẩy) gần như không thưởng

    la = line_anchors or []

    def near(k: int, j: int) -> float:
        """Câu k bắt đầu ở chỗ ngắt j: phạt theo độ xa mốc transcript ai33 của câu k (nếu có).
        Mốc transcript chỉ chọn đúng khoảng lặng; thời điểm vẫn lấy theo chỗ ngắt thật trong audio."""
        if k >= len(la) or la[k] is None:
            return 0.0
        return min(((C[j][0] - la[k]) / 0.3) ** 2, 8.0)

    INF = math.inf
    f = [[INF] * M for _ in range(n)]
    back = [[-1] * M for _ in range(n)]
    for j in range(1, M - 1):                              # câu 0: từ đầu tới chỗ ngắt j
        c = seg(0, 0, j)
        if c < INF:
            f[0][j], back[0][j] = c + bcost(j) + near(1, j), 0
    for i in range(1, n):
        last = i == n - 1
        for j in ([M - 1] if last else range(1, M - 1)):
            best, arg = INF, -1
            for a in range(1, j):
                if f[i - 1][a] == INF:
                    continue
                c = f[i - 1][a] + seg(i, a, j)
                if c < best:
                    best, arg = c, a
            if arg >= 0:
                f[i][j], back[i][j] = best + (0 if last else bcost(j) + near(i + 1, j)), arg
    if f[n - 1][M - 1] == INF:                             # không có lời giải: giữ ước tính
        starts = [0.0] + [round(t, 3) for t in est]
        return starts, {"snapped": 0, "unsnapped": n - 1, "max_shift": 0.0}
    picks, j = [], M - 1
    for i in range(n - 1, 0, -1):
        j = back[i][j]
        picks.append(j)
    picks.reverse()
    starts = [0.0]
    for j in picks:
        t, ln, kind = C[j]
        starts.append(round(max(t - LEAD, t - ln / 2) if kind == 0 else t, 3))
    for i in range(1, len(starts)):
        for s_, e_ in sil:                                 # mốc rơi giữa khoảng lặng -> lúc nói lại
            if s_ < starts[i] < e_ - LEAD and e_ < speech1:
                starts[i] = round(e_ - LEAD, 3)
        starts[i] = max(starts[i], starts[i - 1] + 0.3)
    snapped = sum(C[j][2] != 2 for j in picks)
    shift = max((abs(a - b) for a, b in zip(starts[1:], est)), default=0.0)
    return starts, {"snapped": snapped, "unsnapped": n - 1 - snapped, "max_shift": round(shift, 3)}


_DROP = re.compile(r"[\s\W_]+", re.UNICODE)


def script_starts(cues: list, texts: list[str], min_ratio: float = 0.6) -> tuple[list | None, list[int]]:
    """Khớp TỪNG KÝ TỰ transcript ai33 với kịch bản (cách của yt_pipeline `dialogue._aligned_cuts`).
    Trả (mốc bắt đầu dự đoán của từng câu theo giây trong đoạn — None cho câu không đo được,
    các câu ai33 BỎ ĐỌC). Khớp kém (< min_ratio: transcript không phải bản đã đọc) -> (None, []).
    Bỏ dấu cách và dấu câu trước khi so, vì transcript nhận dạng giọng nói ghi khác kịch bản."""
    from difflib import SequenceMatcher

    heard, htime = [], []                           # ký tự nghe được + giây ứng với nó
    for a, b, t in cues:
        s = _DROP.sub("", str(t))
        for k, ch in enumerate(s):
            heard.append(ch)
            htime.append(a + (b - a) * k / max(len(s), 1))
    script, owner = [], []
    for i, t in enumerate(texts):
        s = _DROP.sub("", t)
        script += list(s)
        owner += [i] * len(s)
    if not heard or not script:
        return None, []
    sm = SequenceMatcher(None, heard, script, autojunk=False)
    if sm.ratio() < min_ratio:
        return None, []
    at: dict[int, float] = {}                       # ký tự kịch bản -> giây (chỉ chỗ khớp đúng)
    for i1, j1, n in sm.get_matching_blocks():
        for k in range(n):
            at[j1 + k] = htime[i1 + k]
    starts, unspoken, j = [], [], 0
    for i, t in enumerate(texts):
        n = len(_DROP.sub("", t))
        idx = range(j, j + n)
        hit = [k for k in idx if k in at]
        if n >= 4 and len(hit) < 0.3 * n:
            unspoken.append(i)
            starts.append(None)
        elif hit:
            k0 = hit[0]                             # ký tự khớp đầu tiên, lùi theo số ký tự bị lệch
            starts.append(max(0.0, at[k0] - (k0 - j) * _char_sec(at, hit)))
        else:
            starts.append(None)
        j += n
    return starts, unspoken


def _char_sec(at: dict, hit: list) -> float:
    if len(hit) < 2:
        return 0.12
    return max(0.03, min(0.3, (at[hit[-1]] - at[hit[0]]) / max(hit[-1] - hit[0], 1)))
