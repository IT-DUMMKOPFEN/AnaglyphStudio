"""Background threads so the user interface never freezes."""
from __future__ import annotations

import copy
import time
import traceback
from pathlib import Path

import cv2
from PySide6.QtCore import QThread, Signal

from .. import depth_ai, media
from ..engine import (AI_METHODS, DEPTH_CLASSIC, DEPTH_SMART, LAYOUT_ANAGLYPH, FrameProcessor, Settings,
                      depth_to_color, packed_size, resize_to)

PREVIEW_MAX_WIDTH = 1280


def _err(exc: BaseException) -> str:
    msg = str(exc).strip() or exc.__class__.__name__
    if not isinstance(exc, (media.ConversionError, OSError)):
        traceback.print_exc()
    return msg


class LoadWorker(QThread):
    """Reads file information and the preview frames (4 frames for videos,
    optionally only from the part between start and end)."""
    loaded = Signal(object, object)     # MediaInfo, list[(time, image)]
    failed = Signal(str)

    def __init__(self, path: str, info=None, start=None, end=None, parent=None):
        super().__init__(parent)
        self.path, self.info, self.start_t, self.end_t = path, info, start, end

    def run(self):
        try:
            info = self.info or media.probe(self.path)
            if info.kind == "image":
                frames = [(0.0, media.load_image(self.path))]
            else:
                frames = media.preview_frames(info, 4, self.start_t, self.end_t)
                if not frames:
                    raise media.ConversionError("No preview frames could be read from the video.")
            self.loaded.emit(info, frames)
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(_err(exc))


class GrabWorker(QThread):
    """Reads a single video frame at a given time (free preview position)."""
    grabbed = Signal(int, float, object)   # token, time, image (or None)

    def __init__(self, token: int, path: str, t: float, parent=None):
        super().__init__(parent)
        self.token, self.path, self.t = token, path, t

    def run(self):
        try:
            frame = media.grab_frame(self.path, self.t)
        except Exception:  # noqa: BLE001
            frame = None
        self.grabbed.emit(self.token, self.t, frame)


class PreviewWorker(QThread):
    """Calculates the preview frames. Depth maps are cached
    so moving the sliders stays smooth."""
    done = Signal(int, object, str)     # token, list[(bgr, caption)], note
    failed = Signal(int, str)

    def __init__(self, token: int, info, frames, settings: Settings, view: str,
                 depth_cache: dict, cache_keys: list, ai, parent=None):
        super().__init__(parent)
        self.token, self.info, self.frames = token, info, frames
        self.settings = copy.copy(settings)
        self.view, self.cache, self.cache_keys, self.ai = view, depth_cache, cache_keys, ai

    def run(self):
        try:
            s = self.settings
            note = ""
            if s.depth_method in AI_METHODS and self.ai is None and s.source_type == "2d":
                note = "3D Deep model not loaded – the preview uses 3D Smart."
            view_w, view_h = media.output_size_for(self.info, s)
            layout = s.output_layout if self.view == "anaglyph" else LAYOUT_ANAGLYPH
            pw, _ = packed_size((view_w, view_h), layout)
            max_w = PREVIEW_MAX_WIDTH if len(self.frames) == 1 else PREVIEW_MAX_WIDTH // 2 + 160
            scale = min(1.0, max_w / float(pw))
            psize = (max(2, int(view_w * scale)), max(2, int(view_h * scale)))
            proc = FrameProcessor(s, psize, ai=self.ai)
            method = proc.method
            raw_key = (method, s.scene, s.subject) if method == DEPTH_SMART else (method,)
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
                if not proc.is_stereo and s.depth_method != DEPTH_CLASSIC:
                    # the raw depth is cached, the 3D effect is applied every time (fast)
                    key = (self.cache_keys[idx], raw_key, psize)
                    raw = self.cache.get(key)
                    if raw is None:
                        raw = proc.raw_depth(prepared)
                        if len(self.cache) > 64:
                            self.cache.clear()
                        self.cache[key] = raw
                    depth = proc.finish_depth(raw)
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

    def __init__(self, info, dst: str, settings: Settings, ai, start=None, end=None, parent=None):
        super().__init__(parent)
        self.info, self.dst, self.settings, self.ai = info, dst, copy.copy(settings), ai
        self.start_t, self.end_t = start, end
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def run(self):
        try:
            warn = media.convert_file(self.info, self.dst, self.settings, self.ai,
                                      progress=lambda d, t, f: self.progress.emit(d, t, f),
                                      is_cancelled=lambda: self._cancel,
                                      start=self.start_t, end=self.end_t)
            self.finished_ok.emit(self.dst, warn or "")
        except media.Cancelled:
            self.cancelled.emit()
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(_err(exc))


class BatchWorker(QThread):
    """Converts several files one after the other with the same settings."""
    file_started = Signal(int)                 # row
    progress = Signal(int, int, int, float)    # row, done, total, fps
    file_done = Signal(int, str, str)          # row, status ("ok", "skipped", "error"), message
    all_done = Signal(int, int, int, bool)     # ok, skipped, errors, canceled

    def __init__(self, files: list[str], out_dir: str | None, settings: Settings, ai,
                 skip_existing: bool, parent=None):
        super().__init__(parent)
        self.files, self.out_dir, self.settings, self.ai = files, out_dir, copy.copy(settings), ai
        self.skip_existing = skip_existing
        self._cancel = False

    def cancel(self):
        self._cancel = True

    @staticmethod
    def target_for(path: str, out_dir: str | None, s: Settings) -> Path:
        src = Path(path)
        ext = s.image_format if media.is_image(path) else s.container
        folder = Path(out_dir) if out_dir else src.parent
        return folder / f"{src.stem}_3D.{ext}"

    def run(self):
        ok = skipped = errors = 0
        for row, path in enumerate(self.files):
            if self._cancel:
                break
            self.file_started.emit(row)
            dst = self.target_for(path, self.out_dir, self.settings)
            try:
                if self.skip_existing and dst.exists():
                    skipped += 1
                    self.file_done.emit(row, "skipped", "already exists")
                    continue
                if dst.resolve() == Path(path).resolve():
                    raise media.ConversionError("The source file cannot be overwritten.")
                dst.parent.mkdir(parents=True, exist_ok=True)
                info = media.probe(path)
                warn = media.convert_file(info, str(dst), self.settings, self.ai,
                                          progress=lambda d, t, f, r=row: self.progress.emit(r, d, t, f),
                                          is_cancelled=lambda: self._cancel)
                ok += 1
                self.file_done.emit(row, "ok", warn.splitlines()[0] if warn else "")
            except media.Cancelled:
                self.file_done.emit(row, "error", "canceled")
                break
            except Exception as exc:  # noqa: BLE001
                errors += 1
                self.file_done.emit(row, "error", _err(exc).splitlines()[0])
        self.all_done.emit(ok, skipped, errors, self._cancel)


class ModelWorker(QThread):
    """Downloads a 3D Deep model (or installs a local file) and loads it."""
    progress = Signal(int, int)
    ready = Signal(str, object)          # model key, DepthModel
    failed = Signal(str, str)            # model key, message

    def __init__(self, mode: str, key: str, local_file: str = "", use_gpu: bool = True, parent=None):
        super().__init__(parent)
        self.mode, self.key, self.local_file, self.use_gpu = mode, key, local_file, use_gpu
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def run(self):
        try:
            if self.mode == "download":
                depth_ai.download_model(self.key, lambda d, t: self.progress.emit(d, t), lambda: self._cancel)
            elif self.mode == "file":
                depth_ai.install_model_file(self.key, self.local_file)
            self.ready.emit(self.key, depth_ai.DepthModel(self.key, use_gpu=self.use_gpu))
        except InterruptedError:
            self.failed.emit(self.key, "Canceled.")
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(self.key, _err(exc))


class HardwareWorker(QThread):
    """Finds the graphics card backend and hardware video encoders in the background."""
    detected = Signal(object, object)     # gpu backend label or None, {codec: (name, label)}

    def run(self):
        t0 = time.time()
        gpu = depth_ai.gpu_backend()
        try:
            enc = media.detect_hw_encoders()
        except Exception:  # noqa: BLE001
            enc = {}
        if time.time() - t0 < 0.05:
            time.sleep(0.05)
        self.detected.emit(gpu, enc)
