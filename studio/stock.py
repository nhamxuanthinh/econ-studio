"""Ảnh/video free license (Pexels, Pixabay): tìm ứng viên -> chọn -> tải, xử lý, ghi giấy phép.

  stock/cand/<asset>.json   ứng viên lần tìm gần nhất (đánh số 1..n)
  stock/cand/<asset>.jpg    ảnh lưới ứng viên có số, để agent nhìn và chọn
  assets/<asset>.mp4|.jpg|.png   file đã xử lý (video nền 1920x1080 không tiếng; ảnh; sticker tách nền)
  licenses/<asset>.json     {provider, source_id, page_url, author, author_url, license, license_url, query, file}}

Key: PEXELS_API_KEY, PIXABAY_API_KEY trong .env. Cả hai cho dùng thương mại, không bắt buộc ghi công;
cấm dùng ảnh người nhận diện được trong ngữ cảnh tiêu cực/sai lệch và cấm bán lại nguyên file.
Openverse (không cần key, chỉ ảnh): chỉ lấy CC0 / Public Domain / CC BY (thương mại + sửa đổi được);
CC BY bắt buộc ghi công -> licenses.json có "attribution", mô tả video in ra.
YouTube (không cần key, chỉ video): chỉ video chủ kênh đặt "Creative Commons Attribution" (CC BY 3.0).
Giấy phép đọc lại từ trang video lúc chọn; video giấy phép thường bị từ chối. Video dài nên agent
xem `stock-peek` (lưới khung hình có mốc giây) rồi chọn --start.
"""
from __future__ import annotations

import io
import json
import os
import subprocess
from pathlib import Path

from . import project
from .config import ROOT

LICENSES = {
    "pexels": ("Pexels License", "https://www.pexels.com/license/"),
    "pixabay": ("Pixabay Content License", "https://pixabay.com/service/license-summary/"),
    "openverse": ("", ""),            # theo từng ảnh
    "youtube": ("CC BY 3.0", "https://creativecommons.org/licenses/by/3.0/"),
}
NO_KEY = {"openverse", "youtube"}
YT_CC_FILTER = "EgIwAQ%253D%253D"     # bộ lọc "Creative Commons" của trang tìm kiếm YouTube
YT_MAX_LEN = 1800                     # giây: bỏ video dài hơn 30 phút (xem trước quá nặng)
OV_LICENSES = "cc0,pdm,by"            # bỏ BY-SA (ràng buộc share-alike), NC, ND
UA = {"User-Agent": "studio-stock/1.0"}
MAX_CLIP = 5.9           # giây: chủ kênh chỉ dùng trích đoạn video ngắn hơn 6 s (giảm rủi ro pháp lý)
CLIP_LIMIT = 6.0
LIB = ROOT / "data" / "library" / "stock"    # kho dùng chung mọi video: file đã xử lý + giấy phép
RAW = LIB / "raw"                                     # file tải gốc, dùng chung để khỏi tải lại


def keys() -> dict[str, str]:
    return {p: os.environ.get(f"{p.upper()}_API_KEY", "") for p in LICENSES if p not in NO_KEY}


# --------------------------------------------------------------------------- #
# Tìm
# --------------------------------------------------------------------------- #
def _pexels(q: str, kind: str, n: int, key: str, client) -> list[dict]:
    h = {"Authorization": key, **UA}
    if kind == "video":
        r = client.get("https://api.pexels.com/videos/search", headers=h,
                       params={"query": q, "per_page": n, "orientation": "landscape", "size": "medium"})
        r.raise_for_status()
        out = []
        for v in r.json().get("videos", []):
            files = [f for f in v.get("video_files", []) if f.get("file_type") == "video/mp4" and f.get("width")]
            if not files:
                continue
            best = min(files, key=lambda f: (abs(f["width"] - 1920), -f["width"]))
            out.append({"provider": "pexels", "source_id": str(v["id"]), "page_url": v.get("url", ""),
                        "author": v.get("user", {}).get("name", ""), "author_url": v.get("user", {}).get("url", ""),
                        "preview": v.get("image", ""), "download": best["link"], "width": best["width"],
                        "height": best.get("height"), "duration": v.get("duration")})
        return out
    r = client.get("https://api.pexels.com/v1/search", headers=h, params={"query": q, "per_page": n})
    r.raise_for_status()
    return [{"provider": "pexels", "source_id": str(p["id"]), "page_url": p.get("url", ""),
             "author": p.get("photographer", ""), "author_url": p.get("photographer_url", ""),
             "preview": p["src"].get("medium", ""), "download": p["src"].get("large2x") or p["src"].get("original"),
             "width": p.get("width"), "height": p.get("height"), "alt": p.get("alt", "")}
            for p in r.json().get("photos", [])]


def _pixabay(q: str, kind: str, n: int, key: str, client) -> list[dict]:
    n = max(3, min(n, 200))
    if kind == "video":
        r = client.get("https://pixabay.com/api/videos/", headers=UA, params={"key": key, "q": q, "per_page": n})
        r.raise_for_status()
        out = []
        for v in r.json().get("hits", []):
            vs = v.get("videos", {})
            best = vs.get("large") if (vs.get("large") or {}).get("url") else vs.get("medium", {})
            if not best.get("url"):
                continue
            out.append({"provider": "pixabay", "source_id": str(v["id"]), "page_url": v.get("pageURL", ""),
                        "author": v.get("user", ""), "author_url": f"https://pixabay.com/users/{v.get('user', '')}-{v.get('user_id', '')}/",
                        "preview": best.get("thumbnail") or vs.get("tiny", {}).get("thumbnail", ""),
                        "download": best["url"], "width": best.get("width"), "height": best.get("height"),
                        "duration": v.get("duration")})
        return out
    r = client.get("https://pixabay.com/api/", headers=UA,
                   params={"key": key, "q": q, "per_page": n, "image_type": "photo", "safesearch": "true"})
    r.raise_for_status()
    return [{"provider": "pixabay", "source_id": str(p["id"]), "page_url": p.get("pageURL", ""),
             "author": p.get("user", ""), "author_url": f"https://pixabay.com/users/{p.get('user', '')}-{p.get('user_id', '')}/",
             "preview": p.get("webformatURL", ""), "download": p.get("largeImageURL") or p.get("webformatURL"),
             "width": p.get("imageWidth"), "height": p.get("imageHeight"), "alt": p.get("tags", "")}
            for p in r.json().get("hits", [])]


def _openverse(q: str, kind: str, n: int, key: str, client) -> list[dict]:
    if kind == "video":
        return []
    r = client.get("https://api.openverse.org/v1/images/", headers=UA,
                   params={"q": q, "page_size": n, "license": OV_LICENSES, "mature": "false"})
    r.raise_for_status()
    out = []
    for p in r.json().get("results", []):
        lic = (p.get("license") or "").lower()
        ver = p.get("license_version") or ""
        name = {"cc0": "CC0 1.0", "pdm": "Public Domain Mark 1.0"}.get(lic, f"CC {lic.upper()} {ver}".strip())
        attr = "" if lic in ("cc0", "pdm") else \
            f'"{p.get("title") or "photo"}" by {p.get("creator") or "unknown"}, {name} ({p.get("foreign_landing_url", "")})'
        out.append({"provider": "openverse", "source_id": p["id"], "page_url": p.get("foreign_landing_url", ""),
                    "author": p.get("creator") or "unknown", "author_url": p.get("creator_url") or "",
                    "preview": p.get("thumbnail") or p.get("url"), "download": p.get("url"),
                    "width": p.get("width"), "height": p.get("height"), "alt": p.get("title", ""),
                    "license_name": name, "license_url": p.get("license_url", ""), "attribution": attr,
                    "upstream": p.get("source", "")})
    return out


def _yt_opts(**kw) -> dict:
    return {"quiet": True, "no_warnings": True, "noprogress": True, "js_runtimes": {"node": {}}, **kw}


def _youtube(q: str, kind: str, n: int, key: str, client) -> list[dict]:
    if kind != "video":
        return []
    import urllib.parse

    import yt_dlp

    url = f"https://www.youtube.com/results?search_query={urllib.parse.quote(q)}&sp={YT_CC_FILTER}"
    with yt_dlp.YoutubeDL(_yt_opts(extract_flat=True, playlistend=n * 2)) as y:
        res = y.extract_info(url, download=False) or {}
    out = []
    for e in res.get("entries") or []:
        dur = e.get("duration") or 0
        if not e.get("id") or not dur or dur > YT_MAX_LEN:
            continue
        out.append({"provider": "youtube", "source_id": e["id"], "page_url": f"https://www.youtube.com/watch?v={e['id']}",
                    "author": e.get("channel") or e.get("uploader") or "", "author_url": e.get("channel_url") or "",
                    "preview": f"https://i.ytimg.com/vi/{e['id']}/hqdefault.jpg", "download": "",
                    "width": None, "height": None, "duration": int(dur), "alt": (e.get("title") or "")[:80],
                    "title": e.get("title") or ""})
        if len(out) >= n:
            break
    return out


def yt_license(video_id: str) -> dict:
    """Đọc giấy phép trên trang video. Chỉ nhận Creative Commons Attribution."""
    import yt_dlp

    with yt_dlp.YoutubeDL(_yt_opts(skip_download=True)) as y:
        info = y.extract_info(f"https://www.youtube.com/watch?v={video_id}", download=False)
    lic = info.get("license") or ""
    if "creative commons" not in lic.lower():
        raise ValueError(f"video {video_id} không phải Creative Commons (license: {lic or 'Standard YouTube License'})")
    return {"title": info.get("title") or "", "channel": info.get("channel") or info.get("uploader") or "",
            "channel_url": info.get("channel_url") or "", "height": info.get("height")}


def _yt_fmt(height: int) -> str:
    """Ưu tiên luồng tải https trực tiếp: với luồng HLS (m3u8) ffmpeg không tua tới đoạn giữa được,
    tải theo đoạn ra file rỗng (vd video bKaS-fQUc6w chỉ có 360p, yt-dlp chọn itag 605 HLS)."""
    h = f"[height<={height}]"
    return (f"bv*{h}[ext=mp4][protocol=https]/bv*{h}[protocol=https]/b{h}[protocol=https]/"
            f"bv*{h}[ext=mp4]/bv*{h}/b{h}/b")


def _yt_download(video_id: str, out: Path, section: tuple[float, float] | None, height: int) -> Path:
    import yt_dlp
    from yt_dlp.utils import download_range_func

    o = _yt_opts(format=_yt_fmt(height), outtmpl=str(out.with_suffix("")) + ".%(ext)s")
    if section:
        o.update(download_ranges=download_range_func(None, [section]), force_keyframes_at_cuts=True)
    with yt_dlp.YoutubeDL(o) as y:
        info = y.extract_info(f"https://www.youtube.com/watch?v={video_id}", download=True)
    got = Path(info["requested_downloads"][0]["filepath"])
    if not got.is_file() or got.stat().st_size < 10_000:
        got.unlink(missing_ok=True)
        if section:   # tải theo đoạn hỏng -> tải cả video rồi tự cắt đoạn trên máy
            return _yt_cut_local(video_id, out, section, height)
        raise RuntimeError(f"YouTube trả về file rỗng cho {video_id}: chọn ứng viên khác")
    return got


def _yt_cut_local(video_id: str, out: Path, section: tuple[float, float], height: int) -> Path:
    full = _yt_full(video_id) if height <= 360 else None
    if full is None:
        full = RAW / f"youtube_{video_id}_{height}_full.mp4"
        if not full.is_file():
            got = _yt_download(video_id, full, None, height)
            if got != full:
                got.replace(full)
    dst = out.with_suffix(".mp4")
    a, b = section
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{a:.3f}", "-i", str(full), "-t", f"{b - a:.3f}",
                    "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p", str(dst)], check=True)
    if not dst.is_file() or dst.stat().st_size < 10_000:
        dst.unlink(missing_ok=True)
        raise RuntimeError(f"Không cắt được đoạn {a:g}-{b:g}s của {video_id}: chọn mốc --start khác hoặc ứng viên khác")
    return dst


def _yt_full(video_id: str) -> Path:
    """Bản 360p của cả video (dùng cho lưới xem trước và dò logo)."""
    raw = RAW / f"youtube_{video_id}_360.mp4"
    raw.parent.mkdir(parents=True, exist_ok=True)
    if not raw.is_file():
        got = _yt_download(video_id, raw, None, 360)
        if got != raw:
            got.replace(raw)
    return raw


def yt_logo(video_id: str) -> dict:
    """Dò logo kênh / watermark trên toàn bộ video YouTube (kết quả lưu cạnh file 360p)."""
    from . import logo

    raw = _yt_full(video_id)
    cache = raw.with_suffix(".logo.json")
    if cache.is_file() and cache.stat().st_mtime >= raw.stat().st_mtime:
        return json.loads(cache.read_text(encoding="utf-8"))
    res = logo.scan(raw, image=raw.with_suffix(".logo.jpg"))
    import numpy as np
    np.save(raw.with_suffix(".mean.npy"), logo.mean_frame(raw))
    cache.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    return res


class LogoFound(ValueError):
    pass


def logo_gate(video_id: str, crop, checked: bool, cutout: bool = False, excerpt: Path | None = None) -> dict:
    """Chủ kênh: không dùng hình có logo kênh. Logo nằm trong vùng giữ lại -> từ chối (gợi ý --crop);
    không xác định được -> phải nhìn ảnh kiểm tra rồi chạy lại với --logo-checked."""
    from . import logo

    r = yt_logo(video_id)
    left = logo.inside(r["boxes"], crop)
    if left and excerpt and excerpt.is_file():      # logo kênh có khi chỉ hiện ở vài đoạn: xét đúng đoạn trích
        import numpy as np
        mp = _yt_full(video_id).with_suffix(".mean.npy")
        ref = np.load(mp) if mp.is_file() else logo.mean_frame(_yt_full(video_id))
        left = logo.present(excerpt, left, ref, 0.0, MAX_CLIP + 0.5)
    img = r.get("image", "")
    if r["status"] == "logo" and left and not (cutout and checked):
        tip = (f"chạy lại với --crop {','.join(map(str, logo.suggest_crop(r['boxes'])))} để cắt bỏ logo"
               if logo.suggest_crop(r["boxes"]) else "logo chiếm chỗ không crop được: chọn ứng viên khác")
        raise LogoFound(f"video {video_id} có logo/watermark kênh ở {left} (tỉ lệ x0,y0,x1,y1) trong vùng giữ lại; "
                        f"{tip}. Ảnh kiểm tra: {img}"
                        + ("; sticker tách nền: nếu Read ảnh preview thấy logo đã bị bỏ cùng nền, thêm --logo-checked"
                           if cutout else ""))
    if r["status"] == "undetermined" and not checked:
        raise LogoFound(f"video {video_id}: không tự dò được logo ({r.get('why', '')}). Read ảnh kiểm tra {img} "
                        "(trái: trung bình mọi khung, logo mờ hiện rõ; phải: 4 góc phóng to). Thấy logo -> --crop "
                        "bỏ nó hoặc chọn ứng viên khác; không thấy -> chạy lại với --logo-checked")
    return {"status": r["status"], "boxes": r["boxes"], "in_excerpt": left, "crop": list(crop) if crop else None,
            "checked_by_eye": bool(checked and (r["status"] == "undetermined" or left))}


def peek(slug: str, asset: str, n: int, every: float = 0.0) -> dict:
    """Video YouTube dài: tải bản 360p, ghép lưới khung hình có mốc giây để chọn --start."""
    from PIL import Image, ImageDraw, ImageFont

    cdir = project.pdir(slug) / "stock" / "cand"
    x = next((c for c in json.loads((cdir / f"{asset}.json").read_text(encoding="utf-8")) if c["n"] == n), None)
    if not x or x["provider"] != "youtube":
        raise ValueError(f"ứng viên {n} của {asset} không phải video YouTube")
    yt_license(x["source_id"])
    raw = _yt_full(x["source_id"])
    dur = duration(raw)
    step = every or max(4.0, round(dur / 40))
    times = [t for t in range(0, int(dur - 1), int(step))][:60]
    w, h, cols = 320, 180, 6
    img = Image.new("RGB", (cols * w, ((len(times) + cols - 1) // cols) * h), "#222")
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 26)
    except OSError:
        font = ImageFont.load_default()
    tmp = raw.parent / "_peek.jpg"
    for i, t in enumerate(times):
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(t), "-i", str(raw), "-frames:v", "1",
                        "-vf", f"scale={w}:{h}", str(tmp)], check=True)
        X, Y = (i % cols) * w, (i // cols) * h
        img.paste(Image.open(tmp).convert("RGB"), (X, Y))
        d.rectangle([X + 2, Y + 2, X + 80, Y + 32], fill="#000")
        d.text((X + 6, Y + 4), f"{t}s", fill="#ffd400", font=font)
    tmp.unlink(missing_ok=True)
    out = cdir / f"{asset}_peek{n}.jpg"
    img.save(out, quality=85)
    lg = yt_logo(x["source_id"])
    return {"sheet": str(out), "duration": dur, "step": step,
            "logo": {k: lg.get(k) for k in ("status", "boxes", "crop", "image", "why") if lg.get(k) is not None}}


SEARCH = {"pexels": _pexels, "pixabay": _pixabay, "openverse": _openverse, "youtube": _youtube}


def search(slug: str, asset: str, q: str, kind: str, n: int = 8, providers: list[str] | None = None) -> dict:
    """Tìm trên mọi nguồn có key, lưu ứng viên + lưới ảnh có số. Trả {candidates, sheet, errors}."""
    import httpx

    ks = keys()
    providers = [p for p in (providers or list(SEARCH)) if p in NO_KEY or ks.get(p)]
    if kind == "video":
        providers = [p for p in providers if p != "openverse"]
    if not providers:
        raise RuntimeError("Không có nguồn nào dùng được cho loại này")
    cands, errors = [], {}
    with httpx.Client(timeout=30, follow_redirects=True) as c:
        for p in providers:
            try:
                cands += SEARCH[p](q, kind, n, ks.get(p, ""), c)
            except Exception as e:  # noqa: BLE001 - một nguồn lỗi thì vẫn dùng nguồn kia
                errors[p] = str(e)[:200]
        for i, x in enumerate(cands, 1):
            x.update(n=i, kind=kind, query=q)
        cdir = project.pdir(slug) / "stock" / "cand"
        cdir.mkdir(parents=True, exist_ok=True)
        (cdir / f"{asset}.json").write_text(json.dumps(cands, ensure_ascii=False, indent=1), encoding="utf-8")
        sheet = _contact_sheet(cands, cdir / f"{asset}.jpg", c) if cands else None
    return {"candidates": [{k: x.get(k) for k in ("n", "provider", "author", "width", "height", "duration", "alt")}
                           for x in cands], "sheet": str(sheet) if sheet else None, "errors": errors}


def _contact_sheet(cands: list[dict], out: Path, client) -> Path:
    from PIL import Image, ImageDraw, ImageFont

    w, h, cols = 400, 225, 4
    rows = (len(cands) + cols - 1) // cols
    img = Image.new("RGB", (cols * w, rows * h), "#222")
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 34)
    except OSError:
        font = ImageFont.load_default()
    for i, x in enumerate(cands):
        X, Y = (i % cols) * w, (i // cols) * h
        try:
            im = Image.open(io.BytesIO(client.get(x["preview"], headers=UA).content)).convert("RGB")
            im.thumbnail((w - 6, h - 6))
            img.paste(im, (X + (w - im.width) // 2, Y + (h - im.height) // 2))
        except Exception:  # noqa: BLE001
            d.text((X + 20, Y + 90), "no preview", fill="#aaa", font=font)
        label = f"{x['n']}" + (f" · {x['duration']}s" if x.get("duration") else "")
        d.rectangle([X + 4, Y + 4, X + 16 + 22 * len(label), Y + 46], fill="#000")
        d.text((X + 10, Y + 6), label, fill="#ffd400", font=font)
    img.save(out, quality=85)
    return out


# --------------------------------------------------------------------------- #
# Chọn + xử lý
# --------------------------------------------------------------------------- #
def licenses(slug: str) -> dict:
    """Mỗi asset một file licenses/<asset>.json (nhiều agent chọn song song không đè nhau)."""
    d = project.pdir(slug) / "licenses"
    return {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in sorted(d.glob("*.json"))} if d.is_dir() else {}


def _save_licenses(slug: str, lic: dict) -> None:
    d = project.pdir(slug) / "licenses"
    d.mkdir(parents=True, exist_ok=True)
    for f in d.glob("*.json"):
        if f.stem not in lic:
            f.unlink()
    for k, v in lic.items():
        (d / f"{k}.json").write_text(json.dumps(v, ensure_ascii=False, indent=1), encoding="utf-8")


def pick(slug: str, asset: str, n: int, *, cutout: bool = False, start: float = 0.0, frame: bool = False,
         crop: tuple[float, float, float, float] | None = None, logo_checked: bool = False) -> Path:
    """frame=True: ứng viên video (vd. YouTube CC BY) -> lấy một khung hình ở giây `start` làm ảnh."""
    import httpx

    cdir = project.pdir(slug) / "stock" / "cand"
    cands = json.loads((cdir / f"{asset}.json").read_text(encoding="utf-8"))
    x = next((c for c in cands if c["n"] == n), None)
    if not x:
        raise ValueError(f"không có ứng viên số {n} cho {asset}")
    adir = project.pdir(slug) / "assets"
    adir.mkdir(parents=True, exist_ok=True)
    src_start = start
    raw = RAW / f"{x['provider']}_{x['source_id']}{'.mp4' if x['kind'] == 'video' else '.img'}"
    raw.parent.mkdir(parents=True, exist_ok=True)
    if x["provider"] == "youtube":
        meta = yt_license(x["source_id"])                # đọc lại giấy phép ngay lúc tải
        x["attribution"] = (f'"{meta["title"]}" by {meta["channel"]}, CC BY 3.0 '
                            f'(https://www.youtube.com/watch?v={x["source_id"]})')
        x["license_name"] = "CC BY 3.0 (YouTube Creative Commons Attribution)"
        x["author"] = x.get("author") or meta["channel"]           # kết quả tìm kiếm có khi thiếu tên kênh
        x["author_url"] = x.get("author_url") or meta["channel_url"]
        raw = raw.with_name(f"youtube_{x['source_id']}_{start:.0f}.mp4")
        if not raw.is_file():
            got = _yt_download(x["source_id"], raw, (start, start + MAX_CLIP + 1), 1080)
            if got != raw:
                got.replace(raw)
        x["logo"] = logo_gate(x["source_id"], crop, logo_checked, cutout, excerpt=raw)
        start = 0.5 if frame else 0.0
    if not raw.is_file():
        with httpx.Client(timeout=300, follow_redirects=True) as c, c.stream("GET", x["download"], headers=UA) as r:
            r.raise_for_status()
            with open(raw, "wb") as f:
                for chunk in r.iter_bytes(1 << 16):
                    f.write(chunk)
    for old in adir.glob(f"{asset}.*"):          # thay asset cũ (svg vẽ tay hoặc lần chọn trước)
        old.unlink()
    if x["kind"] == "video" and frame:
        still = raw.with_suffix(".frame.png")
        vf = ["-vf", "crop=iw*{2}:ih*{3}:iw*{0}:ih*{1}".format(*crop)] if crop else []   # bỏ phụ đề/logo ở mép
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{start:.2f}", "-i", str(raw), *vf, "-frames:v", "1",
                        str(still)], check=True)
        out = adir / f"{asset}.{'png' if cutout else 'jpg'}"
        process_photo(still, out, cutout)
        x = {**x, "kind": "photo"}
    elif x["kind"] == "video":
        out = adir / f"{asset}.mp4"
        process_video(raw, out, start, crop)
    else:
        out = adir / f"{asset}.{'png' if cutout else 'jpg'}"
        process_photo(raw, out, cutout)
    name, url = LICENSES[x["provider"]]
    rec = {"provider": x["provider"], "source_id": x["source_id"], "page_url": x["page_url"],
                  "author": x["author"], "author_url": x.get("author_url", ""),
                  "license": x.get("license_name") or name, "license_url": x.get("license_url") or url,
                  "attribution": x.get("attribution", ""), "upstream": x.get("upstream", ""),
                  "query": x.get("query", ""), "file": out.name, "kind": x["kind"],
                  **({"crop": list(crop)} if crop else {}), **({"logo": x["logo"]} if x.get("logo") else {}),
                  **({"start": src_start, "seconds": duration(out)} if x["kind"] == "video" else {}),
                  **({"start": src_start} if frame else {})}
    d = project.pdir(slug) / "licenses"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{asset}.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    variant = (f"_s{src_start:g}" if x["kind"] == "video" or frame else "") + ("_f" if frame else "") \
        + ("_c" if crop else "") + ("_cut" if cutout else "")
    lib_save(slug, asset, out, rec, f"{x['provider']}-{x['source_id']}{variant}")
    return out


# --------------------------------------------------------------------------- #
# Kho dùng chung
# --------------------------------------------------------------------------- #
def _brief(slug: str, asset: str) -> dict:
    try:
        return next((a for a in project.load(slug, "beats.json").get("assets", []) if a["id"] == asset), {})
    except FileNotFoundError:
        return {}


def _db():
    """data/library/stock/library.db: một dòng mỗi file trong kho; FTS5 để tìm theo từ khoá."""
    import sqlite3

    LIB.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(LIB / "library.db", timeout=30)
    c.row_factory = sqlite3.Row
    c.executescript("""
    CREATE TABLE IF NOT EXISTS items(
      lib_id TEXT PRIMARY KEY,           -- provider-source_id + biến thể: khoá chống trùng theo nguồn
      sha256 TEXT,                       -- chống trùng theo nội dung (cùng ảnh ở hai nguồn)
      file TEXT, kind TEXT, asset_kind TEXT, subject TEXT, brief TEXT, tags TEXT,
      plain INTEGER DEFAULT 0, provider TEXT, source_id TEXT, license TEXT, record TEXT,
      used_in TEXT DEFAULT '[]', created TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE INDEX IF NOT EXISTS items_sha ON items(sha256);
    CREATE VIRTUAL TABLE IF NOT EXISTS items_fts USING fts5(lib_id UNINDEXED, subject, brief, tags);
    """)
    return c


def _slugify(text: str, n: int = 5) -> str:
    import re as _re
    words = _re.findall(r"[a-z0-9]+", text.lower())
    stop = {"isolated", "white", "background", "the", "a", "of", "and", "with", "on", "in", "photo", "video"}
    return "-".join([w for w in words if w not in stop][:n]) or "item"


def _sha(path: Path) -> str:
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def lib_save(slug: str, asset: str, out: Path, rec: dict, lib_id: str) -> str:
    """Ghi file đã xử lý vào kho chung. Đã có (cùng nguồn hoặc cùng nội dung) -> chỉ thêm nơi dùng/từ khoá."""
    import shutil

    a = _brief(slug, asset)
    sha = _sha(out)
    tags_new = {t for t in (asset, a.get("query", ""), rec.get("query", "")) if t}
    with _db() as c:
        row = c.execute("SELECT * FROM items WHERE lib_id=?", (lib_id,)).fetchone() \
            or c.execute("SELECT * FROM items WHERE sha256=?", (sha,)).fetchone()
        if row:
            used = sorted(set(json.loads(row["used_in"])) | {f"{slug}/{asset}"})
            tags = sorted(set(json.loads(row["tags"])) | tags_new)
            c.execute("UPDATE items SET used_in=?, tags=?, plain=MAX(plain, ?) WHERE lib_id=?",
                      (json.dumps(used, ensure_ascii=False), json.dumps(tags, ensure_ascii=False),
                       int(bool(a.get("plain"))), row["lib_id"]))
            c.execute("UPDATE items_fts SET tags=? WHERE lib_id=?", (" ".join(tags), row["lib_id"]))
            return row["lib_id"]
        subject = _slugify(a.get("query") or rec.get("query") or asset)
        kind = a.get("kind") or ("background" if rec.get("kind") == "video" else rec.get("kind", "photo"))
        fname = f"{kind}__{subject}__{lib_id}{out.suffix}"
        shutil.copy2(out, LIB / fname)
        tags = sorted(tags_new)
        c.execute("INSERT INTO items(lib_id, sha256, file, kind, asset_kind, subject, brief, tags, plain, provider,"
                  " source_id, license, record, used_in) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                  (lib_id, sha, fname, rec.get("kind", ""), a.get("kind", ""), subject.replace("-", " "),
                   a.get("brief", ""), json.dumps(tags, ensure_ascii=False), int(bool(a.get("plain"))),
                   rec.get("provider", ""), str(rec.get("source_id", "")), rec.get("license", ""),
                   json.dumps(rec, ensure_ascii=False), json.dumps([f"{slug}/{asset}"], ensure_ascii=False)))
        c.execute("INSERT INTO items_fts(lib_id, subject, brief, tags) VALUES(?,?,?,?)",
                  (lib_id, subject.replace("-", " "), a.get("brief", ""), " ".join(tags)))
    return lib_id


def lib_search(words: str, kind: str = "") -> list[dict]:
    """Tìm theo từ khoá (chủ đề, mô tả, query cũ); kind: background|sticker|polaroid|… hoặc video|photo."""
    import re as _re
    terms = [t for t in _re.findall(r"\w+", words.lower()) if t]
    if not terms:
        return []
    q = " OR ".join(f'"{t}"*' for t in terms)
    sql = ("SELECT i.* FROM items_fts f JOIN items i USING(lib_id) WHERE items_fts MATCH ?"
           + (" AND (i.asset_kind=? OR i.kind=?)" if kind else "") + " ORDER BY bm25(items_fts) LIMIT 30")
    with _db() as c:
        rows = c.execute(sql, (q, kind, kind) if kind else (q,)).fetchall()
    return [{"lib_id": r["lib_id"], "file": str(LIB / r["file"]), "kind": r["kind"], "asset_kind": r["asset_kind"],
             "subject": r["subject"], "brief": r["brief"], "plain": bool(r["plain"]), "provider": r["provider"],
             "license": r["license"], "used_in": json.loads(r["used_in"])} for r in rows]


def lib_use(slug: str, asset: str, lib_id: str, logo_checked: bool = False) -> Path:
    """Lấy một file trong kho cho asset của video này: chép file + giấy phép vào project."""
    import shutil

    with _db() as c:
        row = c.execute("SELECT * FROM items WHERE lib_id=?", (lib_id,)).fetchone()
    if not row:
        raise ValueError(f"không có {lib_id} trong kho")
    old_rec = json.loads(row["record"])
    if row["provider"] == "youtube":                 # file tải trước khi có bước dò logo cũng phải qua
        import re as _re
        st = old_rec.get("start")
        if st is None and (m := _re.search(r"_s([\d.]+)", lib_id)):
            st = float(m.group(1))
        sec = RAW / f"youtube_{row['source_id']}_{float(st or 0):.0f}.mp4" if st is not None else None
        old_rec["logo"] = logo_gate(row["source_id"], old_rec.get("crop"), logo_checked,
                                    Path(row["file"]).suffix == ".png", excerpt=sec)
    adir = project.pdir(slug) / "assets"
    adir.mkdir(parents=True, exist_ok=True)
    for old in adir.glob(f"{asset}.*"):
        old.unlink()
    out = adir / f"{asset}{Path(row['file']).suffix}"
    shutil.copy2(LIB / row["file"], out)
    rec = {**old_rec, "file": out.name, "library": lib_id}
    d = project.pdir(slug) / "licenses"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{asset}.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    lib_save(slug, asset, out, rec, lib_id)                  # ghi thêm nơi dùng
    return out


def process_video(src: Path, out: Path, start: float = 0.0, crop: tuple | None = None) -> None:
    """1920x1080 phủ kín, 30fps, không tiếng, dài tối đa MAX_CLIP giây (< 6 s). Làm mờ/tối để lúc dựng mới làm."""
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{start:.2f}", "-i", str(src), "-t", f"{MAX_CLIP}",
                    "-an", "-vf", ("crop=iw*{2}:ih*{3}:iw*{0}:ih*{1},".format(*crop) if crop else "")
                    + "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,fps=30,format=yuv420p",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-movflags", "+faststart", str(out)], check=True)


def process_photo(src: Path, out: Path, cutout: bool) -> None:
    from PIL import Image

    im = Image.open(src)
    im.thumbnail((2400, 2400))
    if not cutout:
        im.convert("RGB").save(out, quality=90)
        return
    from rembg import remove

    cut = remove(im.convert("RGB"))                 # RGBA, nền trong suốt
    box = cut.getchannel("A").point(lambda a: 255 if a > 24 else 0).getbbox()
    if box:
        cut = cut.crop(box)
    cut.thumbnail((900, 900))
    cut.save(out)


def duration(video: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
                       capture_output=True, text=True, check=True)
    return round(float(r.stdout.strip() or 0), 2)


def poster(video: Path, out: Path, at: float = 1.0) -> Path:
    if not out.is_file() or out.stat().st_mtime < video.stat().st_mtime:
        out.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{at}", "-i", str(video), "-frames:v", "1",
                        "-q:v", "3", str(out)], check=True)
    return out
