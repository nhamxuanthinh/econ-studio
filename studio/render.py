"""Khung hình (Playwright + Chrome có sẵn) -> video (ffmpeg), thumbnail, ảnh tổng quan để QA."""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

from . import langs, project
from .config import LIBRARY, S, TEMPLATES


def asset_path(slug: str, asset_id: str) -> Path | None:
    for base in (project.pdir(slug) / "assets", LIBRARY):
        for ext in (".svg", ".png", ".jpg"):
            p = base / f"{asset_id}{ext}"
            if p.is_file():
                return p
    return None


def _url(slug: str, asset_id: str | None) -> str:
    if not asset_id:
        return ""
    p = asset_path(slug, asset_id)
    if not p:
        raise FileNotFoundError(f"Thiếu asset '{asset_id}' (assets/ hoặc studio/library/)")
    return p.resolve().as_uri()


def _browser(pw):
    try:
        return pw.chromium.launch(channel="chrome")
    except Exception:  # noqa: BLE001 - không có Chrome cài sẵn thì dùng chromium của playwright
        return pw.chromium.launch()


def frame_specs(slug: str) -> list[dict]:
    """Ghép script + beats + timeline thành danh sách khung (mỗi câu một khung)."""
    script = project.load(slug, "script.json")
    beats = {b["line"]: b for b in project.load(slug, "beats.json")["beats"]}
    tl = project.load(slug, "audio/timeline.json")
    lang = langs.of(slug)
    lines = {ln["id"]: (sec, ln) for sec in script["sections"] for ln in sec["lines"]}
    specs, prev_bg = [], ""
    for i, item in enumerate(tl["lines"]):
        sec, ln = lines[item["line"]]
        b = beats.get(ln["id"]) or {}
        bg = b.get("bg") or prev_bg
        prev_bg = bg
        cards = []
        for c in b.get("cards") or []:
            c = dict(c)
            if c.get("asset"):
                c["src"] = _url(slug, c.pop("asset"))
            cards.append(c)
        end = tl["lines"][i + 1]["start"] if i + 1 < len(tl["lines"]) else tl["duration"] + 1.5
        specs.append({"line": ln["id"], "start": item["start"], "dur": round(end - item["start"], 3),
                      "beat": {"bg": _url(slug, bg), "topic": b.get("topic", sec.get("chapter", "")),
                               "source": b.get("source", ""), "sub": ln["text"],
                               "logo": lang.channel, "lang": lang.code, "cards": cards}})
    return specs


def frames(slug: str, only: list[str] | None = None) -> list[dict]:
    from playwright.sync_api import sync_playwright

    fdir = project.pdir(slug) / "frames"
    fdir.mkdir(parents=True, exist_ok=True)
    specs = frame_specs(slug)
    if only:
        specs = [s for s in specs if s["line"] in only]
    # khoá cache gồm cả template: sửa CSS/JS thì mọi khung được vẽ lại
    tpl = "".join(hashlib.sha1((TEMPLATES / n).read_bytes()).hexdigest() for n in ("frame.html", "cards.css", "cards.js"))
    todo = []
    for s in specs:
        h = hashlib.sha1((tpl + json.dumps(s["beat"], sort_keys=True, ensure_ascii=False)).encode()).hexdigest()[:12]
        s["png"] = str(fdir / f"{h}.png")
        if not Path(s["png"]).is_file():
            todo.append(s)
    if todo:
        with sync_playwright() as pw:
            br = _browser(pw)
            page = br.new_page(viewport={"width": 1920, "height": 1080})
            page.goto((TEMPLATES / "frame.html").resolve().as_uri())
            for n, s in enumerate(todo, 1):
                page.evaluate("b => window.renderBeat(b)", s["beat"])
                page.screenshot(path=s["png"])
                if n % 25 == 0:
                    print(f"  khung {n}/{len(todo)}", flush=True)
            br.close()
    project.save(slug, "frames/frames.json", specs)
    return specs


def video(slug: str) -> Path:
    specs = project.load(slug, "frames/frames.json")
    pd = project.pdir(slug)
    lst = pd / "frames" / "concat.txt"
    body = "".join(f"file '{Path(s['png']).as_posix()}'\nduration {s['dur']:.3f}\n" for s in specs)
    body += f"file '{Path(specs[-1]['png']).as_posix()}'\n"
    lst.write_text(body, encoding="utf-8")
    out = pd / "upload" / "video.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-stats", "-f", "concat", "-safe", "0", "-i", str(lst),
                    "-i", str(pd / "audio" / "narration.wav"),
                    "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                    "-tune", "stillimage", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
                    "-shortest", str(out)], check=True)
    return out


def thumbnail(slug: str) -> Path:
    from playwright.sync_api import sync_playwright

    th = project.load(slug, "package.json")["thumbnail"]
    data = {"images": [_url(slug, a) for a in th.get("images", [])], "arrow": th.get("arrow", False),
            "line1": th["line1"], "line2": th["line2"], "tag": th.get("tag", ""), "gold": th.get("gold", False),
            "lang": langs.of(slug).code}
    out = project.pdir(slug) / "upload" / "thumbnail.jpg"
    out.parent.mkdir(parents=True, exist_ok=True)
    png = out.with_suffix(".png")
    with sync_playwright() as pw:
        br = _browser(pw)
        page = br.new_page(viewport={"width": 1280, "height": 720})
        page.goto((TEMPLATES / "thumb.html").resolve().as_uri())
        page.evaluate("d => window.renderThumb(d)", data)
        page.screenshot(path=str(png))
        br.close()
    from PIL import Image
    Image.open(png).convert("RGB").save(out, quality=90)
    png.unlink()
    return out


def sheet(slug: str, every: int = 1, cols: int = 5, limit: int = 60) -> list[Path]:
    """Ảnh tổng quan các khung (để agent nhìn QA). Trả danh sách file sheet_XX.jpg."""
    from PIL import Image, ImageDraw

    specs = project.load(slug, "frames/frames.json")[::every]
    outs = []
    for k in range(0, len(specs), limit):
        chunk = specs[k:k + limit]
        rows = (len(chunk) + cols - 1) // cols
        w, h = 384, 216
        img = Image.new("RGB", (cols * w, rows * (h + 22)), "white")
        d = ImageDraw.Draw(img)
        for i, s in enumerate(chunk):
            x, y = (i % cols) * w, (i // cols) * (h + 22)
            img.paste(Image.open(s["png"]).resize((w, h)), (x, y))
            d.text((x + 4, y + h + 4), f"{s['line']} {s['start']:.0f}s", fill="black")
        out = project.pdir(slug) / "frames" / f"sheet_{k // limit + 1:02d}.jpg"
        img.save(out, quality=80)
        outs.append(out)
    return outs


def preview_assets(slug: str, ids: list[str] | None = None) -> Path:
    """Lưới xem trước asset (nền tối như khi lên hình, có viền sticker) để người vẽ tự soát."""
    from playwright.sync_api import sync_playwright

    adir = project.pdir(slug) / "assets"
    files = sorted(p for p in adir.glob("*.svg") if not ids or p.stem in ids)
    cells = "".join(
        f'<figure><img src="{p.resolve().as_uri()}"><figcaption>{p.stem}</figcaption></figure>' for p in files)
    html = ("<html><body style='margin:0;background:#3a3631;font:16px sans-serif;color:#fff'>"
            "<style>div{display:grid;grid-template-columns:repeat(4,1fr);gap:18px;padding:18px}"
            "figure{margin:0;background:#2a2622;padding:10px;text-align:center}"
            "img{width:100%;height:300px;object-fit:contain;filter:drop-shadow(4px 0 0 #fff) drop-shadow(-4px 0 0 #fff)"
            " drop-shadow(0 4px 0 #fff) drop-shadow(0 -4px 0 #fff)}</style><div>" + cells + "</div></body></html>")
    page_f = adir / "_preview.html"
    page_f.write_text(html, encoding="utf-8")
    out = adir / "_preview.png"
    with sync_playwright() as pw:
        br = _browser(pw)
        page = br.new_page(viewport={"width": 1600, "height": 900})
        page.goto(page_f.resolve().as_uri())
        page.wait_for_timeout(300)
        page.screenshot(path=str(out), full_page=True)
        br.close()
    return out
