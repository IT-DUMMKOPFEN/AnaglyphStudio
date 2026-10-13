# Anaglyph Studio

**3D images and videos for red-cyan glasses – a program by IT-DUMMKÖPFEN.**
Freeware, free for private use. Runs on Windows, macOS and Linux.

## Download

Ready-to-run programs for Windows, macOS and Linux are available on the
[Releases page](../../releases/latest) – no Python installation needed.

| System | File | How to start |
|---|---|---|
| Windows 10/11 | `AnaglyphStudio-Windows.zip` | Unzip, start `Anaglyph Studio.exe` |
| macOS (Apple Silicon) | `AnaglyphStudio-macOS.zip` | Unzip, move the app to “Applications”, first start via right-click → Open |
| Linux (x86-64) | `AnaglyphStudio-Linux.tar.gz` | Unpack, start `Anaglyph Studio` in the folder |

The programs are not digitally signed. Windows: if you see “Windows protected your PC”, click
*More info → Run anyway*. macOS: right-click the app → *Open*.

## Features

- Converts **images** (JPG, PNG, BMP, TIFF, WEBP) and **videos** (MP4, MOV, MKV, AVI) into anaglyph 3D.
- Three methods for regular 2D material:
  - **Perspective** – fast depth approximation without AI
  - **AI depth (MiDaS)** – real per-frame depth estimation, runs offline on your own computer
  - **Classic offset** – the well-known Photoshop/GIMP method (shifting a color channel)
- Existing 3D material: **side-by-side**, **side-by-side crossed** and **over/under**.
- **Depth (offset)** and **screen plane** freely adjustable, swap eyes, automatic edge cropping.
- Glasses: Red/Cyan (color modes Half-color, Dubois, Color, Optimized, Grayscale), Red/Blue, Red/Green.
- **Preview**: the image itself, or four frames from different points of a video –
  as 3D, depth map or original.
- Output as **MP4, MOV or MKV** with H.264, H.265, ProRes (MOV) or lossless FFV1 (MKV).
- Resolution **720p, 1080p, 2K (1440p), 4K** or original. Videos below 720p are upscaled to 720p.
- **Frame rate always exactly as the source**, audio is kept.
- Built-in **Help** (basics, guide, tips, codecs) and **Info** window.

## Running from source

Requirement: **Python 3.10 – 3.13** from <https://www.python.org/downloads/>
(on Windows, tick “Add python.exe to PATH” during installation).

| System  | Start |
|---------|-------|
| Windows | Double-click `start_windows.bat` |
| macOS   | Double-click `start_macos.command` (first time: right-click → Open) |
| Linux   | Run `./start_linux.sh` in a terminal |

On the first start a Python environment is created automatically in the `.venv` folder and the
required packages are downloaded (approx. 300 MB, once). After that the program starts immediately.

**Linux note:** on Debian/Ubuntu you may also need:
`sudo apt install python3-venv libxcb-cursor0`

## Building standalone programs

On the respective system:

```
python -m pip install -r requirements.txt pyinstaller
python build.py
```

The finished program is then in `dist/` (Windows: `Anaglyph Studio.exe`, macOS: `Anaglyph Studio.app`).

**All three systems at once:** on GitHub, open *Actions → “Build apps” → Run workflow*.
GitHub builds the Windows, macOS and Linux versions, tests each of them automatically
(conversion, AI depth, user interface) and publishes them as a release
(`.github/workflows/build.yml`).

## AI depth

The first time you choose “AI depth”, the program downloads the **MiDaS v2.1 small** model
(approx. 65 MB, MIT license) and stores it in your user folder:

- Windows: `%APPDATA%\IT-DUMMKOEPFEN\Anaglyph Studio\`
- macOS: `~/Library/Application Support/IT-DUMMKOEPFEN/Anaglyph Studio/`
- Linux: `~/.local/share/IT-DUMMKOEPFEN/Anaglyph Studio/`

Without internet access: get `model-small.onnx` from the MiDaS release v2_1 (github.com/isl-org/MiDaS)
and load it in the program via “Choose model file …”.

## Project structure

```
main.py                     start file
anaglyph_studio/
  engine.py                 depth, views, anaglyph color mixing (no UI)
  depth_ai.py               AI depth estimation (MiDaS / ONNX)
  media.py                  reading, FFmpeg encoding, audio, frame rate
  gui/                      user interface (PySide6): window, preview, help, info, self-test
  assets/                   icons (PNG, ICO, ICNS)
tools/make_icon.py          recreates the icons
build.py                    PyInstaller build
```

## License

Freeware – free for private use. See `LICENSE.txt` for details.
© IT-DUMMKÖPFEN
