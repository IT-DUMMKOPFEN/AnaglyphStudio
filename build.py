"""Erzeugt eine eigenständige Programmversion mit PyInstaller.

Muss auf dem jeweiligen Zielsystem ausgeführt werden
(Windows-Version unter Windows bauen, macOS-Version auf dem Mac, usw.):

    python -m pip install -r requirements.txt pyinstaller
    python build.py

Ergebnis im Ordner dist/:
    Windows: dist/Anaglyph Studio/Anaglyph Studio.exe
    macOS:   dist/Anaglyph Studio.app
    Linux:   dist/Anaglyph Studio/Anaglyph Studio
"""
import os
import sys
from pathlib import Path

import PyInstaller.__main__

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "anaglyph_studio" / "assets"

if sys.platform.startswith("win"):
    icon = ASSETS / "icon.ico"
elif sys.platform == "darwin":
    icon = ASSETS / "icon.icns"
else:
    icon = ASSETS / "icon.png"

args = [
    str(ROOT / "main.py"),
    "--name", "Anaglyph Studio",
    "--windowed",
    "--noconfirm",
    "--clean",
    f"--icon={icon}",
    f"--add-data={ASSETS}{os.pathsep}anaglyph_studio/assets",
    "--collect-all", "imageio_ffmpeg",     # enthält die FFmpeg-Programmdatei
    "--collect-binaries", "onnxruntime",
    "--exclude-module", "tkinter",
    "--exclude-module", "matplotlib",
]
if sys.platform == "darwin":
    args += ["--osx-bundle-identifier", "de.it-dummkoepfen.anaglyphstudio"]

os.chdir(ROOT)
PyInstaller.__main__.run(args)
print("\nFertig – das Programm liegt im Ordner 'dist'.")
