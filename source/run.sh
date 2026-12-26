#!/usr/bin/env bash
# Starts the app. The first time, it sets up its own Python packages in .venv (about 700 MB).
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
[ "$(id -u)" -ne 0 ] || { echo "Don't use sudo: run it as yourself."; exit 1; }
if ! .venv/bin/python -c 'import PyQt6.QtWebEngineWidgets' 2>/dev/null; then
  echo "Setting up (first run only)..."
  python3 -m venv .venv
  .venv/bin/python -m pip install -q -r requirements-lock.txt
fi
if [ "${1:-}" = "--install" ]; then exec .venv/bin/python app/updates.py; fi
if [ "${1:-}" = "--add-to-menu" ]; then
  if [ "$(uname)" = Darwin ]; then exec .venv/bin/python app/updates.py --menu; fi
  d="${XDG_DATA_HOME:-$HOME/.local/share}/applications"; mkdir -p "$d"
  printf '[Desktop Entry]\nType=Application\nName=Claude Terminal\nComment=Terminal with AI help\nExec="%s/run.sh"\nIcon=%s/app/icon.svg\nStartupWMClass=Claude Terminal\nCategories=System;TerminalEmulator;\n' "$PWD" "$PWD" > "$d/claude-terminal.desktop"
  echo "Added to your apps menu."; exit 0
fi
exec .venv/bin/python app/main.py "$@"
