"""Kiểm tra cứng từng sản phẩm trung gian. Mỗi hàm trả list[(mức, chỗ, vấn đề)], mức = error|warn.
Agent sửa tới khi không còn `error` (warn nên sửa, không bắt buộc)."""
from __future__ import annotations

import re

from . import langs, project, render, sources

Issue = tuple[str, str, str]
CARD_TYPES = {"stat", "vs", "donut", "gauge", "bars", "timeline", "checklist", "polaroid", "sticker",
              "character", "note", "headline", "big", "term", "question", "scene", "clip", "focus"}
ASSET_CARDS = {"polaroid", "sticker", "character", "scene", "clip"}
FLOW = {
    "single": ["hook", "context", "character", "term", "point", "point", "point", "fair", "worry", "tips",
               "ending", "cta"],
    "top7": ["hook", "context", "term", "rank", "rank", "rank", "rank", "rank", "rank", "rank", "twist",
             "worry", "ending", "cta"],
}
KINDS = {"hook", "context", "character", "term", "point", "rank", "twist", "fair", "worry", "tips", "ending", "cta"}
MINUTES = {"single": (15.5, 19.5), "top7": (17.0, 23.0)}


def _nums(text: str) -> set[str]:
    """Các con số trong chuỗi, chuẩn hoá (bỏ dấu phẩy nghìn, bỏ .0)."""
    out = set()
    for m in re.findall(r"\d[\d,]*(?:\.\d+)?", str(text)):
        n = m.replace(",", "")
        if "." in n:
            n = n.rstrip("0").rstrip(".")
        out.add(n)
    return out


def facts(slug: str) -> list[Issue]:
    iss: list[Issue] = []
    f = project.load(slug, "facts.json")
    items = f.get("facts", [])
    if len(items) < 20:
        iss.append(("error", "facts", f"chỉ có {len(items)} fact, cần >= 20"))
    seen = set()
    for x in items:
        fid = x.get("id", "?")
        if fid in seen:
            iss.append(("error", fid, "trùng id"))
        seen.add(fid)
        src = x.get("source") or {}
        if not src.get("url") or not src.get("published"):
            iss.append(("error", fid, "thiếu source.url hoặc source.published"))
        if not claim(x):
            iss.append(("error", fid, "thiếu claim (câu dữ kiện bằng ngôn ngữ của video)"))
    by_id = {x.get("id"): x for x in items}
    for x in items:
        for e in sources.verify_fact(slug, x, by_id, claim(x)):
            iss.append(("error", x.get("id", "?"), f"chưa kiểm chứng: {e}"))
    tf = f.get("topic_fit") or {}
    sc = tf.get("scores") or {}
    need = ["T1", "T2", "T3", "T4", "T5", "T6", "T7"]
    if not sc or any(k not in sc for k in need):
        iss.append(("error", "topic_fit", "thiếu topic_fit.scores T1-T7 (references/topic-fit.md)"))
    else:
        total = sum(min(int(sc[k]), 2 if k == "T2" else 1) for k in need)
        if total < 6:
            iss.append(("error", "topic_fit", f"đề tài chỉ đạt {total}/8 (cần >= 6): đổi góc rồi chấm lại, <= 3 thì bỏ"))
        for k in ("angle", "verdict_quote"):
            if not tf.get(k):
                iss.append(("error", "topic_fit", f"thiếu topic_fit.{k}"))
    p = f.get("paradox") or {}
    if not p.get("statement"):
        iss.append(("error", "paradox", "thiếu paradox.statement"))
    elif not p.get("confirmed"):
        iss.append(("error", "paradox", "nghịch lý CHƯA được số liệu xác nhận -> đổi góc hoặc bỏ đề tài"))
    return iss


def claim(fact: dict) -> str:
    return fact.get("claim") or fact.get("claim_ko") or ""    # claim_ko: tên trường cũ


def _all_lines(script: dict):
    for sec in script.get("sections", []):
        for ln in sec.get("lines", []):
            yield sec, ln


def script(slug: str) -> list[Issue]:
    iss: list[Issue] = []
    sc = project.load(slug, "script.json")
    lang = langs.of(slug)
    fx_all = {x["id"]: x for x in project.load(slug, "facts.json").get("facts", [])}
    fact_ids = set(fx_all)
    fmt = sc.get("format")
    if fmt not in FLOW:
        return [("error", "format", "format phải là 'single' hoặc 'top7'")]
    kinds = [s.get("kind") for s in sc.get("sections", [])]
    for k in kinds:
        if k not in KINDS:
            iss.append(("error", "sections", f"kind lạ: {k}"))
    if kinds[:1] != ["hook"] or kinds[-1:] != ["cta"]:
        iss.append(("error", "sections", "đoạn đầu phải là hook, đoạn cuối phải là cta"))
    for need in set(FLOW[fmt]):
        want = FLOW[fmt].count(need)
        if kinds.count(need) < want:
            iss.append(("error", "sections", f"thiếu đoạn '{need}' (cần {want}, có {kinds.count(need)})"))
    ids = set()
    total = 0
    text_all = ""
    for sec, ln in _all_lines(sc):
        lid = ln.get("id", "?")
        if lid in ids:
            iss.append(("error", lid, "trùng id câu"))
        ids.add(lid)
        t = ln.get("text", "")
        text_all += t + "\n"
        total += len(re.sub(r"\s", "", t))
        n = len(t)
        if n > lang.line_err:
            iss.append(("error", lid, f"câu dài {n} ký tự (> {lang.line_err}): tách ra, mỗi câu = một khung ~3 giây"))
        elif n > lang.line_warn:
            iss.append(("warn", lid, f"câu dài {n} ký tự (nên <= {lang.line_warn})"))
        if not ln.get("vi"):
            iss.append(("warn", lid, "thiếu bản dịch vi"))
        if re.search(r"\d", t):
            tts = ln.get("tts", "")
            if not tts or re.search(r"\d", tts):
                iss.append(("error", lid, "câu có chữ số: cần trường tts viết số bằng chữ đúng cách đọc (references/lang-*.md)"))
            core = re.sub(lang.rank_re, "", t)
            if re.search(r"\d", core) and not ln.get("facts"):
                iss.append(("error", lid, "câu có số liệu nhưng không gắn facts"))
        for fid in ln.get("facts", []):
            if fid not in fact_ids:
                iss.append(("error", lid, f"fact '{fid}' không có trong facts.json"))
        # mỗi con số đọc ra phải khớp số của fact câu đó dẫn (cổng chống bịa số)
        spoken = re.sub(lang.rank_re, "", t)
        cited = [fx_all[f] for f in ln.get("facts", []) if f in fx_all]
        bad = sources.line_numbers_ok(spoken, cited, claim) if re.search(r"\d", spoken) else []
        if bad:
            iss.append(("error", lid, f"số {', '.join(f'{b:g}' for b in bad)} không khớp fact được dẫn "
                                       f"{ln.get('facts', [])} (sai số, dẫn nhầm fact, hoặc cần fact derived)"))
    minutes = total / lang.cpm
    lo, hi = MINUTES[fmt]
    if not lo <= minutes <= hi:
        iss.append(("error", "length", f"ước tính {minutes:.1f} phút ({total} ký tự), cần {lo}-{hi} phút"))
    term = sc.get("coined_term", "")
    if not term:
        iss.append(("error", "coined_term", "thiếu thuật ngữ tự đặt"))
    elif text_all.count(term) < 3:
        iss.append(("error", "coined_term", f"'{term}' chỉ xuất hiện {text_all.count(term)} lần, cần >= 3"))
    if any(c.get("fictional") for c in sc.get("characters", [])) and lang.fictional_word not in text_all:
        iss.append(("error", "characters", f"có nhân vật hư cấu nhưng lời đọc chưa nói '{lang.fictional_word}'"))
    hook = " ".join(ln["text"] for s, ln in _all_lines(sc) if s.get("kind") == "hook")
    if fmt == "single" and lang.half_word not in hook:
        iss.append(("warn", "hook", f"hook dạng single nên có nhịp 'đúng nhưng chỉ một nửa' ({lang.half_word})"))
    if fmt == "top7" and lang.rank1 not in hook:
        iss.append(("warn", "hook", f"hook TOP7 nên hé lộ trước {lang.rank1}"))
    ab = sc.get("ab_question") or {}
    if not all(ab.get(k) for k in ("q", "a", "b")):
        iss.append(("error", "ab_question", "thiếu câu hỏi A/B"))
    return iss


def review(slug: str) -> list[Issue]:
    r = project.load(slug, "review.json")
    iss: list[Issue] = []
    if r.get("verdict") != "pass":
        iss.append(("error", "review", f"reviewer chưa duyệt (verdict={r.get('verdict')})"))
    for x in r.get("issues", []):
        if x.get("severity") == "error" and x.get("status") != "resolved":
            iss.append(("error", x.get("line", "?"), x.get("problem", "")))
    return iss


_SCRIPT = {"ko": r"[가-힣]", "ja": r"[\u3040-\u30ff]"}       # chữ đặc trưng của từng ngôn ngữ
_FOREIGN = {"ko": r"[\u3040-\u30ff]", "ja": r"[가-힣]"}


def in_lang(text: str, code: str) -> bool:
    """Chữ có thuộc ngôn ngữ của video không: có chữ đặc trưng của nó, không lẫn chữ của ngôn ngữ kia."""
    if code not in _SCRIPT:
        return True
    return bool(re.search(_SCRIPT[code], text)) and not re.search(_FOREIGN[code], text)


def package(slug: str, need_assets: bool = True) -> list[Issue]:
    iss: list[Issue] = []
    p = project.load(slug, "package.json")
    lang = langs.of(slug)
    q = re.escape(lang.quotes)
    title = p.get("title", "")
    if not title or len(title) > 100:
        iss.append(("error", "title", "thiếu tiêu đề hoặc dài hơn 100 ký tự"))
    if not re.match(rf"^\s*[{q}]", title):
        iss.append(("error", "title", "tiêu đề phải mở bằng câu trích trong ngoặc (\"…\" / 「…」)"))
    if not any(e.upper() in title.upper() for e in lang.title_endings):
        iss.append(("warn", "title", f"tiêu đề nên kết bằng một trong: {', '.join(lang.title_endings)}"))
    th = p.get("thumbnail") or {}
    for k in ("line1", "line2", "tag"):
        if not th.get(k):
            iss.append(("error", "thumbnail", f"thiếu {k}"))
    if th.get("line1") and not re.match(rf"^\s*[{q}]", th["line1"]):
        iss.append(("error", "thumbnail", "line1 phải là câu trích trong ngoặc kép"))
    q_title = re.findall(r'["“「『](.+?)["”」』]', title)
    q_thumb = re.findall(r'["“「『](.+?)["”」』]', re.sub(r"[\[\]]", "", th.get("line1", "")))
    for k in ("line1", "line2"):
        if str(th.get(k, "")).count("[") != str(th.get(k, "")).count("]"):
            iss.append(("error", "thumbnail", f"{k}: ngoặc [ ] tô vàng phải đóng mở đủ"))
    if th.get("style", "band") not in ("band", "photo"):
        iss.append(("error", "thumbnail", "style phải là photo hoặc band"))
    if th.get("style") == "photo":
        if len(th.get("images", [])) != 1:
            iss.append(("error", "thumbnail", "style photo dùng đúng 1 ảnh thật tràn khung"))
        at = th.get("arrow_at")
        if at is not None and not (isinstance(at, list) and len(at) == 2 and all(0 <= v <= 1 for v in at)):
            iss.append(("error", "thumbnail", "arrow_at phải là [x, y] trong khoảng 0-1"))
        for a in th.get("images", []):
            ap = render.asset_path(slug, a) if need_assets else None
            if ap and ap.suffix == ".svg":
                iss.append(("warn", "thumbnail", f"style photo nhưng '{a}' là hình vẽ: tìm ảnh thật, hoặc đổi style band"))
    elif th.get("images") is not None:
        iss.append(("warn", "thumbnail", "thumbnail kiểu band (hình vẽ): nên dùng style photo với ảnh thật nếu có"))
    if q_title and q_thumb and q_title[0].strip() == q_thumb[0].strip():
        iss.append(("warn", "thumbnail", "câu trích thumbnail nên KHÁC câu trích tiêu đề"))
    if not 1 <= len(th.get("images", [])) <= 2:
        iss.append(("error", "thumbnail", "cần 1-2 ảnh (asset id)"))
    elif len(th["images"]) == 2:
        iss.append(("warn", "thumbnail", "2 ảnh ghép trước/sau: 4/6 video ế của kênh mẫu dùng kiểu này, nên dùng 1 cảnh liền (Th1)"))
    if len(title) > lang.title_max:
        iss.append(("warn", "title", f"tiêu đề {len(title)} ký tự, video ăn khách của kênh mẫu <= {lang.title_max} (Ti4)"))
    for a in th.get("images", []):
        if need_assets and not render.asset_path(slug, a):
            iss.append(("error", "thumbnail", f"thiếu asset {a}"))
    story = p.get("story", "")
    if not story:
        iss.append(("error", "story", "thiếu story: đoạn mô tả kể chuyện (ngôn ngữ của video) mở đầu description"))
    elif not 200 <= len(story) <= 900:
        iss.append(("warn", "story", f"story {len(story)} ký tự (nên 250-700)"))
    hs = p.get("hashtags", [])
    if len(hs) != 5:
        iss.append(("error", "hashtags", f"cần đúng 5 hashtag (đang có {len(hs)})"))
    for h in hs:
        if not re.fullmatch(r"#\S+", h):
            iss.append(("error", "hashtags", f"'{h}': hashtag phải bắt đầu bằng # và không có dấu cách"))
    for k, v in (("title", title), ("story", story), ("hashtags", " ".join(hs)), ("thumbnail", th.get("line2", ""))):
        if v and not in_lang(v, lang.code):
            iss.append(("error", k, f"phải viết bằng ngôn ngữ của video ({lang.code})"))
    tags = p.get("tags", [])
    if not 12 <= len(tags) <= 25:
        iss.append(("warn", "tags", f"{len(tags)} tag (nên 15-20)"))
    if sum(len(t) for t in tags) > 480:
        iss.append(("error", "tags", "tổng độ dài tag > 480 ký tự (YouTube giới hạn 500)"))
    return iss


def beats(slug: str, need_assets: bool = True) -> list[Issue]:
    iss: list[Issue] = []
    sc = project.load(slug, "script.json")
    b = project.load(slug, "beats.json")
    fx = {x["id"]: x for x in project.load(slug, "facts.json").get("facts", [])}
    by_line = {x.get("line"): x for x in b.get("beats", [])}
    first = True
    for sec, ln in _all_lines(sc):
        bt = by_line.get(ln["id"])
        if not bt:
            iss.append(("error", ln["id"], "câu chưa có beat"))
            continue
        if first and not bt.get("bg"):
            iss.append(("error", ln["id"], "beat đầu tiên phải có bg"))
        first = False
        o = bt.get("sfx")
        if o and o != "none":
            from . import sfx
            bad = [s for s in ([o] if isinstance(o, str) else o) if s not in sfx.names()]
            if bad:
                iss.append(("error", ln["id"], f"sfx không có trong studio/sounds/: {', '.join(map(str, bad))}"))
        cards = bt.get("cards") or []
        if len(cards) > 2:
            iss.append(("error", ln["id"], "tối đa 2 thẻ một khung"))
        # số trên thẻ phải khớp lời đọc / fact của ĐOẠN (lỗi QA hay gặp nhất của kênh mẫu)
        allowed = set()
        for l2 in sec["lines"]:
            allowed |= _nums(l2["text"])
            for fid in l2.get("facts", []):
                if fid in fx:
                    allowed |= _nums(claim(fx[fid])) | _nums(fx[fid].get("value", ""))
                    allowed |= _nums(fx[fid].get("as_of", ""))
        for c in cards:
            t = c.get("type")
            if t not in CARD_TYPES:
                iss.append(("error", ln["id"], f"type thẻ lạ: {t}"))
                continue
            if t in ASSET_CARDS and not c.get("asset"):
                iss.append(("error", ln["id"], f"thẻ {t} cần asset"))
            if t == "clip":
                if len(cards) > 1:
                    iss.append(("error", ln["id"], "thẻ clip đứng một mình (khung video + chú thích đã chiếm cả màn)"))
                ap = render.asset_path(slug, c.get("asset", "")) if need_assets and c.get("asset") else None
                if ap and ap.suffix not in render.VIDEO_EXT:
                    iss.append(("warn", ln["id"], f"thẻ clip không có video: '{c['asset']}' là {ap.suffix}, "
                                                  "khung hiện ảnh tĩnh rõ nét (nên tìm video thật nếu có)"))
            if t == "focus":
                txt = str(c.get("text", ""))
                rows = txt.split("\n")
                if len(cards) > 1:
                    iss.append(("error", ln["id"], "thẻ focus đứng một mình (đã phủ tối cả màn)"))
                if not txt.strip() or txt.count("[") != txt.count("]"):
                    iss.append(("error", ln["id"], "thẻ focus cần text, phần tô vàng đặt trong [ ] đóng mở đủ"))
                elif "[" not in txt:
                    iss.append(("warn", ln["id"], "thẻ focus nên tô vàng 1 cụm từ khóa bằng [ ]"))
                if len(rows) > 2 or any(len(re.sub(r"[\[\]]", "", r)) > 14 for r in rows):
                    iss.append(("error", ln["id"], "thẻ focus: tối đa 2 dòng, mỗi dòng <= 14 ký tự"))
            for aid in render.card_assets(c) if need_assets else []:
                if not render.asset_path(slug, aid):
                    iss.append(("error", ln["id"], f"thiếu asset '{aid}'"))
            shown = _nums(" ".join(str(v) for k, v in _flat(c) if k not in ("asset", "type", "value_pct")))
            bad = sorted(n for n in shown - allowed if len(n) > 1 or n not in "0123456789")
            if bad:
                iss.append(("error", ln["id"], f"số trên thẻ không khớp lời đọc/fact của đoạn: {bad}"))
        if need_assets and bt.get("bg") and not render.asset_path(slug, bt["bg"]):
            iss.append(("error", ln["id"], f"thiếu nền '{bt['bg']}'"))
    if need_assets:   # số vẽ trong hình = số liệu không kiểm chứng (giá trên tem, %, năm)
        ids = {bt.get("bg") for bt in b.get("beats", [])} | {a for bt in b.get("beats", []) for c in bt.get("cards") or [] for a in render.card_assets(c)}
        for aid in sorted(i for i in ids if i):
            ap = render.asset_path(slug, aid)
            if ap and ap.suffix == ".svg":
                texts = re.findall(r"<text[^>]*>(.*?)</text>", ap.read_text(encoding="utf-8"), flags=re.S)
                pack = r"\d+(?:\.\d+)?\s*(?:ml|mL|L|ℓ|kg|g)\b"      # dung tích in trên bao bì: được phép
                if any(re.search(r"\d", re.sub(pack, "", re.sub(r"<[^>]+>", "", t))) for t in texts):
                    iss.append(("error", aid, "hình có chữ số trong <text> (giá, %, năm): bỏ số, số liệu chỉ nằm trên thẻ"))
    for x in b.get("assets", []):
        if x.get("source", "draw") not in ("draw", "stock"):
            iss.append(("error", x.get("id", "?"), "source phải là draw hoặc stock"))
        if x.get("source") == "stock" and not x.get("query"):
            iss.append(("warn", x.get("id", "?"), "asset stock nên có query (tiếng Anh) để tìm"))
        if x.get("source") == "stock" and x.get("kind") == "character":
            iss.append(("error", x["id"], "nhân vật hư cấu phải vẽ (source draw): không gán ảnh người thật"))
    srcs = {x["id"]: x.get("source", "draw") for x in b.get("assets", [])}
    plain = {x["id"] for x in b.get("assets", []) if x.get("plain")}
    lines_txt = {ln["id"]: ln["text"] for _, ln in _all_lines(sc)}
    for bt in b.get("beats", []):          # câu có số: ảnh thật chỉ khi đã xác nhận không mang giá/nhãn/số (plain)
        if re.search(r"\d", lines_txt.get(bt["line"], "")):
            for c in bt.get("cards") or []:
                for aid in render.card_assets(c):
                  if srcs.get(aid) == "stock" and aid not in plain:
                    iss.append(("error", bt["line"], f"câu có số liệu: ảnh thật '{aid}' cần \"plain\": true "
                                                     "(đã xem: không giá, nhãn, con số) hoặc đổi sang hình vẽ"))
    share = real_share(slug, b)
    if share is not None and not 0.6 <= share <= 0.92:
        iss.append(("warn", "beats", f"hình thật chiếm {share:.0%} thời lượng nền (nên 70–85%: "
                                     f"{'ít: rà lại câu quay được mà đang vẽ; không có hình khớp thì giữ hình vẽ' if share < 0.6 else 'nhiều: dễ ép hình không khớp, đổi hình gần đúng sang vẽ'})"))
    seq = [((bt.get("cards") or [{}])[0].get("type"), bt["line"]) for bt in b.get("beats", []) if bt.get("cards")]
    n_focus = sum(t == "focus" for t, _ in seq)
    n_clip = sum(t == "clip" for t, _ in seq)
    if not 5 <= n_focus <= 14:
        iss.append(("warn", "beats", f"{n_focus} màn chữ nhấn ý (focus): nên 6–12, ở câu chốt / bước ngoặt của mỗi đoạn"))
    if n_clip < 8:
        iss.append(("warn", "beats", f"chỉ {n_clip} thẻ clip: nên 8–14, ở những câu mà cảnh thật là điểm chính"))
    for (t1, l1), (t2, l2) in zip(seq, seq[1:]):
        if t1 == t2 and t1 in ("focus", "clip"):
            iss.append(("warn", l2, f"hai thẻ {t1} liền nhau ({l1}, {l2}): xen một thẻ khác"))
    if need_assets:
        iss += licenses_issues(slug, b)
    extra = set(by_line) - {ln["id"] for _, ln in _all_lines(sc)}
    if extra:
        iss.append(("error", "beats", f"beat trỏ tới câu không tồn tại: {sorted(extra)[:5]}"))
    return iss


def real_share(slug: str, b: dict) -> float | None:
    """Tỷ lệ thời lượng nền là hình thật (stock). Theo timeline nếu có, không thì theo số câu."""
    src = {x["id"]: x.get("source", "draw") for x in b.get("assets", [])}
    try:
        tl = project.load(slug, "audio/timeline.json")["lines"]
        starts = {x["line"]: x["start"] for x in tl}
        dur = {x["line"]: (tl[i + 1]["start"] if i + 1 < len(tl) else x["start"] + 4) - x["start"] for i, x in enumerate(tl)}
    except (FileNotFoundError, KeyError):
        starts, dur = {}, {}
    real = total = 0.0
    prev = ""
    for bt in b.get("beats", []):
        prev = bt.get("bg") or prev
        if not prev:
            continue
        w = dur.get(bt["line"], 1.0) if starts else 1.0
        total += w
        real += w if src.get(prev) == "stock" else 0
    return real / total if total else None


def licenses_issues(slug: str, b: dict) -> list[Issue]:
    """Mọi file không phải SVG tự vẽ (ảnh/video tải về) phải có giấy phép ghi trong licenses/."""
    from . import stock

    iss: list[Issue] = []
    lic = stock.licenses(slug)
    all_cards = [c for bt in b.get("beats", []) for c in bt.get("cards") or []]
    card_ids = {a for c in all_cards if c.get("type") != "clip" for a in render.card_assets(c)}   # ảnh trong thẻ
    clip_ids = {c.get("asset") for c in all_cards if c.get("type") == "clip"}                     # video trong khung
    ids = {bt.get("bg") for bt in b.get("beats", [])} | card_ids | clip_ids
    try:
        ids |= set(project.load(slug, "package.json").get("thumbnail", {}).get("images", []))
    except FileNotFoundError:
        pass
    for aid in sorted(i for i in ids if i):
        ap = render.asset_path(slug, aid)
        if not ap or ap.suffix == ".svg" or ap.parent != project.pdir(slug) / "assets":
            continue
        if ap.suffix in render.VIDEO_EXT and stock.duration(ap) >= stock.CLIP_LIMIT:
            iss.append(("error", aid, f"video dài {stock.duration(ap)} s: chỉ dùng trích đoạn < {stock.CLIP_LIMIT:.0f} s"))
        if ap.suffix in render.VIDEO_EXT and aid in card_ids:
            iss.append(("error", aid, "video chỉ dùng làm nền (bg) hoặc thẻ clip"))
        x = lic.get(aid) or {}
        miss = [k for k in ("provider", "page_url", "author", "license") if not x.get(k)]
        if x.get("provider") == "youtube" and not ("CC BY" in x.get("license", "") and x.get("attribution")):
            iss.append(("error", aid, "video YouTube phải là Creative Commons Attribution và có dòng ghi công"))
        if miss or x.get("file") != ap.name:
            iss.append(("error", aid, f"file tải về thiếu giấy phép trong licenses/ ({', '.join(miss) or 'file không khớp'}): "
                                      "chỉ dùng file lấy qua `studio stock pick`"))
    return iss


def _flat(obj, key=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from _flat(v, k)
    elif isinstance(obj, list):
        for v in obj:
            yield from _flat(v, key)
    else:
        yield key, obj


ALL = {"facts": facts, "recipe": None, "script": script, "review": review, "beats": beats, "package": package}


def run(slug: str, what: str, draft: bool = False) -> list[Issue]:
    """Cổng kiểm theo ngách của video: cook dùng studio/cook.py (recipe thay facts), econ dùng các hàm trên."""
    from . import cook

    table = {**ALL, "recipe": None}
    if project.niche(slug) == "cook":
        table.update(cook.CHECKS)
        table["facts"] = None
    fn = table.get(what)
    if fn is None:
        return [("error", what, f"ngách {project.niche(slug)} không có bước kiểm '{what}'")]
    try:
        if what in ("beats", "package"):
            return fn(slug, need_assets=not draft)
        return fn(slug)
    except FileNotFoundError as e:
        return [("error", what, str(e))]
