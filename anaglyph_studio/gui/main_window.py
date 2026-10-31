"""Main window of Anaglyph Studio."""
from __future__ import annotations

import json
import math
from pathlib import Path

from PySide6.QtCore import QSettings, Qt, QTime, QTimer, QUrl
from PySide6.QtGui import QAction, QDesktopServices, QIcon, QKeySequence
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QComboBox, QFileDialog, QFrame,
                               QHBoxLayout, QInputDialog, QLabel, QMainWindow, QMenu, QMessageBox,
                               QProgressBar, QPushButton, QScrollArea, QSizePolicy, QSlider, QSplitter,
                               QTimeEdit, QVBoxLayout, QWidget)

from .. import APP_NAME, PUBLISHER, PUBLISHER_ASCII, depth_ai, media
from ..engine import (AI_METHODS, COLOR_DUBOIS, COLOR_FULL, COLOR_GRAY, COLOR_HALF, COLOR_OPTIMIZED,
                      DEPTH_AI, DEPTH_AI_FAST, DEPTH_CLASSIC, DEPTH_SMART, GLASSES_RED_BLUE,
                      GLASSES_RED_CYAN, GLASSES_RED_GREEN, LAYOUT_ANAGLYPH, LAYOUT_HOU, LAYOUT_HSBS,
                      LAYOUT_SBS, SOURCE_2D, SOURCE_OU, SOURCE_SBS, SOURCE_SBS_CROSS, STEREO_SOURCES,
                      Settings)
from . import style
from .app import ASSETS
from .batch_dialog import BatchDialog
from .dialogs import HelpDialog, InfoDialog
from .widgets import Card, DropZone, Notice, PreviewArea, ValueSlider, to_qimage
from .workers import (ExportWorker, GrabWorker, HardwareWorker, LoadWorker, ModelWorker,
                      PreviewWorker)

SOURCE_ITEMS = [
    ("2D – regular image or video", SOURCE_2D),
    ("3D side-by-side (left | right)", SOURCE_SBS),
    ("3D side-by-side crossed (right | left)", SOURCE_SBS_CROSS),
    ("3D over/under (top = left)", SOURCE_OU),
]
METHOD_ITEMS = [
    ("3D Smart – no download", DEPTH_SMART),
    ("3D Deep – best quality (AI)", DEPTH_AI),
    ("3D Deep Fast – quicker (AI)", DEPTH_AI_FAST),
    ("Classic offset – like Photoshop", DEPTH_CLASSIC),
]
def _smart_net_ok():
    """True if the built-in 3D Smart network is available."""
    from .. import depth_smart
    return depth_smart.smart_net() is not None


SCENE_ITEMS = [
    ("Auto – recognize the scene", "auto"),
    ("Landscape & outdoors", "landscape"),
    ("Subject & close-up", "subject"),
    ("Indoor & rooms", "indoor"),
    ("Mixed", "general"),
]
LAYOUT_ITEMS = [
    ("Anaglyph – red-cyan glasses", LAYOUT_ANAGLYPH),
    ("Side-by-side – VR headsets", LAYOUT_SBS),
    ("Half side-by-side – 3D TVs", LAYOUT_HSBS),
    ("Half over/under – 3D TVs", LAYOUT_HOU),
]
GLASSES_ITEMS = [
    ("Red / Cyan (standard)", GLASSES_RED_CYAN),
    ("Red / Blue", GLASSES_RED_BLUE),
    ("Red / Green", GLASSES_RED_GREEN),
]
COLOR_ITEMS = [
    ("Half-color – balanced", COLOR_HALF),
    ("Dubois – least ghosting", COLOR_DUBOIS),
    ("Color – full colors", COLOR_FULL),
    ("Optimized – very calm", COLOR_OPTIMIZED),
    ("Grayscale – best separation", COLOR_GRAY),
]
RES_ITEMS = [
    ("Original (min. 720p)", "original"),
    ("720p – HD", "720p"),
    ("1080p – Full HD", "1080p"),
    ("2K – 1440p", "2k"),
    ("4K – 2160p UHD", "4k"),
]
QUALITY_ITEMS = [
    ("High (recommended)", "high"),
    ("Maximum", "max"),
    ("Standard", "standard"),
    ("Small", "small"),
]
IMAGE_FORMATS = [("PNG (lossless)", "png"), ("JPG (small)", "jpg")]
MODEL_LABELS = {DEPTH_AI: "3D Deep", DEPTH_AI_FAST: "3D Deep Fast"}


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


def _num(v: float, digits: int = 1) -> str:
    return f"{v:.{digits}f}"


def _fps_text(v: float) -> str:
    return _num(v, 3).rstrip("0").rstrip(".")


def _time_edit() -> QTimeEdit:
    t = QTimeEdit()
    t.setDisplayFormat("H:mm:ss")
    t.setTime(QTime(0, 0, 0))
    t.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
    return t


def _secs(t: QTime) -> float:
    return t.hour() * 3600 + t.minute() * 60 + t.second() + t.msec() / 1000.0


def _qtime(sec: float) -> QTime:
    sec = max(0, int(sec))
    return QTime(min(23, sec // 3600), (sec % 3600) // 60, sec % 60)


class MainWindow(QMainWindow):
    def __init__(self, icon: QIcon):
        super().__init__()
        self.icon = icon
        self.setWindowTitle(f"{APP_NAME} – {PUBLISHER}")
        self.setWindowIcon(icon)
        self.setMinimumSize(1000, 680)
        self.resize(1280, 820)
        self.setAcceptDrops(True)

        self.store = QSettings(PUBLISHER_ASCII, APP_NAME)
        self.info: media.MediaInfo | None = None
        self.frames: list = []            # overview frames [(time, image)]
        self.single = None                # (time, image) at the free preview position
        self.preview_mode = "overview"    # "overview" (4 frames) or "single"
        self.file_gen = 0
        self.range_gen = 0
        self.depth_cache: dict = {}
        self.ai_models: dict = {}
        self.view_mode = "anaglyph"
        self.gpu_label = None
        self.hw_encoders: dict = {}
        self.hw_checked = False

        self.preview_token = 0
        self.grab_token = 0
        self.preview_running = False
        self.preview_pending = False
        self.loading = False
        self.export_worker: ExportWorker | None = None
        self.model_worker: ModelWorker | None = None
        self._last_source_is_stereo = False
        self._updating = True

        self._load_worker = None
        self._preview_worker = None
        self._grab_worker = None
        self._range_worker = None
        self.preview_timer = QTimer(self)
        self.preview_timer.setSingleShot(True)
        self.preview_timer.timeout.connect(self.run_preview)
        self.scrub_timer = QTimer(self)
        self.scrub_timer.setSingleShot(True)
        self.scrub_timer.timeout.connect(self._grab_scrub_frame)
        self.range_timer = QTimer(self)
        self.range_timer.setSingleShot(True)
        self.range_timer.timeout.connect(self._reload_range_frames)

        self._build_ui()
        self._build_actions()
        self._restore()
        self._updating = False
        self._update_dependent()

        self._hw_worker = HardwareWorker(self)
        self._hw_worker.detected.connect(self._on_hardware)
        self._hw_worker.start()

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
        split.setSizes([400, 880])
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
        s = QLabel(f"3D images and videos for red-cyan glasses, VR and 3D TVs · by {PUBLISHER}")
        s.setObjectName("AppSubtitle")
        col.addWidget(t)
        col.addWidget(s)
        lay.addLayout(col)
        lay.addStretch(1)
        self.btn_theme = QPushButton()
        self.btn_theme.setObjectName("Flat")
        self.btn_theme.clicked.connect(self.toggle_theme)
        self._update_theme_button()
        lay.addWidget(self.btn_theme)
        self.btn_help = QPushButton("Help")
        self.btn_help.setObjectName("Flat")
        self.btn_help.setToolTip("Guide and basics (F1)")
        self.btn_help.clicked.connect(self.show_help)
        self.btn_info = QPushButton("Info")
        self.btn_info.setObjectName("Flat")
        self.btn_info.setToolTip("About the program, license and codecs")
        self.btn_info.clicked.connect(self.show_info)
        lay.addWidget(self.btn_help)
        lay.addWidget(self.btn_info)
        return h

    def _build_sidebar(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setMinimumWidth(370)
        scroll.setMaximumWidth(480)
        inner = QWidget()
        inner.setObjectName("Sidebar")
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(16, 16, 14, 16)
        lay.setSpacing(12)

        # --- Source
        c = Card("Source")
        self.drop = DropZone()
        self.drop.fileDropped.connect(self.open_file)
        self.drop.browseRequested.connect(self.browse)
        c.body.addWidget(self.drop)
        self.lbl_file = QLabel("No file opened yet")
        self.lbl_file.setObjectName("FileName")
        self.lbl_file.setWordWrap(True)
        self.lbl_fileinfo = QLabel("")
        self.lbl_fileinfo.setObjectName("InfoText")
        self.lbl_fileinfo.setWordWrap(True)
        c.body.addWidget(self.lbl_file)
        c.body.addWidget(self.lbl_fileinfo)
        self.cb_source = _combo(SOURCE_ITEMS)
        c.add_field("Type of source", self.cb_source)

        # part of the video
        self.trim_box = QWidget()
        tl = QVBoxLayout(self.trim_box)
        tl.setContentsMargins(0, 4, 0, 0)
        tl.setSpacing(6)
        self.chk_trim = QCheckBox("Convert only a part of the video")
        tl.addWidget(self.chk_trim)
        row = QHBoxLayout()
        row.setSpacing(6)
        self.lbl_from = QLabel("From")
        self.lbl_from.setObjectName("FieldLabel")
        self.te_start = _time_edit()
        self.lbl_to = QLabel("to")
        self.lbl_to.setObjectName("FieldLabel")
        self.te_end = _time_edit()
        for w in (self.lbl_from, self.te_start, self.lbl_to, self.te_end):
            row.addWidget(w)
        tl.addLayout(row)
        row2 = QHBoxLayout()
        row2.setSpacing(6)
        self.btn_set_start = QPushButton("Set start")
        self.btn_set_end = QPushButton("Set end")
        self.btn_set_start.setToolTip("Use the current position of the preview slider as start")
        self.btn_set_end.setToolTip("Use the current position of the preview slider as end")
        self.btn_set_start.clicked.connect(lambda: self._set_trim_from_position(True))
        self.btn_set_end.clicked.connect(lambda: self._set_trim_from_position(False))
        row2.addWidget(self.btn_set_start)
        row2.addWidget(self.btn_set_end)
        tl.addLayout(row2)
        self.trim_widgets = [self.lbl_from, self.te_start, self.lbl_to, self.te_end,
                             self.btn_set_start, self.btn_set_end]
        self.chk_trim.toggled.connect(self._on_trim_changed)
        self.te_start.timeChanged.connect(self._on_trim_changed)
        self.te_end.timeChanged.connect(self._on_trim_changed)
        self.trim_box.hide()
        c.body.addWidget(self.trim_box)
        lay.addWidget(c)

        # --- 3D
        c = Card("3D settings")
        self.cb_method = _combo(METHOD_ITEMS)
        self.lbl_method = c.add_field("3D method", self.cb_method)
        self.ai_notice = Notice()
        self.btn_ai_dl = self.ai_notice.add_button("Download model", primary=True)
        self.btn_ai_file = self.ai_notice.add_button("Choose model file …")
        self.ai_progress = QProgressBar()
        self.ai_progress.setTextVisible(False)
        self.ai_progress.hide()
        self.ai_notice.layout().addWidget(self.ai_progress)
        self.btn_ai_dl.clicked.connect(lambda: self.start_model("download", self.cb_method.currentData()))
        self.btn_ai_file.clicked.connect(self.choose_model_file)
        self.ai_notice.hide()
        c.body.addWidget(self.ai_notice)

        self.sl_strength = ValueSlider(0, 80, 25, self._fmt_strength)
        c.add_field("Depth (offset)", self.sl_strength,
                    "How strong the 3D effect is. Recommended: 1.5 – 3 %.")
        self.sl_plane = ValueSlider(-100, 100, 20, self._fmt_plane)
        self.lbl_plane_hint = QLabel()
        c.add_field("Screen plane", self.sl_plane)
        self.lbl_plane_hint.setObjectName("Hint")
        self.lbl_plane_hint.setWordWrap(True)
        c.body.addWidget(self.lbl_plane_hint)
        c.body.addSpacing(4)
        self.chk_swap = QCheckBox("Swap eyes (left ↔ right)")
        self.chk_crop = QCheckBox("Crop edges cleanly")
        self.chk_crop.setChecked(True)
        self.chk_crop.setToolTip("Removes the edge strips created by the offset.")
        c.body.addWidget(self.chk_swap)
        c.body.addWidget(self.chk_crop)
        lay.addWidget(c)

        # --- 3D effect
        c = Card("3D effect")
        self.effect_card = c
        self.cb_scene = _combo(SCENE_ITEMS)
        self.cb_scene.setToolTip("3D Smart weights its depth cues by the type of scene.\n"
                                 "Auto recognizes the scene by itself.")
        self.lbl_scene = c.add_field("Scene (3D Smart)", self.cb_scene)
        self.sl_subject = ValueSlider(0, 100, 50, self._fmt_subject)
        self.sl_subject.setToolTip("How much the main subject stands out in front of the background.")
        self.lbl_subject = c.add_field("Subject pop-out (3D Smart)", self.sl_subject)
        self.sl_emphasis = ValueSlider(-100, 100, 0, self._fmt_emphasis)
        self.sl_emphasis.setToolTip("Where the depth differences are: in the background (−) or between\n"
                                    "the near objects in the foreground (+).")
        c.add_field("Depth emphasis", self.sl_emphasis)
        self.sl_layering = ValueSlider(0, 100, 0, self._fmt_layering)
        self.sl_layering.setToolTip("Separates near and far parts into clearly distinct layers\n"
                                    "(pop-up book look). 0 = natural.")
        c.add_field("Layering", self.sl_layering)
        self.sl_softness = ValueSlider(0, 100, 20, self._fmt_softness)
        self.sl_softness.setToolTip("Crisp, cut-out edges (low) or soft transitions with fewer artifacts (high).")
        c.add_field("Edge softness", self.sl_softness)
        self.lbl_effect_hint = QLabel("Tip: check the effect with the “Depth map” view (bright = near).")
        self.lbl_effect_hint.setObjectName("Hint")
        self.lbl_effect_hint.setWordWrap(True)
        c.body.addWidget(self.lbl_effect_hint)
        self.effect_widgets = [self.sl_emphasis, self.sl_layering, self.sl_softness]
        lay.addWidget(c)

        # --- Output
        c = Card("Output")
        self.cb_layout = _combo(LAYOUT_ITEMS)
        c.add_field("3D format", self.cb_layout)
        self.cb_glasses = _combo(GLASSES_ITEMS)
        self.lbl_glasses = c.add_field("Glasses", self.cb_glasses)
        self.cb_color = _combo(COLOR_ITEMS)
        self.lbl_color = c.add_field("Color mode", self.cb_color)
        self.cb_res = _combo(RES_ITEMS)
        _select(self.cb_res, "1080p")
        c.add_field("Resolution", self.cb_res)
        self.cb_format = _combo([(v["label"], k) for k, v in media.CONTAINERS.items()])
        self.lbl_format = c.add_field("Format", self.cb_format)
        self.cb_codec = _combo([])
        self.lbl_codec = c.add_field("Video codec", self.cb_codec)
        self.cb_quality = _combo(QUALITY_ITEMS)
        self.lbl_quality = c.add_field("Quality", self.cb_quality)
        c.body.addSpacing(4)
        self.chk_audio = QCheckBox("Keep audio")
        self.chk_audio.setChecked(True)
        self.chk_444 = QCheckBox("Full color resolution 4:4:4")
        self.chk_444.setToolTip("Cleaner red/cyan edges, but larger files and\n"
                                "not every player can play it.")
        c.body.addWidget(self.chk_audio)
        c.body.addWidget(self.chk_444)
        c.body.addSpacing(4)
        self.lbl_accel = QLabel("Acceleration")
        self.lbl_accel.setObjectName("FieldLabel")
        c.body.addWidget(self.lbl_accel)
        self.chk_gpu = QCheckBox("Graphics card for 3D Deep")
        self.chk_gpu.setChecked(True)
        self.chk_gpu.setEnabled(False)
        self.lbl_gpu = QLabel("checking …")
        self.chk_hw = QCheckBox("Hardware video encoder")
        self.chk_hw.setChecked(True)
        self.chk_hw.setEnabled(False)
        self.lbl_hw = QLabel("checking …")
        for lab in (self.lbl_gpu, self.lbl_hw):
            lab.setObjectName("Hint")
            lab.setWordWrap(True)
            lab.setContentsMargins(26, 0, 0, 2)
        c.body.addWidget(self.chk_gpu)
        c.body.addWidget(self.lbl_gpu)
        c.body.addWidget(self.chk_hw)
        c.body.addWidget(self.lbl_hw)
        self.lbl_output = QLabel("")
        self.lbl_output.setObjectName("InfoText")
        self.lbl_output.setWordWrap(True)
        c.body.addSpacing(4)
        c.body.addWidget(self.lbl_output)
        self.video_only = [self.lbl_codec, self.cb_codec, self.lbl_quality, self.cb_quality,
                           self.chk_audio, self.chk_444, self.chk_hw, self.lbl_hw]
        lay.addWidget(c)
        lay.addStretch(1)

        self.sidebar_inner = inner
        scroll.setWidget(inner)

        for w in (self.cb_source, self.cb_method, self.cb_scene, self.cb_layout, self.cb_glasses, self.cb_color,
                  self.cb_res,
                  self.cb_format, self.cb_codec, self.cb_quality):
            w.currentIndexChanged.connect(self._on_changed)
        for w in (self.chk_swap, self.chk_crop, self.chk_audio, self.chk_444, self.chk_hw):
            w.toggled.connect(self._on_changed)
        self.chk_gpu.toggled.connect(self._on_gpu_toggled)
        self.sl_strength.valueChanged.connect(self._on_changed)
        self.sl_plane.valueChanged.connect(self._on_changed)
        for sl in (self.sl_subject, self.sl_emphasis, self.sl_layering, self.sl_softness):
            sl.valueChanged.connect(self._on_changed)
        return scroll

    def _build_preview(self) -> QWidget:
        w = QWidget()
        w.setObjectName("PreviewPanel")
        lay = QVBoxLayout(w)
        lay.setContentsMargins(14, 16, 16, 12)
        lay.setSpacing(10)
        top = QHBoxLayout()
        top.setSpacing(6)
        t = QLabel("Preview")
        t.setObjectName("PreviewTitle")
        top.addWidget(t)
        self.lbl_busy = QLabel("")
        self.lbl_busy.setObjectName("Hint")
        top.addSpacing(8)
        top.addWidget(self.lbl_busy)
        top.addStretch(1)
        self.view_group = QButtonGroup(self)
        self.view_group.setExclusive(True)
        for text, mode in (("3D", "anaglyph"), ("Depth map", "depth"), ("Original", "original")):
            b = QPushButton(text)
            b.setObjectName("Segment")
            b.setCheckable(True)
            b.setChecked(mode == "anaglyph")
            b.setProperty("mode", mode)
            self.view_group.addButton(b)
            top.addWidget(b)
        self.view_group.buttonClicked.connect(self._on_view)
        top.addSpacing(8)
        self.btn_refresh = QPushButton("Refresh")
        self.btn_refresh.setToolTip("Recalculate the preview (F5)")
        self.btn_refresh.clicked.connect(lambda: self.run_preview(force=True))
        top.addWidget(self.btn_refresh)
        lay.addLayout(top)
        self.preview = PreviewArea()
        lay.addWidget(self.preview, 1)

        # free preview position (videos)
        self.scrub_box = QWidget()
        sl = QHBoxLayout(self.scrub_box)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.setSpacing(10)
        self.btn_overview = QPushButton("4 frames")
        self.btn_overview.setObjectName("Segment")
        self.btn_overview.setCheckable(True)
        self.btn_overview.setChecked(True)
        self.btn_overview.setToolTip("Show four frames spread over the video")
        self.btn_overview.clicked.connect(self._show_overview)
        self.sl_pos = QSlider(Qt.Orientation.Horizontal)
        self.sl_pos.setRange(0, 0)
        self.sl_pos.setToolTip("Drag to see the 3D preview at any position in the video")
        self.sl_pos.valueChanged.connect(self._on_scrub)
        self.lbl_pos = QLabel("0:00 / 0:00")
        self.lbl_pos.setObjectName("ValueLabel")
        self.lbl_pos.setMinimumWidth(110)
        self.lbl_pos.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        sl.addWidget(self.btn_overview)
        sl.addWidget(self.sl_pos, 1)
        sl.addWidget(self.lbl_pos)
        self.scrub_box.hide()
        lay.addWidget(self.scrub_box)

        self.lbl_preview_hint = QLabel("")
        self.lbl_preview_hint.setObjectName("Hint")
        self.lbl_preview_hint.setWordWrap(True)
        lay.addWidget(self.lbl_preview_hint)
        return w

    def _build_bottom(self) -> QWidget:
        b = QFrame()
        b.setObjectName("BottomBar")
        lay = QHBoxLayout(b)
        lay.setContentsMargins(18, 10, 16, 10)
        lay.setSpacing(12)
        self.btn_reset = QPushButton("Reset")
        self.btn_reset.setToolTip("Reset all settings to their defaults")
        self.btn_reset.clicked.connect(self.reset_settings)
        lay.addWidget(self.btn_reset)
        self.btn_presets = QPushButton("Presets ▾")
        self.btn_presets.setToolTip("Save and load your own settings")
        self.presets_menu = QMenu(self)
        self.presets_menu.aboutToShow.connect(self._fill_presets_menu)
        self.btn_presets.setMenu(self.presets_menu)
        lay.addWidget(self.btn_presets)
        self.lbl_status = QLabel("Ready. Open an image or video.")
        self.lbl_status.setObjectName("Status")
        lay.addWidget(self.lbl_status, 1)
        self.progress = QProgressBar()
        self.progress.setFixedWidth(240)
        self.progress.setRange(0, 1000)
        self.progress.setTextVisible(False)
        self.progress.hide()
        lay.addWidget(self.progress)
        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.clicked.connect(self.cancel_export)
        self.btn_cancel.hide()
        lay.addWidget(self.btn_cancel)
        self.btn_batch = QPushButton("Batch …")
        self.btn_batch.setToolTip("Convert several files at once with the current settings")
        self.btn_batch.clicked.connect(self.show_batch)
        lay.addWidget(self.btn_batch)
        self.btn_export = QPushButton("Export …")
        self.btn_export.setObjectName("Primary")
        self.btn_export.setEnabled(False)
        self.btn_export.clicked.connect(self.export)
        lay.addWidget(self.btn_export)
        return b

    def _build_actions(self):
        for text, key, slot in (("Open", QKeySequence.StandardKey.Open, self.browse),
                                ("Export", QKeySequence("Ctrl+E"), self.export),
                                ("Batch", QKeySequence("Ctrl+B"), self.show_batch),
                                ("Preview", QKeySequence("F5"), lambda: self.run_preview(force=True))):
            a = QAction(text, self)
            a.setShortcut(key)
            a.triggered.connect(slot)
            self.addAction(a)
        f1 = QAction("Help F1", self)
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
        if not hasattr(self, "cb_res"):
            return f"{_num(v / 10)} %"
        px = int(round(v / 1000.0 * self._out_width()))
        return f"{_num(v / 10)} % · {px} px"

    @staticmethod
    def _fmt_subject(v: int) -> str:
        return f"{v} · " + ("subtle" if v < 35 else "normal" if v <= 65 else "strong")

    @staticmethod
    def _fmt_emphasis(v: int) -> str:
        if v == 0:
            return "0 · even"
        return f"{v:+d} · {'foreground' if v > 0 else 'background'}"

    @staticmethod
    def _fmt_layering(v: int) -> str:
        return f"{v} · " + ("natural" if v < 15 else "light layers" if v < 55 else "strong layers")

    @staticmethod
    def _fmt_softness(v: int) -> str:
        return f"{v} · " + ("crisp" if v < 30 else "medium" if v < 65 else "soft")

    @staticmethod
    def _fmt_plane(v: int) -> str:
        if v == 0:
            return "0 · center"
        return f"{v:+d} · {'back' if v > 0 else 'front'}"

    # ------------------------------------------------------------ Settings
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
            output_layout=self.cb_layout.currentData(),
            hw_encode=self.chk_hw.isChecked(),
            use_gpu=self.chk_gpu.isChecked(),
            emphasis=self.sl_emphasis.value(),
            layering=self.sl_layering.value(),
            softness=self.sl_softness.value(),
            scene=self.cb_scene.currentData() or "auto",
            subject=self.sl_subject.value(),
        )

    def _container(self) -> str:
        if self._is_image():
            return self.store.value("container", "mp4") or "mp4"
        return self.cb_format.currentData() or "mp4"

    def _is_image(self) -> bool:
        return self.info is not None and self.info.kind == "image"

    def _is_video(self) -> bool:
        return self.info is not None and self.info.kind == "video"

    def _on_changed(self, *_):
        if self._updating:
            return
        self._update_dependent()
        self.schedule_preview()

    def _update_dependent(self):
        """Update the dependencies between the settings."""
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
            anaglyph = self.cb_layout.currentData() == LAYOUT_ANAGLYPH
            for w in (self.cb_glasses, self.lbl_glasses):
                w.setEnabled(anaglyph)
            self.cb_color.setEnabled(anaglyph and self.cb_glasses.currentData() == GLASSES_RED_CYAN)
            self.lbl_color.setEnabled(self.cb_color.isEnabled())
            if stereo:
                self.lbl_plane_hint.setText("Shifts the two views against each other. "
                                            "0 = original, + = picture moves back, − = moves forward.")
            elif method == DEPTH_CLASSIC:
                self.lbl_plane_hint.setText("The whole picture is shifted as one plane. "
                                            "Higher values place it further behind the screen.")
            else:
                self.lbl_plane_hint.setText("Which depth lies exactly on the screen. "
                                            "+ = picture lies behind it (comfortable), − = pops out.")
            self._update_ai_notice(stereo, method)
            # 3D effect: only for methods with a depth map, scene/subject only for 3D Smart
            has_map = not stereo and method != DEPTH_CLASSIC
            for wdg in self.effect_widgets:
                wdg.setEnabled(has_map)
            smart = has_map and method == DEPTH_SMART
            for wdg in (self.lbl_subject, self.sl_subject):
                wdg.setVisible(smart)
            # the scene choice only matters for the classical fallback (built-in network missing)
            for wdg in (self.lbl_scene, self.cb_scene):
                wdg.setVisible(smart and not _smart_net_ok())
            self.lbl_effect_hint.setText(
                "Tip: check the effect with the “Depth map” view (bright = near)." if has_map else
                "The 3D effect needs a depth map – not available for the classic offset and 3D sources.")

            # Output
            is_img = self._is_image()
            for w in self.video_only:
                w.setVisible(not is_img)
            self.cb_res.setItemText(0, "Original" if is_img else "Original (min. 720p)")
            if is_img:
                self.lbl_format.setText("Image format")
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
                self.chk_444.setToolTip(
                    "FFV1 always keeps the full color resolution." if lossless else
                    "Saved as ProRes 4444." if codec == "prores" else
                    "Cleaner red/cyan edges, but larger files and\nnot every player can play it.")
                self.chk_audio.setEnabled(bool(self.info is None or self.info.has_audio))
            self.trim_box.setVisible(self._is_video())
            for w in self.trim_widgets:
                w.setEnabled(self.chk_trim.isChecked())
            self.scrub_box.setVisible(self._is_video())
            self._update_hw_label()
            self._update_output_label()
            self._update_preview_hint()
            self.sl_strength.refresh()
        finally:
            self._updating = False

    def _update_ai_notice(self, stereo: bool, method: str):
        needs = not stereo and method in AI_METHODS and method not in self.ai_models
        if needs and depth_ai.model_available(method) and self.model_worker is None:
            QTimer.singleShot(0, lambda m=method: self.start_model("load", m))
        info = depth_ai.MODELS.get(method)
        if needs and info:
            if self.model_worker is not None and self.model_worker.key == method:
                text = f"{MODEL_LABELS[method]}: loading the model {info['name']} …"
            elif depth_ai.model_available(method):
                text = f"{MODEL_LABELS[method]}: loading the model {info['name']} …"
            else:
                text = (f"{MODEL_LABELS[method]} needs the model {info['name']} once "
                        f"(approx. {info['size_mb']} MB). It is stored locally – after that "
                        f"everything runs offline.")
            self.ai_notice.text.setText(text)
            busy = self.model_worker is not None or depth_ai.model_available(method)
            self.btn_ai_dl.setVisible(not depth_ai.model_available(method))
            self.btn_ai_file.setVisible(not depth_ai.model_available(method))
            self.btn_ai_dl.setEnabled(not busy)
            self.btn_ai_file.setEnabled(not busy)
        # check again: the model may have been loaded in the meantime
        self.ai_notice.setVisible(not stereo and method in AI_METHODS and method not in self.ai_models)

    def _trim_range(self):
        """(start, end) in seconds when only a part is converted, otherwise (None, None)."""
        if not (self._is_video() and self.chk_trim.isChecked()):
            return None, None
        return _secs(self.te_start.time()), _secs(self.te_end.time())

    def _update_output_label(self):
        if self.info is None:
            self.lbl_output.setText("")
            return
        s = self.current_settings()
        w, h = media.frame_size_for(self.info, s)
        if self.info.kind == "image":
            self.lbl_output.setText(f"Result: {w} × {h} px · {s.image_format.upper()}")
            return
        txt = f"Result: {w} × {h} px · {_fps_text(self.info.fps_float)} fps (same as source)"
        a, b = self._trim_range()
        if a is not None:
            if b - a < 0.1:
                txt += "\n⚠ The end of the part must be after its start."
            else:
                txt += f"\nPart: {media.format_time(a)} – {media.format_time(b)} ({media.format_time(b - a)})"
        if min(self.info.width, self.info.height) < 720 and s.resolution == "original":
            txt += "\nSource is smaller than 720p – it will be upscaled to 720p."
        if s.keep_audio and not self.info.has_audio:
            txt += "\nThe source has no audio track."
        if s.output_layout == LAYOUT_SBS and w > 4096 and s.codec == "h264":
            txt += "\nVery wide video – H.265 is recommended for VR headsets."
        self.lbl_output.setText(txt)

    def _update_preview_hint(self):
        layout = self.cb_layout.currentData()
        if layout == LAYOUT_ANAGLYPH:
            txt = "Put on your glasses: red on the left, cyan on the right."
        elif layout == LAYOUT_SBS:
            txt = "Side-by-side: left eye on the left, right eye on the right – for VR headsets and 3D players."
        else:
            txt = "Half side-by-side / over-under: switch your 3D TV to the matching 3D mode."
        if self._is_video():
            txt += " Drag the slider below the preview to see any position – click a frame to enlarge it."
        self.lbl_preview_hint.setText(txt)

    # ------------------------------------------------------------ Acceleration
    def _on_hardware(self, gpu_label, encoders: dict):
        self.gpu_label, self.hw_encoders = gpu_label, encoders or {}
        self.hw_checked = True
        self._updating = True
        try:
            if gpu_label:
                self.lbl_gpu.setText(f"{gpu_label} – used when it is faster than the processor")
                self.chk_gpu.setEnabled(True)
                self.chk_gpu.setChecked(self.store.value("use_gpu", "true") in (True, "true"))
            else:
                self.lbl_gpu.setText("Not available – the processor is used.")
                self.chk_gpu.setChecked(False)
                self.chk_gpu.setEnabled(False)
        finally:
            self._updating = False
        self._update_hw_label()

    def _update_hw_label(self):
        if not self.hw_checked:
            return  # detection still running ("checking …")
        codec = self.cb_codec.currentData()
        enc = self.hw_encoders.get(codec) if codec in ("h264", "h265") else None
        if enc:
            self.lbl_hw.setText(f"{enc[1]} – much faster" +
                                (" (not with 4:4:4)" if self.chk_444.isChecked() else ""))
            self.chk_hw.setEnabled(not self.chk_444.isChecked())
        elif not self.hw_encoders:
            self.lbl_hw.setText("Not available – the software encoder is used.")
            self.chk_hw.setEnabled(False)
        else:
            self.lbl_hw.setText("Only for H.264 and H.265.")
            self.chk_hw.setEnabled(False)

    def _on_gpu_toggled(self, on: bool):
        if self._updating:
            return
        self.store.setValue("use_gpu", "true" if on else "false")
        # reload loaded models on the new device
        keys = list(self.ai_models)
        self.ai_models.clear()
        self.depth_cache.clear()
        self._update_dependent()
        if keys:
            method = self.cb_method.currentData()
            key = method if method in keys else keys[0]
            self.start_model("load", key)

    # ------------------------------------------------------------ Loading files
    def browse(self):
        if self._busy():
            return
        start = self.store.value("last_dir", str(Path.home()))
        exts = " ".join(f"*{e}" for e in sorted(media.VIDEO_EXTENSIONS | media.IMAGE_EXTENSIONS))
        vids = " ".join(f"*{e}" for e in sorted(media.VIDEO_EXTENSIONS))
        imgs = " ".join(f"*{e}" for e in sorted(media.IMAGE_EXTENSIONS))
        path, _ = QFileDialog.getOpenFileName(
            self, "Open image or video", start,
            f"Images and videos ({exts});;Videos ({vids});;Images ({imgs});;All files (*)")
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
                                "This file format is not supported.\n\n"
                                "Videos: MP4, MOV, MKV, AVI\nImages: JPG, PNG, BMP, TIFF, WEBP")
            return
        self.store.setValue("last_dir", str(Path(path).parent))
        self.loading = True
        self.btn_export.setEnabled(False)
        self.lbl_status.setText(f"Loading “{Path(path).name}” …")
        self.preview.set_message("Loading file …")
        w = LoadWorker(path, parent=self)
        w.loaded.connect(self._on_loaded)
        w.failed.connect(self._on_load_failed)
        w.finished.connect(w.deleteLater)
        self._load_worker = w
        w.start()

    def _on_loaded(self, info, frames):
        self.loading = False
        self.info, self.frames = info, frames
        self.single = None
        self.preview_mode = "overview"
        self.file_gen += 1
        self.range_gen += 1
        self.depth_cache.clear()
        name = Path(info.path).name
        self.lbl_file.setText(name)
        if info.kind == "image":
            self.lbl_fileinfo.setText(f"Image · {info.width} × {info.height} px")
        else:
            audio = f"Audio: {info.acodec.upper()}" if info.has_audio else "no audio"
            self.lbl_fileinfo.setText(
                f"Video · {info.width} × {info.height} · {_fps_text(info.fps_float)} fps"
                f" · {media.format_time(info.duration)} · {info.vcodec.upper()} · {audio}")
        self._updating = True
        # image format / container choice depending on the file type
        self.cb_format.clear()
        if info.kind == "image":
            for label, k in IMAGE_FORMATS:
                self.cb_format.addItem(label, k)
            _select(self.cb_format, self.store.value("image_format", "png"))
        else:
            for k, v in media.CONTAINERS.items():
                self.cb_format.addItem(v["label"], k)
            _select(self.cb_format, self.store.value("container", "mp4"))
            # trim range and preview position
            end = _qtime(math.ceil(info.duration))
            for te in (self.te_start, self.te_end):
                te.setMaximumTime(end)
            self.chk_trim.setChecked(False)
            self.te_start.setTime(QTime(0, 0, 0))
            self.te_end.setTime(end)
            self.sl_pos.setRange(0, max(0, int(info.duration * 10)))
            self.sl_pos.setValue(0)
            self.btn_overview.setChecked(True)
            self._update_pos_label()
        # very wide videos are almost always full side-by-side
        if info.width / max(1, info.height) >= 3.0 and self.cb_source.currentData() == SOURCE_2D:
            _select(self.cb_source, SOURCE_SBS)
            self.lbl_status.setText("Very wide picture detected – source set to “side-by-side”.")
        else:
            self.lbl_status.setText(f"“{name}” loaded.")
        self._updating = False
        self._update_dependent()
        self.btn_export.setEnabled(True)
        self.run_preview(force=True)

    def _on_load_failed(self, msg: str):
        self.loading = False
        self.lbl_status.setText("The file could not be loaded.")
        self.preview.set_message("The file could not be loaded.")
        self.btn_export.setEnabled(self.info is not None)
        QMessageBox.critical(self, APP_NAME, msg)

    # ------------------------------------------------------------ Part of the video
    def _on_trim_changed(self, *_):
        if self._updating or not self._is_video():
            return
        self._update_dependent()
        self.range_timer.start(450)

    def _set_trim_from_position(self, is_start: bool):
        t = _qtime(self.sl_pos.value() / 10.0)
        (self.te_start if is_start else self.te_end).setTime(t)

    def _reload_range_frames(self):
        if not self._is_video() or self._busy():
            return
        a, b = self._trim_range()
        if a is not None and b - a < 0.1:
            return
        w = LoadWorker(self.info.path, info=self.info, start=a, end=b, parent=self)
        w.loaded.connect(self._on_range_frames)
        w.finished.connect(w.deleteLater)
        self._range_worker = w
        w.start()

    def _on_range_frames(self, info, frames):
        if self.info is None or info.path != self.info.path:
            return
        self.frames = frames
        self.range_gen += 1
        if self.preview_mode == "overview":
            self.run_preview(force=True)

    # ------------------------------------------------------------ Free preview position
    def _update_pos_label(self):
        if self.info is None:
            return
        self.lbl_pos.setText(f"{media.format_time(self.sl_pos.value() / 10.0)} / "
                             f"{media.format_time(self.info.duration)}")

    def _on_scrub(self, v: int):
        if self._updating or not self._is_video():
            return
        self._update_pos_label()
        self.scrub_timer.start(120)

    def _grab_scrub_frame(self):
        if not self._is_video():
            return
        self.grab_token += 1
        w = GrabWorker(self.grab_token, self.info.path, self.sl_pos.value() / 10.0, self)
        w.grabbed.connect(self._on_grabbed)
        w.finished.connect(w.deleteLater)
        self._grab_worker = w
        w.start()

    def _on_grabbed(self, token: int, t: float, frame):
        if token != self.grab_token or frame is None:
            return
        self.single = (t, frame)
        self.preview_mode = "single"
        self.btn_overview.setChecked(False)
        self.run_preview(force=True)

    def _show_overview(self):
        self.preview_mode = "overview"
        self.btn_overview.setChecked(True)
        self.run_preview(force=True)

    # ------------------------------------------------------------ Preview
    def _on_view(self, btn):
        self.view_mode = btn.property("mode")
        self.run_preview(force=True)

    def schedule_preview(self, delay: int = 160):
        if self.info is not None:
            self.preview_timer.start(delay)

    def current_ai(self, s: Settings | None = None):
        s = s or self.current_settings()
        if s.source_type != SOURCE_2D or s.depth_method not in AI_METHODS:
            return None
        return self.ai_models.get(s.depth_method)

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
        ai = self.current_ai(s)
        if self.preview_mode == "single" and self.single is not None:
            frames = [self.single]
            keys = [(self.file_gen, "t", round(self.single[0], 2))]
        else:
            frames = self.frames
            keys = [(self.file_gen, "overview", self.range_gen, i) for i in range(len(frames))]
        busy_text = "3D Deep is calculating depth …" if ai is not None else "calculating …"
        self.lbl_busy.setText(busy_text)
        w = PreviewWorker(self.preview_token, self.info, frames, s, self.view_mode,
                          self.depth_cache, keys, ai, self)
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
            msg = "No depth map – no depth is calculated for “Classic offset” and 3D sources."
        self.preview.set_items(items, msg)
        if note:
            self.lbl_status.setText(note)

    def _on_preview_failed(self, token: int, msg: str):
        if token == self.preview_token:
            self.preview.set_message("Preview error:\n" + msg)

    def _on_preview_finished(self):
        self.preview_running = False
        self.lbl_busy.setText("")
        if self.preview_pending:
            self.run_preview()

    # ------------------------------------------------------------ 3D Deep models
    def choose_model_file(self):
        key = self.cb_method.currentData()
        if key not in AI_METHODS:
            return
        info = depth_ai.MODELS[key]
        path, _ = QFileDialog.getOpenFileName(
            self, f"Choose {info['name']} model ({info['source_file']})", str(Path.home()),
            "ONNX model (*.onnx)")
        if path:
            self.start_model("file", key, path)

    def start_model(self, mode: str, key: str, local_file: str = ""):
        if self.model_worker is not None or key not in AI_METHODS:
            return
        if mode == "load" and key in self.ai_models:
            return
        if mode == "download":
            self.ai_progress.setRange(0, 0)
            self.ai_progress.show()
            self.lbl_status.setText(f"Downloading the {MODEL_LABELS[key]} model …")
        else:
            self.lbl_status.setText(f"Loading the {MODEL_LABELS[key]} model …")
        w = ModelWorker(mode, key, local_file, self.chk_gpu.isChecked() and self.gpu_label is not None, self)
        w.progress.connect(self._on_model_progress)
        w.ready.connect(self._on_model_ready)
        w.failed.connect(self._on_model_failed)
        w.finished.connect(self._on_model_finished)
        w.finished.connect(w.deleteLater)
        self.model_worker = w
        self._update_dependent()
        w.start()

    def _on_model_progress(self, done: int, total: int):
        if total > 0:
            self.ai_progress.setRange(0, 1000)
            self.ai_progress.setValue(int(done * 1000 / total))
            self.lbl_status.setText(f"Downloading model … {done / 1e6:.0f} of {total / 1e6:.0f} MB")

    def _on_model_ready(self, key: str, model):
        self.ai_models[key] = model
        self.lbl_status.setText(f"{MODEL_LABELS[key]} ready – {model.name} on the {model.device}.")

    def _on_model_failed(self, key: str, msg: str):
        self.lbl_status.setText(f"{MODEL_LABELS.get(key, '3D Deep')} model not available.")
        info = depth_ai.MODELS.get(key, {})
        QMessageBox.warning(self, APP_NAME,
                            "The model could not be loaded.\n\n" + msg +
                            f"\n\nAlternatively, download the file “{info.get('source_file', '')}” yourself "
                            f"({info.get('url', '')}) and load it via “Choose model file …”.")

    def _on_model_finished(self):
        self.model_worker = None
        self.ai_progress.hide()
        self._update_dependent()
        self.schedule_preview(0)
        # load the other selected model if it is waiting
        method = self.cb_method.currentData()
        if method in AI_METHODS and method not in self.ai_models and depth_ai.model_available(method):
            QTimer.singleShot(0, lambda: self.start_model("load", method))

    # ------------------------------------------------------------ Export
    def _busy(self) -> bool:
        return self.export_worker is not None or self.loading

    def _settings_for_export(self) -> tuple[Settings, object] | None:
        """Current settings plus model; asks if the 3D Deep model is missing."""
        s = self.current_settings()
        ai = self.current_ai(s)
        if s.depth_method in AI_METHODS and s.source_type == SOURCE_2D and ai is None:
            r = QMessageBox.question(
                self, APP_NAME,
                f"The {MODEL_LABELS[s.depth_method]} model is not loaded yet.\n\n"
                "Use 3D Smart (no download) instead?")
            if r != QMessageBox.StandardButton.Yes:
                return None
            s.depth_method = DEPTH_SMART
        return s, ai

    def export(self):
        if self.info is None or self._busy():
            return
        a, b = self._trim_range()
        if a is not None and b - a < 0.1:
            QMessageBox.warning(self, APP_NAME, "The end of the part must be after its start.")
            return
        prepared = self._settings_for_export()
        if prepared is None:
            return
        s, ai = prepared
        src = Path(self.info.path)
        if self.info.kind == "image":
            ext = s.image_format
            flt = "PNG image (*.png)" if ext == "png" else "JPEG image (*.jpg *.jpeg)"
        else:
            ext = s.container
            flt = f"{media.CONTAINERS[ext]['label']} video (*.{ext})"
        start_dir = self.store.value("export_dir", str(src.parent))
        suffix = {"anaglyph": "3D", "sbs": "3D_SBS", "hsbs": "3D_HSBS", "hou": "3D_HOU"}.get(s.output_layout, "3D")
        suggestion = str(Path(start_dir) / f"{src.stem}_{suffix}.{ext}")
        path, _ = QFileDialog.getSaveFileName(self, "Save 3D file", suggestion, flt)
        if not path:
            return
        valid = {".jpg", ".jpeg"} if ext == "jpg" else {f".{ext}"}
        if Path(path).suffix.lower() not in valid:
            path += f".{ext}"
        try:
            if Path(path).resolve() == src.resolve():
                QMessageBox.warning(self, APP_NAME, "The source file cannot be overwritten.")
                return
        except OSError:
            pass
        self.store.setValue("export_dir", str(Path(path).parent))
        self._save()

        w = ExportWorker(self.info, path, s, ai, a, b, self)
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
            self.lbl_status.setText("Converting image …")
        else:
            self.progress.setRange(0, 1000)
            self.progress.setValue(0)
            self.lbl_status.setText("Converting video …")
        w.start()

    def _set_busy(self, busy: bool):
        self.sidebar_inner.setEnabled(not busy)
        self.btn_export.setEnabled(not busy and self.info is not None)
        for b in (self.btn_refresh, self.btn_reset, self.btn_presets, self.btn_batch, self.sl_pos,
                  self.btn_overview, self.btn_theme):
            b.setEnabled(not busy)
        for b in self.view_group.buttons():
            b.setEnabled(not busy)
        self.progress.setVisible(busy)
        self.btn_cancel.setVisible(busy)
        self.btn_cancel.setEnabled(True)

    def _on_export_progress(self, done: int, total: int, fps: float):
        self.progress.setValue(int(min(1.0, done / max(1, total)) * 1000))
        remaining = max(0, total - done) / fps if fps > 0 else 0
        self.lbl_status.setText(
            f"Frame {done:,} of ~{total:,}" +
            f" · {_num(fps)} frames/s · approx. {media.format_time(remaining)} left")

    def _on_export_done(self, path: str, warning: str):
        self.lbl_status.setText(f"Done: {Path(path).name}")
        box = QMessageBox(self)
        box.setWindowTitle(APP_NAME)
        box.setIcon(QMessageBox.Icon.Warning if warning else QMessageBox.Icon.Information)
        box.setText("The 3D file has been saved.")
        box.setInformativeText(path + (f"\n\n{warning}" if warning else ""))
        btn_open = box.addButton("Open folder", QMessageBox.ButtonRole.ActionRole)
        box.addButton("OK", QMessageBox.ButtonRole.AcceptRole)
        box.exec()
        if box.clickedButton() == btn_open:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(path).parent)))

    def _on_export_failed(self, msg: str):
        self.lbl_status.setText("Export failed.")
        QMessageBox.critical(self, APP_NAME, "An error occurred during conversion:\n\n" + msg)

    def _on_export_cancelled(self):
        self.lbl_status.setText("Export canceled.")

    def _on_export_finished(self):
        self.export_worker = None
        self._set_busy(False)

    def cancel_export(self):
        if self.export_worker is not None:
            self.export_worker.cancel()
            self.btn_cancel.setEnabled(False)
            self.lbl_status.setText("Canceling …")

    # ------------------------------------------------------------ Batch
    def batch_context(self):
        """Settings and model for the batch dialog (None if the user canceled)."""
        return self._settings_for_export()

    def show_batch(self):
        if self._busy():
            return
        self._save()
        dlg = BatchDialog(self, self.store)
        dlg.exec()

    # ------------------------------------------------------------ Dialogs
    def show_help(self):
        HelpDialog(self).exec()

    def show_info(self):
        InfoDialog(self.icon, self).exec()

    # ------------------------------------------------------------ Presets
    def _presets(self) -> dict:
        try:
            data = json.loads(self.store.value("presets", "") or "{}")
            return data if isinstance(data, dict) else {}
        except (ValueError, TypeError):
            return {}

    def _fill_presets_menu(self):
        m = self.presets_menu
        m.clear()
        m.addAction("Save current settings as preset …", lambda *_: self.save_preset())
        presets = self._presets()
        if presets:
            m.addSeparator()
            for name in sorted(presets, key=str.lower):
                m.addAction(name, lambda *_, n=name: self.load_preset(n))
            m.addSeparator()
            sub = m.addMenu("Delete preset")
            for name in sorted(presets, key=str.lower):
                sub.addAction(name, lambda *_, n=name: self.delete_preset(n))

    def save_preset(self, name: str | None = None):
        if name is None:
            name, ok = QInputDialog.getText(self, "Save preset", "Name of the preset:")
            if not ok:
                return
        name = (name or "").strip()
        if not name:
            return
        presets = self._presets()
        if name in presets and self.isVisible():
            r = QMessageBox.question(self, APP_NAME, f"Replace the preset “{name}”?")
            if r != QMessageBox.StandardButton.Yes:
                return
        d = self.current_settings().to_dict()
        d.pop("source_type", None)
        presets[name] = d
        self.store.setValue("presets", json.dumps(presets))
        self.lbl_status.setText(f"Preset “{name}” saved.")

    def load_preset(self, name: str):
        d = self._presets().get(name)
        if d is None:
            return
        s = Settings.from_dict(d)
        s.source_type = self.cb_source.currentData()
        self._apply_settings(s)
        self.lbl_status.setText(f"Preset “{name}” loaded.")

    def delete_preset(self, name: str):
        presets = self._presets()
        if presets.pop(name, None) is not None:
            self.store.setValue("presets", json.dumps(presets))
            self.lbl_status.setText(f"Preset “{name}” deleted.")

    # ------------------------------------------------------------ Saving
    def _restore(self):
        geo = self.store.value("geometry")
        if geo is not None:
            self.restoreGeometry(geo)
        raw = self.store.value("settings", "")
        try:
            s = Settings.from_dict(json.loads(raw)) if raw else Settings()
        except (ValueError, TypeError):
            s = Settings()
        s.source_type = SOURCE_2D  # the source type is deliberately not remembered
        self._apply_settings(s)
        self.store.setValue("codec", s.codec)

    def _apply_settings(self, s: Settings):
        """Show the given settings in the user interface."""
        self._updating = True
        try:
            _select(self.cb_source, s.source_type)
            self._last_source_is_stereo = s.source_type in STEREO_SOURCES
            _select(self.cb_method, s.depth_method)
            self.sl_strength.setValue(int(round(s.strength * 10)))
            self.sl_plane.setValue(s.plane)
            _select(self.cb_layout, s.output_layout)
            _select(self.cb_glasses, s.glasses)
            _select(self.cb_color, s.color_mode)
            self.chk_swap.setChecked(s.swap_eyes)
            self.chk_crop.setChecked(s.crop_edges)
            _select(self.cb_res, s.resolution)
            _select(self.cb_format, s.image_format if self._is_image() else s.container)
            self.cb_codec.clear()  # the matching codec list is rebuilt in _update_dependent
            self.cb_codec.addItem(media.CODECS.get(s.codec, "H.264 / AVC"), s.codec)
            _select(self.cb_quality, s.quality)
            self.chk_audio.setChecked(s.keep_audio)
            self.chk_444.setChecked(s.chroma444)
            self.chk_hw.setChecked(s.hw_encode)
            _select(self.cb_scene, s.scene)
            self.sl_subject.setValue(s.subject)
            self.sl_emphasis.setValue(s.emphasis)
            self.sl_layering.setValue(s.layering)
            self.sl_softness.setValue(s.softness)
        finally:
            self._updating = False
        self._update_dependent()
        self.schedule_preview()

    def reset_settings(self):
        """Reset all settings to their defaults (theme, presets and source type stay as they are)."""
        if self._busy():
            return
        defaults = Settings()
        defaults.source_type = self.cb_source.currentData()
        self.store.setValue("codec", defaults.codec)
        self.store.setValue("container", defaults.container)
        self.store.setValue("image_format", defaults.image_format)
        self._apply_settings(defaults)
        self.lbl_status.setText("All settings were reset to their defaults.")

    # ------------------------------------------------------------ Theme
    def _update_theme_button(self):
        if style.current == "dark":
            self.btn_theme.setText("☀  Light")
            self.btn_theme.setToolTip("Switch to the light theme")
        else:
            self.btn_theme.setText("☾  Dark")
            self.btn_theme.setToolTip("Switch to the dark theme")

    def toggle_theme(self):
        new = "light" if style.current == "dark" else "dark"
        style.apply_theme(QApplication.instance(), new, ASSETS)
        self.store.setValue("theme", new)
        self._update_theme_button()
        for t in self.preview.tiles:
            t.update()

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
            r = QMessageBox.question(self, APP_NAME, "An export is still running. Cancel it and quit?")
            if r != QMessageBox.StandardButton.Yes:
                e.ignore()
                return
            self.export_worker.cancel()
            self.export_worker.wait(15000)
        if self.model_worker is not None:
            self.model_worker.cancel()
            self.model_worker.wait(5000)
        for w in (self._load_worker, self._preview_worker, self._grab_worker, self._range_worker,
                  self._hw_worker):
            try:
                if w is not None and w.isRunning():
                    w.wait(10000)
            except RuntimeError:  # object has already been deleted by Qt
                pass
        self._save()
        super().closeEvent(e)
