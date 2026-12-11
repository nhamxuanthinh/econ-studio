"""Tách các khối "FILE: <path>" trong báo cáo agent -> ghi analysis.md (chỉ cho phép data/analysis/<yid>/analysis.md)."""
import re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent / "data" / "analysis"
pat = re.compile(r"^(?:=+ FILE: |## FILE: |=== FILE: )(.+?\\data\\analysis\\([\w-]{11})\\analysis\.md)\s*=*\s*$", re.M)
for src in sys.argv[1:]:
    text = Path(src).read_text(encoding="utf-8")
    ms = list(pat.finditer(text))
    for i, m in enumerate(ms):
        body = text[m.end():ms[i + 1].start() if i + 1 < len(ms) else len(text)].strip()
        body = re.sub(r"\n-{3,}\s*$", "", body).strip()
        dst = ROOT / m.group(2) / "analysis.md"
        assert dst.parent.is_dir(), dst
        dst.write_text(body + "\n", encoding="utf-8")
        print(dst.parent.name, len(body), "chars | first:", body.splitlines()[0][:70], "| last:", body.splitlines()[-1][:60])
