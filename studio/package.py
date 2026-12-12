"""Đóng gói đầu ra để đăng: title.txt, description.txt, tags.txt, pinned_comment.txt, upload.json.
Mô tả theo đúng khuôn kênh mẫu: hashtag -> tóm tắt -> 📌 số liệu (nguồn, ngày) -> 💡 diễn giải ->
✅ chapter (tính từ timeline thật) -> ▶참고자료 -> ▶면책 -> hashtag cuối."""
from __future__ import annotations

import json

from . import langs, project
from .checks import claim


def josa(word: str, with_final: str = "은", without: str = "는") -> str:
    """Gắn trợ từ đúng âm cuối: 장부 -> 장부는, 할머니 -> 할머니는, 창고 -> 창고는, 값 -> 값은."""
    w = word.rstrip("'\"」 ")
    last = w[-1] if w else ""
    if "가" <= last <= "힣":
        return word + (with_final if (ord(last) - 0xAC00) % 28 else without)
    return word + f"{with_final}({without})"


def _ts(sec: float) -> str:
    sec = int(sec)
    h, m, s = sec // 3600, sec % 3600 // 60, sec % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def chapters(slug: str) -> list[tuple[str, str]]:
    sc = project.load(slug, "script.json")
    tl = {x["line"]: x for x in project.load(slug, "audio/timeline.json")["lines"]}
    out, last = [], None
    for sec in sc["sections"]:
        name = sec.get("chapter") or sec["id"]
        if name == last:
            continue
        start = tl[sec["lines"][0]["id"]]["start"]
        out.append((_ts(0 if not out else start), name))
        last = name
    return out


def repr_term(t: str, code: str = "ko") -> str:
    return f"「{t}」" if code == "ja" else f"'{t}'"


def build(slug: str) -> dict:
    sc = project.load(slug, "script.json")
    fx = {x["id"]: x for x in project.load(slug, "facts.json")["facts"]}
    p = project.load(slug, "package.json")
    lang = langs.of(slug)
    ui = lang.ui
    dot = "・" if lang.code == "ja" else "·"
    up = project.upload_dir(slug)
    up.mkdir(parents=True, exist_ok=True)

    tags = [t.lstrip("#") for t in p.get("tags", [])]
    hashtags = p.get("hashtags") or [f"#{t.replace(' ', '')}" for t in tags[:5]]
    used = []
    for sec in sc["sections"]:
        for ln in sec["lines"]:
            for fid in ln.get("facts", []):
                if fid in fx and fid not in used:
                    used.append(fid)
    key = [fx[f] for f in p.get("key_facts", []) if f in fx][:6]

    # đầu mô tả: đoạn kể chuyện (ngôn ngữ của video) rồi 5 hashtag xếp dọc, mỗi cái một dòng
    story = (p.get("story") or p.get("summary") or p.get("summary_ko", "")).strip()
    d = [story, ""] + hashtags[:5] + [""]
    if key:
        d.append(ui["key"])
        for x in key:
            s = x["source"]
            d.append(f"{dot} {claim(x)} ({s.get('outlet', '')}, {s.get('published', '')})")
        d.append("")
    if sc.get("coined_term"):
        term = repr_term(sc["coined_term"], lang.code)
        d.append(ui["term"].format(term=josa(term) if lang.code == "ko" else term))
        if p.get("insight_note"):
            d.append(p["insight_note"])
        d.append("")
    d.append(ui["toc"])
    d += [f"{t} {name}" for t, name in chapters(slug)]
    d.append("")
    d.append(ui["refs"])
    seen = set()
    for fid in used:
        s = fx[fid]["source"]
        k = s.get("url")
        if k in seen:
            continue
        seen.add(k)
        d.append(f"{dot} {s.get('outlet', '')} 「{s.get('title', '')}」 ({s.get('published', '')})")
    d.append("")
    d.append(ui["disc"])
    fic = [c["name"] for c in sc.get("characters", []) if c.get("fictional")]
    if fic:
        names = ("、" if lang.code == "ja" else ", ").join(fic)
        d.append(ui["fic"].format(names=josa(names) if lang.code == "ko" else names))
    d.append(ui["img"])
    from . import stock
    used = stock.licenses(slug)
    if used:
        provs = sorted({{"pexels": "Pexels", "pixabay": "Pixabay", "openverse": "Openverse", "youtube": "YouTube (CC BY)"}.get(x["provider"], x["provider"])
                        for x in used.values()})
        d.append(ui["stock"].format(providers=", ".join(provs)))
        for attr in sorted({x["attribution"] for x in used.values() if x.get("attribution")}):
            d.append(f"  {dot} {attr}")         # CC BY: bắt buộc ghi công
    d.append(ui["nums"])
    if p.get("disclaimer_extra"):
        d.append(f"{dot} {p['disclaimer_extra']}")
    desc = "\n".join(d).strip() + "\n"
    if len(desc) > 4900:
        desc = desc[:4900]

    ab = sc["ab_question"]
    pinned = f"{ab['q']}\nA. {ab['a']}\nB. {ab['b']}\n{ui['pin']}"

    (up / "title.txt").write_text(p["title"] + "\n", encoding="utf-8")
    (up / "description.txt").write_text(desc, encoding="utf-8")
    (up / "tags.txt").write_text(", ".join(tags) + "\n", encoding="utf-8")
    (up / "pinned_comment.txt").write_text(pinned + "\n", encoding="utf-8")
    meta = {"title": p["title"], "description": desc, "tags": tags, "pinned_comment": pinned,
            "categoryId": "25", "defaultLanguage": lang.code, "defaultAudioLanguage": lang.code,
            "containsSyntheticMedia": True, "madeForKids": False,
            "files": {"video": project.video_name(slug), "thumbnail": project.thumb_name(slug)},
            "alt_titles": p.get("titles", [])}
    (up / "upload.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    write_script(slug)
    return meta


def write_script(slug: str) -> None:
    """Kịch bản lời đọc: script.txt = đúng chữ đưa vào giọng đọc (tts), script_vi.txt = câu gốc + bản dịch tiếng Việt."""
    sc = project.load(slug, "script.json")
    up = project.upload_dir(slug)
    starts = {name: t for t, name in chapters(slug)}
    voice, vi, last = [], [], None
    for sec in sc["sections"]:
        name = sec.get("chapter") or sec["id"]
        if name != last:
            head = f"[{starts.get(name, '')}] {name}".strip()
            for out in (voice, vi):
                out += (["", ""] if out else []) + [head, ""]
            last = name
        for ln in sec["lines"]:
            voice.append(ln.get("tts") or ln["text"])
            vi.append(ln["text"])
            if ln.get("vi"):
                vi.append(f"  → {ln['vi']}")
    (up / "script.txt").write_text("\n".join(voice).strip() + "\n", encoding="utf-8")
    (up / "script_vi.txt").write_text("\n".join(vi).strip() + "\n", encoding="utf-8")
