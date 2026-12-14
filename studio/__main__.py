"""CLI: .venv\\Scripts\\python -m studio <lệnh> ...   (chạy từ thư mục econ-studio)"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

from . import checks, langs, media_list, package, project, render, sources, stock, tts
from .config import FONTS, LIBRARY, S

sys.stdout.reconfigure(encoding="utf-8")


def _print_issues(what: str, iss) -> bool:
    errs = [i for i in iss if i[0] == "error"]
    for lvl, where, msg in iss:
        print(f"  [{lvl}] {where}: {msg}")
    print(f"{what}: {'OK' if not errs else f'{len(errs)} lỗi'}" + (f", {len(iss) - len(errs)} cảnh báo" if len(iss) > len(errs) else ""))
    return not errs


def cmd_sfx(a):
    from . import sfx
    ev = sfx.plan(a.slug, project.load(a.slug, "frames/frames.json"))
    for e in ev:
        print(f"{e['at']:8.1f}s  {e['line']:8} {e['sound']:12} {e['why']}")
    specs = project.load(a.slug, "frames/frames.json")
    mins = (specs[-1]["start"] + specs[-1]["dur"]) / 60 if specs else 0
    print(f"{len(ev)} âm / {mins:.1f} phút ({len(ev) / max(mins, 0.1):.1f} âm/phút)")
    return 0


def cmd_music(a):
    from . import music
    ts = music.tracks()
    if not ts:
        print(f"chưa có nhạc trong {music.MUSIC_DIR}")
        return 0
    print(f"{'êm':>6} {'giây':>6} {'nhịp/s':>6} {'sáng Hz':>8} {'biến dB':>7}  bài")
    for t in ts:
        print(f"{t['calm']:6.2f} {t['dur']:6.0f} {t['onsets']:6.2f} {t['centroid']:8.0f} {t['var']:7.1f}  {t['name']}"
              + (f"   [ghi nguồn: {t['credit']}]" if t["credit"] else ""))
    print("êm: càng thấp càng nhẹ nhàng; mỗi video dùng nửa êm nhất của kho, xoay vòng.")
    return 0


def cmd_doctor(a):
    ok = True
    for tool in ("ffmpeg", "ffprobe"):
        found = shutil.which(tool)
        print(f"{tool}: {found or 'KHÔNG CÓ'}")
        ok &= bool(found)
    for f in ("BlackHanSans-Regular.ttf", "NanumPenScript-Regular.ttf", "Jua-Regular.ttf",
              "DelaGothicOne-Regular.ttf", "Yomogi-Regular.ttf", "ZenMaruGothic-Medium.ttf"):
        print(f"font {f}: {'ok' if (FONTS / f).is_file() else 'THIẾU'}")
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            render._browser(pw).close()
        print("chrome/playwright: ok")
    except Exception as e:  # noqa: BLE001
        print(f"chrome/playwright: LỖI {e}")
        ok = False
    print(f"AI33_API_KEY: {'có' if S.ai33_api_key else 'THIẾU (đặt trong econ-studio/.env)'}")
    gpu = render._nvenc_ok()
    print(f"mã hoá video: {'GPU NVIDIA (NVENC)' if gpu else 'CPU (libx264) - không thấy GPU NVIDIA, hoặc STUDIO_VENC=x264'}"
          f" | {render.WORKERS} luồng song song")
    from . import music
    n = len(music.tracks())
    print(f"nhạc nền: {n} bài trong {music.MUSIC_DIR}" if n else
          f"nhạc nền: chưa có bài nào - tải nhạc từ YouTube Studio > Thư viện âm thanh vào {music.MUSIC_DIR} (không có thì video chỉ có giọng)")
    need = {it.get("lang", "ko") for it in project.queue() if it["status"] != "done"} or {"ko"}
    for code, lg in langs.LANGS.items():
        mark = "" if code in need else " (chưa dùng trong hàng đợi)"
        print(f"[{code}] STUDIO_VOICE_ID_{code.upper()}: "
              f"{lg.voice_id or f'THIẾU (python -m studio voices --lang {code})'} | kênh: {lg.channel}{mark}")
        if code in need:
            ok &= bool(lg.voice_id)
    ks = stock.keys()
    print("ảnh/video stock: " + ", ".join(f"{p.upper()}_API_KEY {'có' if v else 'THIẾU'}" for p, v in ks.items())
          + ("" if any(ks.values()) else " (không có -> mọi asset phải vẽ)"))
    try:
        import rembg  # noqa: F401
        print("rembg (tách nền sticker): ok")
    except ImportError:
        print("rembg: THIẾU (pip install \"rembg[cpu]\")")
    print(f"dữ liệu: {S.data_dir}")
    ok &= bool(S.ai33_api_key)
    return 0 if ok else 1


def cmd_voices(a):
    for v in tts.voices(language=langs.get(a.lang).voice_language, provider=a.provider, gender=a.gender):
        print(json.dumps({k: v.get(k) for k in ("voice_id", "name", "gender", "age", "accent", "description", "preview_url") if k in v}, ensure_ascii=False))


def cmd_add(a):
    added = project.enqueue(Path(a.file), a.lang, a.niche)
    print(f"Thêm {len(added)} video vào hàng đợi:")
    for r in added:
        print(f"  [{r['lang']}/{r['niche']}{' (đoán)' if r.get('niche_guessed') else ''}] {r['slug']}: {r['topic']}")
    if any(r.get("niche_guessed") for r in added):
        print("Ngách '(đoán)' là tự nhận từ chữ của đề tài. Sai thì: studio set-niche <slug> econ|cook")


def cmd_queue(a):
    for r in project.queue():
        print(f"{r['status']:8} {r['stage']:10} {r.get('lang', 'ko')} {r.get('niche', 'econ'):5} {r['slug']:40} {r['topic']}" + (f"  !! {r['error']}" if r["error"] else ""))


def cmd_next(a):
    for r in project.queue():
        if r["status"] in ("pending", "running"):
            print(json.dumps(r, ensure_ascii=False))
            return 0
    print("{}")
    return 1


def cmd_status(a):
    print(json.dumps(project.set_status(a.slug, status=a.status, stage=a.stage, error=a.error), ensure_ascii=False))


def cmd_check(a):
    ok = True
    for w in a.what:
        ok &= _print_issues(w, checks.run(a.slug, w, draft=a.draft))
    return 0 if ok else 1


def cmd_assets(a):
    b = project.load(a.slug, "beats.json")
    need = {}
    for x in b.get("assets", []):
        need[x["id"]] = x
    try:
        for x in project.load(a.slug, "package.json").get("thumbnail", {}).get("image_briefs", []):
            need[x["id"]] = x
    except FileNotFoundError:
        pass
    used = {bt.get("bg") for bt in b["beats"] if bt.get("bg")} | {a for bt in b["beats"] for c in bt.get("cards") or [] for a in render.card_assets(c)}
    try:
        used |= set(project.load(a.slug, "package.json").get("thumbnail", {}).get("images", []))
    except FileNotFoundError:
        pass
    missing = sorted(u for u in used if not render.asset_path(a.slug, u))
    undeclared = sorted(u for u in used if u not in need and not render.asset_path(a.slug, u))
    lib = sorted(p.stem for p in LIBRARY.glob("*.svg")) if LIBRARY.is_dir() else []
    stock_ids = [u for u in missing if need.get(u, {}).get("source") == "stock"]
    print(json.dumps({"used": len(used), "missing": missing,
                      "missing_stock": stock_ids, "missing_draw": [u for u in missing if u not in stock_ids],
                      "undeclared_missing": undeclared, "library": lib}, ensure_ascii=False, indent=1))
    return 0 if not missing else 1


def cmd_stock_search(a):
    r = stock.search(a.slug, a.asset, a.q, a.kind, a.n, a.provider or None)
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0 if r["candidates"] else 1


def cmd_stock_pick(a):
    out = stock.pick(a.slug, a.asset, a.n, cutout=a.cutout, start=a.start, frame=a.frame,
                     crop=tuple(map(float, a.crop.split(","))) if a.crop else None, logo_checked=a.logo_checked)
    print(out)


def cmd_tts(a):
    info = tts.synthesize(a.slug, dry=a.dry)
    print(f"audio {info['duration'] / 60:.1f} phút, {len(info['lines'])} câu, credit {info['credits']}")
    if info.get("align"):
        al = info["align"]
        print(f"canh câu: {al['on_pause']}/{al['boundaries']} ranh giới khớp chỗ ngắt trong audio"
              + (f"; đoán (không thấy chỗ ngắt) ở đoạn {', '.join(al['guessed'])}" if al["guessed"] else ""))
        print(f"transcript ai33 khớp kịch bản: {al.get('transcript', 0)}/{len(al['sections'])} đoạn")
        if al.get("unspoken"):
            print(f"CẢNH BÁO ai33 bỏ không đọc câu: {', '.join(al['unspoken'])} -> xoá file wav của đoạn đó "
                  "trong audio/ và chạy lại tts để đọc lại (chữ không có tiếng thì phụ đề sai)")


def cmd_voice_all(a):
    """Lồng tiếng thật cho nhiều video cùng lúc: gửi hết task ai33 của mọi video trước, rồi chờ/tải
    song song từng video, rồi dựng lại lần lượt (dựng ngốn CPU). Mặc định: mọi video đã xong mà còn giọng thử."""
    from concurrent.futures import ThreadPoolExecutor

    slugs = a.slugs or [v["slug"] for v in project.queue() if v.get("status") == "done"
                        and (project.pdir(v["slug"]) / "audio" / "timeline.json").is_file()
                        and project.load(v["slug"], "audio/timeline.json").get("dry")]
    if not slugs:
        print("không có video nào còn giọng thử")
        return 0
    for s_ in slugs:
        print(f"{s_}: gửi {tts.submit(s_)} task ai33")
    with ThreadPoolExecutor(max_workers=len(slugs)) as ex:
        for s_, info in zip(slugs, ex.map(lambda x: tts.synthesize(x, dry=False), slugs)):
            print(f"{s_}: audio {info['duration'] / 60:.1f} phút, credit {info['credits']}")
    if a.no_render:
        return 0
    rc = 0
    for s_ in slugs:
        print(f"== dựng {s_}")
        rc |= cmd_produce(argparse.Namespace(slug=s_, dry=False, retts=False)) or 0
    return rc


def cmd_produce(a):
    """Từ beats + assets + package -> data/upload/<slug>/ hoàn chỉnh."""
    for w in ("script", "beats", "package"):
        if not _print_issues(w, checks.run(a.slug, w)):
            return 1
    tl = project.pdir(a.slug) / "audio" / "timeline.json"
    # giọng thử (dry) còn đó mà lần này dựng thật -> phải lồng tiếng lại, không dùng khoảng lặng cũ
    if a.dry or a.retts or not tl.is_file() or project.load(a.slug, "audio/timeline.json").get("dry") != a.dry:
        cmd_tts(a)
    print("Render khung hình...")
    specs = render.frames(a.slug)
    print(f"  {len(specs)} khung")
    print("Dựng video...")
    render.video(a.slug)
    render.thumbnail(a.slug)
    package.build(a.slug)
    print("media list:", media_list.build(a.slug))
    sheets = render.sheet(a.slug)
    print("sheet QA:", ", ".join(str(s) for s in sheets))
    return cmd_verify(a)


def cmd_verify(a):
    up = project.upload_dir(a.slug)
    ok = True
    for f in (project.video_name(a.slug), project.thumb_name(a.slug), "title.txt", "description.txt", "tags.txt", "pinned_comment.txt", *package.script_files(a.slug), "upload.json", "media.html"):
        p = up / f
        print(f"  {f}: {p.stat().st_size:,} B" if p.is_file() else f"  {f}: THIẾU")
        ok &= p.is_file()
    if ok:
        vd = tts.duration(project.video_path(a.slug))
        ad = project.load(a.slug, "audio/timeline.json")["duration"]
        print(f"  video {vd / 60:.2f} phút (audio {ad / 60:.2f})")
        ok &= abs(vd - ad) < 3
        from PIL import Image
        im = Image.open(project.thumb_path(a.slug))
        ok &= im.size == (1280, 720) and project.thumb_path(a.slug).stat().st_size < 2_000_000
        probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,width,height",
                                "-of", "csv=p=0", str(project.video_path(a.slug))], capture_output=True, text=True).stdout.split()
        print("  streams:", probe)
    print("verify:", "OK" if ok else "LỖI")
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(prog="studio")
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("doctor").set_defaults(fn=cmd_doctor)
    p = sp.add_parser("voices"); p.add_argument("--lang", default="ko", choices=list(langs.LANGS)); p.add_argument("--provider", default="elevenlabs"); p.add_argument("--gender", default=""); p.set_defaults(fn=cmd_voices)
    p = sp.add_parser("add"); p.add_argument("file"); p.add_argument("--lang", default="ko", choices=list(langs.LANGS), help="ngôn ngữ mặc định nếu file không ghi 'lang:'"); p.add_argument("--niche", default="auto", choices=[*project.NICHES, "auto"], help="ngách mặc định nếu file không ghi 'niche:'; auto = tự nhận từ đề tài"); p.set_defaults(fn=cmd_add)
    p = sp.add_parser("set-niche", help="sửa ngách của video chưa làm (khi tự nhận sai)"); p.add_argument("slug"); p.add_argument("niche", choices=list(project.NICHES))
    p.set_defaults(fn=lambda a: print(f"{a.slug}: ngách {project.set_niche(a.slug, a.niche)['niche']}"))
    sp.add_parser("queue").set_defaults(fn=cmd_queue)
    sp.add_parser("music", help="nghe và xếp hạng kho nhạc nền (êm nhất trước)").set_defaults(fn=cmd_music)
    p = sp.add_parser("sfx", help="xem trước hiệu ứng âm sẽ đặt ở câu nào (cần frames/frames.json)"); p.add_argument("slug"); p.set_defaults(fn=cmd_sfx)
    sp.add_parser("next").set_defaults(fn=cmd_next)
    p = sp.add_parser("status"); p.add_argument("slug"); p.add_argument("--status"); p.add_argument("--stage"); p.add_argument("--error"); p.set_defaults(fn=cmd_status)
    p = sp.add_parser("check"); p.add_argument("slug"); p.add_argument("what", nargs="+", choices=list(checks.ALL)); p.add_argument("--draft", action="store_true", help="chưa có ảnh: bỏ qua kiểm tra file asset"); p.set_defaults(fn=cmd_check)
    p = sp.add_parser("fetch-sources", help="tải trang nguồn vào sources/ để kiểm chứng"); p.add_argument("slug"); p.add_argument("urls", nargs="*"); p.add_argument("--force", action="store_true"); p.set_defaults(fn=lambda a: sources.fetch(a.slug, a.urls, a.force) and None)
    p = sp.add_parser("verify-facts", help="bảng fact đã/chưa khớp nguồn -> sources/verify.json"); p.add_argument("slug"); p.set_defaults(fn=lambda a: print(json.dumps(sources.report(a.slug), ensure_ascii=False, indent=1)))
    p = sp.add_parser("stock-search", help="tìm ảnh/video free license cho một asset")
    p.add_argument("slug"); p.add_argument("asset"); p.add_argument("--q", required=True)
    p.add_argument("--kind", choices=("video", "photo"), default="photo"); p.add_argument("--n", type=int, default=8)
    p.add_argument("--provider", nargs="*", choices=tuple(stock.SEARCH)); p.set_defaults(fn=cmd_stock_search)
    p = sp.add_parser("lib-search", help="tìm ảnh/video đã tải trước đây trong kho chung data/library/stock")
    p.add_argument("words"); p.add_argument("--kind", default="")
    p.set_defaults(fn=lambda a: print(json.dumps(stock.lib_search(a.words, a.kind), ensure_ascii=False, indent=1)))
    p = sp.add_parser("lib-use", help="dùng một file trong kho chung cho asset của video (chép file + giấy phép)")
    p.add_argument("slug"); p.add_argument("asset"); p.add_argument("lib_id")
    p.add_argument("--logo-checked", action="store_true", help="như stock-pick")
    p.set_defaults(fn=lambda a: print(stock.lib_use(a.slug, a.asset, a.lib_id, a.logo_checked)))
    p = sp.add_parser("stock-peek", help="video YouTube dài: lưới khung hình có mốc giây để chọn --start")
    p.add_argument("slug"); p.add_argument("asset"); p.add_argument("n", type=int); p.add_argument("--every", type=float, default=0.0)
    p.set_defaults(fn=lambda a: print(json.dumps(stock.peek(a.slug, a.asset, a.n, a.every), ensure_ascii=False)))
    p = sp.add_parser("stock-pick", help="tải + xử lý ứng viên số n, ghi giấy phép")
    p.add_argument("slug"); p.add_argument("asset"); p.add_argument("n", type=int)
    p.add_argument("--cutout", action="store_true", help="tách nền (sticker)")
    p.add_argument("--start", type=float, default=0.0, help="giây bắt đầu cắt video")
    p.add_argument("--frame", action="store_true", help="ứng viên video: lấy khung hình ở --start làm ảnh (polaroid/sticker)")
    p.add_argument("--crop", help="x,y,w,h theo tỉ lệ 0-1 (vd 0,0,0.85,1): cắt bỏ phụ đề/logo ở mép, rồi phóng lại đủ khung")
    p.add_argument("--logo-checked", action="store_true",
                   help="YouTube: máy không tự dò được logo, bạn đã Read ảnh kiểm tra và không thấy logo")
    p.set_defaults(fn=cmd_stock_pick)
    p = sp.add_parser("assets"); p.add_argument("slug"); p.set_defaults(fn=cmd_assets)
    p = sp.add_parser("preview-assets"); p.add_argument("slug"); p.add_argument("ids", nargs="*"); p.set_defaults(fn=lambda a: print(render.preview_assets(a.slug, a.ids)))
    p = sp.add_parser("tts"); p.add_argument("slug"); p.add_argument("--dry", action="store_true"); p.set_defaults(fn=cmd_tts)
    p = sp.add_parser("frames"); p.add_argument("slug"); p.add_argument("--only", nargs="*"); p.set_defaults(fn=lambda a: print(len(render.frames(a.slug, a.only)), "khung"))
    p = sp.add_parser("sheet"); p.add_argument("slug"); p.set_defaults(fn=lambda a: print("\n".join(map(str, render.sheet(a.slug)))))
    p = sp.add_parser("thumb"); p.add_argument("slug"); p.set_defaults(fn=lambda a: print(render.thumbnail(a.slug)))
    p = sp.add_parser("media-list", help="data/upload/<slug>/media.html: ảnh/clip thật hiện trong khung (không tính nền)"); p.add_argument("slugs", nargs="+"); p.set_defaults(fn=lambda a: [print(media_list.build(s_)) for s_ in a.slugs] and None)
    p = sp.add_parser("voice-all"); p.add_argument("slugs", nargs="*"); p.add_argument("--no-render", action="store_true"); p.set_defaults(fn=cmd_voice_all)
    p = sp.add_parser("produce"); p.add_argument("slug"); p.add_argument("--dry", action="store_true"); p.add_argument("--retts", action="store_true"); p.set_defaults(fn=cmd_produce)
    p = sp.add_parser("verify"); p.add_argument("slug"); p.set_defaults(fn=cmd_verify)
    a = ap.parse_args(argv)
    rc = a.fn(a)
    sys.exit(rc or 0)


if __name__ == "__main__":
    main()
