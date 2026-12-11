"""Chặn đưa key lên git: .env không được track, và không file nào được gán giá trị cho biến *_KEY / *_TOKEN / *_SECRET.

Chạy: python tools/check_secrets.py  (pre-commit hook và tests đều gọi nó). Thoát 1 nếu thấy vấn đề.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSIGN = re.compile(r"^[ \t]*(?:export[ \t]+)?([A-Z0-9_]*(?:API_KEY|_TOKEN|_SECRET|PASSWORD))[ \t]*=[ \t]*['\"]?([^'\"\s#]+)", re.M)
RAW = re.compile(r"\b(sk-[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{30,}|AKIA[0-9A-Z]{16})\b")


def problems(staged: bool = False) -> list[str]:
    cmd = ["git", "diff", "--cached", "--name-only", "--diff-filter=ACM"] if staged else ["git", "ls-files"]
    files = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    out = []
    for f in files:
        name = Path(f).name
        if name == ".env" or (name.startswith(".env.") and name != ".env.example"):
            out.append(f"{f}: file .env không được đưa lên git")
            continue
        p = ROOT / f
        if not p.is_file() or p.stat().st_size > 2_000_000:
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for m in ASSIGN.finditer(text):
            if not m.group(2).startswith(("os.environ", "$", "<", "…", "...")):
                out.append(f"{f}: {m.group(1)} có giá trị (key phải nằm trong .env)")
        if RAW.search(text):
            out.append(f"{f}: chuỗi trông như key")
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    found = problems(staged="--staged" in sys.argv)
    for line in found:
        print("SECRET?", line)
    sys.exit(1 if found else 0)
