"""Hilfe- und Info-Fenster."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QTabWidget,
                               QTextBrowser, QVBoxLayout)

from .. import APP_NAME
from . import texts
from .style import HTML_CSS


def _browser(html: str) -> QTextBrowser:
    b = QTextBrowser()
    b.setOpenExternalLinks(True)
    b.setHtml(HTML_CSS + html)
    return b


class HelpDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Hilfe – {APP_NAME}")
        self.resize(860, 660)
        self.setMinimumSize(560, 420)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 12)
        tabs = QTabWidget()
        tabs.addTab(_browser(texts.HELP_BASICS), "Grundlagen 3D")
        tabs.addTab(_browser(texts.HELP_PROGRAM), "Programm-Anleitung")
        tabs.addTab(_browser(texts.HELP_TIPS), "Tipps && Probleme")
        tabs.addTab(_browser(texts.HELP_CODECS), "Codecs && Formate")
        lay.addWidget(tabs, 1)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        bb.rejected.connect(self.reject)
        bb.button(QDialogButtonBox.StandardButton.Close).setText("Schließen")
        lay.addWidget(bb)


class InfoDialog(QDialog):
    def __init__(self, icon: QIcon, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Info – {APP_NAME}")
        self.resize(640, 620)
        self.setMinimumSize(480, 420)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 20, 20, 12)
        lay.setSpacing(14)

        head = QHBoxLayout()
        head.setSpacing(16)
        ic = QLabel()
        ic.setPixmap(icon.pixmap(80, 80))
        ic.setFixedSize(80, 80)
        head.addWidget(ic, 0, Qt.AlignmentFlag.AlignTop)
        col = QVBoxLayout()
        col.setSpacing(4)
        title = QLabel(APP_NAME)
        title.setStyleSheet("font-size: 20px; font-weight: 600;")
        sub = QLabel(texts.ABOUT_LINE)
        sub.setObjectName("InfoText")
        free = QLabel("Freeware · kostenlos für den privaten Gebrauch")
        free.setStyleSheet("color: #22b8cf; font-weight: 600; font-size: 12px;")
        col.addStretch(1)
        col.addWidget(title)
        col.addWidget(sub)
        col.addWidget(free)
        col.addStretch(1)
        head.addLayout(col, 1)
        lay.addLayout(head)

        body = _browser(texts.INFO_HTML)
        body.setStyleSheet("QTextBrowser { border-radius: 8px; }")
        lay.addWidget(body, 1)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        bb.rejected.connect(self.reject)
        bb.button(QDialogButtonBox.StandardButton.Close).setText("Schließen")
        lay.addWidget(bb)
