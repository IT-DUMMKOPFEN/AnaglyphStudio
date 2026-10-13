"""Eigene Bedienelemente: Vorschau-Kacheln, Drop-Bereich, Karten, Schieberegler."""
from __future__ import annotations

import cv2
import numpy as np
from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton,
                               QSizePolicy, QSlider, QVBoxLayout, QWidget)

from . import style


def to_qimage(bgr: np.ndarray) -> QImage:
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    h, w = rgb.shape[:2]
    return QImage(rgb.data, w, h, 3 * w, QImage.Format.Format_RGB888).copy()


# ---------------------------------------------------------------------------
class Card(QFrame):
    """Abgerundete Fläche mit Titel."""

    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        self.setObjectName("Card")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(16, 14, 16, 16)
        self.body.setSpacing(8)
        t = QLabel(title)
        t.setObjectName("CardTitle")
        self.body.addWidget(t)

    def add_field(self, label: str, widget: QWidget, hint: str | None = None) -> QLabel:
        lab = QLabel(label)
        lab.setObjectName("FieldLabel")
        self.body.addSpacing(2)
        self.body.addWidget(lab)
        self.body.addWidget(widget)
        if hint:
            h = QLabel(hint)
            h.setObjectName("Hint")
            h.setWordWrap(True)
            self.body.addWidget(h)
        return lab


class ValueSlider(QWidget):
    """Schieberegler mit Wertanzeige rechts."""
    valueChanged = Signal(int)

    def __init__(self, minimum: int, maximum: int, value: int, formatter, parent=None):
        super().__init__(parent)
        self.formatter = formatter
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(minimum, maximum)
        self.slider.setValue(value)
        self.slider.setPageStep(max(1, (maximum - minimum) // 10))
        self.label = QLabel()
        self.label.setObjectName("ValueLabel")
        self.label.setMinimumWidth(96)
        self.label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        lay.addWidget(self.slider, 1)
        lay.addWidget(self.label)
        self.slider.valueChanged.connect(self._changed)
        self._changed(value)

    def _changed(self, v: int):
        self.label.setText(self.formatter(v))
        self.valueChanged.emit(v)

    def value(self) -> int:
        return self.slider.value()

    def setValue(self, v: int):
        self.slider.setValue(v)

    def refresh(self):
        self.label.setText(self.formatter(self.slider.value()))


# ---------------------------------------------------------------------------
class DropZone(QFrame):
    """Bereich zum Hineinziehen oder Auswählen einer Datei."""
    fileDropped = Signal(str)
    browseRequested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("DropZone")
        self.setAcceptDrops(True)
        self.setProperty("active", False)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 16, 14, 16)
        lay.setSpacing(6)
        title = QLabel("Datei hierher ziehen")
        title.setObjectName("DropTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub = QLabel("Videos: MP4 · MOV · MKV · AVI\nBilder: JPG · PNG · BMP · TIFF · WEBP")
        sub.setObjectName("Hint")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        btn = QPushButton("Datei auswählen …")
        btn.clicked.connect(self.browseRequested)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(btn)
        row.addStretch(1)
        lay.addWidget(title)
        lay.addWidget(sub)
        lay.addSpacing(4)
        lay.addLayout(row)

    def _set_active(self, on: bool):
        self.setProperty("active", on)
        self.style().unpolish(self)
        self.style().polish(self)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()
            self._set_active(True)

    def dragLeaveEvent(self, e):
        self._set_active(False)

    def dropEvent(self, e):
        self._set_active(False)
        urls = e.mimeData().urls()
        if urls and urls[0].isLocalFile():
            self.fileDropped.emit(urls[0].toLocalFile())


# ---------------------------------------------------------------------------
class PreviewTile(QWidget):
    clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.image: QImage | None = None
        self.caption = ""
        self.message = ""
        self.setMinimumSize(160, 100)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_content(self, image: QImage | None, caption: str = "", message: str = ""):
        self.image, self.caption, self.message = image, caption, message
        self.update()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(r, 10, 10)
        p.fillPath(path, QColor(style.SURFACE))
        if self.image is not None and not self.image.isNull():
            iw, ih = self.image.width(), self.image.height()
            scale = min(r.width() / iw, r.height() / ih)
            w, h = iw * scale, ih * scale
            target = QRectF(r.x() + (r.width() - w) / 2, r.y() + (r.height() - h) / 2, w, h)
            p.save()
            p.setClipPath(path)
            p.drawImage(target, self.image)
            p.restore()
            if self.caption:
                f = QFont(self.font())
                f.setPointSizeF(max(8.0, f.pointSizeF() - 1))
                f.setBold(True)
                p.setFont(f)
                tw = p.fontMetrics().horizontalAdvance(self.caption) + 16
                badge = QRectF(target.x() + 8, target.y() + 8, tw, 22)
                bp = QPainterPath()
                bp.addRoundedRect(badge, 6, 6)
                p.fillPath(bp, QColor(0, 0, 0, 150))
                p.setPen(QColor("#ffffff"))
                p.drawText(badge, Qt.AlignmentFlag.AlignCenter.value, self.caption)
        else:
            p.setPen(QColor(style.MUTED))
            flags = Qt.AlignmentFlag.AlignCenter.value | Qt.TextFlag.TextWordWrap.value
            p.drawText(r.adjusted(20, 20, -20, -20), flags, self.message or "Keine Vorschau")
        p.setPen(QPen(QColor(style.BORDER), 1))
        p.drawPath(path)
        p.end()


class PreviewArea(QWidget):
    """Ein großes Bild oder ein 2×2-Raster. Klick auf eine Kachel vergrößert sie."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(10)
        self.tiles = [PreviewTile() for _ in range(4)]
        for i, t in enumerate(self.tiles):
            t.clicked.connect(lambda i=i: self._toggle(i))
        self.items: list[tuple[QImage | None, str]] = []
        self.focused: int | None = None
        self.message = "Öffne ein Bild oder Video, um hier die 3D-Vorschau zu sehen."
        self._relayout()

    def set_message(self, text: str):
        self.items, self.focused, self.message = [], None, text
        self._relayout()

    def set_items(self, items: list[tuple[QImage | None, str]], message: str = ""):
        if len(items) != len(self.items):
            self.focused = None
        self.items = items
        self.message = message
        self._relayout()

    def _toggle(self, i: int):
        if len(self.items) <= 1:
            return
        self.focused = None if self.focused is not None else i
        self._relayout()

    def _relayout(self):
        for t in self.tiles:
            self.grid.removeWidget(t)
            t.hide()
        for r in range(2):
            self.grid.setRowStretch(r, 0)
            self.grid.setColumnStretch(r, 0)
        if not self.items:
            t = self.tiles[0]
            t.set_content(None, "", self.message)
            t.setToolTip("")
            self.grid.addWidget(t, 0, 0)
            t.show()
            return
        if self.focused is not None and self.focused < len(self.items):
            img, cap = self.items[self.focused]
            t = self.tiles[0]
            t.set_content(img, cap, self.message)
            t.setToolTip("Klicken für alle Vorschaubilder")
            self.grid.addWidget(t, 0, 0)
            t.show()
            return
        # Normale Anordnung
        n = len(self.items)
        positions = [(0, 0)] if n == 1 else [(i // 2, i % 2) for i in range(n)]
        for i, (img, cap) in enumerate(self.items[:4]):
            t = self.tiles[i]
            t.set_content(img, cap, self.message)
            t.setToolTip("Klicken zum Vergrößern" if n > 1 else "")
            self.grid.addWidget(t, *positions[i])
            t.show()
        rows = 1 if n == 1 else (n + 1) // 2
        for r in range(rows):
            self.grid.setRowStretch(r, 1)
        for c in range(1 if n == 1 else 2):
            self.grid.setColumnStretch(c, 1)


class Notice(QFrame):
    """Hinweisbox mit Text und optionalen Knöpfen (z.B. KI-Modell laden)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Notice")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(8)
        self.text = QLabel()
        self.text.setObjectName("InfoText")
        self.text.setWordWrap(True)
        lay.addWidget(self.text)
        self.buttons = QHBoxLayout()
        self.buttons.setSpacing(8)
        lay.addLayout(self.buttons)

    def add_button(self, text: str, primary: bool = False) -> QPushButton:
        b = QPushButton(text)
        if primary:
            b.setObjectName("Primary")
        self.buttons.addWidget(b)
        return b
