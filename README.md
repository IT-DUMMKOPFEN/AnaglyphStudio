# Anaglyph Studio

**3D images and videos for red-cyan glasses, VR headsets and 3D TVs – a program by IT-DUMMKÖPFEN.**
Freeware, free for private use. Runs on Windows, macOS and Linux.

## Download

Ready-to-run programs are available on the [Releases page](../../releases/latest) – no Python installation needed.

| System | File | How to install |
|---|---|---|
| Windows 10/11 | `…-Windows-Setup.exe` | Run the setup (no administrator rights needed) |
| Windows 10/11 (without installing) | `…-Windows-portable.zip` | Unzip, start `Anaglyph Studio.exe` |
| macOS with Apple chip (M1–M4) | `…-macOS-AppleSilicon.dmg` | Open, drag the app into “Applications” |
| macOS with Intel processor | `…-macOS-Intel.dmg` | Open, drag the app into “Applications” |
| Linux (x86-64) | `…-Linux-x86_64.AppImage` | `chmod +x` and start it |
| Linux (x86-64) | `…-Linux-x86_64.tar.gz` | Unpack, start `Anaglyph Studio` in the folder |

**First start on macOS:** the app is not signed by Apple. Try to open it once, then go to
*System Settings → Privacy & Security* and click *Open Anyway* (macOS 14 and older: right-click → *Open*).
**Windows:** unsigned programs show “Windows protected your PC” – click *More info → Run anyway*.

## Features

- Converts **images** (JPG, PNG, BMP, TIFF, WEBP) and **videos** (MP4, MOV, MKV, AVI) into 3D.
- Four methods for regular 2D material:
  - **3D Deep** – AI depth estimation with Depth Anything V2: crisp edges, hair, leaves, thin structures
  - **3D Deep Fast** – smaller AI model (MiDaS), several times faster without a graphics card
  - **3D Smart** – no download: a small built-in depth network (about 4 MB) that learned from 3D Deep
    (distillation on about 12,000 photos) – fast enough for videos, also on computers without a graphics card
  - **Classic offset** – the well-known Photoshop/GIMP method (shifting a color channel)
- Edge-aware view synthesis: object edges stay with the object, stretching moves into the background.
- Existing 3D material: **side-by-side**, **side-by-side crossed** and **over/under**.
- **3D formats:** anaglyph (red-cyan, red-blue, red-green), **side-by-side for VR headsets**,
  **half side-by-side** and **half over/under for 3D TVs**.
- **Depth (offset)** and **screen plane** freely adjustable, swap eyes, automatic edge cropping.
- **3D effect** for all depth methods: depth emphasis (foreground ↔ background), layering (natural ↔ pop-up
  layers), edge softness; for 3D Smart also subject pop-out.
- **Preview** as 3D, depth map or original – four frames of a video or **any position** via slider.
- **Convert only a part** of a video (start and end time).
- **Batch conversion** of many files and folders with the same settings.
- **Presets** for your own settings, **Reset** to the defaults, **light and dark theme**.
- **Acceleration:** graphics card for 3D Deep (DirectML on Windows, Core ML on Mac) and hardware video
  encoders (NVIDIA NVENC, Intel Quick Sync, AMD AMF, Apple VideoToolbox) – each with automatic fallback.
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

## Building

On GitHub, open *Actions → “Build apps” → Run workflow*. GitHub builds Windows, macOS (Apple chip and
Intel) and Linux, tests every finished program automatically (3D Deep, 3D formats, acceleration, batch,
presets, user interface), creates the installers and publishes them as a release
(`.github/workflows/build.yml`).

**Optional Windows signing:** add the repository secrets `WINDOWS_CERT_PFX_BASE64` (the code signing
certificate as base64) and `WINDOWS_CERT_PASSWORD`. The program and the setup are then signed automatically.

Building by hand on one system:

```
python -m pip install -r requirements.txt pyinstaller
python build.py
```

The finished program is then in `dist/`. The Windows installer is built with Inno Setup from
`installer/windows.iss`.

## 3D Deep models

The first time you choose “3D Deep” or “3D Deep Fast”, the program downloads the model once and
stores it in your user folder:

| Method | Model | Size | License | File |
|---|---|---|---|---|
| 3D Deep | Depth Anything V2 Small | approx. 99 MB | Apache 2.0 | `depth_anything_v2_vits.onnx` |
| 3D Deep Fast | MiDaS v2.1 small | approx. 66 MB | MIT | `model-small.onnx` |

- Windows: `%APPDATA%\IT-DUMMKOEPFEN\Anaglyph Studio\`
- macOS: `~/Library/Application Support/IT-DUMMKOEPFEN/Anaglyph Studio/`
- Linux: `~/.local/share/IT-DUMMKOEPFEN/Anaglyph Studio/`

Without internet access, download the files yourself
([Depth Anything V2](https://github.com/fabio-sim/Depth-Anything-ONNX/releases/tag/v2.0.0),
[MiDaS](https://github.com/isl-org/MiDaS/releases/tag/v2_1)) and load them via “Choose model file …”.

## Project structure

```
main.py                     start file
anaglyph_studio/
  engine.py                 depth, views, 3D formats, anaglyph color mixing (no UI)
  depth_ai.py               3D Deep models (ONNX, graphics card with fallback)
  depth_smart.py            3D Smart: built-in depth network, classical depth cues as fallback
  media.py                  reading, FFmpeg encoding, hardware encoders, parts, audio, frame rate
  gui/                      user interface (PySide6): window, preview, batch, help, info, self-test
  assets/                   icons (PNG, ICO, ICNS) and the 3D Smart network (smart_depth.onnx)
installer/                  Windows setup (Inno Setup) and Linux AppImage files
tools/make_icon.py          recreates the icons
tools/train_smart.py        trains the 3D Smart network (workflow “Train 3D Smart model”)
build.py                    PyInstaller build
```

## License

Freeware – free for private use. See `LICENSE.txt` for details.
© IT-DUMMKÖPFEN
