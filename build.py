"""Creates a standalone program build with PyInstaller.

Must be run on the respective target system
(build the Windows version on Windows, the macOS version on a Mac, etc.):

    python -m pip install -r requirements.txt pyinstaller
    python build.py

Result in the dist/ folder:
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
    "--collect-all", "imageio_ffmpeg",     # contains the FFmpeg executable
    "--collect-binaries", "onnxruntime",
    "--exclude-module", "tkinter",
    "--exclude-module", "matplotlib",
]
if sys.platform == "darwin":
    args += ["--osx-bundle-identifier", "de.it-dummkoepfen.anaglyphstudio"]

os.chdir(ROOT)
PyInstaller.__main__.run(args)
print("\nDone – the program is in the 'dist' folder.")
