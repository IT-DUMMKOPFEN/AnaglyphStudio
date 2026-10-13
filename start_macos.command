#!/usr/bin/env bash
# Anaglyph Studio – Start unter macOS (IT-DUMMKÖPFEN)
# Doppelklick im Finder startet das Programm.
cd "$(dirname "$0")" || exit 1

PY="$(command -v python3)"
if [ -z "$PY" ]; then
    echo "Python 3 wurde nicht gefunden."
    echo "Bitte von https://www.python.org/downloads/ installieren (Version 3.10 – 3.13)."
    read -r -p "Enter zum Schließen …"
    exit 1
fi

if [ ! -x .venv/bin/python ]; then
    echo "Erstelle Python-Umgebung (nur beim ersten Start) …"
    "$PY" -m venv .venv || { read -r -p "Fehler. Enter zum Schließen …"; exit 1; }
fi

if [ ! -f .venv/installed.txt ]; then
    echo "Installiere benötigte Pakete (nur beim ersten Start) …"
    .venv/bin/python -m pip install --upgrade pip &&
    .venv/bin/python -m pip install -r requirements.txt &&
    echo ok > .venv/installed.txt || { read -r -p "Paketinstallation fehlgeschlagen. Enter …"; exit 1; }
fi

.venv/bin/python main.py "$@" &
disown
