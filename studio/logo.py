"""Dò logo kênh / watermark in chìm trong video (kể cả logo mờ, bán trong suốt).

Ý tưởng: lấy trung bình nhiều khung hình rải khắp video. Cảnh thay đổi nên trung bình của chúng
nhoè thành mảng mịn; logo đứng yên một chỗ nên vẫn còn nét. Vì vậy mép (gradient) còn sắc trên ảnh
trung bình = thứ đứng yên = logo. Logo trong suốt 20% vẫn hiện ra, vì ta không đòi điểm ảnh đứng yên
(nền vẫn thấy qua logo), chỉ đòi mép của nó đứng yên.

Cảnh quay tĩnh (một shot, máy đứng) thì cả cảnh đều "đứng yên": không phân biệt được -> trả
`undetermined`, phải nhìn ảnh kiểm tra bằng mắt. Vì thế với YouTube nên quét cả video (bản 360p
của stock-peek), không chỉ đoạn 6 s.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

W, H = 480, 270          # độ phân giải phân tích
GX, GY = 24, 14          # lưới ô ~20x19 px
FRAMES = 48


def _frames(video: Path, start: float = 0.0, length: float = 0.0, n: int = FRAMES):
    import numpy as np

    dur = length or _duration(video) - start
    rate = max(n / max(dur, 0.5), 0.02)
    cmd = ["ffmpeg", "-loglevel", "error", "-ss", f"{start:.2f}", "-i", str(video)]
    if length:
        cmd += ["-t", f"{length:.2f}"]
    cmd += ["-vf", f"fps={rate:.5f},scale={W}:{H},format=gray", "-f", "rawvideo", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    a = np.frombuffer(raw, np.uint8)
    k = len(a) // (W * H)
    return a[: k * W * H].reshape(k, H, W).astype(np.float32)


def _duration(video: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip() or 0)


def _grad(img):
    import numpy as np

    gx = np.zeros_like(img); gy = np.zeros_like(img)
    gx[:, 1:-1] = img[:, 2:] - img[:, :-2]
    gy[1:-1, :] = img[2:, :] - img[:-2, :]
    return np.hypot(gx, gy) / 2


def _components(cells):
    """Nhóm các ô bị đánh dấu liền nhau (4 hướng). Trả list (x0, y0, x1, y1) theo chỉ số ô."""
    seen, out = set(), []
    ys, xs = cells.nonzero()
    for y, x in zip(ys.tolist(), xs.tolist()):
        if (y, x) in seen:
            continue
        stack, comp = [(y, x)], []
        seen.add((y, x))
        while stack:
            cy, cx = stack.pop()
            comp.append((cy, cx))
            for ny, nx in ((cy + 1, cx), (cy - 1, cx), (cy, cx + 1), (cy, cx - 1)):
                if 0 <= ny < cells.shape[0] and 0 <= nx < cells.shape[1] and cells[ny, nx] and (ny, nx) not in seen:
                    seen.add((ny, nx)); stack.append((ny, nx))
        cy_, cx_ = zip(*comp)
        out.append((min(cx_), min(cy_), max(cx_) + 1, max(cy_) + 1, len(comp)))
    return out


def scan(video: Path, start: float = 0.0, length: float = 0.0, image: Path | None = None) -> dict:
    """status: clean | logo | undetermined. boxes: [x0,y0,x1,y1] tỉ lệ 0-1. crop: gợi ý --crop bỏ logo."""
    import numpy as np

    fr = _frames(video, start, length)
    if len(fr) < 4:
        return {"status": "undetermined", "why": "quá ít khung hình", "boxes": [], "crop": None}
    mean = fr.mean(0)
    motion = float(fr.std(0).mean())               # cảnh có thay đổi không
    s = _grad(mean)
    # mép ảnh trung bình so với độ sắc trung bình của từng khung: cảnh nhoè đi, logo giữ nguyên
    per = np.mean([_grad(f) for f in fr[:: max(1, len(fr) // 12)]], 0)
    keep = (s > 6) & (s > 0.6 * per)
    # bỏ viền khung 2 px và mép dải đen letterbox (hàng/cột gần như đen, đứng yên)
    keep[:2, :] = keep[-2:, :] = False; keep[:, :2] = keep[:, -2:] = False
    dark_r = (mean.mean(1) < 20); dark_c = (mean.mean(0) < 20)
    for idx in np.flatnonzero(dark_r):
        keep[max(0, idx - 3): idx + 4, :] = False
    for idx in np.flatnonzero(dark_c):
        keep[:, max(0, idx - 3): idx + 4] = False
    cw, ch = W / GX, H / GY
    frac = np.array([[keep[int(y * ch): int((y + 1) * ch), int(x * cw): int((x + 1) * cw)].mean()
                      for x in range(GX)] for y in range(GY)])
    static_share = float((frac > 0.04).mean())
    res: dict = {"motion": round(motion, 1), "static_share": round(static_share, 3), "frames": len(fr)}
    if motion < 14 or static_share > 0.30:
        res.update(status="undetermined", boxes=[], crop=None,
                   why="cảnh gần như không đổi nên không tách được logo; nhìn ảnh kiểm tra (4 góc phóng to)")
    else:
        boxes = []
        for x0, y0, x1, y1, n in _components(frac > 0.04):
            bw, bh = (x1 - x0) / GX, (y1 - y0) / GY
            if bw > 0.6 or bh > 0.6 or n < 2:        # đường kẻ dài (viền, letterbox) hoặc 1 ô lẻ
                continue
            boxes.append([round(x0 / GX, 3), round(y0 / GY, 3), round(x1 / GX, 3), round(y1 / GY, 3)])
        res.update(status="logo" if boxes else "clean", boxes=boxes, crop=suggest_crop(boxes) if boxes else None)
    if image:
        res["image"] = str(_inspect_image(video, start, length, mean, res.get("boxes", []), image))
    return res


def suggest_crop(boxes: list, pad: float = 0.02) -> list | None:
    """--crop x,y,w,h (tỉ lệ 0-1, w == h nên giữ đúng 16:9) lớn nhất không chạm logo nào, ưu tiên khung
    gần giữa; None nếu phải bỏ quá nhiều (cạnh < 0.6: hình vỡ khi phóng lại 1080p -> bỏ clip)."""
    for i in range(0, 17):
        side = round(1.0 - 0.025 * i, 3)
        steps = [round((1 - side) * k / 8, 4) for k in range(9)]
        ok = [(x, y) for x in steps for y in steps
              if not any(_hit((x, y, x + side, y + side), b, pad) for b in boxes)]
        if ok:
            c = (1 - side) / 2
            x, y = min(ok, key=lambda p: (p[0] - c) ** 2 + (p[1] - c) ** 2)
            return [x, y, side, side]
    return None


def _hit(r, b, pad: float = 0.0) -> bool:
    return not (r[2] <= b[0] - pad or r[0] >= b[2] + pad or r[3] <= b[1] - pad or r[1] >= b[3] + pad)


def inside(boxes: list, crop: tuple | list | None) -> list:
    """Logo nào còn nằm trong vùng giữ lại sau --crop x,y,w,h."""
    if not crop:
        return list(boxes)
    x, y, w, h = crop
    return [b for b in boxes if _hit((x, y, x + w, y + h), b)]


def _inspect_image(video: Path, start: float, length: float, mean, boxes: list, out: Path) -> Path:
    """Ảnh kiểm tra bằng mắt: trái = trung bình mọi khung (đã tăng tương phản, logo mờ hiện rõ),
    phải = 4 góc của một khung gốc phóng to 2x, tăng tương phản."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageOps

    m = Image.fromarray(np.clip(mean, 0, 255).astype(np.uint8)).resize((960, 540))
    m = ImageOps.equalize(m).convert("RGB")
    d = ImageDraw.Draw(m)
    for b in boxes:
        d.rectangle([b[0] * 960, b[1] * 540, b[2] * 960, b[3] * 540], outline="#ff2020", width=4)
    tmp = out.with_suffix(".src.png")
    t = start + (length or _duration(video) - start) / 2
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1", str(tmp)],
                   check=True)
    f = Image.open(tmp).convert("RGB")
    tmp.unlink(missing_ok=True)
    fw, fh = f.size
    cw, chh = fw // 4, fh // 4
    tiles = [f.crop(b) for b in ((0, 0, cw, chh), (fw - cw, 0, fw, chh), (0, fh - chh, cw, fh), (fw - cw, fh - chh, fw, fh))]
    tiles = [ImageOps.autocontrast(t.resize((480, 270)), cutoff=1) for t in tiles]
    img = Image.new("RGB", (960 + 960, 540), "#111")
    img.paste(m, (0, 0))
    for i, t in enumerate(tiles):
        img.paste(t, (960 + (i % 2) * 480, (i // 2) * 270))
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, quality=88)
    return out


def mean_frame(video: Path, start: float = 0.0, length: float = 0.0):
    return _frames(video, start, length).mean(0)


def present(excerpt: Path, boxes: list, ref_mean, start: float = 0.0, length: float = 0.0) -> list:
    """Logo dò được trên cả video có nằm trong đoạn trích này không (logo kênh có khi chỉ hiện ở vài đoạn).
    So mép logo trên ảnh trung bình của cả video với mép cùng chỗ trên từng khung của đoạn trích."""
    import numpy as np

    fr = _frames(excerpt, start, length, n=12)
    if not len(fr) or not boxes:
        return list(boxes)
    gr = _grad(ref_mean)
    out = []
    for b in boxes:
        x0, y0 = int(b[0] * W), int(b[1] * H)
        x1, y1 = max(int(b[2] * W), x0 + 2), max(int(b[3] * H), y0 + 2)
        ref = gr[y0:y1, x0:x1]
        mask = ref > 6
        if mask.sum() < 8:
            out.append(b); continue
        hits = 0
        for f in fr:
            g = _grad(f)[y0:y1, x0:x1]
            # mép logo còn ở đúng chỗ: tương quan cao giữa hai bản đồ mép trong ô
            a, c = ref[mask] - ref[mask].mean(), g[mask] - g[mask].mean()
            corr = float((a * c).sum() / (np.sqrt((a * a).sum() * (c * c).sum()) + 1e-6))
            hits += corr > 0.35
        if hits >= max(2, len(fr) // 4):
            out.append(b)
    return out
