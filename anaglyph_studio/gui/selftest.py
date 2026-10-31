"""Automatic functional test of the finished program build.

Usage:  "Anaglyph Studio" --selftest <folder>
Creates test media, converts them in all variants, opens the main window and saves
screenshots plus a report (selftest_<os>.txt) in the given folder.
Exit code 0 = everything OK.
"""
from __future__ import annotations

import json
import os

import numpy as np
import platform
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

from PySide6.QtCore import QTime
from PySide6.QtWidgets import QInputDialog, QMessageBox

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
    report: list[str] = [f"Anaglyph Studio {APP_VERSION} – self-test",
                         f"System: {platform.platform()} / {platform.machine()} / Python {sys.version.split()[0]}"]
    tag = os.environ.get("ANAGLYPH_SELFTEST_TAG") or \
        {"win32": "windows", "darwin": "macos"}.get(sys.platform, "linux")
    popups: list[str] = []

    def write():
        (out / f"selftest_{tag}.txt").write_text("\n".join(report) + "\n", encoding="utf-8")

    def check(ok: bool, text: str):
        report.append(f"{text}: {'OK' if ok else 'ERROR'}")
        write()
        if not ok:
            raise RuntimeError(text)

    # emergency brake in case anything hangs
    watchdog = threading.Timer(1500, lambda: (report.append("ABORTED: timeout"), write(), os._exit(3)))
    watchdog.daemon = True
    watchdog.start()

    # message boxes would block the test -> only log them
    QMessageBox.critical = staticmethod(lambda *a, **k: popups.append(f"critical: {a[-1]}"))
    QMessageBox.warning = staticmethod(lambda *a, **k: popups.append(f"warning: {a[-1]}"))
    QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)

    try:
        ff = media.ffmpeg_exe()
        report.append(f"FFmpeg: {ff}")
        nw = subprocess.CREATE_NO_WINDOW if sys.platform.startswith("win") else 0
        # --- create test media
        src_video = out / "test_input.mp4"
        subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y",
                        "-f", "lavfi", "-i", "mandelbrot=size=640x360:rate=30000/1001",
                        "-f", "lavfi", "-i", "sine=frequency=440",
                        "-t", "2", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
                        str(src_video)], check=True, creationflags=nw)
        src_image = out / "test_image.png"
        media.save_image(str(src_image), media.grab_frame(str(src_video), 1.5))
        report.append("Test media created: OK")

        # --- acceleration
        gpu = depth_ai.gpu_backend()
        encs = media.detect_hw_encoders()
        report.append(f"Graphics card backend: {gpu or 'none'}")
        report.append("Hardware encoders: " + (", ".join(f"{k}={v[0]}" for k, v in encs.items()) or "none"))

        # --- 3D Deep models
        models = {}
        if os.environ.get("ANAGLYPH_SELFTEST_AI") == "1":
            for key in ("ai", "ai_fast"):
                t0 = time.time()
                if not depth_ai.model_available(key):
                    depth_ai.download_model(key)
                m = depth_ai.DepthModel(key, use_gpu=True)
                models[key] = m
                img = media.load_image(str(src_image))
                t1 = time.time()
                for _ in range(3):
                    m.estimate(img)
                report.append(f"Model {m.name}: loaded in {t1 - t0:.1f} s on {m.device}, "
                              f"{(time.time() - t1) / 3 * 1000:.0f} ms per frame: OK")
        write()

        # --- convert videos
        info = media.probe(str(src_video))
        report.append(f"Input: {info.width}x{info.height}, {info.fps} fps, audio={info.has_audio}")
        cases = [  # codec, container, method, layout, expected size, trim
            ("h264", "mp4", "ai", "anaglyph", (1280, 720), None),
            ("h265", "mkv", "ai_fast", "sbs", (2560, 720), None),
            ("prores", "mov", "smart", "hsbs", (1280, 720), None),
            ("h264", "mkv", "smart", "hou", (1280, 720), (0.5, 1.5)),
        ]
        for codec, cont, method, layout, size, trim in cases:
            ai = models.get(method)
            if method in ("ai", "ai_fast") and ai is None:
                method = "smart"
            dst = out / f"test_3d_{codec}_{layout}.{cont}"
            s = Settings(resolution="original", container=cont, codec=codec, depth_method=method,
                         output_layout=layout)
            t0 = time.time()
            warn = media.convert_video(info, str(dst), s, ai=ai,
                                       start=trim[0] if trim else None, end=trim[1] if trim else None)
            res = media.probe(str(dst))
            want_dur = (trim[1] - trim[0]) if trim else info.duration
            enc = media.hw_encoder_for(s, size)
            ok = ((res.width, res.height) == size and res.fps == info.fps and res.has_audio
                  and abs(res.duration - want_dur) < 0.15)
            report.append(f"Video {codec}/{cont} {method} {layout}{' trimmed' if trim else ''}: "
                          f"{res.width}x{res.height}, {res.fps} fps, {res.duration:.2f} s, audio={res.has_audio}, "
                          f"encoder={enc[0] if enc else 'software'}, {time.time() - t0:.1f} s"
                          f"{' – ' + warn if warn else ''} -> {'OK' if ok else 'ERROR'}")
            write()
            if not ok:
                raise RuntimeError(f"Video output {codec}/{layout} is faulty")
            dst.unlink(missing_ok=True)
        # --- 3D Smart and the 3D effect settings on a still image
        from ..engine import FrameProcessor
        still = media.load_image(str(src_image))
        base = FrameProcessor(Settings(depth_method="smart"), (still.shape[1], still.shape[0]))
        t0 = time.time()
        raw = base.raw_depth(still)
        t_smart = (time.time() - t0) * 1000
        d0 = base.finish_depth(raw)
        from .. import depth_smart
        net = depth_smart.smart_net()
        check(net is not None, "Built-in 3D Smart network loaded")
        diffs = []
        for kw in (dict(emphasis=80), dict(layering=80), dict(softness=90), dict(subject=100)):
            p = FrameProcessor(Settings(depth_method="smart", **kw), (still.shape[1], still.shape[0]))
            diffs.append(float(np.abs(p.finish_depth(p.raw_depth(still)) - d0).mean()))
        check(raw is not None and all(x > 0.002 for x in diffs),
              f"3D Smart depth ({t_smart:.0f} ms) and effect settings change the depth "
              f"({', '.join(f'{x:.3f}' for x in diffs)})")
        img_out = out / "test_3d_image.jpg"
        media.convert_image(media.probe(str(src_image)), str(img_out), Settings(depth_method="ai"),
                            ai=models.get("ai"))
        check(img_out.is_file(), "Image converted")

        # --- batch conversion (worker without window)
        from .workers import BatchWorker
        bdir = out / "batch"
        results = []
        bw = BatchWorker([str(src_video), str(src_image)], str(bdir), Settings(resolution="720p"), None, False)
        bw.file_done.connect(lambda r, st, msg: results.append(st))
        bw.run()
        check(results == ["ok", "ok"] and len(list(bdir.glob("*_3D.*"))) == 2, "Batch conversion of 2 files")

        # --- user interface
        from . import style
        from .batch_dialog import BatchDialog
        from .dialogs import HelpDialog, InfoDialog
        from .main_window import MainWindow
        win = MainWindow(icon)
        win.resize(1280, 820)
        win.show()
        win.ai_models.update(models)
        _wait(app, lambda: win.hw_checked, 60)

        def ready():
            return (not win.loading and not win.preview_running and not win.preview_timer.isActive()
                    and not win.scrub_timer.isActive() and bool(win.preview.items))

        def shot(name, widget=None):
            _wait(app, lambda: False, 0.4)
            (widget or win).grab().save(str(out / f"screenshot_{tag}_{name}.png"))

        win.open_file(str(src_image))
        check(_wait(app, ready, 180), "Window with image preview")
        win.open_file(str(src_video))
        _wait(app, lambda: ready() and len(win.preview.items) == 4, 180)
        need = win.sidebar_inner.minimumSizeHint().width()
        have = win.sidebar_inner.parentWidget().width()
        check(need <= have, f"Sidebar fits without cutting off ({need} <= {have} px)")
        win.open_file(str(src_image))
        _wait(app, lambda: ready() and len(win.preview.items) == 1, 180)
        shot("image")

        win.open_file(str(src_video))
        check(_wait(app, lambda: ready() and len(win.preview.items) == 4, 180), "Window with video preview (4 frames)")
        if models:
            win.cb_method.setCurrentIndex(win.cb_method.findData("ai"))
            _wait(app, lambda: False, 0.5)
            _wait(app, ready, 300)
        shot("video")

        for b in win.view_group.buttons():
            if b.property("mode") == "depth":
                b.click()
        _wait(app, lambda: False, 0.3)
        _wait(app, ready, 300)
        shot("depthmap")
        for b in win.view_group.buttons():
            if b.property("mode") == "anaglyph":
                b.click()
        _wait(app, lambda: False, 0.3)
        _wait(app, ready, 300)

        # 3D Smart with the 3D effect card and the depth map
        win.cb_method.setCurrentIndex(win.cb_method.findData("smart"))
        win.sl_layering.setValue(40)
        for b in win.view_group.buttons():
            if b.property("mode") == "depth":
                b.click()
        _wait(app, lambda: False, 0.4)
        _wait(app, ready, 300)
        check(win.sl_subject.isVisible() and not win.cb_scene.isVisible(),
              "3D Smart shows the subject setting (scene only without the network)")
        win.sidebar_inner.parentWidget().parentWidget().verticalScrollBar().setValue(
            win.effect_card.y() - 10)
        shot("smart_depthmap")
        win.sl_layering.setValue(0)
        for b in win.view_group.buttons():
            if b.property("mode") == "anaglyph":
                b.click()
        _wait(app, lambda: False, 0.3)
        _wait(app, ready, 300)
        win.sidebar_inner.parentWidget().parentWidget().verticalScrollBar().setValue(0)
        if models:
            win.cb_method.setCurrentIndex(win.cb_method.findData("ai"))
            _wait(app, lambda: False, 0.4)
            _wait(app, ready, 300)

        # free preview position
        win.sl_pos.setValue(12)
        check(_wait(app, lambda: ready() and win.preview_mode == "single" and len(win.preview.items) == 1, 120),
              "Free preview position (single frame)")
        shot("position")
        win._show_overview()
        _wait(app, ready, 300)

        # part of the video
        win.chk_trim.setChecked(True)
        win.te_start.setTime(QTime(0, 0, 0))
        win.te_end.setTime(QTime(0, 0, 1))
        _wait(app, lambda: False, 0.8)
        _wait(app, ready, 300)
        a, b = win._trim_range()
        check(a == 0.0 and b == 1.0 and "Part:" in win.lbl_output.text(), "Part of the video in the window")
        win.chk_trim.setChecked(False)

        # 3D formats
        win.cb_layout.setCurrentIndex(win.cb_layout.findData("sbs"))
        _wait(app, lambda: False, 0.3)
        _wait(app, ready, 300)
        check(win.preview.items[0][0].width() > 2 * win.preview.items[0][0].height(), "Side-by-side preview")
        shot("sbs")

        for name, dlg in (("help", HelpDialog(win)), ("info", InfoDialog(icon, win))):
            dlg.show()
            shot(name, dlg)
            dlg.close()
        report.append("Help and Info windows: OK")

        dlg = BatchDialog(win, win.store)
        dlg._add_paths([str(src_video), str(src_image)])
        dlg.show()
        shot("batch", dlg)
        dlg.close()
        report.append("Batch window: OK")

        # presets
        QInputDialog.getText = staticmethod(lambda *a, **k: ("Selftest preset", True))
        win.sl_strength.setValue(44)
        win.save_preset()
        win.reset_settings()
        win.load_preset("Selftest preset")
        _wait(app, lambda: False, 0.3)
        ok = win.sl_strength.value() == 44 and win.cb_layout.currentData() == "sbs"
        win.delete_preset("Selftest preset")
        check(ok and "Selftest preset" not in json.loads(win.store.value("presets", "{}")), "Presets save/load/delete")

        # reset
        win.sl_plane.setValue(-50)
        win.chk_swap.setChecked(True)
        win.cb_res.setCurrentIndex(win.cb_res.findData("4k"))
        win.reset_settings()
        _wait(app, lambda: False, 0.3)
        d, cur = Settings(), win.current_settings()
        check((cur.strength, cur.plane, cur.swap_eyes, cur.resolution, cur.container, cur.codec,
               cur.output_layout) == (d.strength, d.plane, d.swap_eyes, d.resolution, d.container, d.codec,
                                      d.output_layout), "Reset to defaults")

        # light theme
        if models:
            win.cb_method.setCurrentIndex(win.cb_method.findData("ai"))
        _wait(app, lambda: False, 0.3)
        _wait(app, ready, 300)
        if style.current != "light":
            win.toggle_theme()
        shot("light")
        dlg = HelpDialog(win)
        dlg.show()
        shot("help_light", dlg)
        dlg.close()
        win.toggle_theme()
        check(style.current == "dark", "Theme switch light/dark")
        win.close()

        if popups:
            report.append("Messages: " + " | ".join(popups))
            raise RuntimeError("Error messages were shown")
        report.append("RESULT: OK")
        write()
        return 0
    except Exception:  # noqa: BLE001
        report.append("ERROR:\n" + traceback.format_exc())
        if popups:
            report.append("Messages: " + " | ".join(popups))
        report.append("RESULT: ERROR")
        write()
        return 1
    finally:
        watchdog.cancel()
        for f in ("test_input.mp4",):
            try:
                (out / f).unlink()
            except OSError:
                pass
