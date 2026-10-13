#!/usr/bin/env bash
# Anaglyph Studio – start on Linux (IT-DUMMKÖPFEN)
cd "$(dirname "$0")" || exit 1

PY="$(command -v python3 || command -v python)"
if [ -z "$PY" ]; then
    echo "Python 3 was not found. Please install it, e.g.:"
    echo "  sudo apt install python3 python3-venv"
    exit 1
fi

if [ ! -x .venv/bin/python ]; then
    echo "Creating Python environment (first start only) …"
    if ! "$PY" -m venv .venv; then
        echo "Error: on Debian/Ubuntu please run 'sudo apt install python3-venv' first."
        exit 1
    fi
fi

if [ ! -f .venv/installed.txt ]; then
    echo "Installing required packages (first start only) …"
    .venv/bin/python -m pip install --upgrade pip &&
    .venv/bin/python -m pip install -r requirements.txt &&
    echo ok > .venv/installed.txt || { echo "Package installation failed."; exit 1; }
fi

exec .venv/bin/python main.py "$@"
