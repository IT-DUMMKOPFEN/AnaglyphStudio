"""Background threads so the user interface never freezes."""
from __future__ import annotations

import copy
import traceback

import cv2
from PySide6.QtCore import QThread, Signal

from .. import depth_ai, media
from ..engine import (DEPTH_AI, FrameProcessor, Settings, depth_to_color, resize_to)

PREVIEW_MAX_WIDTH = 1280


def _err(exc: BaseException) -> str:
    msg = str(exc).strip() or exc.__class__.__name__
    if not isinstance(exc, (media.ConversionError, OSError)):
        traceback.print_exc()
    return msg


class LoadWorker(QThread):
    loaded = Signal(object, object)     # MediaInfo, list[(time, image)]
    failed = Signal(str)

    def __init__(self, path: str, parent=None):
        super().__init__(parent)
        self.path = path

    def run(self):
        try:
            info = media.probe(self.path)
            if info.kind == "image":
                frames = [(0.0, media.load_image(self.path))]
            else:
                frames = media.preview_frames(info, 4)
                if not frames:
                    raise media.ConversionError("No preview frames could be read from the video.")
            self.loaded.emit(info, frames)
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(_err(exc))


class PreviewWorker(QThread):
    """Calculates the preview frames. Depth maps are cached
    so moving the sliders stays smooth."""
    done = Signal(int, object, str)     # token, list[(bgr, caption)], note
    failed = Signal(int, str)

    def __init__(self, token: int, info, frames, settings: Settings, view: str,
                 depth_cache: dict, cache_key, ai, parent=None):
        super().__init__(parent)
        self.token, self.info, self.frames = token, info, frames
        self.settings = copy.copy(settings)
        self.view, self.cache, self.cache_key, self.ai = view, depth_cache, cache_key, ai

    def run(self):
        try:
            s = self.settings
            note = ""
            if s.depth_method == DEPTH_AI and self.ai is None and s.source_type == "2d":
                note = "3D Deep model not loaded – preview uses “Perspective”."
            out_w, out_h = media.output_size_for(self.info, s)
            max_w = PREVIEW_MAX_WIDTH if len(self.frames) == 1 else PREVIEW_MAX_WIDTH // 2 + 160
            scale = min(1.0, max_w / float(out_w))
            psize = (max(2, int(out_w * scale)), max(2, int(out_h * scale)))
            proc = FrameProcessor(s, psize, ai=self.ai)
            results = []
            for idx, (t, frame) in enumerate(self.frames):
                caption = media.format_time(t) if self.info.kind == "video" else ""
                if self.view == "original":
                    f = frame
                    if f.shape[1] > max_w:
                        f = resize_to(f, (max_w, max(2, int(f.shape[0] * max_w / f.shape[1]))))
                    results.append((f, caption))
                    continue
                prepared = proc.prepare(frame)
                depth = None
                if not proc.is_stereo:
                    key = (self.cache_key, idx, s.depth_method if (s.depth_method != DEPTH_AI or self.ai) else "perspective", psize)
                    if key in self.cache:
                        depth = self.cache[key]
                    else:
                        depth = proc.compute_depth(prepared)
                        self.cache[key] = depth
                if self.view == "depth":
                    if depth is None:
                        results.append((None, caption))
                    else:
                        results.append((cv2.resize(depth_to_color(depth), psize), caption))
                    continue
                results.append((proc.render(prepared, depth), caption))
            self.done.emit(self.token, results, note)
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(self.token, _err(exc))


class ExportWorker(QThread):
    progress = Signal(int, int, float)   # done, total, fps
    finished_ok = Signal(str, str)       # target path, warning
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, info, dst: str, settings: Settings, ai, parent=None):
        super().__init__(parent)
        self.info, self.dst, self.settings, self.ai = info, dst, copy.copy(settings), ai
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def run(self):
        try:
            if self.info.kind == "image":
                warn = media.convert_image(self.info, self.dst, self.settings, self.ai)
            else:
                warn = media.convert_video(self.info, self.dst, self.settings, self.ai,
                                           progress=lambda d, t, f: self.progress.emit(d, t, f),
                                           is_cancelled=lambda: self._cancel)
            self.finished_ok.emit(self.dst, warn or "")
        except media.Cancelled:
            self.cancelled.emit()
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(_err(exc))


class ModelWorker(QThread):
    """Downloads the 3D Deep model (or installs a local file) and loads it."""
    progress = Signal(int, int)
    ready = Signal(object)              # MidasDepth
    failed = Signal(str)

    def __init__(self, mode: str, local_file: str = "", parent=None):
        super().__init__(parent)
        self.mode, self.local_file = mode, local_file
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def run(self):
        try:
            if self.mode == "download":
                depth_ai.download_model(lambda d, t: self.progress.emit(d, t), lambda: self._cancel)
            elif self.mode == "file":
                depth_ai.install_model_file(self.local_file)
            self.ready.emit(depth_ai.MidasDepth())
        except InterruptedError:
            self.failed.emit("Canceled.")
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(_err(exc))
