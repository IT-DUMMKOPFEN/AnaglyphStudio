"""Program start: QApplication, design and main window."""
from __future__ import annotations

import os
import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QIcon, QPalette
from PySide6.QtWidgets import QApplication

from .. import APP_NAME, APP_VERSION, PUBLISHER_ASCII
from . import style

ASSETS = Path(__file__).resolve().parent.parent / "assets"


def _dark_palette() -> QPalette:
    p = QPalette()
    c = QColor
    p.setColor(QPalette.ColorRole.Window, c(style.BG))
    p.setColor(QPalette.ColorRole.WindowText, c(style.TEXT))
    p.setColor(QPalette.ColorRole.Base, c(style.SURFACE))
    p.setColor(QPalette.ColorRole.AlternateBase, c(style.SURFACE_2))
    p.setColor(QPalette.ColorRole.ToolTipBase, c(style.SURFACE_2))
    p.setColor(QPalette.ColorRole.ToolTipText, c(style.TEXT))
    p.setColor(QPalette.ColorRole.Text, c(style.TEXT))
    p.setColor(QPalette.ColorRole.Button, c(style.SURFACE_2))
    p.setColor(QPalette.ColorRole.ButtonText, c(style.TEXT))
    p.setColor(QPalette.ColorRole.Highlight, c(style.ACCENT))
    p.setColor(QPalette.ColorRole.HighlightedText, c("#071417"))
    p.setColor(QPalette.ColorRole.Link, c(style.ACCENT))
    p.setColor(QPalette.ColorRole.PlaceholderText, c(style.MUTED))
    for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText):
        p.setColor(QPalette.ColorGroup.Disabled, role, c("#5d6470"))
    return p


def app_icon() -> QIcon:
    icon = QIcon()
    for name in ("icon_256.png", "icon.png"):
        f = ASSETS / name
        if f.is_file():
            icon.addFile(str(f))
    return icon


def run() -> int:
    if sys.platform.startswith("win"):
        try:  # own taskbar icon on Windows
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(f"{PUBLISHER_ASCII}.AnaglyphStudio")
        except Exception:  # noqa: BLE001
            pass
    selftest_dir = None
    if "--selftest" in sys.argv:  # automatic functional test (for the build)
        i = sys.argv.index("--selftest")
        selftest_dir = sys.argv[i + 1] if i + 1 < len(sys.argv) else os.getcwd()
        if sys.platform.startswith("linux"):
            os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setOrganizationName(PUBLISHER_ASCII)
    app.setStyle("Fusion")
    app.setPalette(_dark_palette())
    app.setStyleSheet(style.STYLESHEET + style.arrow_css(str(ASSETS / "chevron_down.png")))
    icon = app_icon()
    app.setWindowIcon(icon)

    if selftest_dir is not None:
        from .selftest import run_selftest
        return run_selftest(app, icon, selftest_dir)

    from .main_window import MainWindow  # import only after QApplication exists
    win = MainWindow(icon)
    win.show()
    # file as start parameter (e.g. "Open with …" or drag & drop onto the program icon)
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    if args and os.path.isfile(args[0]):
        win.open_file(args[0])
    return app.exec()
