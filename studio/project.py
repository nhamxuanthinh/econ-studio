"""Thư mục một video và hàng đợi danh sách video.

data/studio/
  queue.json                     hàng đợi: [{slug, lang, topic, notes, status, stage, error}]
  <slug>/
    brief.json                   đề tài + ghi chú + lang (ko/ja) từ file danh sách
    facts.json                   econ-researcher
    script.json                  econ-scriptwriter
    review.json                  econ-reviewer (vòng duyệt tự động)
    package.json                 tiêu đề / thumbnail / tag (econ-scriptwriter)
    beats.json                   econ-visual-director
    assets/*.svg                 econ-illustrator
    audio/                       TTS ai33 từng đoạn + narration.wav + timeline.json
    frames/                      PNG từng beat
    (data/upload/<slug>/)        ĐẦU RA CUỐI: <slug>.mp4, <slug>.jpg (thumbnail), title.txt, description.txt,
                                 tags.txt, pinned_comment.txt, upload.json
"""
from __future__ import annotations

import json
import re
import zipfile
from pathlib import Path

from .config import S


def pdir(slug: str) -> Path:
    return S.data_dir / slug


def upload_dir(slug: str) -> Path:
    """Đầu ra để đăng, gom chung một chỗ: data/upload/<slug>/ (tải cả thư mục upload lên một lần)."""
    return S.data_dir.parent / "upload" / slug


def video_name(slug: str) -> str:
    """Tên file video đầu ra theo số thứ tự video (01-ko.mp4...), chia sẻ khỏi phải đổi tên."""
    return f"{slug}.mp4"


def video_path(slug: str) -> Path:
    return upload_dir(slug) / video_name(slug)


def thumb_name(slug: str) -> str:
    return f"{slug}.jpg"


def thumb_path(slug: str) -> Path:
    return upload_dir(slug) / thumb_name(slug)


def load(slug: str, name: str, default=None):
    f = pdir(slug) / name
    if not f.is_file():
        if default is not None:
            return default
        raise FileNotFoundError(f"Thiếu {f}")
    return json.loads(f.read_text(encoding="utf-8"))


def save(slug: str, name: str, data) -> Path:
    f = pdir(slug) / name
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(f.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(f)
    return f


# --------------------------------------------------------------------------- #
# Đọc file danh sách đề tài (.txt / .md / .docx)
# --------------------------------------------------------------------------- #
def _docx_text(path: Path) -> str:
    with zipfile.ZipFile(path) as z:
        xml = z.read("word/document.xml").decode("utf-8")
    paras = []
    for p in re.findall(r"<w:p[ >].*?</w:p>", xml, flags=re.S):
        t = "".join(re.findall(r"<w:t[^>]*>(.*?)</w:t>", p, flags=re.S))
        paras.append(t)
    import html
    return "\n".join(html.unescape(p) for p in paras)


LANG_LINE = re.compile(r"(?i)^\s*(lang|language|ngôn ngữ|thị trường)\s*:\s*([a-z]{2})\s*$")
NOTE = re.compile(r"(?i)^(ghi chú|note|메모|メモ|備考)\s*[:：]\s*")
LANG_TAG = re.compile(r"(?i)^\[(ko|ja|[a-z]{2})\]\s*")
NICHE_LINE = re.compile(r"(?i)^\s*(niche|ngách|ngach)\s*:\s*([a-z]+)\s*$")
NICHES = ("econ", "cook")          # econ: giải thích kinh tế; cook: mẹo nấu ăn (.claude/skills/cook-video)


def niche(slug: str) -> str:
    """Ngách của video (brief.json -> niche), mặc định econ cho các video cũ."""
    try:
        return load(slug, "brief.json").get("niche") or "econ"
    except FileNotFoundError:
        return "econ"


def parse_list(path: Path, lang: str = "ko", niche: str = "econ") -> list[dict]:
    """Mỗi mục là một dòng đề tài (gạch đầu dòng / đánh số / dòng thường).
    Dòng thụt vào hoặc bắt đầu bằng '>' / 'ghi chú:' ngay sau đó = ghi chú cho mục trước.
    Ngôn ngữ: dòng 'lang: ja' đổi mặc định cho các mục bên dưới; '[ja] đề tài' cho riêng một mục.
    Ngách: dòng 'niche: cook' đổi ngách cho các mục bên dưới (econ | cook).
    Bỏ dòng trống, tiêu đề markdown (#), dòng đã gạch (~~...~~) hoặc '[x]'."""
    text = _docx_text(path) if path.suffix.lower() == ".docx" else path.read_text(encoding="utf-8-sig")
    items: list[dict] = []
    for raw in text.splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        m = LANG_LINE.match(raw)
        if m:
            lang = m.group(2).lower()
            continue
        m = NICHE_LINE.match(raw)
        if m:
            niche = m.group(2).lower()
            if niche not in NICHES:
                raise ValueError(f"ngách '{niche}' chưa hỗ trợ (có: {', '.join(NICHES)})")
            continue
        indented = raw[:1] in (" ", "\t") and items and not re.match(r"\s*([-*+]|\d+[.)])\s", raw)
        line = raw.strip()
        if line.startswith(">") or NOTE.match(line) or indented:
            if items:
                note = NOTE.sub("", re.sub(r"^>\s*", "", line))
                items[-1]["notes"] = (items[-1]["notes"] + "\n" + note).strip()
            continue
        if "[x]" in line.lower() or line.startswith("~~"):
            continue
        line = re.sub(r"^([-*+]|\d+[.)])\s+", "", line)
        line = re.sub(r"^\[ \]\s*", "", line).strip()
        m = LANG_TAG.match(line)
        item_lang = m.group(1).lower() if m else lang
        line = LANG_TAG.sub("", line).strip()
        if line:
            items.append({"topic": line, "notes": "", "lang": item_lang, "niche": niche})
    return items


def slugify(taken: set[str], lang: str = "ko") -> str:
    """Tên thư mục dễ tìm: số thứ tự chạy chung mọi ngôn ngữ + mã ngôn ngữ (01-ko, 02-ko, 09-ja)."""
    nums = [int(m.group(1)) for t in taken if (m := re.match(r"(\d+)-", t))]
    return f"{max(nums, default=0) + 1:02d}-{lang}"


# --------------------------------------------------------------------------- #
# Hàng đợi
# --------------------------------------------------------------------------- #
def queue() -> list[dict]:
    f = S.data_dir / "queue.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else []


def save_queue(q: list[dict]) -> None:
    S.data_dir.mkdir(parents=True, exist_ok=True)
    f = S.data_dir / "queue.json"
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(q, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(f)


def enqueue(path: Path, lang: str = "ko", niche: str = "econ") -> list[dict]:
    from . import langs
    q = queue()
    have = {(it.get("lang", "ko"), it["topic"]) for it in q}
    taken = {it["slug"] for it in q}
    added = []
    for it in parse_list(path, lang, niche):
        langs.get(it["lang"])                       # ngôn ngữ chưa hỗ trợ -> báo lỗi ngay
        if it["niche"] == "cook" and it["lang"] != "ko":
            raise ValueError(f"ngách cook hiện chỉ có tiếng Hàn (ko): '{it['topic']}' đang là {it['lang']}")
        if (it["lang"], it["topic"]) in have:
            continue
        slug = slugify(taken, it["lang"])
        taken.add(slug)
        first = "recipe" if it["niche"] == "cook" else "research"
        rec = {"slug": slug, "lang": it["lang"], "niche": it["niche"], "topic": it["topic"], "notes": it["notes"],
               "status": "pending", "stage": first, "error": ""}
        q.append(rec)
        added.append(rec)
        save(slug, "brief.json", {"slug": slug, "lang": it["lang"], "niche": it["niche"], "topic": it["topic"],
                                  "notes": it["notes"], "source_list": str(path)})
    save_queue(q)
    return added


def set_status(slug: str, *, status: str | None = None, stage: str | None = None,
               error: str | None = None) -> dict:
    q = queue()
    for it in q:
        if it["slug"] == slug:
            if status is not None:
                it["status"] = status
            if stage is not None:
                it["stage"] = stage
            if error is not None:
                it["error"] = error
            save_queue(q)
            return it
    raise KeyError(slug)
