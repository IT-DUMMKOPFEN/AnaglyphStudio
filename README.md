# Anaglyph Studio

**3D-Bilder und -Videos für die Rot-Cyan-Brille – ein Programm von IT-DUMMKÖPFEN.**
Freeware, kostenlos für den privaten Gebrauch. Läuft unter Windows, macOS und Linux.

## Was das Programm kann

- Wandelt **Bilder** (JPG, PNG, BMP, TIFF, WEBP) und **Videos** (MP4, MOV, MKV, AVI) in Anaglyphen-3D um.
- Drei Methoden für normales 2D-Material:
  - **Perspektive** – schnelle Tiefen-Näherung ohne KI
  - **KI-Tiefe (MiDaS)** – echte Tiefenschätzung pro Bild, läuft offline auf dem eigenen Rechner
  - **Klassischer Versatz** – die bekannte Photoshop-/GIMP-Methode (Farbkanal verschieben)
- Vorhandenes 3D-Material: **Side-by-Side**, **Side-by-Side gekreuzt** und **Over/Under**.
- **Tiefe (Versatz)** und **Bildschirmebene** frei einstellbar, Augen tauschen, Ränder automatisch beschneiden.
- Brillen: Rot/Cyan (Farbmodi Halbfarbe, Dubois, Farbe, Optimiert, Graustufen), Rot/Blau, Rot/Grün.
- **Vorschau**: bei Bildern das Bild, bei Videos vier Bilder aus verschiedenen Stellen –
  als 3D, Tiefenkarte oder Original.
- Ausgabe als **MP4, MOV oder MKV** mit H.264, H.265, ProRes (MOV) oder FFV1 verlustfrei (MKV).
- Auflösung **720p, 1080p, 2K (1440p), 4K** oder Original. Videos unter 720p werden auf 720p hochskaliert.
- **Bildrate immer exakt wie die Quelle**, Ton wird übernommen.
- Eingebaute **Hilfe** (Grundlagen, Anleitung, Tipps, Codecs) und **Info**-Fenster.

## Starten (einfachster Weg)

Voraussetzung: **Python 3.10 – 3.13** von <https://www.python.org/downloads/>
(unter Windows bei der Installation „Add python.exe to PATH“ anhaken).

| System  | Start |
|---------|-------|
| Windows | Doppelklick auf `start_windows.bat` |
| macOS   | Doppelklick auf `start_macos.command` (beim ersten Mal: Rechtsklick → Öffnen) |
| Linux   | `./start_linux.sh` im Terminal |

Beim ersten Start wird automatisch eine Python-Umgebung im Ordner `.venv` angelegt und es werden die
Pakete geladen (ca. 300 MB, einmalig). Danach startet das Programm sofort.

**Linux-Hinweis:** Unter Debian/Ubuntu werden ggf. noch benötigt:
`sudo apt install python3-venv libxcb-cursor0`

## Als eigenständiges Programm (ohne Python) bauen

Auf dem jeweiligen System:

```
python -m pip install -r requirements.txt pyinstaller
python build.py
```

Das fertige Programm liegt dann in `dist/` (Windows: `Anaglyph Studio.exe`, macOS: `Anaglyph Studio.app`).

**Alle drei Systeme auf einmal:** Den Ordner in ein GitHub-Repository hochladen und unter
*Actions → „Programm bauen“ → Run workflow* starten. GitHub baut Windows-, macOS- und Linux-Version
und stellt sie als Download bereit (`.github/workflows/build.yml`).

## KI-Tiefe

Beim ersten Auswählen von „KI-Tiefe“ lädt das Programm das Modell **MiDaS v2.1 small** (ca. 65 MB, MIT-Lizenz)
und speichert es im Benutzerordner:

- Windows: `%APPDATA%\IT-DUMMKOEPFEN\Anaglyph Studio\`
- macOS: `~/Library/Application Support/IT-DUMMKOEPFEN/Anaglyph Studio/`
- Linux: `~/.local/share/IT-DUMMKOEPFEN/Anaglyph Studio/`

Ohne Internet: `model-small.onnx` aus dem MiDaS-Release v2_1 (github.com/isl-org/MiDaS) besorgen und im
Programm über „Modelldatei wählen …“ einbinden.

## Projektaufbau

```
main.py                     Startdatei
anaglyph_studio/
  engine.py                 Tiefe, Ansichten, Anaglyphen-Farbmischung (ohne Oberfläche)
  depth_ai.py               KI-Tiefenschätzung (MiDaS / ONNX)
  media.py                  Einlesen, FFmpeg-Kodierung, Ton, Bildrate
  gui/                      Oberfläche (PySide6): Fenster, Vorschau, Hilfe, Info
  assets/                   Icons (PNG, ICO, ICNS)
tools/make_icon.py          erzeugt die Icons neu
build.py                    PyInstaller-Build
```

## Lizenz

Freeware – kostenlos für den privaten Gebrauch. Details siehe `LIZENZ.txt`.
© IT-DUMMKÖPFEN
