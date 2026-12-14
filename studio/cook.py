"""Ngách nấu ăn (cook): cổng kiểm và đóng gói riêng. Khuôn kênh mẫu 오천년의 지혜, luật ở
.claude/skills/cook-video/references/. Phần chung (giọng, canh câu, dựng, nhạc, kho stock) dùng lại của econ.

data/studio/<slug>/ của video cook:
  brief.json     niche: "cook"
  recipe.json    công thức đã nấu thử hoặc có nguồn (thay facts.json)
  script.json    kịch bản (kinds riêng), package.json, beats.json, review.json: như econ
"""
from __future__ import annotations

import json
import re

from . import langs, project, render

Issue = tuple[str, str, str]

KINDS = {"hook", "subscribe", "why", "habit", "reveal", "step", "myth", "extras", "recap", "outro"}
NEED = {"hook": 1, "why": 1, "reveal": 1, "step": 3, "recap": 1, "outro": 1}
MINUTES = (6.0, 10.5)          # kênh mẫu 8-11,5 phút; bớt lặp nên ngắn hơn (người xem chê "nói dài")
BAN_MAX = 4                    # câu cấm ("제발 … 마세요") nói tối đa 4 lần cả video
FOCUS = (3, 8)
BG_RUN = 4                     # cảnh nền nên đổi sau tối đa 4 câu (kênh mẫu cắt cảnh 4-6 giây)
TOPIC_KEYS = ("F1", "F2", "F3", "F4", "F5")
CORE_TAGS = ("살림", "살림꿀팁", "시니어", "50대", "60대", "70대", "주부", "시니어요리", "60대요리", "집밥")

# Thẻ của ngách nấu ăn: (ô trên khung). Hai thẻ cùng ô thì đè nhau -> lỗi.
COOK_CARDS = {"step": "top", "badge": "side", "meter": "side", "xo": "right", "num": "right", "mark": "center"}
SHARED_CARDS = {"big": "full", "focus": "full", "checklist": "right", "question": "full", "note": "right",
                "sticker": "right", "polaroid": "right"}
CARD_SLOTS = {**COOK_CARDS, **SHARED_CARDS}
ALONE = {"focus", "question", "big"}

UI = {"ko": {
    "head": "📌 오늘 영상 핵심 정리 ✨",
    "ingredients": "🥘 재료 ({servings}인분)",
    "steps": "🔥 만드는 순서",
    "points": "💡 핵심 포인트",
    "toc": "🕒 타임라인",
    "ask_ab": "💬 여러분은 어느 쪽이세요? 댓글로 알려 주세요",
    "ask_word": "💬 도움 되셨다면 댓글에 \"{word}\" 딱 두 글자만 남겨 주세요",
    "pin_head": "📌 오늘 레시피 한눈에 보기 (캡처해 두세요)",
    "credits": "▶ 영상 자료",
    "stock": "· 일부 장면은 무료 라이선스 영상/사진입니다 ({providers}).",
    "voice": "· 이 영상의 내레이션은 AI 음성입니다.",
    "minutes": "{n}분",
}}


def ui(slug: str) -> dict:
    code = langs.of(slug).code
    if code not in UI:
        raise ValueError(f"ngách cook chưa có chữ giao diện cho ngôn ngữ {code}")
    return UI[code]


def nums(text) -> set[str]:
    """Con số trong chuỗi, chuẩn hoá (bỏ dấu phẩy nghìn, .0)."""
    out = set()
    for m in re.findall(r"\d[\d,]*(?:\.\d+)?", str(text)):
        n = m.replace(",", "")
        if "." in n:
            n = n.rstrip("0").rstrip(".")
        out.add(n)
    return out


def _lines(sc: dict):
    for sec in sc.get("sections", []):
        for ln in sec.get("lines", []):
            yield sec, ln


def recipe_numbers(slug: str) -> set[str]:
    """Mọi con số được phép đọc/hiện: lượng, thời gian, khẩu phần, số bước, mức nhiệt, quy đổi đời thường."""
    r = project.load(slug, "recipe.json")
    found = nums(json.dumps({k: v for k, v in r.items() if k not in ("tested", "topic_fit", "safety")}, ensure_ascii=False))
    found |= nums(" ".join(x.get("line", "") for x in r.get("safety", [])))
    found |= {str(i) for i in range(1, len(r.get("steps", [])) + 1)}
    total = sum(float(s.get("minutes") or 0) for s in r.get("steps", []))
    if total:
        found.add(f"{total:g}")
    return found


# --------------------------------------------------------------------------- #
# recipe.json
# --------------------------------------------------------------------------- #
def recipe(slug: str) -> list[Issue]:
    iss: list[Issue] = []
    r = project.load(slug, "recipe.json")
    if not r.get("dish"):
        iss.append(("error", "dish", "thiếu tên món"))
    if not isinstance(r.get("servings"), (int, float)) or r["servings"] <= 0:
        iss.append(("error", "servings", "servings phải là số người ăn > 0"))
    fx = r.get("fix") or {}
    if not fx.get("name") or not fx.get("why"):
        iss.append(("error", "fix", "thiếu fix.name ('이것'/'이렇게') hoặc fix.why (vì sao nó hiệu quả)"))
    if fx.get("kind") not in ("ingredient", "method"):
        iss.append(("error", "fix", "fix.kind phải là ingredient (một thứ có sẵn trong bếp) hoặc method (một cách làm)"))
    ing = r.get("ingredients") or []
    if len(ing) < 2:
        iss.append(("error", "ingredients", "cần ít nhất 2 nguyên liệu"))
    for i, x in enumerate(ing):
        where = f"ingredients[{i}]"
        if not x.get("name") or not x.get("amount"):
            iss.append(("error", where, "nguyên liệu cần name và amount"))
        elif not x.get("everyday") and re.search(r"\d\s*(g|kg|ml|mL|L|ℓ)\b", str(x["amount"])):
            iss.append(("warn", where, f"'{x['name']}' {x['amount']}: nên có everyday (quy đổi đời thường: 숟갈, 종이컵, 생수병…)"))
    steps = r.get("steps") or []
    if len(steps) < 3:
        iss.append(("error", "steps", "cần ít nhất 3 bước"))
    for i, s in enumerate(steps):
        if not s.get("do"):
            iss.append(("error", f"steps[{i}]", "bước thiếu do"))
        if s.get("minutes") is not None and not isinstance(s["minutes"], (int, float)):
            iss.append(("error", f"steps[{i}]", "minutes phải là số"))
    if steps and not any(s.get("cue") for s in steps):
        iss.append(("error", "steps", "không bước nào có cue (dấu hiệu nhìn bằng mắt: '무가 반쯤 비쳐 보이면')"))
    tested = str(r.get("tested", ""))
    if not (re.search(r"\b(19|20)\d\d-\d\d-\d\d\b", tested) or re.search(r"https?://", tested)):
        iss.append(("error", "tested", "công thức phải đã nấu thử (ghi ngày YYYY-MM-DD) hoặc lấy từ nguồn tin cậy (ghi URL)"))
    for i, x in enumerate(r.get("safety") or []):
        if not x.get("line") or not re.search(r"https?://", str(x.get("source", ""))):
            iss.append(("error", f"safety[{i}]", "câu an toàn thực phẩm cần line và source (URL nguồn chính thức)"))
    for i, x in enumerate(r.get("myths") or []):
        if not x.get("claim") or not x.get("answer"):
            iss.append(("error", f"myths[{i}]", "lời đồn cần claim và answer"))
    tf = (r.get("topic_fit") or {}).get("scores") or {}
    if any(k not in tf for k in TOPIC_KEYS):
        iss.append(("error", "topic_fit", "thiếu topic_fit.scores F1-F5 (references/topic-fit.md)"))
    else:
        sc = {k: int(tf[k]) for k in TOPIC_KEYS}
        if any(not 1 <= v <= 5 for v in sc.values()):
            iss.append(("error", "topic_fit", "điểm F1-F5 phải từ 1 đến 5"))
        elif sum(sc.values()) < 16 or min(sc.values()) == 1:
            iss.append(("error", "topic_fit", f"đề tài đạt {sum(sc.values())}/25 (cần >= 16, không mục nào = 1): đổi góc hoặc bỏ"))
    return iss


# --------------------------------------------------------------------------- #
# script.json
# --------------------------------------------------------------------------- #
def script(slug: str) -> list[Issue]:
    iss: list[Issue] = []
    sc = project.load(slug, "script.json")
    lang = langs.of(slug)
    try:
        allowed = recipe_numbers(slug)
    except FileNotFoundError:
        return [("error", "recipe", "chưa có recipe.json: viết và qua `studio check <slug> recipe` trước")]
    kinds = [s.get("kind") for s in sc.get("sections", [])]
    for k in kinds:
        if k not in KINDS:
            iss.append(("error", "sections", f"kind lạ: {k} (có: {', '.join(sorted(KINDS))})"))
    if kinds[:1] != ["hook"] or kinds[-1:] != ["outro"]:
        iss.append(("error", "sections", "đoạn đầu phải là hook, đoạn cuối phải là outro"))
    for k, n in NEED.items():
        if kinds.count(k) < n:
            iss.append(("error", "sections", f"thiếu đoạn '{k}' (cần {n}, có {kinds.count(k)})"))
    ids, total, by_kind = set(), 0, {}
    for sec, ln in _lines(sc):
        lid = ln.get("id", "?")
        if lid in ids:
            iss.append(("error", lid, "trùng id câu"))
        ids.add(lid)
        t = ln.get("text", "")
        by_kind.setdefault(sec.get("kind"), []).append(t)
        total += len(re.sub(r"\s", "", t))
        if len(t) > lang.line_err:
            iss.append(("error", lid, f"câu dài {len(t)} ký tự (> {lang.line_err}): tách ra"))
        elif len(t) > lang.line_warn:
            iss.append(("warn", lid, f"câu dài {len(t)} ký tự (nên <= {lang.line_warn})"))
        if not ln.get("vi"):
            iss.append(("warn", lid, "thiếu bản dịch vi"))
        if re.search(r"\d", t):
            tts = ln.get("tts", "")
            if not tts or re.search(r"\d", tts):
                iss.append(("error", lid, "câu có chữ số: cần trường tts viết số bằng chữ đúng cách đọc (lang-ko.md)"))
            bad = sorted(nums(t) - allowed)
            if bad:
                iss.append(("error", lid, f"số {bad} không có trong recipe.json (lượng, thời gian, khẩu phần): sửa câu hoặc recipe"))
    minutes = total / lang.cpm
    lo, hi = MINUTES
    if not lo <= minutes <= hi:
        iss.append(("error", "length", f"ước tính {minutes:.1f} phút ({total} ký tự), cần {lo}-{hi} phút"))
    text_all = "\n".join(t for ts in by_kind.values() for t in ts)
    ban = sc.get("ban", "")
    if not ban:
        iss.append(("error", "ban", "thiếu ban: cụm thói quen bị cấm (vd '고기부터 볶지')"))
    elif text_all.count(ban) > BAN_MAX:
        iss.append(("error", "ban", f"'{ban}' lặp {text_all.count(ban)} lần (tối đa {BAN_MAX}: kênh mẫu bị chê nói dài vì lặp)"))
    elif ban not in " ".join(by_kind.get("hook", [])):
        iss.append(("error", "ban", f"hook phải nói câu cấm '{ban}'"))
    fix = sc.get("hidden_fix", "")
    if not fix:
        iss.append(("error", "hidden_fix", "thiếu hidden_fix: tên thật của '이것'/'이렇게' (lộ ở đoạn reveal)"))
    else:
        if fix in " ".join(by_kind.get("hook", [])):
            iss.append(("error", "hidden_fix", f"hook đã lộ '{fix}': giữ bí mật tới đoạn reveal"))
        if fix not in " ".join(by_kind.get("reveal", [])):
            iss.append(("error", "hidden_fix", f"đoạn reveal phải nói ra '{fix}'"))
    if len(by_kind.get("recap", [])) < 3:
        iss.append(("error", "recap", "đoạn recap cần ít nhất 3 câu (첫째/둘째/셋째)"))
    ab, word = sc.get("ab_question") or {}, sc.get("comment_word", "")
    if not all(ab.get(k) for k in ("q", "a", "b")) and not word:
        iss.append(("error", "comment", "cần ab_question {q, a, b} (khuyên dùng) hoặc comment_word"))
    if word and word not in " ".join(by_kind.get("outro", [])):
        iss.append(("error", "comment", f"outro phải mời bình luận '{word}'"))
    return iss


# --------------------------------------------------------------------------- #
# beats.json
# --------------------------------------------------------------------------- #
def beats(slug: str, need_assets: bool = True) -> list[Issue]:
    from . import checks

    iss: list[Issue] = []
    sc = project.load(slug, "script.json")
    b = project.load(slug, "beats.json")
    rnums = recipe_numbers(slug)
    by_line = {x.get("line"): x for x in b.get("beats", [])}
    first, run, n_focus = True, 0, 0
    for sec, ln in _lines(sc):
        bt = by_line.get(ln["id"])
        if not bt:
            iss.append(("error", ln["id"], "câu chưa có beat"))
            continue
        if first and not bt.get("bg"):
            iss.append(("error", ln["id"], "beat đầu tiên phải có bg (clip nền)"))
        first = False
        run = 1 if bt.get("bg") else run + 1
        if run == BG_RUN + 1:
            iss.append(("warn", ln["id"], f"cùng một cảnh nền hơn {BG_RUN} câu: đổi clip khi bước/nguyên liệu/trạng thái đổi"))
        o = bt.get("sfx")
        if o and o != "none":
            from . import sfx
            bad = [s for s in ([o] if isinstance(o, str) else o) if s not in sfx.names()]
            if bad:
                iss.append(("error", ln["id"], f"sfx không có trong studio/sounds/: {', '.join(map(str, bad))}"))
        cards = bt.get("cards") or []
        if len(cards) > 2:
            iss.append(("error", ln["id"], "tối đa 2 thẻ một khung (nền là cảnh nấu, đừng che)"))
        allowed = set(rnums)
        for l2 in sec["lines"]:
            allowed |= nums(l2["text"])
        slots = []
        for c in cards:
            t = c.get("type")
            if t not in CARD_SLOTS:
                iss.append(("error", ln["id"], f"type thẻ '{t}' không dùng cho ngách nấu ăn (có: {', '.join(sorted(CARD_SLOTS))})"))
                continue
            slots.append(CARD_SLOTS[t])
            if t in ALONE and len(cards) > 1:
                iss.append(("error", ln["id"], f"thẻ {t} đứng một mình"))
            n_focus += t == "focus"
            if t == "step" and not 2 <= len(str(c.get("text", ""))) <= 12:
                iss.append(("error", ln["id"], "thẻ step: text 2-12 ký tự (tóm bước, không chép phụ đề)"))
            if t == "mark" and c.get("mark") not in ("x", "o"):
                iss.append(("error", ln["id"], "thẻ mark: mark phải là 'x' (cách sai) hoặc 'o' (cách đúng)"))
            if t == "xo" and not (1 <= len(c.get("items") or []) <= 3 and all(i.get("mark") in ("x", "o") and i.get("text") for i in c["items"])):
                iss.append(("error", ln["id"], "thẻ xo: 1-3 dòng, mỗi dòng {mark: x|o, text}"))
            if t == "meter" and not (c.get("left") and c.get("right") and 0 <= float(c.get("value", -1)) <= 100):
                iss.append(("error", ln["id"], "thẻ meter cần left, right và value 0-100"))
            if t == "badge" and c.get("text") not in ("+1", "!"):
                iss.append(("error", ln["id"], "thẻ badge: text là '+1' (thêm nguyên liệu) hoặc '!' (lưu ý)"))
            if t == "num" and not nums(c.get("value", "")):
                iss.append(("error", ln["id"], "thẻ num cần value là số (vd 30) và unit (분)"))
            if t in ("sticker", "polaroid") and not c.get("asset"):
                iss.append(("error", ln["id"], f"thẻ {t} cần asset"))
            for aid in render.card_assets(c) if need_assets else []:
                if not render.asset_path(slug, aid):
                    iss.append(("error", ln["id"], f"thiếu asset '{aid}'"))
            shown = nums(" ".join(str(v) for k, v in checks._flat(c) if k not in ("asset", "type", "value", "mark")
                                  or (t == "num" and k == "value")))
            bad = sorted(n for n in shown - allowed if len(n) > 1 or n not in "0123456789")
            if bad:
                iss.append(("error", ln["id"], f"số trên thẻ {bad} không khớp lời đọc của đoạn hoặc recipe.json"))
        if len(slots) != len(set(slots)) or ("full" in slots and len(slots) > 1):
            iss.append(("error", ln["id"], f"hai thẻ cùng một chỗ trên khung ({slots}): đè nhau"))
        if need_assets and bt.get("bg") and not render.asset_path(slug, bt["bg"]):
            iss.append(("error", ln["id"], f"thiếu nền '{bt['bg']}'"))
    if not FOCUS[0] <= n_focus <= FOCUS[1]:
        iss.append(("warn", "beats", f"{n_focus} thẻ focus: nên {FOCUS[0]}-{FOCUS[1]} (lúc lộ bí quyết, câu chốt của đoạn)"))
    for x in b.get("assets", []):
        if x.get("source", "stock") not in ("stock", "draw"):
            iss.append(("error", x.get("id", "?"), "source phải là stock hoặc draw"))
        if x.get("source") == "stock" and not x.get("query"):
            iss.append(("warn", x.get("id", "?"), "asset stock nên có query (tiếng Anh) để tìm"))
        if x.get("kind") == "background" and x.get("source") == "draw":
            iss.append(("warn", x["id"], "nền nấu ăn nên là clip thật (stock), hình vẽ chỉ khi không tìm được"))
    if need_assets:
        bgs = [bt["bg"] for bt in b.get("beats", []) if bt.get("bg")]
        still = [a for a in bgs if (p := render.asset_path(slug, a)) and p.suffix not in render.VIDEO_EXT]
        if bgs and len(still) / len(bgs) > 0.3:
            iss.append(("warn", "beats", f"{len(still)}/{len(bgs)} cảnh nền là ảnh tĩnh: nấu ăn nên là clip chuyển động (>= 70%)"))
        iss += checks.licenses_issues(slug, b)
    extra = set(by_line) - {ln["id"] for _, ln in _lines(sc)}
    if extra:
        iss.append(("error", "beats", f"beat trỏ tới câu không tồn tại: {sorted(extra)[:5]}"))
    return iss


# --------------------------------------------------------------------------- #
# package.json
# --------------------------------------------------------------------------- #
def package(slug: str, need_assets: bool = True) -> list[Issue]:
    from .checks import in_lang

    iss: list[Issue] = []
    p = project.load(slug, "package.json")
    lang = langs.of(slug)
    title = p.get("title", "")
    if not title or len(title) > 100:
        iss.append(("error", "title", "thiếu tiêu đề hoặc dài hơn 100 ký tự"))
    if not re.search(r"마세요|말고", title):
        iss.append(("warn", "title", "tiêu đề nên có lệnh cấm thói quen ('제발 … 마세요' / '… 말고')"))
    if not re.search(r"['‘’\"“”](이것|이렇게)['‘’\"“”]", title):
        iss.append(("warn", "title", "tiêu đề nên giấu bí quyết trong '이것' hoặc '이렇게'"))
    try:
        rcp = project.load(slug, "recipe.json")
        total = sum(float(s.get("minutes") or 0) for s in rcp.get("steps", []))
        for m in re.findall(r"(\d+)\s*분", title):
            if total and float(m) + 0.01 < total:
                iss.append(("error", "title", f"tiêu đề hứa {m}분 nhưng các bước cộng lại {total:g} phút"))
    except FileNotFoundError:
        pass
    th = p.get("thumbnail") or {}
    lines = th.get("lines") or []
    if not 3 <= len(lines) <= 4 or not all(str(x).strip() for x in lines):
        iss.append(("error", "thumbnail", "thumbnail.lines: 3-4 dòng chữ (tên món / thói quen sai / '이것' / kết quả)"))
    if any(str(x).count("[") != str(x).count("]") for x in lines):
        iss.append(("error", "thumbnail", "ngoặc [ ] (băng đỏ) phải đóng mở đủ"))
    if len(th.get("images", [])) != 1:
        iss.append(("error", "thumbnail", "thumbnail cần đúng 1 ảnh món đã xong (asset id)"))
    for a in th.get("images", []):
        if need_assets and not render.asset_path(slug, a):
            iss.append(("error", "thumbnail", f"thiếu asset {a}"))
    if not p.get("intro"):
        iss.append(("error", "intro", "thiếu intro: 2-3 câu nỗi khổ mở đầu mô tả"))
    hs = p.get("hashtags", [])
    if len(hs) != 5 or not all(re.fullmatch(r"#\S+", h) for h in hs):
        iss.append(("error", "hashtags", "cần đúng 5 hashtag dạng #từ"))
    tags = p.get("tags", [])
    if not 15 <= len(tags) <= 25:
        iss.append(("warn", "tags", f"{len(tags)} tag (nên 20-24)"))
    miss = [t for t in CORE_TAGS if t not in tags]
    if miss:
        iss.append(("warn", "tags", f"thiếu tag cốt lõi của ngách: {', '.join(miss)}"))
    if sum(len(t) for t in tags) > 480:
        iss.append(("error", "tags", "tổng độ dài tag > 480 ký tự (YouTube giới hạn 500)"))
    for k, v in (("title", title), ("intro", p.get("intro", "")), ("thumbnail", " ".join(map(str, lines)))):
        if v and not in_lang(v, lang.code):
            iss.append(("error", k, f"phải viết bằng ngôn ngữ của video ({lang.code})"))
    return iss


CHECKS = {"recipe": recipe, "script": script, "beats": beats, "package": package}


# --------------------------------------------------------------------------- #
# Đóng gói đầu ra
# --------------------------------------------------------------------------- #
def recipe_block(slug: str) -> list[str]:
    """Công thức dạng checklist (mô tả + bình luận ghim): nguyên liệu, các bước có thời gian và dấu hiệu."""
    r = project.load(slug, "recipe.json")
    u = ui(slug)
    out = [u["ingredients"].format(servings=f"{r['servings']:g}")]
    for x in r.get("ingredients", []):
        out.append(f"🔹 {x['name']} {x['amount']}" + (f" ({x['everyday']})" if x.get("everyday") else ""))
    out += ["", u["steps"]]
    for i, s in enumerate(r.get("steps", []), 1):
        extra = ", ".join(v for v in (s.get("heat", ""), u["minutes"].format(n=f"{s['minutes']:g}") if s.get("minutes") else "") if v)
        out.append(f"{i}. {s['do']}" + (f" ({extra})" if extra else "") + (f" → {s['cue']}" if s.get("cue") else ""))
    return out


def build(slug: str) -> dict:
    from . import music, stock
    from .package import chapters, write_script

    sc = project.load(slug, "script.json")
    p = project.load(slug, "package.json")
    lang = langs.of(slug)
    u = ui(slug)
    up = project.upload_dir(slug)
    up.mkdir(parents=True, exist_ok=True)
    tags = [t.lstrip("#") for t in p.get("tags", [])]
    hashtags = p.get("hashtags") or [f"#{t.replace(' ', '')}" for t in tags[:5]]
    recap = [ln["text"] for sec, ln in _lines(sc) if sec.get("kind") == "recap"]
    ab, word = sc.get("ab_question") or {}, sc.get("comment_word", "")

    d = [u["head"], "", p.get("intro", "").strip(), ""] + recipe_block(slug) + [""]
    if recap:
        d += [u["points"]] + [f"✅ {t}" for t in recap] + [""]
    d += [u["toc"]] + [f"{t} {name}" for t, name in chapters(slug)] + [""]
    d.append(u["ask_ab"] if ab.get("q") else u["ask_word"].format(word=word))
    d += ["", u["credits"], u["voice"]]
    used = stock.licenses(slug)
    if used:
        provs = sorted({{"pexels": "Pexels", "pixabay": "Pixabay", "openverse": "Openverse", "youtube": "YouTube (CC BY)"}.get(x["provider"], x["provider"])
                        for x in used.values()})
        d.append(u["stock"].format(providers=", ".join(provs)))
        for attr in sorted({x["attribution"] for x in used.values() if x.get("attribution")}):
            d.append(f"  · {attr}")
    for c in music.credits(slug):
        d.append(f"· {c}")
    d += ["", " ".join(hashtags[:5])]
    desc = "\n".join(d).strip() + "\n"
    if len(desc) > 4900:
        desc = desc[:4900]

    pin = [u["pin_head"], ""] + recipe_block(slug) + [""]
    pin += [ab["q"], f"A. {ab['a']}", f"B. {ab['b']}"] if ab.get("q") else [u["ask_word"].format(word=word)]
    pinned = "\n".join(pin).strip()

    (up / "title.txt").write_text(p["title"] + "\n", encoding="utf-8")
    (up / "description.txt").write_text(desc, encoding="utf-8")
    (up / "tags.txt").write_text(", ".join(tags) + "\n", encoding="utf-8")
    (up / "pinned_comment.txt").write_text(pinned + "\n", encoding="utf-8")
    meta = {"title": p["title"], "description": desc, "tags": tags, "pinned_comment": pinned,
            "categoryId": "26", "defaultLanguage": lang.code, "defaultAudioLanguage": lang.code,
            "containsSyntheticMedia": True, "madeForKids": False,
            "files": {"video": project.video_name(slug), "thumbnail": project.thumb_name(slug)},
            "alt_titles": p.get("titles", [])}
    (up / "upload.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    write_script(slug)
    return meta
