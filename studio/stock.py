"""Ảnh/video free license (Pexels, Pixabay): tìm ứng viên -> chọn -> tải, xử lý, ghi giấy phép.

  stock/cand/<asset>.json   ứng viên lần tìm gần nhất (đánh số 1..n)
  stock/cand/<asset>.jpg    ảnh lưới ứng viên có số, để agent nhìn và chọn
  assets/<asset>.mp4|.jpg|.png   file đã xử lý (video nền 1920x1080 không tiếng; ảnh; sticker tách nền)
  licenses/<asset>.json     {provider, source_id, page_url, author, author_url, license, license_url, query, file}}

Key: PEXELS_API_KEY, PIXABAY_API_KEY trong .env. Cả hai cho dùng thương mại, không bắt buộc ghi công;
cấm dùng ảnh người nhận diện được trong ngữ cảnh tiêu cực/sai lệch và cấm bán lại nguyên file.
Openverse (không cần key, chỉ ảnh): chỉ lấy CC0 / Public Domain / CC BY (thương mại + sửa đổi được);
CC BY bắt buộc ghi công -> licenses.json có "attribution", mô tả video in ra.
"""
from __future__ import annotations

import io
import json
import os
import subprocess
from pathlib import Path

from . import project

LICENSES = {
    "pexels": ("Pexels License", "https://www.pexels.com/license/"),
    "pixabay": ("Pixabay Content License", "https://pixabay.com/service/license-summary/"),
    "openverse": ("", ""),            # theo từng ảnh
}
NO_KEY = {"openverse"}
OV_LICENSES = "cc0,pdm,by"            # bỏ BY-SA (ràng buộc share-alike), NC, ND
UA = {"User-Agent": "studio-stock/1.0"}
MAX_CLIP = 5.9           # giây: chủ kênh chỉ dùng trích đoạn video ngắn hơn 6 s (giảm rủi ro pháp lý)
CLIP_LIMIT = 6.0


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


SEARCH = {"pexels": _pexels, "pixabay": _pixabay, "openverse": _openverse}


def search(slug: str, asset: str, q: str, kind: str, n: int = 8, providers: list[str] | None = None) -> dict:
    """Tìm trên mọi nguồn có key, lưu ứng viên + lưới ảnh có số. Trả {candidates, sheet, errors}."""
    import httpx

    ks = keys()
    providers = [p for p in (providers or list(SEARCH)) if p in NO_KEY or ks.get(p)]
    if kind == "video":
        providers = [p for p in providers if p not in NO_KEY]
    if not providers:
        raise RuntimeError("Chưa có PEXELS_API_KEY hoặc PIXABAY_API_KEY trong .env (video cần một trong hai)")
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


def pick(slug: str, asset: str, n: int, *, cutout: bool = False, start: float = 0.0) -> Path:
    import httpx

    cdir = project.pdir(slug) / "stock" / "cand"
    cands = json.loads((cdir / f"{asset}.json").read_text(encoding="utf-8"))
    x = next((c for c in cands if c["n"] == n), None)
    if not x:
        raise ValueError(f"không có ứng viên số {n} cho {asset}")
    adir = project.pdir(slug) / "assets"
    adir.mkdir(parents=True, exist_ok=True)
    raw = project.pdir(slug) / "stock" / "raw" / f"{x['provider']}_{x['source_id']}{'.mp4' if x['kind'] == 'video' else '.img'}"
    raw.parent.mkdir(parents=True, exist_ok=True)
    if not raw.is_file():
        with httpx.Client(timeout=300, follow_redirects=True) as c, c.stream("GET", x["download"], headers=UA) as r:
            r.raise_for_status()
            with open(raw, "wb") as f:
                for chunk in r.iter_bytes(1 << 16):
                    f.write(chunk)
    for old in adir.glob(f"{asset}.*"):          # thay asset cũ (svg vẽ tay hoặc lần chọn trước)
        old.unlink()
    if x["kind"] == "video":
        out = adir / f"{asset}.mp4"
        process_video(raw, out, start)
    else:
        out = adir / f"{asset}.{'png' if cutout else 'jpg'}"
        process_photo(raw, out, cutout)
    name, url = LICENSES[x["provider"]]
    rec = {"provider": x["provider"], "source_id": x["source_id"], "page_url": x["page_url"],
                  "author": x["author"], "author_url": x.get("author_url", ""),
                  "license": x.get("license_name") or name, "license_url": x.get("license_url") or url,
                  "attribution": x.get("attribution", ""), "upstream": x.get("upstream", ""),
                  "query": x.get("query", ""), "file": out.name, "kind": x["kind"],
                  **({"start": start, "seconds": duration(out)} if x["kind"] == "video" else {})}
    d = project.pdir(slug) / "licenses"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{asset}.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def process_video(src: Path, out: Path, start: float = 0.0) -> None:
    """1920x1080 phủ kín, 30fps, không tiếng, dài tối đa MAX_CLIP giây (< 6 s). Làm mờ/tối để lúc dựng mới làm."""
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{start:.2f}", "-i", str(src), "-t", f"{MAX_CLIP}",
                    "-an", "-vf", "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,fps=30,format=yuv420p",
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
