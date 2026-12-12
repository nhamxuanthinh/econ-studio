"""data/upload/<slug>/media.html: danh sách ảnh thật / clip thật (footage có giấy phép) xuất hiện TRONG khung của video.
Không tính ảnh/video làm nền (bg) và hình tự vẽ. Mỗi mục: xem trước, mốc thời gian từng lần xuất hiện
(bấm để tua video), câu thoại lúc đó, nguồn + tác giả + giấy phép."""
from __future__ import annotations

import html
import json
import os
from pathlib import Path

from . import project, render
from .package import _ts

VIDEO_EXT = {".mp4", ".webm", ".mov"}


def _rel(p: Path, base: Path) -> str:
    return Path(os.path.relpath(p, base)).as_posix()


def collect(slug: str) -> list[dict]:
    pd = project.pdir(slug)
    beats = project.load(slug, "beats.json")
    kinds = {a["id"]: a for a in beats.get("assets", [])}
    tl = {x["line"]: x for x in (project.load(slug, "audio/timeline.json", {}) or {}).get("lines", [])}
    text = {ln["id"]: (ln.get("text", ""), ln.get("vi", "")) for sec in project.load(slug, "script.json")["sections"] for ln in sec["lines"]}

    items: dict[str, dict] = {}

    def use(aid: str, where: dict) -> None:
        lic_p = pd / "licenses" / f"{aid}.json"
        if not lic_p.is_file():
            return   # tự vẽ -> bỏ; chỉ đếm lần hiện TRONG thẻ, nền của beat (bt.bg) không đi qua đây
        ap = render.asset_path(slug, aid)
        if not ap or ap.suffix == ".svg":
            return
        it = items.setdefault(aid, {"id": aid, "path": ap, "license": json.loads(lic_p.read_text(encoding="utf-8")),
                                    "kind": kinds.get(aid, {}).get("kind", ""), "uses": []})
        it["uses"].append(where)

    for bt in beats.get("beats", []):
        lid = bt.get("line")
        t = tl.get(lid, {})
        for c in bt.get("cards") or []:
            for aid in render.card_assets(c):
                use(aid, {"line": lid, "card": c.get("type", ""), "start": t.get("start"), "end": t.get("end"),
                          "text": text.get(lid, ("", ""))[0], "vi": text.get(lid, ("", ""))[1], "tag": c.get("tag") or c.get("caption") or c.get("label") or ""})
    pkg = project.load(slug, "package.json", {}) or {}
    th = pkg.get("thumbnail") or {}
    for aid in (th.get("images") or []) if isinstance(th, dict) else []:
        use(aid, {"line": "thumbnail", "card": "thumbnail", "start": None, "end": None, "text": "", "vi": "", "tag": ""})

    out = list(items.values())
    for it in out:
        it["video"] = it["path"].suffix.lower() in VIDEO_EXT
    out.sort(key=lambda it: min([u["start"] for u in it["uses"] if u["start"] is not None] or [1e9]))
    return out


CSS = """
:root{--bg:#f6f5f1;--card:#fff;--ink:#1f1f1c;--mute:#6b6a64;--line:#e4e2da;--acc:#c2410c;--clip:#1d4ed8}
*{box-sizing:border-box}body{margin:0;font:14px/1.5 system-ui,-apple-system,"Segoe UI","Malgun Gothic","Yu Gothic",sans-serif;background:var(--bg);color:var(--ink)}
header{position:sticky;top:0;z-index:5;background:var(--bg);border-bottom:1px solid var(--line);padding:14px 24px;display:flex;gap:20px;align-items:flex-start}
header .meta{flex:1;min-width:0}h1{font-size:18px;margin:0 0 4px}.sub{color:var(--mute)}
.counts{display:flex;gap:8px;margin-top:8px;flex-wrap:wrap}.pill{border:1px solid var(--line);background:var(--card);border-radius:99px;padding:2px 10px;cursor:pointer;user-select:none}
.pill.on{background:var(--ink);color:#fff;border-color:var(--ink)}
#player{width:360px;max-width:40vw;border-radius:8px;background:#000}
main{padding:20px 24px;display:grid;gap:14px}
.item{background:var(--card);border:1px solid var(--line);border-radius:10px;display:grid;grid-template-columns:260px 1fr;overflow:hidden}
.prev{background:#eceae3;display:flex;align-items:center;justify-content:center;min-height:160px}
.prev img,.prev video{max-width:100%;max-height:220px;display:block}
.body{padding:12px 16px;min-width:0}.row{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.badge{font-size:12px;font-weight:600;border-radius:4px;padding:1px 7px;color:#fff;background:var(--acc)}.badge.clip{background:var(--clip)}
code{font-size:12px;color:var(--mute)}.src{margin-top:6px;color:var(--mute);font-size:13px}.src a{color:inherit}
ul{list-style:none;padding:0;margin:8px 0 0}li{padding:5px 0;border-top:1px dashed var(--line);display:flex;gap:10px}
.ts{font-variant-numeric:tabular-nums;font-weight:600;color:var(--clip);cursor:pointer;white-space:nowrap;background:none;border:0;padding:0;font-size:14px}
.ts[disabled]{color:var(--mute);cursor:default}.line{color:var(--mute);font-size:12px;white-space:nowrap}.say{flex:1}
.empty{padding:40px;text-align:center;color:var(--mute)}
"""

JS = """
const pl=document.getElementById('player');
document.querySelectorAll('.ts[data-t]').forEach(b=>b.onclick=()=>{pl.currentTime=+b.dataset.t;pl.play();window.scrollTo({top:0,behavior:'smooth'})});
document.querySelectorAll('.prev video').forEach(v=>{v.onmouseenter=()=>v.play();v.onmouseleave=()=>v.pause()});
const pills=document.querySelectorAll('.pill');pills.forEach(p=>p.onclick=()=>{pills.forEach(x=>x.classList.toggle('on',x===p));
const f=p.dataset.f;document.querySelectorAll('.item').forEach(it=>it.hidden=!(f==='all'||it.dataset.k===f))});
"""


def build(slug: str) -> Path:
    pd = project.pdir(slug)
    up = project.upload_dir(slug)
    up.mkdir(parents=True, exist_ok=True)
    items = collect(slug)
    title = ""
    if (up / "title.txt").is_file():
        title = (up / "title.txt").read_text(encoding="utf-8").strip()
    title = title or (project.load(slug, "package.json", {}) or {}).get("title", slug)
    n_clip = sum(it["video"] for it in items)
    n_img = len(items) - n_clip
    n_use = sum(len(it["uses"]) for it in items)
    e = html.escape

    rows = []
    for it in items:
        lic = it["license"]
        src = _rel(it["path"], up)
        prev = (f'<video src="{e(src)}" muted loop playsinline preload="metadata"></video>' if it["video"]
                else f'<img src="{e(src)}" loading="lazy" alt="{e(it["id"])}">')
        who = e(lic.get("author") or "?")
        if lic.get("author_url"):
            who = f'<a href="{e(lic["author_url"])}" target="_blank">{who}</a>'
        page = f'<a href="{e(lic["page_url"])}" target="_blank">{e(lic.get("provider", ""))} #{e(str(lic.get("source_id", "")))}</a>' if lic.get("page_url") else e(lic.get("provider", ""))
        lic_s = f'<a href="{e(lic["license_url"])}" target="_blank">{e(lic.get("license", ""))}</a>' if lic.get("license_url") else e(lic.get("license", ""))
        extra = []
        if it["video"] and lic.get("seconds"):
            extra.append(f'đoạn {lic.get("start", 0):g}s, dài {lic["seconds"]:g}s')
        if lic.get("attribution"):
            extra.append("ghi công: " + e(lic["attribution"]))
        uses = []
        for u in it["uses"]:
            ts = (f'<button class="ts" data-t="{u["start"]:.2f}">{_ts(u["start"])}–{_ts(u["end"])}</button>'
                  if u["start"] is not None else '<button class="ts" disabled>thumbnail</button>')
            tag = f' <b>[{e(u["tag"])}]</b>' if u["tag"] else ""
            uses.append(f'<li>{ts}<span class="line">{e(u["line"] or "")} · {e(u["card"])}</span><span class="say">{e(u["text"])}{tag}{'<br><i class="sub">' + e(u["vi"]) + '</i>' if u["vi"] else ''}</span></li>')
        rows.append(f"""<section class="item" data-k="{'clip' if it['video'] else 'img'}">
<div class="prev">{prev}</div>
<div class="body"><div class="row"><span class="badge{' clip' if it['video'] else ''}">{'CLIP' if it['video'] else 'ẢNH'}</span>
<b>{e(it['id'])}</b><code>{e(it['path'].name)}</code><span class="sub">· xuất hiện {len(it['uses'])} lần</span></div>
<div class="src">Nguồn: {page} · Tác giả: {who} · {lic_s}{' · ' + ' · '.join(extra) if extra else ''}{' · tìm: “' + e(lic['query']) + '”' if lic.get('query') else ''}</div>
<ul>{''.join(uses)}</ul></div></section>""")

    vn = project.video_name(slug)
    vid = f'<video id="player" src="{e(vn)}" controls preload="metadata"></video>' if (up / vn).is_file() else '<video id="player"></video>'
    doc = f"""<!DOCTYPE html><html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Ảnh & clip thật · {e(slug)}</title><style>{CSS}</style></head><body>
<header><div class="meta"><h1>Ảnh &amp; clip thật trong video · {e(slug)}</h1><div class="sub">{e(title)}</div>
<div class="sub">Chỉ tính footage thật có giấy phép hiện trong khung (clip, sticker, polaroid, scene). Không tính nền và hình tự vẽ. Bấm mốc giờ để tua video.</div>
<div class="counts"><span class="pill on" data-f="all">Tất cả {len(items)}</span><span class="pill" data-f="clip">Clip {n_clip}</span><span class="pill" data-f="img">Ảnh {n_img}</span><span class="sub">· {n_use} lần xuất hiện</span></div></div>
{vid}</header>
<main>{''.join(rows) or '<div class="empty">Video này không dùng ảnh hay clip thật nào ngoài nền.</div>'}</main>
<script>{JS}</script></body></html>"""
    out = up / "media.html"
    out.write_text(doc, encoding="utf-8")
    return out
