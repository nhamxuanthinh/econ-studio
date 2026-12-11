"""Kiểm chứng số liệu bằng máy, không tin lời agent.

1. `studio fetch-sources <slug> [url...]` tải trang nguồn (httpx, hỏng thì Chrome qua Playwright),
   lưu chữ thuần vào data/studio/<slug>/sources/<hash>.txt + sources/index.json.
2. Researcher đọc file .txt đó và chép câu trích NGUYÊN VĂN vào fact.source.quote.
3. Cổng `check facts` (offline, dùng bản đã lưu) đòi mỗi fact:
   - quote có thật trong trang đã lưu (so sau khi bỏ khoảng trắng),
   - value và mọi con số trong claim có trong quote (năm có thể nằm ở as_of),
   - hoặc là fact suy ra: derived = {"from": [fact id...], "calc": "1246/320"} -> máy tính lại, lệch <= 1%.
4. Cổng `check script`: mỗi con số đọc trong câu phải khớp số của các fact câu đó dẫn
   (cho lệch <= 5% chỉ khi câu có từ ước lượng: 쯤, 약, 안팎, 約, ほど ...).
"""
from __future__ import annotations

import ast
import hashlib
import html
import json
import operator
import re
import time
from html.parser import HTMLParser
from pathlib import Path

from . import project

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0 Safari/537.36")
APPROX = re.compile(r"쯤|약\s|약\d|안팎|가량|정도|대략|어림|넘게|가까이|남짓|이상|이하|여\s?[명개원톤곳]|"
                    r"約|およそ|ほど|程度|近く|超|余り|前後")
UNIT = {"천": 1e3, "만": 1e4, "억": 1e8, "조": 1e12, "千": 1e3, "万": 1e4, "億": 1e8, "兆": 1e12}
NUM_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")
_U = r"(?:[천千]\s*[만억조万億兆]?|[만억조万億兆])"   # '3천만' = 3 × 천 × 만
GROUP_RE = re.compile(r"(?:\d[\d,]*(?:\.\d+)?\s*" + _U + r"\s*)+(?:\d[\d,]*(?:\.\d+)?(?![\d.,]))?")


# --------------------------------------------------------------------------- #
# Số
# --------------------------------------------------------------------------- #
def _f(s: str) -> float:
    return float(s.replace(",", ""))


def values(text: str) -> list[set[float]]:
    """Mỗi con số trong câu -> tập các cách hiểu (số trần, và số đã nhân 천/만/억...).
    '3천 원' -> {3, 3000}; '1만 2천' -> {12000}; '26.2kg' -> {26.2}."""
    text = str(text)
    out: list[set[float]] = []
    taken: list[tuple[int, int]] = []
    for m in GROUP_RE.finditer(text):
        total = 0.0
        for n, u in re.findall(r"(\d[\d,]*(?:\.\d+)?)\s*(" + _U + "?)", m.group(0)):
            mult = 1.0
            for ch in u.replace(" ", ""):
                mult *= UNIT[ch]
            total += _f(n) * mult
        out.append({total})
        taken.append(m.span())
    for m in NUM_RE.finditer(text):
        if any(a <= m.start() < b for a, b in taken):
            continue
        out.append({_f(m.group(0))})
    return out


def pool(*texts) -> set[float]:
    s: set[float] = set()
    for t in texts:
        for vs in values(t):
            s |= vs
        for n in NUM_RE.findall(str(t)):        # cả số trần trước 천/만
            s.add(_f(n))
    return s


def matches(cands: set[float], allowed: set[float], approx: bool) -> bool:
    for c in cands:
        for a in allowed:
            if c == a or (approx and a and abs(c - a) / abs(a) <= 0.05):
                return True
    return False


# --------------------------------------------------------------------------- #
# Tải trang
# --------------------------------------------------------------------------- #
class _Text(HTMLParser):
    BLOCK = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article", "td", "th"}

    def __init__(self):
        super().__init__()
        self.out, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript", "svg"):
            self.skip += 1
        elif tag in self.BLOCK:
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript", "svg") and self.skip:
            self.skip -= 1
        elif tag in self.BLOCK:
            self.out.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data)


def html_text(markup: str) -> str:
    p = _Text()
    p.feed(markup)
    t = html.unescape("".join(p.out))
    t = re.sub(r"[ \t ]+", " ", t)
    return re.sub(r"\n\s*\n+", "\n", t).strip()


def _decode(raw: bytes, header_ct: str) -> str:
    m = re.search(rb'charset=["\']?([\w-]+)', raw[:4000]) or re.search(r"charset=([\w-]+)", header_ct or "")
    enc = (m.group(1).decode() if isinstance(m.group(1), bytes) else m.group(1)) if m else "utf-8"
    for e in (enc, "utf-8", "cp949", "shift_jis", "euc-jp"):
        try:
            return raw.decode(e)
        except (LookupError, UnicodeDecodeError):
            continue
    return raw.decode("utf-8", "replace")


def _fetch_http(url: str) -> str:
    import httpx
    r = httpx.get(url, headers={"User-Agent": UA, "Accept-Language": "ko,ja;q=0.8,en;q=0.5"},
                  follow_redirects=True, timeout=30)
    r.raise_for_status()
    return html_text(_decode(r.content, r.headers.get("content-type", "")))


def _fetch_browser(url: str) -> str:
    from playwright.sync_api import sync_playwright
    from .render import _browser
    with sync_playwright() as pw:
        br = _browser(pw)
        page = br.new_page(user_agent=UA)
        page.goto(url, wait_until="domcontentloaded", timeout=45000)
        page.wait_for_timeout(2500)
        txt = page.evaluate("document.body.innerText")
        br.close()
    return re.sub(r"\n\s*\n+", "\n", txt).strip()


def _key(url: str) -> str:
    return hashlib.sha1(url.encode()).hexdigest()[:16]


def index(slug: str) -> dict:
    return project.load(slug, "sources/index.json", {})


def fetch(slug: str, urls: list[str] | None = None, force: bool = False) -> dict:
    """Tải các URL (mặc định: mọi source.url trong facts.json) vào sources/. Trả index."""
    if not urls:
        urls = sorted({(x.get("source") or {}).get("url", "") for x in
                       project.load(slug, "facts.json").get("facts", [])} - {""})
    idx = index(slug)
    sdir = project.pdir(slug) / "sources"
    sdir.mkdir(parents=True, exist_ok=True)
    for url in urls:
        if not force and idx.get(url, {}).get("ok"):
            continue
        rec = {"file": f"{_key(url)}.txt", "fetched": time.strftime("%Y-%m-%d %H:%M")}
        text, errs = "", []
        for how, fn in (("http", _fetch_http), ("browser", _fetch_browser)):
            try:
                text = fn(url)
                if len(re.sub(r"\s", "", text)) > 300:
                    rec["via"] = how
                    break
                errs.append(f"{how}: trang gần như rỗng")
            except Exception as e:  # noqa: BLE001
                errs.append(f"{how}: {type(e).__name__} {str(e)[:120]}")
        rec["ok"] = bool(rec.get("via"))
        if rec["ok"]:
            (sdir / rec["file"]).write_text(f"URL: {url}\n\n{text}", encoding="utf-8")
            rec["chars"] = len(text)
        else:
            rec["error"] = "; ".join(errs)
        idx[url] = rec
        project.save(slug, "sources/index.json", idx)
        print(f"{'ok ' if rec['ok'] else 'LỖI'} {url}  -> {rec.get('file') if rec['ok'] else rec['error']}")
    return idx


def page_text(slug: str, url: str) -> str | None:
    rec = index(slug).get(url)
    if not rec or not rec.get("ok"):
        return None
    f = project.pdir(slug) / "sources" / rec["file"]
    return f.read_text(encoding="utf-8") if f.is_file() else None


# --------------------------------------------------------------------------- #
# Kiểm fact
# --------------------------------------------------------------------------- #
def _squash(s: str) -> str:
    s = re.sub(r"[\s​]", "", s)
    return s.translate(str.maketrans("“”‘’「」『』", "\"\"''\"\"\"\""))


_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def _calc(expr: str) -> float:
    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return float(n.value)
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return -ev(n.operand)
        raise ValueError("calc chỉ được dùng số và + - * / ( )")
    return ev(ast.parse(expr.replace(",", ""), mode="eval"))


def verify_fact(slug: str, x: dict, by_id: dict, claim: str) -> list[str]:
    """Trả danh sách lỗi (rỗng = đã kiểm chứng)."""
    errs: list[str] = []
    d = x.get("derived")
    if d:
        srcs = [by_id.get(f) for f in d.get("from", [])]
        if not srcs or None in srcs:
            return ["derived.from trỏ tới fact không có"]
        try:
            got = _calc(str(d.get("calc", "")))
        except Exception as e:  # noqa: BLE001
            return [f"derived.calc không tính được: {e}"]
        inputs = pool(*[s.get("value", "") for s in srcs], *[s.get("source", {}).get("quote", "") for s in srcs])
        bad_in = [n for n in NUM_RE.findall(str(d.get("calc", ""))) if _f(n) not in inputs and _f(n) not in (100, 1000, 10000, 12, 365)]
        if bad_in:
            errs.append(f"derived.calc dùng số không có trong fact nguồn: {bad_in}")
        want = values(x.get("value", ""))
        if not want or not matches({got}, want[0], approx=True):
            errs.append(f"derived: calc ra {got:g} nhưng value là {x.get('value')}")
        return errs
    src = x.get("source") or {}
    quote = src.get("quote", "")
    if not quote:
        return ["thiếu source.quote (câu trích nguyên văn từ trang đã lưu trong sources/)"]
    text = page_text(slug, src.get("url", ""))
    if text is None:
        return ["chưa tải được trang nguồn: chạy `studio fetch-sources` (trang chặn -> đổi nguồn khác)"]
    if _squash(quote) not in _squash(text):
        return ["source.quote không có nguyên văn trong trang đã lưu (chép đúng từ file sources/*.txt)"]
    allowed = pool(quote, x.get("as_of", ""), src.get("published", ""))
    for vs in values(x.get("value", "")):
        if not matches(vs, allowed, approx=False):
            errs.append(f"value {x.get('value')} không có trong quote")
    for vs in values(claim):
        if not matches(vs, allowed, approx=False):
            errs.append(f"số {sorted(vs)[0]:g} trong claim không có trong quote")
            break
    return errs


def line_numbers_ok(text: str, cited: list[dict], claim_of) -> list[float]:
    """Các số trong câu đọc không khớp số của fact được dẫn. Trả danh sách số sai."""
    allowed: set[float] = set()
    for x in cited:
        allowed |= pool(claim_of(x), x.get("value", ""), x.get("as_of", ""),
                        (x.get("source") or {}).get("quote", ""))
    approx = bool(APPROX.search(text))
    bad = []
    for vs in values(text):
        if vs == {1.0}:                       # "1리터", "1인당", "1kg": đơn vị, không phải số liệu
            continue
        if not matches(vs, allowed, approx):
            bad.append(sorted(vs)[-1])
    return bad


def report(slug: str) -> dict:
    """Tóm tắt kiểm chứng để người xem: fact nào đã khớp nguồn, fact nào chưa."""
    from .checks import claim
    facts = project.load(slug, "facts.json").get("facts", [])
    by_id = {x["id"]: x for x in facts}
    rows = {x["id"]: verify_fact(slug, x, by_id, claim(x)) for x in facts}
    out = {"verified": sorted(k for k, v in rows.items() if not v),
           "failed": {k: v for k, v in rows.items() if v}}
    project.save(slug, "sources/verify.json", out)
    return out


__all__ = ["fetch", "verify_fact", "line_numbers_ok", "values", "report"]


if __name__ == "__main__":  # pragma: no cover
    print(json.dumps(values("3천 원, 1만 2천 명, 26.2kg, 7,114원, 2.5배"), default=list))
