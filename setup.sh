#!/usr/bin/env sh
# macOS / Linux / Git Bash: kiểm tra mọi thứ, thiếu thì tự cài.  ./setup.sh [--check] [--no-capcut]
cd "$(dirname "$0")" && exec "$(command -v python3 || command -v python)" tools/setup.py "$@"
