#!/usr/bin/env bash
# Anaglyph Studio – Start unter Linux (IT-DUMMKÖPFEN)
cd "$(dirname "$0")" || exit 1

PY="$(command -v python3 || command -v python)"
if [ -z "$PY" ]; then
    echo "Python 3 wurde nicht gefunden. Bitte installieren, z.B.:"
    echo "  sudo apt install python3 python3-venv"
    exit 1
fi

if [ ! -x .venv/bin/python ]; then
    echo "Erstelle Python-Umgebung (nur beim ersten Start) …"
    if ! "$PY" -m venv .venv; then
        echo "Fehler: Unter Debian/Ubuntu bitte zuerst 'sudo apt install python3-venv' ausführen."
        exit 1
    fi
fi

if [ ! -f .venv/installed.txt ]; then
    echo "Installiere benötigte Pakete (nur beim ersten Start) …"
    .venv/bin/python -m pip install --upgrade pip &&
    .venv/bin/python -m pip install -r requirements.txt &&
    echo ok > .venv/installed.txt || { echo "Paketinstallation fehlgeschlagen."; exit 1; }
fi

exec .venv/bin/python main.py "$@"
