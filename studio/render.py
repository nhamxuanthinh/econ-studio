"""Khung hình (Playwright + Chrome có sẵn) -> video (ffmpeg), thumbnail, ảnh tổng quan để QA."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import uuid
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

from . import langs, project
from .config import LIBRARY, S, TEMPLATES


FPS = 30
# Giống CSS #bg (cards.css): phóng to phủ viền, blur 5px, saturate .85, brightness .55
BG_FILTER = ("scale=1000:562,crop=960:540,gblur=sigma=2.5,eq=saturation=0.85,"
             "colorchannelmixer=rr=0.55:gg=0.55:bb=0.55,scale=1920:1080")   # làm mờ ở nửa độ phân giải: nhanh gần gấp đôi
VIDEO_EXT = (".mp4",)
CLIP_RECT = (720, 170, 1040, 585)   # thẻ clip: khung video rõ nét (x, y, w, h) bên phải; chú thích bên trái


WORKERS = int(os.environ.get("STUDIO_WORKERS", "0")) or max(2, min(6, (os.cpu_count() or 4) // 3))


@lru_cache(maxsize=1)
def _nvenc_ok() -> bool:
    """GPU NVIDIA mã hoá được H.264 không (thử 1 giây). Tắt bằng STUDIO_VENC=x264."""
    if os.environ.get("STUDIO_VENC", "auto") == "x264":
        return False
    r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "color=s=256x256:r=30",
                        "-t", "1", "-c:v", "h264_nvenc", "-f", "null", "-"], capture_output=True)
    return r.returncode == 0


def venc(crf: int = 20, gpu: bool = True) -> list[str]:
    """Tham số mã hoá H.264: NVENC (nhanh gấp nhiều lần, chất lượng tương đương CQ) hoặc libx264."""
    if gpu and _nvenc_ok():
        return ["-c:v", "h264_nvenc", "-preset", "p3", "-rc", "vbr", "-cq", str(crf + 1), "-b:v", "0",
                "-pix_fmt", "yuv420p", "-g", "60"]
    return ["-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), "-pix_fmt", "yuv420p"]


def _ffmpeg(args: list[str], enc_at: int, gpu: bool = True) -> str:
    """Chạy ffmpeg với bộ mã hoá chèn ở vị trí enc_at; NVENC lỗi (hết phiên GPU...) thì chạy lại bằng libx264.
    Trả về bộ mã hoá đã dùng ("nvenc" / "x264")."""
    cmd = ["ffmpeg", "-y", "-loglevel", "error"]
    if gpu and _nvenc_ok():
        r = subprocess.run([*cmd, *args[:enc_at], *venc(), *args[enc_at:]], capture_output=True, text=True, errors="replace")
        if r.returncode == 0:
            return "nvenc"
    subprocess.run([*cmd, *args[:enc_at], *venc(gpu=False), *args[enc_at:]], check=True)
    return "x264"


def asset_path(slug: str, asset_id: str) -> Path | None:
    for base in (project.pdir(slug) / "assets", LIBRARY):
        for ext in (".svg", ".png", ".jpg", ".mp4"):
            p = base / f"{asset_id}{ext}"
            if p.is_file():
                return p
    return None


def card_assets(c: dict) -> list[str]:
    """Mọi asset một thẻ dùng: c.asset và, với thẻ vs, ảnh của từng bên (left.asset / right.asset)."""
    out = [c.get("asset")] + [(c.get(k) or {}).get("asset") for k in ("left", "right") if isinstance(c.get(k), dict)]
    return [a for a in out if a]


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


def _tpl_hash() -> str:
    return "".join(hashlib.sha1((TEMPLATES / n).read_bytes()).hexdigest()[:10] for n in ("frame.html", "cards.css", "cards.js"))


def _file_key(p: Path) -> str:
    st = p.stat()
    return f"{p.name}:{st.st_size}:{int(st.st_mtime)}"


def frame_specs(slug: str) -> list[dict]:
    """Ghép script + beats + timeline thành danh sách khung (mỗi câu một khung).
    Khung = lớp thẻ trong suốt (beat.bg rỗng); nền ghi riêng ở spec["bg"] để ffmpeg ghép."""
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
        if bg and not asset_path(slug, bg):
            raise FileNotFoundError(f"Thiếu nền '{bg}'")
        cards, clip = [], ""
        for c in b.get("cards") or []:
            c = dict(c)
            if c.get("type") == "clip":                 # video rõ nét trong khung: ffmpeg ghép, overlay chỉ vẽ viền
                clip = c.pop("asset")
                if not asset_path(slug, clip):
                    raise FileNotFoundError(f"Thiếu clip '{clip}'")
                c["rect"] = list(CLIP_RECT)
                if asset_path(slug, clip).suffix not in VIDEO_EXT and any(w in str(c.get("tag", "")) for w in ("영상", "動画", "▶")):
                    c.pop("tag")                        # ảnh tĩnh thay video: không gắn nhãn "video"
            if c.get("asset"):
                c["src"] = _url(slug, c.pop("asset"))
            for k in ("left", "right"):
                if isinstance(c.get(k), dict) and c[k].get("asset"):
                    side = dict(c[k])
                    side["src"] = _url(slug, side.pop("asset"))
                    c[k] = side
            cards.append(c)
        end = tl["lines"][i + 1]["start"] if i + 1 < len(tl["lines"]) else tl["duration"] + 1.5
        specs.append({"line": ln["id"], "start": item["start"], "dur": round(end - item["start"], 3), "bg": bg, "clip": clip,
                      "beat": {"bg": "", "topic": b.get("topic", sec.get("chapter", "")),
                               "source": b.get("source", ""), "sub": ln["text"],
                               "logo": lang.channel, "lang": lang.code, "cards": cards}})
    return specs


def _plates(slug: str, ids: set[str], page) -> dict[str, str]:
    """Ảnh nền tĩnh đã làm mờ/tối (CSS) cho mỗi nền; nền video dùng khung poster. Dùng cho nền ảnh và cho QA."""
    from . import stock

    bdir = project.pdir(slug) / "frames" / "bg"
    bdir.mkdir(parents=True, exist_ok=True)
    tpl, out = _tpl_hash(), {}
    for aid in sorted(ids):
        src = asset_path(slug, aid)
        h = hashlib.sha1(f"{tpl}|{_file_key(src)}".encode()).hexdigest()[:10]
        png = bdir / f"plate_{aid}_{h}.png"
        if not png.is_file():
            img = stock.poster(src, bdir / f"poster_{aid}.jpg") if src.suffix in VIDEO_EXT else src
            page.evaluate("u => window.renderPlate(u)", img.resolve().as_uri())
            page.screenshot(path=str(png))
        out[aid] = str(png)
    return out


def _still_path(slug: str, aid: str) -> Path:
    """Thẻ clip mà không có video (chỉ có ảnh/hình vẽ): ảnh rõ nét đúng cỡ khung, dùng thay video."""
    src = asset_path(slug, aid)
    h = hashlib.sha1(f"{_file_key(src)}|{CLIP_RECT}".encode()).hexdigest()[:10]
    return project.pdir(slug) / "frames" / "bg" / f"still_{aid}_{h}.png"


def _make_still(slug: str, aid: str, browser) -> Path:
    from PIL import Image, ImageOps

    out = _still_path(slug, aid)
    if out.is_file():
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    src, (w, h) = asset_path(slug, aid), CLIP_RECT[2:]
    if src.suffix == ".svg":                     # hình vẽ: trình duyệt vẽ đúng cỡ khung
        import base64
        pg = browser.new_page(viewport={"width": w, "height": h})
        data = "data:image/svg+xml;base64," + base64.b64encode(src.read_bytes()).decode()   # trang trống không đọc được file://
        pg.set_content(f'<html><body style="margin:0;background:#fff"><img src="{data}" '
                       f'style="width:{w}px;height:{h}px;object-fit:cover;display:block"></body></html>')
        pg.wait_for_timeout(200)
        pg.screenshot(path=str(out))
        pg.close()
    else:
        ImageOps.fit(Image.open(src).convert("RGB"), (w, h), Image.LANCZOS).save(out)
    return out


def _overlay_chunk(items: list[tuple[dict, str]]) -> int:
    """Một tiến trình: một Chrome, vẽ lần lượt các thẻ của phần việc được chia."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        br = _browser(pw)
        page = br.new_page(viewport={"width": 1920, "height": 1080})
        page.goto((TEMPLATES / "frame.html").resolve().as_uri())
        for beat, png in items:
            page.evaluate("b => window.renderBeat(b)", beat)
            page.screenshot(path=png, omit_background=True)
        br.close()
    return len(items)


def _render_overlays(todo: list[dict]) -> None:
    """Vẽ lớp thẻ trong suốt: ít khung thì một Chrome, nhiều khung thì chia đều cho WORKERS Chrome song song."""
    items = list({s["png"]: (s["beat"], s["png"]) for s in todo}.values())   # cùng thẻ = cùng file: vẽ một lần
    if not items:
        return
    n = min(WORKERS, max(1, len(items) // 30))
    if n == 1:
        _overlay_chunk(items)
        return
    chunks = [items[i::n] for i in range(n)]
    done = 0
    with ProcessPoolExecutor(n) as ex:
        for k in ex.map(_overlay_chunk, chunks):
            done += k
            print(f"  khung {done}/{len(items)}", flush=True)


def frames(slug: str, only: list[str] | None = None) -> list[dict]:
    from playwright.sync_api import sync_playwright

    fdir = project.pdir(slug) / "frames"
    fdir.mkdir(parents=True, exist_ok=True)
    specs = frame_specs(slug)
    if only:
        specs = [s for s in specs if s["line"] in only]
    tpl = _tpl_hash()            # khoá cache gồm cả template: sửa CSS/JS thì mọi khung được vẽ lại
    todo = []
    for s in specs:
        h = hashlib.sha1((tpl + json.dumps(s["beat"], sort_keys=True, ensure_ascii=False)).encode()).hexdigest()[:12]
        s["png"] = str(fdir / f"ov_{h}.png")
        if not Path(s["png"]).is_file():
            todo.append(s)
    with sync_playwright() as pw:
        br = _browser(pw)
        page = br.new_page(viewport={"width": 1920, "height": 1080})
        page.goto((TEMPLATES / "frame.html").resolve().as_uri())
        plates = _plates(slug, {s["bg"] for s in specs if s["bg"]}, page)
        for cid in {s["clip"] for s in specs if s.get("clip")}:
            if asset_path(slug, cid).suffix not in VIDEO_EXT:
                _make_still(slug, cid, br)
        br.close()
    _render_overlays(todo)
    from . import stock
    for s in specs:
        s["plate"] = plates.get(s["bg"], "")
        if s.get("clip"):
            src = asset_path(slug, s["clip"])
            if src.suffix not in VIDEO_EXT:
                s["clip_poster"] = str(_still_path(slug, s["clip"]))
                continue
            s["clip_poster"] = str(stock.poster(src, fdir / "bg" / f"poster_{s['clip']}_end.jpg", at=max(stock.duration(src) - 0.2, 0)))
    if not only:
        project.save(slug, "frames/frames.json", specs)
    return specs


def compose(spec: dict, size: tuple[int, int] = (1920, 1080)):
    """Khung hoàn chỉnh (nền poster + lớp thẻ) dạng PIL, để QA."""
    from PIL import Image

    base = Image.open(spec["plate"]).convert("RGBA") if spec.get("plate") else Image.new("RGBA", (1920, 1080), "#111")
    if spec.get("clip_poster"):
        x, y, w, h = CLIP_RECT
        base.paste(Image.open(spec["clip_poster"]).convert("RGBA").resize((w, h)), (x, y))
    base.alpha_composite(Image.open(spec["png"]).convert("RGBA"))
    return base.convert("RGB").resize(size) if size != (1920, 1080) else base.convert("RGB")


def _bg_runs(specs: list[dict]) -> list[tuple[str, int, str]]:
    """Gộp các câu liền nhau cùng nền (và cùng clip) -> [(bg, số khung, clip)] theo khung 30fps, không trôi."""
    runs, t = [], 0.0
    for s in specs:
        f0, t = round(t * FPS), t + s["dur"]
        nf = round(t * FPS) - f0
        clip = s.get("clip", "")
        if runs and runs[-1][0] == s["bg"] and runs[-1][2] == clip:
            runs[-1] = (s["bg"], runs[-1][1] + nf, clip)
        else:
            runs.append((s["bg"], nf, clip))
    return runs


def _bg_segment(slug: str, bg: str, plate: str, nframes: int, k: int, clip: str = "",
                ov: list[tuple[str, int]] | None = None, gpu: bool = True) -> tuple[Path, str]:
    """Một cảnh hoàn chỉnh trong MỘT lượt mã hoá: nền (video/ảnh trôi) + khung clip + lớp thẻ từng câu (ov: [(png, số khung)]).
    Trả (file, bộ mã hoá). Cache theo nội dung; file mang tên bộ mã hoá để các cảnh nối được không mã hoá lại."""
    sdir = project.pdir(slug) / "frames" / "bg"
    sdir.mkdir(parents=True, exist_ok=True)
    src = asset_path(slug, bg) if bg else None
    csrc = asset_path(slug, clip) if clip else None
    still = csrc is not None and csrc.suffix not in VIDEO_EXT
    if still:                                    # thẻ clip không có video: ảnh rõ nét trong khung
        csrc = _still_path(slug, clip)
    key = (f"scene3|{BG_FILTER}|{_file_key(src) if src else 'none'}|{Path(plate).name if plate else ''}|{nframes}|{k % 2}"
           f"|{_file_key(csrc) if csrc else ''}|{CLIP_RECT}|{[(Path(a).name, n) for a, n in ov or []]}")

    def name(enc: str) -> Path:              # tên gồm cả thiết lập mã hoá: đổi venc() thì không nối lẫn đoạn cũ
        settings = " ".join(venc(gpu=(enc == "nvenc")))
        return sdir / f"seg_{hashlib.sha1(f'{key}|{enc}|{settings}'.encode()).hexdigest()[:12]}.mp4"

    want = "nvenc" if gpu and _nvenc_ok() else "x264"
    if name(want).is_file():
        return name(want), want

    inputs, chains = [], []
    if src and src.suffix in VIDEO_EXT:          # video thật chạy MỘT lần (< 6 s), lọc (mờ, tối) rồi giữ khung cuối
        inputs += ["-i", str(src)]
        chains.append(f"[0:v]fps={FPS},{BG_FILTER},tpad=stop_mode=clone:stop_duration={nframes / FPS + 1:.2f}[b]")
    elif plate:                                  # ảnh tĩnh: phóng MỘT lần, lặp, mỗi khung chỉ cắt (trôi chậm)
        d = max(nframes / FPS, 1)
        x = f"96*t/{d:.2f}" if k % 2 == 0 else f"96-96*t/{d:.2f}"
        inputs += ["-i", plate]
        chains.append(f"[0:v]scale=2016:1134,loop=loop=-1:size=1,fps={FPS},crop=1920:1080:x='{x}':y='27'[b]")
    else:
        inputs += ["-f", "lavfi", "-i", f"color=c=0x111111:s=1920x1080:r={FPS}"]
        chains.append("[0:v]null[b]")
    cur = "b"
    if csrc:                                     # thẻ clip: video rõ nét trong khung, chạy MỘT lần rồi giữ khung cuối
        x, y, w, h = CLIP_RECT
        n = inputs.count("-i")
        inputs += ["-i", str(csrc)]
        if still:
            chains.append(f"[{n}:v]scale={w}:{h},loop=loop=-1:size=1,fps={FPS}[c]")
        else:
            chains.append(f"[{n}:v]fps={FPS},scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},"
                          f"tpad=stop_mode=clone:stop_duration={nframes / FPS + 1:.2f}[c]")
        chains.append(f"[{cur}][c]overlay={x}:{y}[m]")
        cur = "m"
    if ov:                                       # lớp thẻ: mỗi ảnh đổi sang yuva420p MỘT lần rồi mới nhân khung
        lst = sdir / f"_ov_{uuid.uuid4().hex}.txt"
        fr = f"option framerate {FPS}\n"          # ảnh PNG mặc định 25 fps: làm tròn mốc câu lệch 1 khung
        body = "".join(f"file '{Path(a).as_posix()}'\n{fr}duration {n / FPS:.6f}\n" for a, n in ov if n > 0)
        lst.write_text(body + f"file '{Path([a for a, n in ov if n > 0][-1]).as_posix()}'\n{fr}", encoding="utf-8")
        n = inputs.count("-i")
        inputs += ["-f", "concat", "-safe", "0", "-i", str(lst)]
        chains.append(f"[{n}:v]format=yuva420p,fps={FPS}[o]")
        chains.append(f"[{cur}][o]overlay=format=yuv420:eof_action=repeat[v]")
        cur = "v"
    tmp = sdir / f"_tmp_{uuid.uuid4().hex}.mp4"    # ghi tạm rồi đổi tên: lỗi giữa chừng không để lại file hỏng
    args = [*inputs, "-filter_complex", ";".join(chains), "-map", f"[{cur}]", "-frames:v", str(nframes), "-an",
            "-r", str(FPS), str(tmp)]
    enc = _ffmpeg(args, args.index("-an"), gpu)
    tmp.replace(name(enc))
    if ov:
        lst.unlink(missing_ok=True)
    return name(enc), enc


def _runs(specs: list[dict]) -> list[dict]:
    """Các câu liền nhau cùng nền + clip gộp thành một cảnh, số khung tính trên dòng thời gian chung (không trôi):
    [{k, bg, clip, nf, lines: [chỉ số câu], lf: [số khung từng câu]}]."""
    runs, t = [], 0.0
    for i, sp in enumerate(specs):
        f0, t = round(t * FPS), t + sp["dur"]
        nf = round(t * FPS) - f0
        key = (sp["bg"], sp.get("clip", ""))
        if runs and (runs[-1]["bg"], runs[-1]["clip"]) == key:
            runs[-1]["nf"] += nf
            runs[-1]["lines"].append(i)
            runs[-1]["lf"].append(nf)
        else:
            runs.append({"k": len(runs), "bg": key[0], "clip": key[1], "nf": nf, "lines": [i], "lf": [nf]})
    return runs


def video(slug: str) -> Path:
    """Mỗi cảnh (các câu liền nhau cùng nền) là MỘT lượt ffmpeg: nền + clip + lớp thẻ, mã hoá GPU nếu có;
    nhiều cảnh chạy song song, rồi nối lại không mã hoá lại và ghép giọng đọc."""
    specs = project.load(slug, "frames/frames.json")
    fdir = project.pdir(slug) / "frames"
    plates = {s["bg"]: s.get("plate", "") for s in specs}
    runs = [r for r in _runs(specs) if r["nf"] > 0]

    def scene(r: dict, gpu: bool = True) -> tuple[Path, str]:
        ov = [(specs[i]["png"], nf) for i, nf in zip(r["lines"], r["lf"])]
        return _bg_segment(slug, r["bg"], plates.get(r["bg"], ""), r["nf"], r["k"], r["clip"], ov, gpu)

    # cảnh dài làm trước để các luồng xong gần cùng lúc
    order = sorted(range(len(runs)), key=lambda i: -runs[i]["nf"])
    with ThreadPoolExecutor(WORKERS) as ex:
        done = dict(zip(order, ex.map(lambda i: scene(runs[i]), order)))
    res = [done[i] for i in range(len(runs))]
    if len({e for _, e in res}) > 1:             # cảnh GPU lẫn cảnh CPU (GPU hết phiên): làm lại bằng CPU cho đồng nhất
        with ThreadPoolExecutor(WORKERS) as ex:
            res = list(ex.map(lambda r: scene(r, gpu=False), runs))
    lst = fdir / "scenes.txt"
    lst.write_text("".join(f"file '{p.as_posix()}'\n" for p, _ in res), encoding="utf-8")
    out = project.video_path(slug)
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                    "-i", str(project.pdir(slug) / "audio" / "narration.wav"), "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", str(out)],
                   check=True)
    return out


def thumbnail(slug: str) -> Path:
    from playwright.sync_api import sync_playwright

    th = project.load(slug, "package.json")["thumbnail"]
    data = {"images": [_url(slug, a) for a in th.get("images", [])], "arrow": th.get("arrow", False),
            "line1": th["line1"], "line2": th["line2"], "tag": th.get("tag", ""), "gold": th.get("gold", False),
            "style": th.get("style", "band"), "arrow_at": th.get("arrow_at"),
            "lang": langs.of(slug).code}
    out = project.thumb_path(slug)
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
            img.paste(compose(s, (w, h)), (x, y))
            d.text((x + 4, y + h + 4), f"{s['line']} {s['start']:.0f}s", fill="black")
        out = project.pdir(slug) / "frames" / f"sheet_{k // limit + 1:02d}.jpg"
        img.save(out, quality=80)
        outs.append(out)
    return outs


def preview_assets(slug: str, ids: list[str] | None = None) -> Path:
    """Lưới xem trước asset (nền tối như khi lên hình, có viền sticker) để người vẽ tự soát."""
    from playwright.sync_api import sync_playwright

    adir = project.pdir(slug) / "assets"
    from . import stock

    files = sorted(p for p in adir.iterdir() if p.suffix in (".svg", ".png", ".jpg", ".mp4")
                   and not p.stem.startswith("_") and (not ids or p.stem in ids))
    def show(p: Path) -> Path:
        return stock.poster(p, project.pdir(slug) / "frames" / "bg" / f"poster_{p.stem}.jpg") if p.suffix == ".mp4" else p
    cells = "".join(
        f'<figure><img src="{show(p).resolve().as_uri()}"><figcaption>{p.stem}{" ▶" if p.suffix == ".mp4" else ""}</figcaption></figure>'
        for p in files)
    html = ("<html><body style='margin:0;background:#3a3631;font:16px sans-serif;color:#fff'>"
            "<style>div{display:grid;grid-template-columns:repeat(4,1fr);gap:18px;padding:18px}"
            "figure{margin:0;background:#2a2622;padding:10px;text-align:center}"
            "img{width:100%;height:300px;object-fit:contain;filter:drop-shadow(4px 0 0 #fff) drop-shadow(-4px 0 0 #fff)"
            " drop-shadow(0 4px 0 #fff) drop-shadow(0 -4px 0 #fff)}</style><div>" + cells + "</div></body></html>")
    import hashlib
    tag = hashlib.sha1(" ".join(sorted(ids or [])).encode()).hexdigest()[:8] if ids else "all"
    page_f = adir / f"_preview_{tag}.html"          # mỗi bộ id một file: agent song song không ghi đè nhau
    page_f.write_text(html, encoding="utf-8")
    out = adir / f"_preview_{tag}.png"
    with sync_playwright() as pw:
        br = _browser(pw)
        page = br.new_page(viewport={"width": 1600, "height": 900})
        page.goto(page_f.resolve().as_uri())
        page.wait_for_timeout(300)
        page.screenshot(path=str(out), full_page=True)
        br.close()
    return out
