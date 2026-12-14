"""Cài / kiểm tra mọi thứ econ-studio cần trên một máy mới. Chạy lại bao nhiêu lần cũng được: cái gì có rồi thì bỏ qua.

    python tools/setup.py            # kiểm tra, thiếu thì tự cài
    python tools/setup.py --check    # chỉ kiểm tra, không cài gì
    python tools/setup.py --capcut   # thêm CapCut desktop + CapCut MCP (tuỳ chọn)

Các bước: Python, ffmpeg/ffprobe, Node.js, Git, .venv + thư viện, trình duyệt cho Playwright, .env (khoá API),
git hook chặn lộ khoá, nhạc nền, rồi `studio doctor`. CapCut desktop + CapCut MCP (VectCutAPI) đăng ký vào Claude Code
chỉ cài khi thêm `--capcut` (chủ máy tự quyết).
Trên Windows dùng winget để cài phần mềm hệ thống; macOS dùng brew; Linux in lệnh apt để tự chạy.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WIN = platform.system() == "Windows"
MAC = platform.system() == "Darwin"
VENV_PY = ROOT / ".venv" / ("Scripts/python.exe" if WIN else "bin/python")

# CapCut MCP: VectCutAPI, ghim đúng bản đã đọc kiểm tra mã (2026-12-12). Đổi bản thì đọc lại mã trước khi đổi.
VECTCUT_REPO = "https://github.com/sun-guannan/VectCutAPI.git"
VECTCUT_COMMIT = "7a49974"
VECTCUT_DIR = ROOT / "vendor" / "VectCutAPI"
VECTCUT_PY = VECTCUT_DIR / "venv-mcp" / ("Scripts/python.exe" if WIN else "bin/python")

UTF8 = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}   # pip trên Windows đọc file theo cp1252
results: list[tuple[str, str, str]] = []                                # (mục, trạng thái, ghi chú)


def ok(name, note=""):
    results.append((name, "OK", note)); print(f"  [OK]    {name} {note}")


def fixed(name, note=""):
    results.append((name, "ĐÃ CÀI", note)); print(f"  [CÀI]   {name} {note}")


def missing(name, note=""):
    results.append((name, "THIẾU", note)); print(f"  [THIẾU]  {name} {note}")


def run(cmd, **kw) -> subprocess.CompletedProcess:
    print("    $", " ".join(str(c) for c in cmd))
    return subprocess.run([str(c) for c in cmd], env=kw.pop("env", UTF8), **kw)


def refresh_path() -> None:
    """winget cài xong thì PATH của tiến trình này chưa có: đọc lại PATH từ registry (Windows)."""
    if not WIN:
        return
    try:
        import winreg
        parts = []
        for hive, key in ((winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
                          (winreg.HKEY_CURRENT_USER, "Environment")):
            with winreg.OpenKey(hive, key) as k:
                parts.append(os.path.expandvars(winreg.QueryValueEx(k, "Path")[0]))
        os.environ["PATH"] = os.pathsep.join(parts + [os.environ.get("PATH", "")])
        # gói ffmpeg của winget nằm trong Links
        links = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Links"
        if links.is_dir():
            os.environ["PATH"] += os.pathsep + str(links)
    except OSError:
        pass
    UTF8["PATH"] = os.environ["PATH"]


def sys_install(name: str, winget_id: str, brew: str, apt: str, check: bool) -> bool:
    if check:
        return False
    if WIN and shutil.which("winget"):
        r = run(["winget", "install", "-e", "--id", winget_id, "--accept-source-agreements",
                 "--accept-package-agreements", "--silent"])
        refresh_path()
        return r.returncode == 0
    if MAC and shutil.which("brew"):
        return run(["brew", "install", *brew.split()]).returncode == 0
    print(f"    tự cài {name}: sudo apt install {apt}")
    return False


def need_tool(name, exe, winget_id, brew, apt, check) -> bool:
    if shutil.which(exe):
        ok(name, shutil.which(exe)); return True
    if sys_install(name, winget_id, brew, apt, check) and shutil.which(exe):
        fixed(name, shutil.which(exe)); return True
    missing(name, f"(winget {winget_id} / brew {brew} / apt {apt}) - cài xong mở terminal mới rồi chạy lại")
    return False


def step_python():
    v = sys.version_info
    if v >= (3, 11):
        ok("Python", f"{v.major}.{v.minor}.{v.micro}")
    else:
        missing("Python", f"{v.major}.{v.minor} - cần 3.11+ (khuyên 3.12): winget install Python.Python.3.12")


def step_venv(check: bool):
    if not VENV_PY.is_file():
        if check:
            missing(".venv", "chưa có"); return
        run([sys.executable, "-m", "venv", ROOT / ".venv"], check=True)
    probe = subprocess.run([VENV_PY, "-c", "import playwright, httpx, PIL, numpy, markdown, yt_dlp, rembg"],
                           capture_output=True, env=UTF8)
    if probe.returncode == 0:
        ok(".venv + thư viện"); return
    if check:
        missing(".venv + thư viện", "thiếu thư viện trong requirements.txt"); return
    run([VENV_PY, "-m", "pip", "install", "-q", "--upgrade", "pip"])
    r = run([VENV_PY, "-m", "pip", "install", "-q", "-r", ROOT / "requirements.txt"])
    (fixed if r.returncode == 0 else missing)(".venv + thư viện", "" if r.returncode == 0 else "pip lỗi, xem log ở trên")


def step_browser(check: bool):
    if not VENV_PY.is_file():
        return
    code = ("from playwright.sync_api import sync_playwright\n"
            "with sync_playwright() as p:\n"
            "    try: b = p.chromium.launch(channel='chrome')\n"
            "    except Exception: b = p.chromium.launch()\n"
            "    b.close()")
    if subprocess.run([VENV_PY, "-c", code], capture_output=True, env=UTF8).returncode == 0:
        ok("trình duyệt (Playwright)"); return
    if check:
        missing("trình duyệt (Playwright)", "chạy: .venv python -m playwright install chromium"); return
    r = run([VENV_PY, "-m", "playwright", "install", "chromium"])
    (fixed if r.returncode == 0 else missing)("trình duyệt (Playwright)")


def step_env():
    env, ex = ROOT / ".env", ROOT / ".env.example"
    if not env.is_file():
        shutil.copy(ex, env)
        fixed(".env", "tạo từ .env.example - điền khoá vào")
    have = {}
    for line in env.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, _, v = line.partition("=")
            have[k.strip()] = v.strip()
    need = ["AI33_API_KEY", "STUDIO_VOICE_ID_KO", "PEXELS_API_KEY", "PIXABAY_API_KEY"]
    empty = [k for k in need if not have.get(k)]
    if empty:
        missing(".env khoá API", "chưa điền: " + ", ".join(empty) + " (chép từ máy cũ, KHÔNG đưa lên git)")
    else:
        ok(".env khoá API")


def step_hooks(check: bool):
    cur = subprocess.run(["git", "-C", ROOT, "config", "core.hooksPath"], capture_output=True, text=True).stdout.strip()
    if cur == "tools/hooks":
        ok("git hook chặn lộ khoá"); return
    if check:
        missing("git hook chặn lộ khoá", "git config core.hooksPath tools/hooks"); return
    run(["git", "-C", ROOT, "config", "core.hooksPath", "tools/hooks"])
    fixed("git hook chặn lộ khoá")


def step_music():
    d = ROOT / "data" / "music"
    d.mkdir(parents=True, exist_ok=True)
    n = sum(1 for p in d.iterdir() if p.suffix.lower() in {".mp3", ".wav", ".m4a", ".ogg", ".flac", ".aac"})
    if n:
        ok("nhạc nền", f"{n} bài")
    else:
        missing("nhạc nền", f"(không bắt buộc) tải từ YouTube Studio > Thư viện âm thanh vào {d}")


def capcut_desktop() -> Path | None:
    if WIN:
        p = Path(os.environ.get("LOCALAPPDATA", "")) / "CapCut"
        return p if (p / "Apps").is_dir() else None
    if MAC:
        p = Path("/Applications/CapCut.app")
        return p if p.exists() else None
    return None


def step_capcut(check: bool):
    # 1. CapCut desktop
    if capcut_desktop():
        ok("CapCut desktop")
    elif (WIN or MAC) and sys_install("CapCut", "ByteDance.CapCut", "--cask capcut", "-", check) and capcut_desktop():
        fixed("CapCut desktop")
    else:
        missing("CapCut desktop", "tải bản desktop ở https://www.capcut.com/download")

    # 2. mã nguồn VectCutAPI (ghim commit)
    if not (VECTCUT_DIR / "mcp_server.py").is_file():
        if check:
            missing("CapCut MCP (VectCutAPI)", "chưa tải"); return
        VECTCUT_DIR.parent.mkdir(parents=True, exist_ok=True)
        run(["git", "clone", VECTCUT_REPO, VECTCUT_DIR], check=True)
    head = subprocess.run(["git", "-C", VECTCUT_DIR, "rev-parse", "--short=7", "HEAD"], capture_output=True, text=True).stdout.strip()
    if head != VECTCUT_COMMIT and not check:
        run(["git", "-C", VECTCUT_DIR, "fetch", "--depth", "50", "origin"])
        run(["git", "-C", VECTCUT_DIR, "checkout", "-q", VECTCUT_COMMIT])
    # chỉ lưu nháp trên máy, không tải lên dịch vụ của họ
    cfg = VECTCUT_DIR / "config.json"
    if not cfg.is_file() and not check:
        cfg.write_text(json.dumps({"draft_profile": "capcut_legacy", "is_capcut_env": True, "port": 9001,
                                   "is_upload_draft": False}, indent=2), encoding="utf-8")

    # 3. venv riêng + thư viện
    if not VECTCUT_PY.is_file():
        if check:
            missing("CapCut MCP venv", "chưa có"); return
        run([sys.executable, "-m", "venv", VECTCUT_DIR / "venv-mcp"], check=True)
    if subprocess.run([VECTCUT_PY, "-c", "import mcp, flask, json5"], capture_output=True, env=UTF8).returncode != 0:
        if check:
            missing("CapCut MCP thư viện"); return
        run([VECTCUT_PY, "-m", "pip", "install", "-q", "-r", VECTCUT_DIR / "requirements.txt",
             "-r", VECTCUT_DIR / "requirements-mcp.txt"])

    # 4. chạy thử: server phải trả danh sách công cụ
    msgs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05",
             "capabilities": {}, "clientInfo": {"name": "econ-studio-setup", "version": "1"}}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}]
    try:
        r = subprocess.run([VECTCUT_PY, VECTCUT_DIR / "mcp_server.py"], input="\n".join(json.dumps(m) for m in msgs) + "\n",
                           capture_output=True, text=True, timeout=60, cwd=VECTCUT_DIR,
                           env={**UTF8, "PYTHONPATH": str(VECTCUT_DIR)}, encoding="utf-8", errors="replace")
        tools = [t["name"] for line in r.stdout.splitlines() if '"tools"' in line
                 for t in json.loads(line).get("result", {}).get("tools", [])]
    except (subprocess.TimeoutExpired, json.JSONDecodeError):
        tools = []
    if tools:
        ok("CapCut MCP server", f"{len(tools)} công cụ: {', '.join(tools)}")
    else:
        missing("CapCut MCP server", "không trả danh sách công cụ - chạy tay mcp_server.py xem lỗi"); return

    # 5. đăng ký vào Claude Code (phạm vi user: dùng được ở mọi thư mục)
    claude = shutil.which("claude")
    if not claude:
        missing("CapCut MCP trong Claude Code", "chưa có lệnh claude - cài Claude Code rồi chạy lại"); return
    got = subprocess.run([claude, "mcp", "get", "capcut"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    here = VECTCUT_DIR.as_posix().lower()
    if got.returncode == 0 and here in got.stdout.replace("\\", "/").lower():
        ok("CapCut MCP trong Claude Code", "(tên 'capcut')"); return
    if check:
        missing("CapCut MCP trong Claude Code", "chưa đăng ký" if got.returncode else "đang trỏ tới bản khác"); return
    if got.returncode == 0:                       # đăng ký cũ trỏ tới chỗ khác: trỏ lại về bản trong repo
        run([claude, "mcp", "remove", "capcut", "-s", "user"])
    r = run([claude, "mcp", "add", "capcut", "--scope", "user", "-e", f"PYTHONPATH={VECTCUT_DIR}", "-e", "PYTHONUTF8=1",
             "--", VECTCUT_PY, VECTCUT_DIR / "mcp_server.py"])
    (fixed if r.returncode == 0 else missing)("CapCut MCP trong Claude Code",
                                              "- khởi động lại Claude Code để thấy công cụ" if r.returncode == 0 else "")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="chỉ kiểm tra, không cài")
    ap.add_argument("--capcut", action="store_true", help="cài/kiểm tra thêm CapCut desktop + CapCut MCP (tuỳ chọn)")
    a = ap.parse_args()
    os.chdir(ROOT)
    refresh_path()
    print(f"econ-studio setup ({'chỉ kiểm tra' if a.check else 'kiểm tra + tự cài'}) - {ROOT}\n")
    step_python()
    need_tool("Git", "git", "Git.Git", "git", "git", a.check)
    need_tool("ffmpeg", "ffmpeg", "Gyan.FFmpeg", "ffmpeg", "ffmpeg", a.check)
    need_tool("ffprobe", "ffprobe", "Gyan.FFmpeg", "ffmpeg", "ffmpeg", a.check)
    need_tool("Node.js", "node", "OpenJS.NodeJS.LTS", "node", "nodejs", a.check)
    step_venv(a.check)
    step_browser(a.check)
    step_env()
    step_hooks(a.check)
    step_music()
    if a.capcut:
        step_capcut(a.check)
    else:
        print("  [BỎ QUA] CapCut / CapCut MCP (tuỳ chọn, thêm --capcut nếu muốn cài)")
    if VENV_PY.is_file():
        print("\nstudio doctor:")
        subprocess.run([VENV_PY, "-m", "studio", "doctor"], env=UTF8)
    bad = [r for r in results if r[1] == "THIẾU"]
    print(f"\nKết quả: {sum(r[1] == 'OK' for r in results)} OK, {sum(r[1] == 'ĐÃ CÀI' for r in results)} vừa cài, {len(bad)} còn thiếu")
    for n, _, note in bad:
        print(f"  - {n}: {note}")
    return 1 if any(n not in ("nhạc nền", ".env khoá API") for n, _, _ in bad) else 0


if __name__ == "__main__":
    sys.exit(main())
