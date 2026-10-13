"""Automatischer Funktionstest der fertigen Programmversion.

Aufruf:  "Anaglyph Studio" --selftest <ordner>
Erzeugt Testmedien, wandelt sie um, öffnet das Hauptfenster unsichtbar und
speichert Screenshots sowie einen Bericht (selftest.txt) im angegebenen Ordner.
Rückgabewert 0 = alles in Ordnung.
"""
from __future__ import annotations

import os
import platform
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

from PySide6.QtWidgets import QMessageBox

from .. import APP_VERSION, depth_ai, media
from ..engine import Settings


def _wait(app, cond, timeout: float) -> bool:
    t0 = time.time()
    while time.time() - t0 < timeout:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.02)
    app.processEvents()
    return cond()


def run_selftest(app, icon, outdir: str) -> int:
    out = Path(outdir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    report: list[str] = [f"Anaglyph Studio {APP_VERSION} – Selbsttest",
                         f"System: {platform.platform()} / Python {sys.version.split()[0]}"]
    tag = {"win32": "windows", "darwin": "macos"}.get(sys.platform, "linux")
    popups: list[str] = []

    def write():
        (out / f"selftest_{tag}.txt").write_text("\n".join(report) + "\n", encoding="utf-8")

    # Notbremse, falls irgendetwas hängt
    watchdog = threading.Timer(600, lambda: (report.append("ABBRUCH: Zeitüberschreitung"), write(), os._exit(3)))
    watchdog.daemon = True
    watchdog.start()

    # Meldungsfenster würden den Test blockieren -> nur protokollieren
    QMessageBox.critical = staticmethod(lambda *a, **k: popups.append(f"critical: {a[-1]}"))
    QMessageBox.warning = staticmethod(lambda *a, **k: popups.append(f"warning: {a[-1]}"))
    QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)

    try:
        ff = media.ffmpeg_exe()
        report.append(f"FFmpeg: {ff}")
        nw = subprocess.CREATE_NO_WINDOW if sys.platform.startswith("win") else 0
        # --- Testmedien erzeugen
        src_video = out / "test_eingabe.mp4"
        subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y",
                        "-f", "lavfi", "-i", "mandelbrot=size=640x360:rate=30000/1001",
                        "-f", "lavfi", "-i", "sine=frequency=440",
                        "-t", "3", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
                        str(src_video)], check=True, creationflags=nw)
        src_image = out / "test_bild.png"
        frame = media.grab_frame(str(src_video), 2.5)
        media.save_image(str(src_image), frame)
        report.append("Testmedien erzeugt: OK")

        # --- KI-Modell (optional)
        ai = None
        if os.environ.get("ANAGLYPH_SELFTEST_AI") == "1":
            if not depth_ai.model_available():
                depth_ai.download_model()
            ai = depth_ai.MidasDepth()
            report.append("KI-Modell (MiDaS) geladen: OK")

        # --- Video umwandeln
        info = media.probe(str(src_video))
        report.append(f"Eingabe: {info.width}x{info.height}, {info.fps} fps, Ton={info.has_audio}")
        for codec, cont in (("h264", "mp4"), ("h265", "mkv"), ("prores", "mov")):
            dst = out / f"test_3d_{codec}.{cont}"
            s = Settings(resolution="original", container=cont, codec=codec,
                         depth_method="ai" if ai else "perspective")
            warn = media.convert_video(info, str(dst), s, ai=ai)
            res = media.probe(str(dst))
            ok = (res.width, res.height) == (1280, 720) and res.fps == info.fps and res.has_audio
            report.append(f"Video {codec}/{cont}: {res.width}x{res.height}, {res.fps} fps, "
                          f"Ton={res.has_audio} -> {'OK' if ok else 'FEHLER'} {warn}")
            if not ok:
                raise RuntimeError(f"Video-Ausgabe {codec} fehlerhaft")
            dst.unlink(missing_ok=True)
        img_out = out / "test_3d_bild.jpg"
        media.convert_image(media.probe(str(src_image)), str(img_out), Settings(), ai=ai)
        report.append(f"Bild umgewandelt: {'OK' if img_out.is_file() else 'FEHLER'}")

        # --- Oberfläche
        from .dialogs import HelpDialog, InfoDialog
        from .main_window import MainWindow
        win = MainWindow(icon)
        win.resize(1280, 800)
        win.show()
        if ai is not None:
            win.ai = ai

        def ready():
            return (not win.loading and not win.preview_running and not win.preview_timer.isActive()
                    and bool(win.preview.items))

        win.open_file(str(src_image))
        if not _wait(app, ready, 120):
            raise RuntimeError("Bild-Vorschau wurde nicht fertig")
        win.grab().save(str(out / f"screenshot_{tag}_bild.png"))
        report.append("Fenster mit Bild-Vorschau: OK")

        win.open_file(str(src_video))
        if not _wait(app, lambda: ready() and len(win.preview.items) == 4, 120):
            raise RuntimeError("Video-Vorschau wurde nicht fertig")
        if ai is not None:
            win.cb_method.setCurrentIndex(win.cb_method.findData("ai"))
            _wait(app, lambda: False, 0.5)
            _wait(app, ready, 120)
        win.grab().save(str(out / f"screenshot_{tag}_video.png"))
        report.append("Fenster mit Video-Vorschau (4 Bilder): OK")

        for b in win.view_group.buttons():
            if b.property("mode") == "depth":
                b.click()
        _wait(app, lambda: False, 0.3)
        _wait(app, ready, 120)
        win.grab().save(str(out / f"screenshot_{tag}_tiefenkarte.png"))

        for name, dlg in (("hilfe", HelpDialog(win)), ("info", InfoDialog(icon, win))):
            dlg.show()
            _wait(app, lambda: False, 0.3)
            dlg.grab().save(str(out / f"screenshot_{tag}_{name}.png"))
            dlg.close()
        report.append("Hilfe- und Info-Fenster: OK")
        win.close()

        if popups:
            report.append("Meldungen: " + " | ".join(popups))
            raise RuntimeError("Es wurden Fehlermeldungen angezeigt")
        report.append("ERGEBNIS: OK")
        write()
        return 0
    except Exception:  # noqa: BLE001
        report.append("FEHLER:\n" + traceback.format_exc())
        if popups:
            report.append("Meldungen: " + " | ".join(popups))
        report.append("ERGEBNIS: FEHLER")
        write()
        return 1
    finally:
        watchdog.cancel()
        for f in ("test_eingabe.mp4",):
            try:
                (out / f).unlink()
            except OSError:
                pass
