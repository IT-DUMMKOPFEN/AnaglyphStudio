"""Batch conversion: several files one after the other with the current settings."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QDialog, QFileDialog, QHBoxLayout, QLabel,
                               QListWidget, QListWidgetItem, QMessageBox, QProgressBar, QPushButton,
                               QVBoxLayout)

from .. import APP_NAME, media
from .workers import BatchWorker

_STATUS = {"waiting": "waiting", "running": "converting …", "ok": "✓ done", "skipped": "skipped",
           "error": "✗ error"}


class BatchDialog(QDialog):
    def __init__(self, main_window, store):
        super().__init__(main_window)
        self.main = main_window
        self.store = store
        self.worker: BatchWorker | None = None
        self.files: list[str] = []
        self.out_dir: str = store.value("batch_out_dir", "") or ""
        self.setWindowTitle(f"Batch conversion – {APP_NAME}")
        self.resize(720, 560)
        self.setMinimumSize(560, 440)
        self.setAcceptDrops(True)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 18, 18, 14)
        lay.setSpacing(10)
        head = QLabel("Convert several images and videos one after the other.")
        head.setObjectName("CardTitle")
        lay.addWidget(head)
        hint = QLabel("All files use the current settings of the main window (3D method, depth, 3D format, "
                      "resolution, format …). The result is saved as “name_3D” next to each file or in a "
                      "folder of your choice. You can also drag files and folders into the list.")
        hint.setObjectName("Hint")
        hint.setWordWrap(True)
        lay.addWidget(hint)

        self.list = QListWidget()
        self.list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        lay.addWidget(self.list, 1)

        row = QHBoxLayout()
        self.btn_add = QPushButton("Add files …")
        self.btn_folder = QPushButton("Add folder …")
        self.btn_remove = QPushButton("Remove")
        self.btn_clear = QPushButton("Clear list")
        for b in (self.btn_add, self.btn_folder, self.btn_remove, self.btn_clear):
            row.addWidget(b)
        row.addStretch(1)
        lay.addLayout(row)
        self.btn_add.clicked.connect(self.add_files)
        self.btn_folder.clicked.connect(self.add_folder)
        self.btn_remove.clicked.connect(self.remove_selected)
        self.btn_clear.clicked.connect(self.clear)

        out = QHBoxLayout()
        self.chk_folder = QCheckBox("Save into one folder:")
        self.lbl_folder = QLabel(self.out_dir or "(none chosen)")
        self.lbl_folder.setObjectName("InfoText")
        self.btn_choose = QPushButton("Choose …")
        out.addWidget(self.chk_folder)
        out.addWidget(self.lbl_folder, 1)
        out.addWidget(self.btn_choose)
        lay.addLayout(out)
        self.chk_folder.setChecked(bool(self.out_dir) and store.value("batch_use_folder", "false") == "true")
        self.btn_choose.clicked.connect(self.choose_folder)
        self.chk_skip = QCheckBox("Skip files whose result already exists")
        self.chk_skip.setChecked(store.value("batch_skip", "true") == "true")
        lay.addWidget(self.chk_skip)

        self.lbl_status = QLabel("Add files to start.")
        self.lbl_status.setObjectName("InfoText")
        lay.addWidget(self.lbl_status)
        self.bar_file = QProgressBar()
        self.bar_file.setTextVisible(False)
        self.bar_file.setRange(0, 1000)
        self.bar_all = QProgressBar()
        self.bar_all.setTextVisible(False)
        lay.addWidget(self.bar_file)
        lay.addWidget(self.bar_all)

        bottom = QHBoxLayout()
        bottom.addStretch(1)
        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.setEnabled(False)
        self.btn_cancel.clicked.connect(self.cancel)
        self.btn_close = QPushButton("Close")
        self.btn_close.clicked.connect(self.close)
        self.btn_start = QPushButton("Start")
        self.btn_start.setObjectName("Primary")
        self.btn_start.clicked.connect(self.start)
        for b in (self.btn_cancel, self.btn_close, self.btn_start):
            bottom.addWidget(b)
        lay.addLayout(bottom)
        self._update_buttons()

    # ---------------------------------------------------------------- list
    def _add_paths(self, paths):
        added = 0
        for p in paths:
            p = str(p)
            if (media.is_video(p) or media.is_image(p)) and p not in self.files:
                self.files.append(p)
                item = QListWidgetItem(f"{Path(p).name}    —    {_STATUS['waiting']}")
                item.setToolTip(p)
                self.list.addItem(item)
                added += 1
        self.lbl_status.setText(f"{len(self.files)} file(s) in the list.")
        self._update_buttons()
        return added

    def add_files(self):
        exts = " ".join(f"*{e}" for e in sorted(media.VIDEO_EXTENSIONS | media.IMAGE_EXTENSIONS))
        start = self.store.value("last_dir", str(Path.home()))
        paths, _ = QFileDialog.getOpenFileNames(self, "Add images and videos", start,
                                                f"Images and videos ({exts});;All files (*)")
        self._add_paths(paths)

    def _folder_files(self, folder: str):
        return sorted((p for p in Path(folder).iterdir() if p.is_file()), key=lambda p: p.name.lower())

    def add_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Add all images and videos of a folder",
                                                  self.store.value("last_dir", str(Path.home())))
        if folder:
            if not self._add_paths(self._folder_files(folder)):
                QMessageBox.information(self, APP_NAME, "No supported images or videos were found in this folder.")

    def remove_selected(self):
        rows = sorted((self.list.row(i) for i in self.list.selectedItems()), reverse=True)
        for r in rows:
            self.list.takeItem(r)
            del self.files[r]
        self.lbl_status.setText(f"{len(self.files)} file(s) in the list.")
        self._update_buttons()

    def clear(self):
        self.list.clear()
        self.files.clear()
        self.lbl_status.setText("Add files to start.")
        self._update_buttons()

    def choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Folder for the results",
                                                  self.out_dir or str(Path.home()))
        if folder:
            self.out_dir = folder
            self.lbl_folder.setText(folder)
            self.chk_folder.setChecked(True)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        if self.worker is not None:
            return
        paths = []
        for u in e.mimeData().urls():
            if u.isLocalFile():
                p = Path(u.toLocalFile())
                paths.extend(self._folder_files(str(p)) if p.is_dir() else [p])
        self._add_paths(paths)

    def _set_item(self, row: int, status: str, msg: str = ""):
        item = self.list.item(row)
        if item is not None:
            text = f"{Path(self.files[row]).name}    —    {_STATUS.get(status, status)}"
            if msg:
                text += f"  ({msg})"
            item.setText(text)
            self.list.scrollToItem(item)

    def _update_buttons(self):
        running = self.worker is not None
        for b in (self.btn_add, self.btn_folder, self.btn_remove, self.btn_clear, self.btn_choose,
                  self.chk_folder, self.chk_skip):
            b.setEnabled(not running)
        self.btn_start.setEnabled(not running and bool(self.files))
        self.btn_cancel.setEnabled(running)
        self.btn_close.setEnabled(not running)

    # ---------------------------------------------------------------- run
    def start(self):
        if not self.files or self.worker is not None:
            return
        if self.chk_folder.isChecked() and not self.out_dir:
            self.choose_folder()
            if not self.out_dir:
                return
        ctx = self.main.batch_context()
        if ctx is None:
            return
        settings, ai = ctx
        self.store.setValue("batch_out_dir", self.out_dir)
        self.store.setValue("batch_use_folder", "true" if self.chk_folder.isChecked() else "false")
        self.store.setValue("batch_skip", "true" if self.chk_skip.isChecked() else "false")
        for r in range(len(self.files)):
            self._set_item(r, "waiting")
        self.bar_all.setRange(0, len(self.files))
        self.bar_all.setValue(0)
        self.bar_file.setValue(0)
        self.worker = BatchWorker(list(self.files), self.out_dir if self.chk_folder.isChecked() else None,
                                  settings, ai, self.chk_skip.isChecked(), self)
        self.worker.file_started.connect(self._on_started)
        self.worker.progress.connect(self._on_progress)
        self.worker.file_done.connect(self._on_file_done)
        self.worker.all_done.connect(self._on_all_done)
        self.worker.finished.connect(self._on_finished)
        self._update_buttons()
        self.worker.start()

    def _on_started(self, row: int):
        self._set_item(row, "running")
        self.bar_file.setRange(0, 0 if media.is_image(self.files[row]) else 1000)
        self.bar_file.setValue(0)
        self.lbl_status.setText(f"File {row + 1} of {len(self.files)}: {Path(self.files[row]).name}")

    def _on_progress(self, row: int, done: int, total: int, fps: float):
        self.bar_file.setRange(0, 1000)
        self.bar_file.setValue(int(min(1.0, done / max(1, total)) * 1000))
        remaining = max(0, total - done) / fps if fps > 0 else 0
        self.lbl_status.setText(f"File {row + 1} of {len(self.files)}: {Path(self.files[row]).name} · "
                                f"frame {done:,} of ~{total:,} · approx. {media.format_time(remaining)} left")

    def _on_file_done(self, row: int, status: str, msg: str):
        self._set_item(row, status, msg)
        self.bar_all.setValue(row + 1)
        self.bar_file.setRange(0, 1000)
        self.bar_file.setValue(1000)

    def _on_all_done(self, ok: int, skipped: int, errors: int, canceled: bool):
        parts = [f"{ok} converted"]
        if skipped:
            parts.append(f"{skipped} skipped")
        if errors:
            parts.append(f"{errors} with errors")
        self.lbl_status.setText(("Canceled – " if canceled else "Finished – ") + ", ".join(parts) + ".")

    def _on_finished(self):
        self.worker = None
        self._update_buttons()

    def cancel(self):
        if self.worker is not None:
            self.worker.cancel()
            self.btn_cancel.setEnabled(False)
            self.lbl_status.setText("Canceling after the current frame …")

    def closeEvent(self, e):
        if self.worker is not None:
            r = QMessageBox.question(self, APP_NAME, "The batch conversion is still running. Cancel it?")
            if r != QMessageBox.StandardButton.Yes:
                e.ignore()
                return
            self.worker.cancel()
            self.worker.wait(15000)
        super().closeEvent(e)

    def reject(self):
        # Esc key: behave like the close button
        if self.worker is None:
            super().reject()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Delete and self.worker is None:
            self.remove_selected()
            return
        super().keyPressEvent(e)
