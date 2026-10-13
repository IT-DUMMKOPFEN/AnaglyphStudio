"""Hauptfenster von Anaglyph Studio."""
from __future__ import annotations

import json
import os
from pathlib import Path

from PySide6.QtCore import QSettings, Qt, QTimer, QUrl
from PySide6.QtGui import QAction, QDesktopServices, QIcon, QKeySequence
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QFileDialog, QFrame, QHBoxLayout,
                               QLabel, QMainWindow, QMessageBox, QProgressBar, QPushButton, QScrollArea,
                               QSizePolicy, QSplitter, QVBoxLayout, QWidget)

from .. import APP_NAME, PUBLISHER, PUBLISHER_ASCII, depth_ai, media
from ..engine import (COLOR_DUBOIS, COLOR_FULL, COLOR_GRAY, COLOR_HALF, COLOR_OPTIMIZED, DEPTH_AI,
                      DEPTH_CLASSIC, DEPTH_PERSPECTIVE, GLASSES_RED_BLUE, GLASSES_RED_CYAN,
                      GLASSES_RED_GREEN, SOURCE_2D, SOURCE_OU, SOURCE_SBS, SOURCE_SBS_CROSS,
                      STEREO_SOURCES, Settings)
from .dialogs import HelpDialog, InfoDialog
from .widgets import Card, DropZone, Notice, PreviewArea, ValueSlider, to_qimage
from .workers import ExportWorker, LoadWorker, ModelWorker, PreviewWorker

SOURCE_ITEMS = [
    ("2D – normales Bild oder Video", SOURCE_2D),
    ("3D Side-by-Side (links | rechts)", SOURCE_SBS),
    ("3D Side-by-Side gekreuzt (rechts | links)", SOURCE_SBS_CROSS),
    ("3D Over/Under (oben = links)", SOURCE_OU),
]
METHOD_ITEMS = [
    ("Perspektive – schnell", DEPTH_PERSPECTIVE),
    ("KI-Tiefe (MiDaS) – beste Qualität", DEPTH_AI),
    ("Klassischer Versatz – wie Photoshop", DEPTH_CLASSIC),
]
GLASSES_ITEMS = [
    ("Rot / Cyan (Standard)", GLASSES_RED_CYAN),
    ("Rot / Blau", GLASSES_RED_BLUE),
    ("Rot / Grün", GLASSES_RED_GREEN),
]
COLOR_ITEMS = [
    ("Halbfarbe – ausgewogen", COLOR_HALF),
    ("Dubois – wenig Geisterbilder", COLOR_DUBOIS),
    ("Farbe – volle Farben", COLOR_FULL),
    ("Optimiert – sehr ruhig", COLOR_OPTIMIZED),
    ("Graustufen – beste Trennung", COLOR_GRAY),
]
RES_ITEMS = [
    ("Original (mind. 720p)", "original"),
    ("720p – HD", "720p"),
    ("1080p – Full HD", "1080p"),
    ("2K – 1440p", "2k"),
    ("4K – 2160p UHD", "4k"),
]
QUALITY_ITEMS = [
    ("Hoch (empfohlen)", "high"),
    ("Maximal", "max"),
    ("Standard", "standard"),
    ("Klein", "small"),
]
IMAGE_FORMATS = [("PNG (verlustfrei)", "png"), ("JPG (klein)", "jpg")]


def _combo(items) -> QComboBox:
    c = QComboBox()
    for label, data in items:
        c.addItem(label, data)
    c.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
    c.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    c.setMinimumContentsLength(12)
    return c


def _select(combo: QComboBox, data) -> None:
    i = combo.findData(data)
    if i >= 0:
        combo.setCurrentIndex(i)


def _de(v: float, digits: int = 1) -> str:
    return f"{v:.{digits}f}".replace(".", ",")


class MainWindow(QMainWindow):
    def __init__(self, icon: QIcon):
        super().__init__()
        self.icon = icon
        self.setWindowTitle(f"{APP_NAME} – {PUBLISHER}")
        self.setWindowIcon(icon)
        self.setMinimumSize(1000, 660)
        self.resize(1260, 800)
        self.setAcceptDrops(True)

        self.store = QSettings(PUBLISHER_ASCII, APP_NAME)
        self.info: media.MediaInfo | None = None
        self.frames: list = []
        self.file_gen = 0
        self.depth_cache: dict = {}
        self.ai = None
        self.view_mode = "anaglyph"

        self.preview_token = 0
        self.preview_running = False
        self.preview_pending = False
        self.loading = False
        self.export_worker: ExportWorker | None = None
        self.model_worker: ModelWorker | None = None
        self._last_source_is_stereo = False
        self._updating = True

        self._load_worker = None
        self._preview_worker = None
        self.preview_timer = QTimer(self)
        self.preview_timer.setSingleShot(True)
        self.preview_timer.timeout.connect(self.run_preview)

        self._build_ui()
        self._build_actions()
        self._restore()
        self._updating = False
        self._update_dependent()

    # ------------------------------------------------------------------ UI
    def _build_ui(self):
        root = QWidget()
        rl = QVBoxLayout(root)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(0)
        rl.addWidget(self._build_header())
        accent = QFrame()
        accent.setObjectName("AccentLine")
        rl.addWidget(accent)

        split = QSplitter(Qt.Orientation.Horizontal)
        split.setChildrenCollapsible(False)
        split.setHandleWidth(1)
        split.addWidget(self._build_sidebar())
        split.addWidget(self._build_preview())
        split.setStretchFactor(0, 0)
        split.setStretchFactor(1, 1)
        split.setSizes([380, 880])
        rl.addWidget(split, 1)
        rl.addWidget(self._build_bottom())
        self.setCentralWidget(root)

    def _build_header(self) -> QWidget:
        h = QFrame()
        h.setObjectName("Header")
        lay = QHBoxLayout(h)
        lay.setContentsMargins(18, 10, 14, 10)
        lay.setSpacing(12)
        ic = QLabel()
        ic.setPixmap(self.icon.pixmap(34, 34))
        ic.setFixedSize(34, 34)
        lay.addWidget(ic)
        col = QVBoxLayout()
        col.setSpacing(0)
        t = QLabel(APP_NAME)
        t.setObjectName("AppTitle")
        s = QLabel(f"3D-Bilder und -Videos für die Rot-Cyan-Brille · von {PUBLISHER}")
        s.setObjectName("AppSubtitle")
        col.addWidget(t)
        col.addWidget(s)
        lay.addLayout(col)
        lay.addStretch(1)
        self.btn_help = QPushButton("Hilfe")
        self.btn_help.setObjectName("Flat")
        self.btn_help.setToolTip("Anleitung und Grundlagen (F1)")
        self.btn_help.clicked.connect(self.show_help)
        self.btn_info = QPushButton("Info")
        self.btn_info.setObjectName("Flat")
        self.btn_info.setToolTip("Über das Programm, Lizenz und Codecs")
        self.btn_info.clicked.connect(self.show_info)
        lay.addWidget(self.btn_help)
        lay.addWidget(self.btn_info)
        return h

    def _build_sidebar(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setMinimumWidth(340)
        scroll.setMaximumWidth(460)
        inner = QWidget()
        inner.setObjectName("Sidebar")
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(16, 16, 10, 16)
        lay.setSpacing(12)

        # --- Quelle
        c = Card("Quelle")
        self.drop = DropZone()
        self.drop.fileDropped.connect(self.open_file)
        self.drop.browseRequested.connect(self.browse)
        c.body.addWidget(self.drop)
        self.lbl_file = QLabel("Noch keine Datei geöffnet")
        self.lbl_file.setObjectName("FileName")
        self.lbl_file.setWordWrap(True)
        self.lbl_fileinfo = QLabel("")
        self.lbl_fileinfo.setObjectName("InfoText")
        self.lbl_fileinfo.setWordWrap(True)
        c.body.addWidget(self.lbl_file)
        c.body.addWidget(self.lbl_fileinfo)
        self.cb_source = _combo(SOURCE_ITEMS)
        c.add_field("Art der Quelle", self.cb_source)
        lay.addWidget(c)

        # --- 3D
        c = Card("3D-Einstellungen")
        self.cb_method = _combo(METHOD_ITEMS)
        self.lbl_method = c.add_field("3D-Methode", self.cb_method)
        self.ai_notice = Notice()
        self.ai_notice.text.setText(
            "Für die KI-Tiefe wird einmalig das Modell MiDaS benötigt (ca. 65 MB). "
            "Es wird lokal gespeichert, danach läuft alles offline.")
        self.btn_ai_dl = self.ai_notice.add_button("Modell herunterladen", primary=True)
        self.btn_ai_file = self.ai_notice.add_button("Modelldatei wählen …")
        self.ai_progress = QProgressBar()
        self.ai_progress.setTextVisible(False)
        self.ai_progress.hide()
        self.ai_notice.layout().addWidget(self.ai_progress)
        self.btn_ai_dl.clicked.connect(lambda: self.start_model("download"))
        self.btn_ai_file.clicked.connect(self.choose_model_file)
        self.ai_notice.hide()
        c.body.addWidget(self.ai_notice)

        self.sl_strength = ValueSlider(0, 80, 25, self._fmt_strength)
        c.add_field("Tiefe (Versatz)", self.sl_strength,
                    "Wie stark der räumliche Effekt ist. Empfohlen: 1,5 – 3 %.")
        self.sl_plane = ValueSlider(-100, 100, 20, self._fmt_plane)
        self.lbl_plane_hint = QLabel()
        c.add_field("Bildschirmebene", self.sl_plane)
        self.lbl_plane_hint.setObjectName("Hint")
        self.lbl_plane_hint.setWordWrap(True)
        c.body.addWidget(self.lbl_plane_hint)
        self.cb_glasses = _combo(GLASSES_ITEMS)
        c.add_field("Brille", self.cb_glasses)
        self.cb_color = _combo(COLOR_ITEMS)
        self.lbl_color = c.add_field("Farbmodus", self.cb_color)
        c.body.addSpacing(4)
        self.chk_swap = QCheckBox("Augen tauschen (links ↔ rechts)")
        self.chk_crop = QCheckBox("Ränder sauber beschneiden")
        self.chk_crop.setChecked(True)
        self.chk_crop.setToolTip("Schneidet die durch den Versatz entstehenden Randstreifen ab.")
        c.body.addWidget(self.chk_swap)
        c.body.addWidget(self.chk_crop)
        lay.addWidget(c)

        # --- Ausgabe
        c = Card("Ausgabe")
        self.cb_res = _combo(RES_ITEMS)
        _select(self.cb_res, "1080p")
        c.add_field("Auflösung", self.cb_res)
        self.cb_format = _combo([(v["label"], k) for k, v in media.CONTAINERS.items()])
        self.lbl_format = c.add_field("Format", self.cb_format)
        self.cb_codec = _combo([])
        self.lbl_codec = c.add_field("Video-Codec", self.cb_codec)
        self.cb_quality = _combo(QUALITY_ITEMS)
        self.lbl_quality = c.add_field("Qualität", self.cb_quality)
        c.body.addSpacing(4)
        self.chk_audio = QCheckBox("Ton übernehmen")
        self.chk_audio.setChecked(True)
        self.chk_444 = QCheckBox("Volle Farbauflösung 4:4:4")
        self.chk_444.setToolTip("Sauberere Rot/Cyan-Kanten, aber größere Dateien und\n"
                                "nicht jeder Player kann das abspielen.")
        c.body.addWidget(self.chk_audio)
        c.body.addWidget(self.chk_444)
        self.lbl_output = QLabel("")
        self.lbl_output.setObjectName("InfoText")
        self.lbl_output.setWordWrap(True)
        c.body.addSpacing(4)
        c.body.addWidget(self.lbl_output)
        self.video_only = [self.lbl_codec, self.cb_codec, self.lbl_quality, self.cb_quality,
                           self.chk_audio, self.chk_444]
        lay.addWidget(c)
        lay.addStretch(1)

        self.sidebar_inner = inner
        scroll.setWidget(inner)

        for w in (self.cb_source, self.cb_method, self.cb_glasses, self.cb_color, self.cb_res,
                  self.cb_format, self.cb_codec, self.cb_quality):
            w.currentIndexChanged.connect(self._on_changed)
        for w in (self.chk_swap, self.chk_crop, self.chk_audio, self.chk_444):
            w.toggled.connect(self._on_changed)
        self.sl_strength.valueChanged.connect(self._on_changed)
        self.sl_plane.valueChanged.connect(self._on_changed)
        return scroll

    def _build_preview(self) -> QWidget:
        w = QWidget()
        w.setObjectName("PreviewPanel")
        lay = QVBoxLayout(w)
        lay.setContentsMargins(14, 16, 16, 12)
        lay.setSpacing(10)
        top = QHBoxLayout()
        top.setSpacing(6)
        t = QLabel("Vorschau")
        t.setObjectName("PreviewTitle")
        top.addWidget(t)
        self.lbl_busy = QLabel("")
        self.lbl_busy.setObjectName("Hint")
        top.addSpacing(8)
        top.addWidget(self.lbl_busy)
        top.addStretch(1)
        self.view_group = QButtonGroup(self)
        self.view_group.setExclusive(True)
        for text, mode in (("3D", "anaglyph"), ("Tiefenkarte", "depth"), ("Original", "original")):
            b = QPushButton(text)
            b.setObjectName("Segment")
            b.setCheckable(True)
            b.setChecked(mode == "anaglyph")
            b.setProperty("mode", mode)
            self.view_group.addButton(b)
            top.addWidget(b)
        self.view_group.buttonClicked.connect(self._on_view)
        top.addSpacing(8)
        self.btn_refresh = QPushButton("Aktualisieren")
        self.btn_refresh.setToolTip("Vorschau neu berechnen (F5)")
        self.btn_refresh.clicked.connect(lambda: self.run_preview(force=True))
        top.addWidget(self.btn_refresh)
        lay.addLayout(top)
        self.preview = PreviewArea()
        lay.addWidget(self.preview, 1)
        hint = QLabel("Brille aufsetzen: Rot links, Cyan rechts. Bei Videos zeigt die Vorschau vier Stellen "
                      "aus dem Film – ein Klick vergrößert ein Bild.")
        hint.setObjectName("Hint")
        hint.setWordWrap(True)
        lay.addWidget(hint)
        return w

    def _build_bottom(self) -> QWidget:
        b = QFrame()
        b.setObjectName("BottomBar")
        lay = QHBoxLayout(b)
        lay.setContentsMargins(18, 10, 16, 10)
        lay.setSpacing(12)
        self.lbl_status = QLabel("Bereit. Öffne ein Bild oder Video.")
        self.lbl_status.setObjectName("Status")
        lay.addWidget(self.lbl_status, 1)
        self.progress = QProgressBar()
        self.progress.setFixedWidth(260)
        self.progress.setRange(0, 1000)
        self.progress.setTextVisible(False)
        self.progress.hide()
        lay.addWidget(self.progress)
        self.btn_cancel = QPushButton("Abbrechen")
        self.btn_cancel.clicked.connect(self.cancel_export)
        self.btn_cancel.hide()
        lay.addWidget(self.btn_cancel)
        self.btn_export = QPushButton("Exportieren …")
        self.btn_export.setObjectName("Primary")
        self.btn_export.setEnabled(False)
        self.btn_export.clicked.connect(self.export)
        lay.addWidget(self.btn_export)
        return b

    def _build_actions(self):
        for text, key, slot in (("Öffnen", QKeySequence.StandardKey.Open, self.browse),
                                ("Exportieren", QKeySequence("Ctrl+E"), self.export),
                                ("Vorschau", QKeySequence("F5"), lambda: self.run_preview(force=True))):
            a = QAction(text, self)
            a.setShortcut(key)
            a.triggered.connect(slot)
            self.addAction(a)
        f1 = QAction("Hilfe F1", self)
        f1.setShortcut(QKeySequence("F1"))
        f1.triggered.connect(self.show_help)
        self.addAction(f1)

    # ------------------------------------------------------------ Formatter
    def _out_width(self) -> int:
        if self.info is not None:
            try:
                return media.output_size_for(self.info, self.current_settings())[0]
            except Exception:  # noqa: BLE001
                pass
        return 1920

    def _fmt_strength(self, v: int) -> str:
        if getattr(self, "_updating", True) and not hasattr(self, "cb_res"):
            return f"{_de(v / 10)} %"
        px = int(round(v / 1000.0 * self._out_width()))
        return f"{_de(v / 10)} % · {px} px"

    @staticmethod
    def _fmt_plane(v: int) -> str:
        if v == 0:
            return "0 · Mitte"
        return f"{v:+d} · {'hinten' if v > 0 else 'vorn'}"

    # ------------------------------------------------------------ Einstellungen
    def current_settings(self) -> Settings:
        return Settings(
            source_type=self.cb_source.currentData(),
            depth_method=self.cb_method.currentData(),
            strength=self.sl_strength.value() / 10.0,
            plane=self.sl_plane.value(),
            glasses=self.cb_glasses.currentData(),
            color_mode=self.cb_color.currentData(),
            swap_eyes=self.chk_swap.isChecked(),
            crop_edges=self.chk_crop.isChecked(),
            resolution=self.cb_res.currentData(),
            container=self._container(),
            codec=self.cb_codec.currentData() or "h264",
            quality=self.cb_quality.currentData(),
            keep_audio=self.chk_audio.isChecked(),
            chroma444=self.chk_444.isChecked(),
            image_format=self.cb_format.currentData() if self._is_image() else
            (self.store.value("image_format", "png") or "png"),
        )

    def _container(self) -> str:
        if self._is_image():
            return self.store.value("container", "mp4") or "mp4"
        return self.cb_format.currentData() or "mp4"

    def _is_image(self) -> bool:
        return self.info is not None and self.info.kind == "image"

    def _on_changed(self, *_):
        if self._updating:
            return
        self._update_dependent()
        self.schedule_preview()

    def _update_dependent(self):
        """Abhängigkeiten zwischen den Einstellungen aktualisieren."""
        self._updating = True
        try:
            src = self.cb_source.currentData()
            stereo = src in STEREO_SOURCES
            if stereo != self._last_source_is_stereo:
                self.sl_plane.setValue(0 if stereo else 20)
                self._last_source_is_stereo = stereo
            method = self.cb_method.currentData()
            self.cb_method.setEnabled(not stereo)
            self.lbl_method.setEnabled(not stereo)
            self.cb_color.setEnabled(self.cb_glasses.currentData() == GLASSES_RED_CYAN)
            self.lbl_color.setEnabled(self.cb_color.isEnabled())
            if stereo:
                self.lbl_plane_hint.setText("Verschiebt die beiden Ansichten gegeneinander. "
                                            "0 = Original, + = Bild nach hinten, − = nach vorn.")
            elif method == DEPTH_CLASSIC:
                self.lbl_plane_hint.setText("Das ganze Bild wird als eine Ebene verschoben. "
                                            "Höhere Werte legen es weiter hinter den Bildschirm.")
            else:
                self.lbl_plane_hint.setText("Welche Tiefe genau auf dem Bildschirm liegt. "
                                            "+ = Bild liegt dahinter (angenehm), − = kommt heraus.")
            self.ai_notice.setVisible(not stereo and method == DEPTH_AI and self.ai is None)
            if not stereo and method == DEPTH_AI and self.ai is None and depth_ai.model_available() \
                    and self.model_worker is None:
                QTimer.singleShot(0, lambda: self.start_model("load"))

            # Ausgabe
            is_img = self._is_image()
            for w in self.video_only:
                w.setVisible(not is_img)
            self.cb_res.setItemText(0, "Original" if is_img else "Original (mind. 720p)")
            if is_img:
                self.lbl_format.setText("Bildformat")
            else:
                self.lbl_format.setText("Format")
                cont = self.cb_format.currentData()
                allowed = media.CONTAINERS.get(cont, media.CONTAINERS["mp4"])["codecs"]
                cur = self.cb_codec.currentData() or self.store.value("codec", "h264")
                if [self.cb_codec.itemData(i) for i in range(self.cb_codec.count())] != allowed:
                    self.cb_codec.clear()
                    for k in allowed:
                        self.cb_codec.addItem(media.CODECS[k], k)
                    _select(self.cb_codec, cur if cur in allowed else "h264")
                codec = self.cb_codec.currentData()
                lossless = codec == "ffv1"
                self.cb_quality.setEnabled(codec in ("h264", "h265"))
                self.chk_444.setEnabled(not lossless)
                self.chk_444.setText("Volle Farbauflösung 4:4:4" + (" (immer bei FFV1)" if lossless else
                                     " (ProRes 4444)" if codec == "prores" else ""))
                self.chk_audio.setEnabled(bool(self.info is None or self.info.has_audio))
            self._update_output_label()
            self.sl_strength.refresh()
        finally:
            self._updating = False

    def _update_output_label(self):
        if self.info is None:
            self.lbl_output.setText("")
            return
        s = self.current_settings()
        w, h = media.output_size_for(self.info, s)
        if self.info.kind == "image":
            self.lbl_output.setText(f"Ergebnis: {w} × {h} px · {s.image_format.upper()}")
            return
        txt = f"Ergebnis: {w} × {h} px · {_de(self.info.fps_float, 3).rstrip('0').rstrip(',')} fps (wie Quelle)"
        if min(self.info.width, self.info.height) < 720 and s.resolution == "original":
            txt += "\nQuelle kleiner als 720p – wird auf 720p hochskaliert."
        if s.keep_audio and not self.info.has_audio:
            txt += "\nDie Quelle hat keine Tonspur."
        self.lbl_output.setText(txt)

    # ------------------------------------------------------------ Datei laden
    def browse(self):
        if self._busy():
            return
        start = self.store.value("last_dir", str(Path.home()))
        exts = " ".join(f"*{e}" for e in sorted(media.VIDEO_EXTENSIONS | media.IMAGE_EXTENSIONS))
        vids = " ".join(f"*{e}" for e in sorted(media.VIDEO_EXTENSIONS))
        imgs = " ".join(f"*{e}" for e in sorted(media.IMAGE_EXTENSIONS))
        path, _ = QFileDialog.getOpenFileName(
            self, "Bild oder Video öffnen", start,
            f"Bilder und Videos ({exts});;Videos ({vids});;Bilder ({imgs});;Alle Dateien (*)")
        if path:
            self.open_file(path)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        urls = e.mimeData().urls()
        if urls and urls[0].isLocalFile():
            self.open_file(urls[0].toLocalFile())

    def open_file(self, path: str):
        if self._busy():
            return
        if not (media.is_video(path) or media.is_image(path)):
            QMessageBox.warning(self, APP_NAME,
                                "Dieses Dateiformat wird nicht unterstützt.\n\n"
                                "Videos: MP4, MOV, MKV, AVI\nBilder: JPG, PNG, BMP, TIFF, WEBP")
            return
        self.store.setValue("last_dir", str(Path(path).parent))
        self.loading = True
        self.btn_export.setEnabled(False)
        self.lbl_status.setText(f"Lade „{Path(path).name}“ …")
        self.preview.set_message("Datei wird geladen …")
        w = LoadWorker(path, self)
        w.loaded.connect(self._on_loaded)
        w.failed.connect(self._on_load_failed)
        w.finished.connect(w.deleteLater)
        self._load_worker = w
        w.start()

    def _on_loaded(self, info, frames):
        self.loading = False
        self.info, self.frames = info, frames
        self.file_gen += 1
        self.depth_cache.clear()
        name = Path(info.path).name
        self.lbl_file.setText(name)
        if info.kind == "image":
            self.lbl_fileinfo.setText(f"Bild · {info.width} × {info.height} px")
        else:
            audio = f"Ton: {info.acodec.upper()}" if info.has_audio else "kein Ton"
            self.lbl_fileinfo.setText(
                f"Video · {info.width} × {info.height} · {_de(info.fps_float, 3).rstrip('0').rstrip(',')} fps"
                f" · {media.format_time(info.duration)} · {info.vcodec.upper()} · {audio}")
        # Bildformat-/Container-Auswahl je nach Dateityp
        self._updating = True
        self.cb_format.clear()
        if info.kind == "image":
            for label, k in IMAGE_FORMATS:
                self.cb_format.addItem(label, k)
            _select(self.cb_format, self.store.value("image_format", "png"))
        else:
            for k, v in media.CONTAINERS.items():
                self.cb_format.addItem(v["label"], k)
            _select(self.cb_format, self.store.value("container", "mp4"))
        # Sehr breite Videos sind fast immer Full-Side-by-Side
        if info.width / max(1, info.height) >= 3.0 and self.cb_source.currentData() == SOURCE_2D:
            _select(self.cb_source, SOURCE_SBS)
            self.lbl_status.setText("Sehr breites Bild erkannt – Quelle auf „Side-by-Side“ gesetzt.")
        else:
            self.lbl_status.setText(f"„{name}“ geladen.")
        self._updating = False
        self._update_dependent()
        self.btn_export.setEnabled(True)
        self.run_preview(force=True)

    def _on_load_failed(self, msg: str):
        self.loading = False
        self.lbl_status.setText("Datei konnte nicht geladen werden.")
        self.preview.set_message("Datei konnte nicht geladen werden.")
        self.btn_export.setEnabled(self.info is not None)
        QMessageBox.critical(self, APP_NAME, msg)

    # ------------------------------------------------------------ Vorschau
    def _on_view(self, btn):
        self.view_mode = btn.property("mode")
        self.run_preview(force=True)

    def schedule_preview(self, delay: int = 160):
        if self.info is not None:
            self.preview_timer.start(delay)

    def run_preview(self, force: bool = False):
        if self.info is None or not self.frames:
            return
        if self.preview_running:
            self.preview_pending = True
            return
        self.preview_pending = False
        self.preview_running = True
        self.preview_token += 1
        s = self.current_settings()
        busy_text = "KI berechnet Tiefe …" if (s.depth_method == DEPTH_AI and self.ai and
                                              not any(k[0] == self.file_gen for k in self.depth_cache)) \
            else "berechne …"
        self.lbl_busy.setText(busy_text)
        w = PreviewWorker(self.preview_token, self.info, self.frames, s, self.view_mode,
                          self.depth_cache, self.file_gen, self.ai, self)
        w.done.connect(self._on_preview)
        w.failed.connect(self._on_preview_failed)
        w.finished.connect(self._on_preview_finished)
        w.finished.connect(w.deleteLater)
        self._preview_worker = w
        w.start()

    def _on_preview(self, token: int, results, note: str):
        if token != self.preview_token:
            return
        items = [(to_qimage(img) if img is not None else None, cap) for img, cap in results]
        msg = ""
        if any(img is None for img, _ in items):
            msg = "Keine Tiefenkarte – bei „Klassischer Versatz“ und 3D-Quellen wird keine Tiefe berechnet."
        self.preview.set_items(items, msg)
        if note:
            self.lbl_status.setText(note)

    def _on_preview_failed(self, token: int, msg: str):
        if token == self.preview_token:
            self.preview.set_message("Vorschau-Fehler:\n" + msg)

    def _on_preview_finished(self):
        self.preview_running = False
        self.lbl_busy.setText("")
        if self.preview_pending:
            self.run_preview()

    # ------------------------------------------------------------ KI-Modell
    def choose_model_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "MiDaS-Modell (ONNX) wählen", str(Path.home()),
                                              "ONNX-Modell (*.onnx)")
        if path:
            self.start_model("file", path)

    def start_model(self, mode: str, local_file: str = ""):
        if self.model_worker is not None:
            return
        self.btn_ai_dl.setEnabled(False)
        self.btn_ai_file.setEnabled(False)
        if mode == "download":
            self.ai_progress.setRange(0, 0)
            self.ai_progress.show()
            self.lbl_status.setText("KI-Modell wird heruntergeladen …")
        else:
            self.lbl_status.setText("KI-Modell wird geladen …")
        w = ModelWorker(mode, local_file, self)
        w.progress.connect(self._on_model_progress)
        w.ready.connect(self._on_model_ready)
        w.failed.connect(self._on_model_failed)
        w.finished.connect(self._on_model_finished)
        w.finished.connect(w.deleteLater)
        self.model_worker = w
        w.start()

    def _on_model_progress(self, done: int, total: int):
        if total > 0:
            self.ai_progress.setRange(0, 1000)
            self.ai_progress.setValue(int(done * 1000 / total))
            self.lbl_status.setText(f"KI-Modell wird heruntergeladen … {done / 1e6:.0f} von {total / 1e6:.0f} MB")

    def _on_model_ready(self, ai):
        self.ai = ai
        self.lbl_status.setText(f"KI-Tiefe bereit ({depth_ai.MODEL_INFO}).")
        self._update_dependent()
        self.schedule_preview(0)

    def _on_model_failed(self, msg: str):
        self.lbl_status.setText("KI-Modell nicht verfügbar.")
        QMessageBox.warning(self, APP_NAME,
                            "Das KI-Modell konnte nicht geladen werden.\n\n" + msg +
                            "\n\nAlternativ kannst du die Datei „model-small.onnx“ von der MiDaS-Projektseite "
                            "(github.com/isl-org/MiDaS, Release v2_1) laden und über „Modelldatei wählen …“ "
                            "einbinden.")

    def _on_model_finished(self):
        self.model_worker = None
        self.ai_progress.hide()
        self.btn_ai_dl.setEnabled(True)
        self.btn_ai_file.setEnabled(True)

    # ------------------------------------------------------------ Export
    def _busy(self) -> bool:
        return self.export_worker is not None or self.loading

    def export(self):
        if self.info is None or self._busy():
            return
        s = self.current_settings()
        if s.depth_method == DEPTH_AI and s.source_type == SOURCE_2D and self.ai is None:
            r = QMessageBox.question(
                self, APP_NAME,
                "Das KI-Modell ist noch nicht geladen.\n\nStattdessen mit der Methode „Perspektive“ exportieren?")
            if r != QMessageBox.StandardButton.Yes:
                return
            s.depth_method = DEPTH_PERSPECTIVE
        src = Path(self.info.path)
        if self.info.kind == "image":
            ext = s.image_format
            flt = "PNG-Bild (*.png)" if ext == "png" else "JPEG-Bild (*.jpg *.jpeg)"
        else:
            ext = s.container
            flt = f"{media.CONTAINERS[ext]['label']}-Video (*.{ext})"
        start_dir = self.store.value("export_dir", str(src.parent))
        suggestion = str(Path(start_dir) / f"{src.stem}_3D.{ext}")
        path, _ = QFileDialog.getSaveFileName(self, "3D-Datei speichern", suggestion, flt)
        if not path:
            return
        suffix = Path(path).suffix.lower()
        valid = {".jpg", ".jpeg"} if ext == "jpg" else {f".{ext}"}
        if suffix not in valid:
            path += f".{ext}"
        try:
            if Path(path).resolve() == src.resolve():
                QMessageBox.warning(self, APP_NAME, "Die Quelldatei kann nicht überschrieben werden.")
                return
        except OSError:
            pass
        self.store.setValue("export_dir", str(Path(path).parent))
        self._save()

        ai = self.ai if (s.depth_method == DEPTH_AI and s.source_type == SOURCE_2D) else None
        w = ExportWorker(self.info, path, s, ai, self)
        w.progress.connect(self._on_export_progress)
        w.finished_ok.connect(self._on_export_done)
        w.failed.connect(self._on_export_failed)
        w.cancelled.connect(self._on_export_cancelled)
        w.finished.connect(self._on_export_finished)
        w.finished.connect(w.deleteLater)
        self.export_worker = w
        self._set_busy(True)
        if self.info.kind == "image":
            self.progress.setRange(0, 0)
            self.lbl_status.setText("Bild wird umgewandelt …")
        else:
            self.progress.setRange(0, 1000)
            self.progress.setValue(0)
            self.lbl_status.setText("Video wird umgewandelt …")
        w.start()

    def _set_busy(self, busy: bool):
        self.sidebar_inner.setEnabled(not busy)
        self.btn_export.setEnabled(not busy and self.info is not None)
        self.btn_refresh.setEnabled(not busy)
        for b in self.view_group.buttons():
            b.setEnabled(not busy)
        self.progress.setVisible(busy)
        self.btn_cancel.setVisible(busy)
        self.btn_cancel.setEnabled(True)

    def _on_export_progress(self, done: int, total: int, fps: float):
        self.progress.setValue(int(min(1.0, done / max(1, total)) * 1000))
        remaining = max(0, total - done) / fps if fps > 0 else 0
        self.lbl_status.setText(
            f"Bild {done:,} von ~{total:,}".replace(",", ".") +
            f" · {_de(fps)} Bilder/s · noch ca. {media.format_time(remaining)}")

    def _on_export_done(self, path: str, warning: str):
        self.lbl_status.setText(f"Fertig: {Path(path).name}")
        box = QMessageBox(self)
        box.setWindowTitle(APP_NAME)
        box.setIcon(QMessageBox.Icon.Warning if warning else QMessageBox.Icon.Information)
        box.setText("Die 3D-Datei wurde gespeichert.")
        box.setInformativeText(path + (f"\n\n{warning}" if warning else ""))
        btn_open = box.addButton("Ordner öffnen", QMessageBox.ButtonRole.ActionRole)
        box.addButton("OK", QMessageBox.ButtonRole.AcceptRole)
        box.exec()
        if box.clickedButton() == btn_open:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(path).parent)))

    def _on_export_failed(self, msg: str):
        self.lbl_status.setText("Export fehlgeschlagen.")
        QMessageBox.critical(self, APP_NAME, "Beim Umwandeln ist ein Fehler aufgetreten:\n\n" + msg)

    def _on_export_cancelled(self):
        self.lbl_status.setText("Export abgebrochen.")

    def _on_export_finished(self):
        self.export_worker = None
        self._set_busy(False)

    def cancel_export(self):
        if self.export_worker is not None:
            self.export_worker.cancel()
            self.btn_cancel.setEnabled(False)
            self.lbl_status.setText("Breche ab …")

    # ------------------------------------------------------------ Dialoge
    def show_help(self):
        HelpDialog(self).exec()

    def show_info(self):
        InfoDialog(self.icon, self).exec()

    # ------------------------------------------------------------ Speichern
    def _restore(self):
        geo = self.store.value("geometry")
        if geo is not None:
            self.restoreGeometry(geo)
        raw = self.store.value("settings", "")
        try:
            s = Settings.from_dict(json.loads(raw)) if raw else Settings()
        except (ValueError, TypeError):
            s = Settings()
        _select(self.cb_source, SOURCE_2D)  # Quelle bewusst nicht merken
        _select(self.cb_method, s.depth_method)
        self.sl_strength.setValue(int(round(s.strength * 10)))
        self.sl_plane.setValue(s.plane)
        _select(self.cb_glasses, s.glasses)
        _select(self.cb_color, s.color_mode)
        self.chk_swap.setChecked(s.swap_eyes)
        self.chk_crop.setChecked(s.crop_edges)
        _select(self.cb_res, s.resolution)
        _select(self.cb_format, s.container)
        self.cb_codec.addItem(media.CODECS[s.codec] if s.codec in media.CODECS else "H.264", s.codec)
        _select(self.cb_quality, s.quality)
        self.chk_audio.setChecked(s.keep_audio)
        self.chk_444.setChecked(s.chroma444)
        self.store.setValue("codec", s.codec)

    def _save(self):
        s = self.current_settings()
        self.store.setValue("settings", json.dumps(s.to_dict()))
        self.store.setValue("geometry", self.saveGeometry())
        if self._is_image():
            self.store.setValue("image_format", s.image_format)
        else:
            self.store.setValue("container", s.container)
            self.store.setValue("codec", s.codec)

    def closeEvent(self, e):
        if self.export_worker is not None:
            r = QMessageBox.question(self, APP_NAME, "Es läuft noch ein Export. Abbrechen und beenden?")
            if r != QMessageBox.StandardButton.Yes:
                e.ignore()
                return
            self.export_worker.cancel()
            self.export_worker.wait(15000)
        if self.model_worker is not None:
            self.model_worker.cancel()
            self.model_worker.wait(5000)
        for w in (self._load_worker, self._preview_worker):
            try:
                if w is not None and w.isRunning():
                    w.wait(10000)
            except RuntimeError:  # Objekt wurde bereits von Qt gelöscht
                pass
        self._save()
        super().closeEvent(e)
