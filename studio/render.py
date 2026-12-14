"""Khung hình (Playwright + Chrome có sẵn) -> video (ffmpeg), thumbnail, ảnh tổng quan để QA."""
from __future__ import annotations

import hashlib
import json
import os
import threading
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
# Ngách nấu ăn: cảnh nấu là nội dung chính -> clip nét, phủ kín khung, không làm mờ/tối (CSS body.cook #bg giống vậy)
BG_FILTER_COOK = "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,setsar=1"


def bg_filter(slug: str) -> str:
    return BG_FILTER_COOK if project.niche(slug) == "cook" else BG_FILTER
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


ENC = "__ENC__"   # chỗ chèn tham số mã hoá trong lệnh ffmpeg (mỗi file ra một chỗ)
NVENC_SESSIONS = int(os.environ.get("STUDIO_NVENC_SESSIONS", "4"))   # GPU GeForce cho ~8 phiên cùng lúc, chừa chỗ
_nv_lock = threading.Condition()
_nv_used = 0


def _nv_take(n: int) -> None:
    global _nv_used
    n = min(n, NVENC_SESSIONS)
    with _nv_lock:
        _nv_lock.wait_for(lambda: _nv_used + n <= NVENC_SESSIONS)
        _nv_used += n


def _nv_give(n: int) -> None:
    global _nv_used
    with _nv_lock:
        _nv_used -= min(n, NVENC_SESSIONS)
        _nv_lock.notify_all()


def _ffmpeg(args: list[str], gpu: bool = True) -> str:
    """Chạy ffmpeg, thay mỗi ENC bằng tham số bộ mã hoá; NVENC lỗi (hết phiên GPU...) thì chạy lại bằng libx264.
    Trả về bộ mã hoá đã dùng ("nvenc" / "x264")."""
    cmd = ["ffmpeg", "-y", "-loglevel", "error"]

    def build(g: bool) -> list[str]:
        return [*cmd, *[x for a in args for x in (venc(gpu=g) if a == ENC else [a])]]

    if gpu and _nvenc_ok():
        n = args.count(ENC)                       # mỗi file ra là một phiên NVENC
        for _ in range(2):                        # lỗi thoáng qua: thử lại một lần trước khi về CPU
            _nv_take(n)
            try:
                r = subprocess.run(build(True), capture_output=True, text=True, errors="replace")
            finally:
                _nv_give(n)
            if r.returncode == 0:
                return "nvenc"
    subprocess.run(build(False), check=True)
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
                      # ghi đè chuyển cảnh nằm NGOÀI "beat": beat là khoá cache lớp thẻ, thêm vào đó thì vẽ lại mọi khung
                      "transition": str(b.get("transition", "") or ""),
                      "beat": {"bg": "", "topic": b.get("topic", sec.get("chapter", "")),
                               "source": b.get("source", ""), "sub": ln["text"],
                               "logo": lang.channel, "lang": lang.code, "cards": cards,
                               **({"niche": "cook"} if project.niche(slug) == "cook" else {})}})
    return specs


def _plates(slug: str, ids: set[str], page) -> dict[str, str]:
    """Ảnh nền tĩnh đã làm mờ/tối (CSS) cho mỗi nền; nền video dùng khung poster. Dùng cho nền ảnh và cho QA."""
    from . import stock

    bdir = project.pdir(slug) / "frames" / "bg"
    bdir.mkdir(parents=True, exist_ok=True)
    tpl, out = _tpl_hash(), {}
    for aid in sorted(ids):
        src = asset_path(slug, aid)
        niche = project.niche(slug)
        h = hashlib.sha1(f"{tpl}|{_file_key(src)}|{niche}".encode()).hexdigest()[:10]
        png = bdir / f"plate_{aid}_{h}.png"
        if not png.is_file():
            img = stock.poster(src, bdir / f"poster_{aid}.jpg") if src.suffix in VIDEO_EXT else src
            page.evaluate("([u, n]) => window.renderPlate(u, n)", [img.resolve().as_uri(), niche])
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


def _ov_list(sdir: Path, ov: list[tuple[str, int]]) -> Path:
    """Danh sách concat cho lớp thẻ: mỗi PNG giữ đúng số khung của câu (file tạm, người gọi tự xoá)."""
    fr = f"option framerate {FPS}\n"              # ảnh PNG mặc định 25 fps: làm tròn mốc câu lệch 1 khung
    ov = [(a, n) for a, n in ov if n > 0]
    lst = sdir / f"_ov_{uuid.uuid4().hex}.txt"
    lst.write_text("".join(f"file '{Path(a).as_posix()}'\n{fr}duration {n / FPS:.6f}\n" for a, n in ov)
                   + f"file '{Path(ov[-1][0]).as_posix()}'\n{fr}", encoding="utf-8")
    return lst


def _bg_segment(slug: str, bg: str, plate: str, nframes: int, k: int, clip: str = "",
                ov: list[tuple[str, int]] | None = None, gpu: bool = True, head: int = 0,
                last: bool = False) -> tuple[list[Path], str, Path | None]:
    """Một cảnh hoàn chỉnh trong MỘT lượt mã hoá: nền (video/ảnh trôi) + khung clip + lớp thẻ từng câu (ov: [(png, số khung)]).
    head > 0: ra HAI file - [head khung đầu CHỈ CÓ NỀN (chưa có thẻ), phần còn lại có thẻ]; phần đầu được thay bằng
    đoạn chuyển cảnh (nền hoà vào nền, thẻ câu mới hiện gọn từ khung đầu). last: ghi thêm khung nền cuối (PNG, chưa
    có thẻ) cho cảnh SAU dùng làm điểm bắt đầu chuyển cảnh.
    Trả ([file...], bộ mã hoá, PNG khung nền cuối | None). Cache theo nội dung; tên gồm bộ mã hoá để nối không mã hoá lại."""
    head = head if 0 < head < nframes else 0
    sdir = project.pdir(slug) / "frames" / "bg"
    sdir.mkdir(parents=True, exist_ok=True)
    src = asset_path(slug, bg) if bg else None
    csrc = asset_path(slug, clip) if clip else None
    still = csrc is not None and csrc.suffix not in VIDEO_EXT
    if still:                                    # thẻ clip không có video: ảnh rõ nét trong khung
        csrc = _still_path(slug, clip)
    bgf = bg_filter(slug)
    key = (f"scene3|{bgf}|{_file_key(src) if src else 'none'}|{Path(plate).name if plate else ''}|{nframes}|{k % 2}"
           f"|{_file_key(csrc) if csrc else ''}|{CLIP_RECT}|{[(Path(a).name, n) for a, n in ov or []]}|head{head}")

    def name(enc: str) -> Path:              # tên gồm cả thiết lập mã hoá: đổi venc() thì không nối lẫn đoạn cũ
        settings = " ".join(venc(gpu=(enc == "nvenc")))
        return sdir / f"seg_{hashlib.sha1(f'{key}|{enc}|{settings}'.encode()).hexdigest()[:12]}.mp4"

    def files(enc: str) -> list[Path]:
        return [name(enc).with_suffix(".h.mp4"), name(enc).with_suffix(".b.mp4")] if head else [name(enc)]

    want = "nvenc" if gpu and _nvenc_ok() else "x264"
    last_png = name("png").with_suffix(".last.png") if last else None
    if all(f.is_file() for f in files(want)) and (not last or last_png.is_file()):
        return files(want), want, last_png

    inputs, chains = [], []
    if src and src.suffix in VIDEO_EXT:          # video thật chạy MỘT lần (< 6 s), lọc (mờ, tối) rồi giữ khung cuối
        inputs += ["-i", str(src)]
        chains.append(f"[0:v]fps={FPS},{bgf},tpad=stop_mode=clone:stop_duration={nframes / FPS + 1:.2f}[b]")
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
    pre = cur                                    # nền (+ khung clip) trước khi đè thẻ
    uses = (["ov"] if ov else []) + (["head"] if head else []) + (["last"] if last else [])
    if len(uses) > 1:
        chains.append(f"[{pre}]split={len(uses)}" + "".join(f"[p_{u}]" for u in uses))
        src_of = {u: f"p_{u}" for u in uses}
    else:
        src_of = {u: pre for u in uses}
    cur = src_of.get("ov", pre)
    if ov:                                       # lớp thẻ: mỗi ảnh đổi sang yuva420p MỘT lần rồi mới nhân khung
        lst = _ov_list(sdir, ov)
        n = inputs.count("-i")
        inputs += ["-f", "concat", "-safe", "0", "-i", str(lst)]
        chains.append(f"[{n}:v]format=yuva420p,fps={FPS}[o]")
        chains.append(f"[{cur}][o]overlay=format=yuv420:eof_action=repeat[v]")
        cur = "v"
    tag = uuid.uuid4().hex                       # ghi tạm rồi đổi tên: lỗi giữa chừng không để lại file hỏng
    if head:
        chains.append(f"[{src_of['head']}]trim=end_frame={head}[hv];"
                      f"[{cur}]trim=start_frame={head},setpts=PTS-STARTPTS[bv]")
        outs = [("hv", head), ("bv", nframes - head)]
    else:
        outs = [(cur, nframes)]
    tmps = [sdir / f"_tmp_{tag}_{i}.mp4" for i in range(len(outs))]
    args = [*inputs, "-filter_complex", ";".join(chains)]
    for (lab, n), t in zip(outs, tmps):
        args += ["-map", f"[{lab}]", "-frames:v", str(n), ENC, "-an", "-r", str(FPS), str(t)]
    if last:
        chains.append(f"[{src_of['last']}]trim=start_frame={nframes - 1}:end_frame={nframes}[lv]")
        args[args.index("-filter_complex") + 1] = ";".join(chains)
        tmp_png = sdir / f"_tmp_{tag}.png"
        args += ["-map", "[lv]", "-frames:v", "1", "-update", "1", str(tmp_png)]
    enc = _ffmpeg(args, gpu)
    for t, f in zip(tmps, files(enc)):
        t.replace(f)
    if last:
        tmp_png.replace(last_png)
    if ov:
        lst.unlink(missing_ok=True)
    return files(enc), enc, last_png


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


# --------------------------------------------------------------------------- chuyển cảnh (luật biên tập)
# Mặc định là CẮT THẲNG. Hiệu ứng chỉ đặt ở chỗ nối có nghĩa, mỗi loại một nghĩa cố định (không ngẫu nhiên):
TRANSITIONS = {
    "chapter":   ("fadeblack", 0.8),   # sang chương mới: lặng một nhịp, người xem biết sắp sang ý khác
    "story":     ("dissolve", 0.7),    # vào đoạn nhân vật / kết (quay lại với nhân vật): cảm giác kể chuyện
    "twist":     ("zoomin", 0.5),      # vào cú lật: nhấn vào điều bất ngờ
    "section":   ("fade", 0.5),        # sang đoạn khác trong cùng chương: chuyển ý nhẹ
    "style":     ("fade", 0.4),        # hình vẽ <-> ảnh/video thật: làm mềm cú nhảy phong cách
    "evidence":  ("smoothleft", 0.5),  # thẻ clip (bằng chứng thật) hiện ra: "bằng chứng tiếp theo"
}
STORY_KINDS = {"character", "ending"}
XFADE_OK = {"fade", "dissolve", "fadeblack", "fadewhite", "wipeleft", "wiperight", "slideleft", "smoothleft",
            "smoothright", "circleopen", "zoomin", "radial", "hblur"}


def transition_plan(slug: str, specs: list[dict], runs: list[dict]) -> dict[int, tuple[str, int, str]]:
    """{chỉ số cảnh: (hiệu ứng xfade, số khung, lý do)} cho các cảnh mở đầu bằng chuyển cảnh.
    Câu đầu cảnh có thể ghi đè trong beats.json: "transition": "none" | "<tên xfade>" | "<tên xfade>:<giây>"."""
    sc = project.load(slug, "script.json", {"sections": []})
    sec_of = {ln["id"]: sec for sec in sc["sections"] for ln in sec["lines"]}

    def real(r: dict) -> bool:
        p = asset_path(slug, r["bg"]) if r["bg"] else None
        if not p:
            return False
        lic = project.pdir(slug) / "licenses" / f"{r['bg']}.json"
        return p.suffix != ".svg" and (lic.is_file() or p.suffix == ".mp4")

    plan = {}
    for n in range(1, len(runs)):
        a, b = runs[n - 1], runs[n]
        first = specs[b["lines"][0]]
        sa, sb = sec_of.get(specs[a["lines"][-1]]["line"], {}), sec_of.get(first["line"], {})
        why = None
        new_sec = sb.get("id") != sa.get("id")
        if new_sec and sb.get("kind") in STORY_KINDS:     # vào chuyện nhân vật / quay lại với nhân vật: kể chuyện
            why = "story"
        elif new_sec and sb.get("kind") == "twist":       # vào cú lật
            why = "twist"
        elif sb.get("chapter") != sa.get("chapter"):
            why = "chapter"
        elif new_sec:
            why = "section"
        elif b["clip"] and b["clip"] != a["clip"]:
            why = "evidence"
        elif real(a) != real(b):
            why = "style"
        eff, sec = TRANSITIONS[why] if why else (None, 0)
        o = str(first.get("transition", "") or "")
        if o:                                      # đạo diễn hình ghi đè cho đúng chỗ này
            if o == "none":
                eff = None
            else:
                e, _, d = o.partition(":")
                if e in XFADE_OK:
                    try:
                        sec = float(d.strip().rstrip("s").replace(",", ".")) if d.strip() else (sec or 0.5)
                    except ValueError:
                        sec = sec or 0.5                  # "fade:abc": giữ độ dài mặc định
                    eff, why = e, "beats"
        nf = round(sec * FPS) if eff else 0
        if eff and nf >= 6 and b["nf"] > nf + 2:  # cảnh quá ngắn thì cắt thẳng
            plan[n] = (eff, nf, why)
    return plan


def _transition(slug: str, prev_last: Path, head_bg: Path, ov: list[tuple[str, int]], effect: str, nf: int,
                gpu: bool = True) -> tuple[Path, str]:
    """Đoạn chuyển nf khung: NỀN cảnh trước (khung cuối, đứng yên) hoà vào NỀN cảnh sau bằng xfade, rồi đè thẻ của
    câu mới lên trên - chữ không bị hoà lẫn hai câu. Không đổi độ dài video."""
    sdir = project.pdir(slug) / "frames" / "bg"
    key = f"tr3|{prev_last.name}|{head_bg.name}|{effect}|{nf}|{[(Path(a).name, n) for a, n in ov]}"
    want = "nvenc" if gpu and _nvenc_ok() else "x264"

    def name(enc: str) -> Path:
        settings = " ".join(venc(gpu=(enc == "nvenc")))
        return sdir / f"tr_{hashlib.sha1(f'{key}|{enc}|{settings}'.encode()).hexdigest()[:12]}.mp4"

    if name(want).is_file():
        return name(want), want
    tag = uuid.uuid4().hex
    d = (nf - 1) / FPS                            # khung cuối đã hoàn toàn là nền mới: nối vào thân cảnh không giật
    lst = _ov_list(sdir, ov)
    tmp = sdir / f"_tmp_{tag}.mp4"
    args = ["-loop", "1", "-framerate", str(FPS), "-i", str(prev_last), "-i", str(head_bg),
            "-f", "concat", "-safe", "0", "-i", str(lst), "-filter_complex",
            f"[0:v]format=yuv420p,trim=end_frame={nf},setpts=PTS-STARTPTS,fps={FPS}[a];"     # fps cuối: xfade cần nhịp cố định
            f"[1:v]format=yuv420p,setpts=PTS-STARTPTS,fps={FPS}[b];"
            f"[a][b]xfade=transition={effect}:duration={d:.4f}:offset=0[x];"
            f"[2:v]format=yuva420p,fps={FPS}[o];[x][o]overlay=format=yuv420:eof_action=repeat[v]",
            "-map", "[v]", "-frames:v", str(nf), ENC, "-an", "-r", str(FPS), str(tmp)]
    enc = _ffmpeg(args, gpu)
    tmp.replace(name(enc))
    lst.unlink(missing_ok=True)
    return name(enc), enc


def video(slug: str) -> Path:
    """Mỗi cảnh (các câu liền nhau cùng nền) là MỘT lượt ffmpeg: nền + clip + lớp thẻ, mã hoá GPU nếu có;
    nhiều cảnh chạy song song. Cảnh mở đầu bằng chuyển cảnh: phần đầu được thay bằng đoạn hoà từ khung cuối
    cảnh trước (transition_plan). Cuối cùng nối lại không mã hoá lại và ghép giọng đọc."""
    specs = project.load(slug, "frames/frames.json")
    fdir = project.pdir(slug) / "frames"
    plates = {s["bg"]: s.get("plate", "") for s in specs}
    runs = [r for r in _runs(specs) if r["nf"] > 0]
    plan = transition_plan(slug, specs, runs)

    def build(gpu: bool) -> tuple[list[Path], set[str]]:
        def scene(i: int):
            r = runs[i]
            ov = [(specs[k]["png"], nf) for k, nf in zip(r["lines"], r["lf"])]
            return _bg_segment(slug, r["bg"], plates.get(r["bg"], ""), r["nf"], r["k"], r["clip"], ov, gpu,
                               head=plan[i][1] if i in plan else 0, last=(i + 1) in plan)
        order = sorted(range(len(runs)), key=lambda i: -runs[i]["nf"])     # cảnh dài làm trước
        with ThreadPoolExecutor(WORKERS) as ex:
            done = dict(zip(order, ex.map(scene, order)))
        encs = {e for _, e, _ in done.values()}

        def trans(i: int):
            eff, nf, _ = plan[i]
            files, prev_last = done[i][0], done[i - 1][2]
            if len(files) < 2 or prev_last is None:
                return None
            r, ov, acc = runs[i], [], 0              # thẻ của các câu nằm trong phần đầu cảnh
            for k, n in zip(r["lines"], r["lf"]):
                take = min(n, nf - acc)
                if take > 0:
                    ov.append((specs[k]["png"], take))
                acc += take
            return _transition(slug, prev_last, files[0], ov, eff, nf, gpu)
        with ThreadPoolExecutor(WORKERS) as ex:
            tr = dict(zip(plan, ex.map(trans, plan)))
        encs |= {t[1] for t in tr.values() if t}
        seq = []
        for i in range(len(runs)):
            files = done[i][0]
            if tr.get(i):
                seq += [tr[i][0], files[1]]       # đoạn chuyển thay cho phần đầu cảnh
            else:
                seq += files
        return seq, encs

    seq, encs = build(True)
    if len(encs) > 1:                             # lẫn GPU và CPU (GPU hết phiên): làm lại bằng CPU cho đồng nhất
        seq, encs = build(False)
    lst = fdir / "scenes.txt"
    lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in seq), encoding="utf-8")
    project.save(slug, "frames/transitions.json",
                 [{"at": round(sum(r["nf"] for r in runs[:i]) / FPS, 2), "effect": e, "sec": round(n / FPS, 2), "why": w}
                  for i, (e, n, w) in sorted(plan.items())])
    out = project.video_path(slug)
    out.parent.mkdir(parents=True, exist_ok=True)
    from . import music, sfx
    narr = project.pdir(slug) / "audio" / "narration.wav"
    narr = sfx.mix(slug, specs, narr) or narr       # hiệu ứng âm (studio/sounds/) theo luật biên tập, dưới giọng
    total = sum(r["nf"] for r in runs) / FPS
    mx = music.mix_args(slug, narr, total, 2)       # nhạc nền nhẹ dưới giọng (data/music/); không có thì chỉ giọng
    audio = ["-map", "1:a"]
    extra = []
    if mx:
        extra, fc, seq = mx
        audio = ["-filter_complex", fc, "-map", "[a]"]
    project.save(slug, "frames/music.json", {"tracks": [{k: t[k] for k in ("name", "calm", "credit")} for t in seq]}
                 if mx else {"tracks": []})
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                    "-i", str(narr), *extra, "-map", "0:v", *audio,
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", str(out)],
                   check=True)
    return out


def thumbnail(slug: str) -> Path:
    from playwright.sync_api import sync_playwright

    th = project.load(slug, "package.json")["thumbnail"]
    data = {"images": [_url(slug, a) for a in th.get("images", [])], "arrow": th.get("arrow", False),
            "line1": th.get("line1", ""), "line2": th.get("line2", ""), "tag": th.get("tag", ""), "gold": th.get("gold", False),
            "style": "cook" if project.niche(slug) == "cook" else th.get("style", "band"), "arrow_at": th.get("arrow_at"),
            "lines": th.get("lines", []), "colors": th.get("colors", []),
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
