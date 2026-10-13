#!/usr/bin/env bash
# Anaglyph Studio – start on macOS (IT-DUMMKÖPFEN)
# Double-click in Finder to start the program.
cd "$(dirname "$0")" || exit 1

PY="$(command -v python3)"
if [ -z "$PY" ]; then
    echo "Python 3 was not found."
    echo "Please install it from https://www.python.org/downloads/ (version 3.10 – 3.13)."
    read -r -p "Press Enter to close …"
    exit 1
fi

if [ ! -x .venv/bin/python ]; then
    echo "Creating Python environment (first start only) …"
    "$PY" -m venv .venv || { read -r -p "Error. Press Enter to close …"; exit 1; }
fi

if [ ! -f .venv/installed.txt ]; then
    echo "Installing required packages (first start only) …"
    .venv/bin/python -m pip install --upgrade pip &&
    .venv/bin/python -m pip install -r requirements.txt &&
    echo ok > .venv/installed.txt || { read -r -p "Package installation failed. Press Enter …"; exit 1; }
fi

.venv/bin/python main.py "$@" &
disown
