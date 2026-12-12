"""Dựng báo cáo HTML (một file, ảnh nhúng sẵn) từ data/analysis/ -> data/analysis/report.html

Chạy:  .venv\\Scripts\\python tools\\build_report.py
Đầu vào: <yid>/stats.json, meta.json, summary.json, analysis.md, thumbnail.jpg, hook.jpg, beats_*.jpg
         channel.md (tổng hợp cả kênh — viết sau khi có phân tích từng video)
"""
from __future__ import annotations

import base64
import datetime as dt
import html
import io
import json
from pathlib import Path

import markdown
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
A = ROOT / "data" / "analysis"
TODAY = dt.date(2026, 12, 11)
ILLUSTRATED = {"9RLiCCwXhRs", "QrjIF5vUEVY", "AikCgiEEfSc"}  # tranh AI minh hoạ; còn lại: nền stock + đồ hoạ dán
STYLE = {"ill": ("Tranh AI minh hoạ (hạ tầng, 26–30 phút)", "var(--s1)"),
         "stk": ("Nền stock + đồ hoạ dán (đời sống, 17–24 phút)", "var(--s2)")}
esc = html.escape


def load(p: Path, default=None):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def img64(p: Path, width: int, q: int = 70) -> str:
    if not p.exists():
        return ""
    im = Image.open(p).convert("RGB")
    if im.width > width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=q, optimize=True)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def md(text: str) -> str:
    return markdown.markdown(text, extensions=["tables", "fenced_code", "sane_lists"])


def fmt_num(n) -> str:
    return "—" if n is None else f"{n:,}".replace(",", ".")


def mmss(s: float) -> str:
    s = int(s)
    return f"{s // 60}:{s % 60:02d}"


# ------------------------------------------------------------------ dữ liệu
def videos() -> list[dict]:
    out = []
    for d in sorted(p for p in A.iterdir() if p.is_dir()):
        st, me = load(d / "stats.json"), load(d / "meta.json", {})
        if not st:
            continue
        up = me.get("upload_date")
        day = dt.date(int(up[:4]), int(up[4:6]), int(up[6:])) if up else None
        age = max((TODAY - day).days, 0) if day else None
        views = st.get("views") or 0
        out.append({"yid": d.name, "dir": d, "st": st, "me": me, "sum": load(d / "summary.json", {}),
                    "analysis": (d / "analysis.md").read_text(encoding="utf-8") if (d / "analysis.md").exists() else "",
                    "day": day, "age": age, "views": views,
                    "vpd": round(views / max(age or 0, 1)),
                    "style": "ill" if d.name in ILLUSTRATED else "stk"})
    return sorted(out, key=lambda v: v["day"] or TODAY)


# ------------------------------------------------------------------ biểu đồ (SVG tay, không thư viện)
def bar_chart(vs: list[dict], key: str, label: str, fmt) -> str:
    """Thanh ngang, một trục, màu theo phong cách (2 nhóm, có chú thích), nhãn giá trị ở đầu thanh, tooltip khi rê."""
    w, row, left, right = 900, 30, 360, 70
    h = row * len(vs) + 36
    top = max(v[key] for v in vs) or 1
    step = nice_step(top / 4)
    mx = step * -(-top // step)  # trục tới mốc tròn kế tiếp
    plot = w - left - right
    ticks = [step * i for i in range(int(mx // step) + 1)]
    g = [f'<svg class="chart" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(label)}">']
    for t in ticks:  # lưới dọc mờ
        x = left + plot * t / mx
        g.append(f'<line x1="{x:.1f}" y1="6" x2="{x:.1f}" y2="{h - 26}" class="grid"/>'
                 f'<text x="{x:.1f}" y="{h - 8}" class="axis" text-anchor="middle">{esc(fmt(t))}</text>')
    for i, v in enumerate(vs):
        y = 10 + i * row
        bw = max(plot * v[key] / mx, 2)
        title = (f"{v['st']['title']}\nĐăng {v['day']:%d/%m/%Y} ({v['age']} ngày) · {fmt_num(v['views'])} lượt xem"
                 f" · {fmt_num(v['vpd'])} lượt/ngày")
        g.append(f'<g class="bar"><title>{esc(title)}</title>'
                 f'<rect x="0" y="{y - 4}" width="{w}" height="{row}" class="hit"/>'
                 f'<text x="{left - 10}" y="{y + 13}" class="lbl" text-anchor="end">'
                 f'{v["day"]:%d/%m} · {esc(short_title(v))}</text>'
                 f'<rect x="{left}" y="{y}" width="{bw:.1f}" height="{row - 10}" rx="4" fill="{STYLE[v["style"]][1]}"/>'
                 f'<text x="{left + bw + 6:.1f}" y="{y + 14}" class="val">{esc(fmt(v[key]))}</text></g>')
    g.append("</svg>")
    return "".join(g)


def nice_step(raw: float) -> float:
    import math
    p = 10 ** math.floor(math.log10(max(raw, 1)))
    return next(m * p for m in (1, 2, 2.5, 5, 10) if m * p >= raw)


def short_title(v: dict) -> str:
    """Nhãn trục: bản dịch tiếng Việt (ngắn) nếu có, không thì tiếng Hàn (chữ rộng: cắt ngắn hơn)."""
    t, n = (v["sum"].get("title_vi"), 36) if v["sum"].get("title_vi") else (v["st"]["title"], 22)
    t = t.strip()
    return t if len(t) <= n else t[:n - 1] + "…"


def sparkline(hm: list[dict], dur: float) -> str:
    """Đồ thị 'most replayed' (YouTube heatmap): một chuỗi, vùng tô nhạt + đường 2px, đánh dấu đỉnh."""
    if not hm:
        return '<div class="muted small">YouTube chưa có dữ liệu "most replayed" cho video này.</div>'
    w, h = 520, 64
    pts = [((p["start_time"] + p["end_time"]) / 2, p["value"]) for p in hm]
    xs = [w * t / max(dur, 1) for t, _ in pts]
    ys = [h - 6 - (h - 14) * val for _, val in pts]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys))
    peak = max(range(len(pts)), key=lambda i: pts[i][1])
    return (f'<svg class="spark" viewBox="0 0 {w} {h + 14}" role="img" aria-label="Đồ thị most replayed">'
            f'<polygon points="0,{h - 6} {line} {w},{h - 6}" class="area"/>'
            f'<polyline points="{line}" class="line"/>'
            f'<circle cx="{xs[peak]:.1f}" cy="{ys[peak]:.1f}" r="4" class="peak"><title>Đỉnh {mmss(pts[peak][0])}</title></circle>'
            f'<text x="{min(max(xs[peak], 30), w - 30):.1f}" y="{h + 10}" class="axis" text-anchor="middle">đỉnh {mmss(pts[peak][0])}</text>'
            f'<text x="0" y="{h + 10}" class="axis">0:00</text>'
            f'<text x="{w}" y="{h + 10}" class="axis" text-anchor="end">{mmss(dur)}</text></svg>')


def scores(s: dict) -> str:
    rows = [("Hook", s.get("score_hook")), ("Kể chuyện", s.get("score_story")),
            ("Hình ảnh", s.get("score_visual")), ("Thumbnail", s.get("score_thumbnail"))]
    out = []
    for name, val in rows:
        if isinstance(val, (int, float)):
            out.append(f'<div class="score"><span>{name}</span><i><b style="width:{val * 10}%"></b></i>'
                       f'<em>{val}/10</em></div>')
    return '<div class="scores">' + "".join(out) + "</div>" if out else ""


# ------------------------------------------------------------------ trang
def card(v: dict) -> str:
    st, me, s, d = v["st"], v["me"], v["sum"], v["dir"]
    beats = sorted(d.glob("beats_*.jpg"))
    picks = [beats[0], beats[len(beats) // 2]] if len(beats) > 1 else beats
    chips = [f"Đăng {v['day']:%d/%m/%Y}" + (f" ({v['age']} ngày)" if v["age"] else " (hôm nay)"),
             f"{st['duration_min']} phút", f"{fmt_num(v['views'])} lượt xem", f"{fmt_num(v['vpd'])}/ngày",
             f"{fmt_num(st.get('likes'))} thích ({st.get('like_per_1k_views')}/1k)",
             f"{st.get('visual_beats')} lần đổi hình (~{st.get('beat_avg_gap_sec')} s/lần)",
             f"{st.get('speech_chars_per_min')} ký tự/phút"]
    hook = ""
    if s.get("hook_quote_ko"):
        hook = (f'<blockquote><div lang="ko">{esc(s["hook_quote_ko"])}</div>'
                f'<div class="muted">{esc(s.get("hook_quote_vi", ""))}</div></blockquote>')
    tags = "".join(f'<span class="tag">{esc(t)}</span>' for t in (s.get("hook_type") or [])[:4])
    frames = "".join(f'<figure><img src="{img64(p, 1100, 62)}" alt="Khung hình {p.stem}" loading="lazy">'
                     f'<figcaption>{"Mở đầu" if i == 0 else "Giữa video"}: mỗi ô = một lần hình thay đổi</figcaption></figure>'
                     for i, p in enumerate(picks))
    return f"""
<article class="video" id="v-{v['yid']}">
  <div class="vhead">
    <a href="https://www.youtube.com/watch?v={v['yid']}" target="_blank" rel="noopener">
      <img class="thumb" src="{img64(d / 'thumbnail.jpg', 560, 72)}" alt="Thumbnail"></a>
    <div>
      <span class="pill" style="--c:{STYLE[v['style']][1]}">{esc(STYLE[v['style']][0].split(' (')[0])}</span>
      <span class="pill neutral">{esc(s.get('format', ''))}</span>
      <h3 lang="ko">{esc(st['title'])}</h3>
      <p class="vi">{esc(s.get('title_vi', ''))}</p>
      <div class="chips">{''.join(f'<span>{esc(c)}</span>' for c in chips)}</div>
      {scores(s)}
    </div>
  </div>
  <div class="vbody">
    <div><h4>Câu mở đầu (hook) {tags}</h4>{hook}</div>
    <div><h4>Đoạn được xem lại nhiều nhất</h4>{sparkline(me.get('heatmap') or [], st['duration_min'] * 60)}</div>
  </div>
  <details><summary>Khung hình: 60 giây đầu + các lần đổi hình</summary>
    <figure><img src="{img64(d / 'hook.jpg', 1100, 62)}" alt="60 giây đầu" loading="lazy">
      <figcaption>60 giây đầu, 1 khung / 2,5 giây</figcaption></figure>{frames}</details>
  <details class="full"><summary>Phân tích đầy đủ</summary><div class="md">{md(v['analysis']) or '<p class="muted">Chưa có.</p>'}</div></details>
</article>"""


CSS = """
:root{--bg:#f6f7f9;--surface:#fff;--text:#191919;--muted:#666;--line:#e3e6ea;--s1:#257de0;--s2:#f47230;--accent:#0b1b3a;--teal:#00a8bf}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:15.5px/1.65 system-ui,-apple-system,"Segoe UI","Malgun Gothic",sans-serif}
header.hero{background:linear-gradient(135deg,#0b1b3a,#0096aa);color:#fff;padding:44px 24px 36px}
.wrap{max-width:1120px;margin:0 auto;padding:0 24px}header .wrap{padding:0}
.hero h1{margin:0 0 6px;font-size:30px;letter-spacing:-.3px}.hero p{margin:0;opacity:.85}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin-top:26px}
.kpi{background:#ffffff14;border:1px solid #ffffff26;border-radius:12px;padding:12px 16px}.kpi b{display:block;font-size:26px;line-height:1.2}.kpi span{font-size:13px;opacity:.85}
nav.toc{position:sticky;top:0;z-index:5;background:#fffffff0;backdrop-filter:blur(6px);border-bottom:1px solid var(--line)}
nav.toc .wrap{display:flex;gap:18px;overflow-x:auto;padding:10px 24px;font-size:14px;white-space:nowrap}nav.toc a{color:var(--muted);text-decoration:none}nav.toc a:hover{color:var(--text)}
section{background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:26px 30px;margin:22px 0}
h2{font-size:22px;margin:0 0 14px;color:var(--accent)}h3{margin:6px 0 2px;font-size:18px}h4{margin:0 0 8px;font-size:14px;color:var(--muted);text-transform:uppercase;letter-spacing:.4px}
.md h2{font-size:20px;margin-top:28px}.md h3{font-size:17px;margin-top:22px}.md table{border-collapse:collapse;width:100%;font-size:14px;margin:10px 0}
.md th,.md td,table.data th,table.data td{border-bottom:1px solid var(--line);padding:7px 9px;text-align:left;vertical-align:top}.md th,table.data th{background:#f1f3f6;font-weight:600}
.md blockquote,blockquote{margin:8px 0;border-left:3px solid var(--teal);padding:6px 14px;background:#f3fafb;border-radius:0 8px 8px 0}
.md code{background:#f1f3f6;padding:1px 5px;border-radius:4px;font-size:.92em}
.muted{color:var(--muted)}.small{font-size:13px}
.chart{width:100%;height:auto;font-size:12.5px}.grid{stroke:#e8eaee}.axis{fill:var(--muted);font-size:11.5px}.lbl{fill:var(--text)}.val{fill:var(--text);font-weight:600}
.bar .hit{fill:transparent}.bar:hover .hit{fill:#00000008}.legend{display:flex;gap:18px;flex-wrap:wrap;font-size:13.5px;margin:4px 0 10px}.legend i{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:6px;vertical-align:-1px}
table.data{border-collapse:collapse;width:100%;font-size:13.5px}table.data td.n{text-align:right;font-variant-numeric:tabular-nums}
.gallery{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:16px}.gallery a{color:inherit;text-decoration:none}
.gallery img{width:100%;aspect-ratio:16/9;object-fit:cover;border-radius:10px;display:block;border:1px solid var(--line)}.gallery .t{font-size:13.5px;margin-top:6px;line-height:1.4}.gallery .m{font-size:12.5px;color:var(--muted)}
article.video{background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:22px 24px;margin:18px 0}
.vhead{display:grid;grid-template-columns:300px 1fr;gap:20px}.thumb{width:100%;border-radius:10px;display:block}
.vi{margin:0 0 8px;color:var(--muted)}.chips{display:flex;flex-wrap:wrap;gap:6px}.chips span{font-size:12.5px;background:#f1f3f6;border-radius:99px;padding:2px 10px}
.pill{display:inline-block;font-size:12px;font-weight:600;border-radius:99px;padding:2px 10px;color:#fff;background:var(--c)}.pill.neutral{background:#e9ecf0;color:#444}
.tag{display:inline-block;font-size:11.5px;background:#e8f6f8;color:#05606d;border-radius:99px;padding:1px 8px;margin-left:4px;text-transform:none;letter-spacing:0}
.scores{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:4px 18px;margin-top:10px;max-width:520px}.score{display:grid;grid-template-columns:78px 1fr 44px;align-items:center;gap:8px;font-size:13px}
.score i{height:7px;background:#e9ecf0;border-radius:99px;overflow:hidden}.score b{display:block;height:100%;background:var(--teal);border-radius:99px}.score em{font-style:normal;color:var(--muted);text-align:right}
.vbody{display:grid;grid-template-columns:1fr 1fr;gap:22px;margin-top:16px}
.spark{width:100%;height:auto}.spark .area{fill:#257de022}.spark .line{fill:none;stroke:var(--s1);stroke-width:2}.spark .peak{fill:var(--s1);stroke:#fff;stroke-width:2}
details{margin-top:14px;border-top:1px solid var(--line);padding-top:10px}summary{cursor:pointer;font-weight:600;color:var(--accent)}
figure{margin:12px 0}figure img{width:100%;border-radius:8px;display:block}figcaption{font-size:12.5px;color:var(--muted);margin-top:4px}
footer{color:var(--muted);font-size:13px;text-align:center;padding:30px 0 50px}
@media(max-width:760px){.vhead,.vbody{grid-template-columns:1fr}section{padding:20px}}
"""


def build() -> Path:
    vs = videos()
    total_views = sum(v["views"] for v in vs)
    minutes = sum(v["st"]["duration_min"] for v in vs)
    subs = next((v["me"].get("channel_follower_count") for v in vs if v["me"].get("channel_follower_count")), None)
    channel = (A / "channel.md").read_text(encoding="utf-8") if (A / "channel.md").exists() else "_Chưa có tổng hợp._"
    legend = "".join(f'<span><i style="background:{c}"></i>{esc(n)}</span>' for n, c in STYLE.values())
    k = lambda n: f"{n / 1000:.0f}k" if n >= 1000 else str(int(n))
    table = "".join(
        f"<tr><td>{v['day']:%d/%m/%Y}</td><td lang='ko'>{esc(v['st']['title'])}</td><td>{esc(STYLE[v['style']][0].split(' (')[0])}</td>"
        f"<td class='n'>{v['st']['duration_min']}</td><td class='n'>{fmt_num(v['views'])}</td><td class='n'>{fmt_num(v['vpd'])}</td>"
        f"<td class='n'>{fmt_num(v['st'].get('likes'))}</td><td class='n'>{v['st'].get('like_per_1k_views')}</td>"
        f"<td class='n'>{v['st'].get('visual_beats')}</td><td class='n'>{v['st'].get('beat_avg_gap_sec')}</td>"
        f"<td class='n'>{v['st'].get('speech_chars_per_min')}</td></tr>" for v in vs)
    gallery = "".join(
        f'<a href="#v-{v["yid"]}"><img src="{img64(v["dir"] / "thumbnail.jpg", 480, 68)}" alt="">'
        f'<div class="t" lang="ko">{esc(v["st"]["title"])}</div>'
        f'<div class="m">{fmt_num(v["views"])} lượt xem · {v["day"]:%d/%m}</div></a>' for v in vs)
    page = f"""<!DOCTYPE html><html lang="vi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Phân tích kênh 얄궂은 경제학</title>
<style>{CSS}</style></head><body>
<header class="hero"><div class="wrap">
  <h1>Phân tích kênh YouTube “얄궂은 경제학”</h1>
  <p>{len(vs)} video đã tải · phân tích lời thoại, khung hình, thumbnail, số liệu và bình luận · dữ liệu ngày {TODAY:%d/%m/%Y}</p>
  <div class="kpis">
    <div class="kpi"><b>{len(vs)}</b><span>video phân tích</span></div>
    <div class="kpi"><b>{minutes / 60:.1f} giờ</b><span>tổng thời lượng</span></div>
    <div class="kpi"><b>{total_views / 1e6:.2f} triệu</b><span>tổng lượt xem (12 video)</span></div>
    <div class="kpi"><b>{k(subs) if subs else '—'}</b><span>người đăng ký kênh</span></div>
    <div class="kpi"><b>~3 giây</b><span>hình đổi một lần (video đời sống)</span></div>
  </div></div></header>
<nav class="toc"><div class="wrap"><a href="#tong-hop">Tổng hợp & công thức</a><a href="#so-lieu">Số liệu</a>
  <a href="#thumbnail">Thumbnail</a><a href="#tung-video">Từng video</a><a href="#phuong-phap">Phương pháp</a></div></nav>
<main class="wrap">
<section id="tong-hop"><div class="md">{md(channel)}</div></section>
<section id="so-lieu"><h2>Số liệu</h2>
  <p class="muted">Các video đăng cách nhau tới 3,5 tháng nên so <b>lượt xem / ngày kể từ khi đăng</b> thay vì tổng lượt xem.
  Video đăng hôm nay tính là 1 ngày. Rê chuột vào thanh để xem chi tiết.</p>
  <div class="legend">{legend}</div>
  {bar_chart(vs, 'vpd', 'Lượt xem mỗi ngày theo video', k)}
  <h3 style="margin-top:22px">Bảng số liệu</h3>
  <div style="overflow-x:auto"><table class="data"><thead><tr><th>Ngày đăng</th><th>Tiêu đề</th><th>Phong cách</th>
  <th>Phút</th><th>Lượt xem</th><th>Xem/ngày</th><th>Thích</th><th>Thích/1k</th><th>Lần đổi hình</th><th>Giây/lần</th><th>Ký tự/phút</th></tr></thead>
  <tbody>{table}</tbody></table></div></section>
<section id="thumbnail"><h2>Thumbnail</h2><div class="gallery">{gallery}</div></section>
<section id="tung-video" style="background:none;border:0;padding:0"><h2>Từng video</h2>{''.join(card(v) for v in vs)}</section>
<section id="phuong-phap"><h2>Phương pháp & giới hạn</h2><div class="md">{md(METHOD)}</div></section>
</main><footer>Tạo bởi econ-studio · tools/build_report.py · {dt.datetime.now():%d/%m/%Y %H:%M}</footer></body></html>"""
    out = A / "report.html"
    out.write_text(page, encoding="utf-8")
    return out


METHOD = """
- **Dữ liệu YouTube** (lấy chậm, tuần tự để tránh bị chặn 429): tiêu đề, mô tả, tag, ngày đăng, lượt xem/thích/bình luận,
  đồ thị *most replayed*, 40 bình luận nổi bật, thumbnail gốc, phụ đề tiếng Hàn.
- **Lời thoại:** phụ đề tiếng Hàn của YouTube (cả 12 video đều có), đọc toàn bộ.
- **Hình:** quét cả video ở 6 khung/giây, đo mức thay đổi hình (ffmpeg scene score). Mỗi lần đổi ≥ 0,05 là một
  *lần đổi hình* (đồ hoạ mới xuất hiện); ≥ 0,20 là *đổi nền / cắt cảnh*. Lấy 1 khung tại mỗi lần đổi hình
  (tổng cộng hơn 3.800 khung), thêm 60 giây đầu (1 khung / 2,5 giây) và 1 khung / 15 giây cho cả video.
- **Phân tích:** 4 agent AI song song, mỗi agent đọc toàn bộ lời thoại, xem toàn bộ khung hình, thumbnail, số liệu và
  bình luận của 3 video theo cùng một khung 11 mục; sau đó tổng hợp thành công thức chung của kênh.
- **Giới hạn:** không nghe âm thanh (giọng đọc, nhạc nền chỉ suy luận từ lời thoại và độ to); điểm 1–10 là đánh giá
  định tính; lượt xem là ảnh chụp tại một thời điểm, video càng mới càng chưa ổn định (video đăng hôm nay mới có vài chục lượt).
"""

if __name__ == "__main__":
    print(build())
