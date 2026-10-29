"""3D Deep: AI depth estimation with ONNX models. Runs completely locally on the computer.

Two models are available:
  * "ai"      – 3D Deep:      Depth Anything V2 Small (Apache-2.0) – best quality
  * "ai_fast" – 3D Deep Fast: MiDaS v2.1 small (MIT)               – faster on the processor

A model is downloaded once on first use and stored in the user folder. Alternatively an
existing .onnx file can be selected. If a graphics card is available it is tried
(DirectML on Windows, Core ML on Apple-chip Macs, CUDA if installed): the result is checked
against the processor and both are timed once – the graphics card is only used if its result
is correct AND it is faster. Otherwise the processor is used.
"""
from __future__ import annotations

import os
import platform
import shutil
import sys
import threading
import time
import urllib.request
from pathlib import Path

import cv2
import numpy as np

from . import APP_NAME, PUBLISHER_ASCII

MODELS = {
    "ai": {
        "name": "Depth Anything V2 Small",
        "url": "https://github.com/fabio-sim/Depth-Anything-ONNX/releases/download/v2.0.0/"
               "depth_anything_v2_vits.onnx",
        "file": "depth_anything_v2_vits.onnx",
        "source_file": "depth_anything_v2_vits.onnx",
        "size_mb": 99,
        "input": 518,
        "sharp": True,
        "license": "Apache-2.0",
    },
    "ai_fast": {
        "name": "MiDaS v2.1 small",
        "url": "https://github.com/isl-org/MiDaS/releases/download/v2_1/model-small.onnx",
        "file": "midas_v21_small.onnx",
        "source_file": "model-small.onnx",
        "size_mb": 66,
        "input": 256,
        "sharp": False,
        "license": "MIT",
    },
}

_MEAN = np.array([0.485, 0.456, 0.406], np.float32)
_STD = np.array([0.229, 0.224, 0.225], np.float32)


def user_data_dir() -> Path:
    if sys.platform.startswith("win"):
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    p = base / PUBLISHER_ASCII / APP_NAME
    p.mkdir(parents=True, exist_ok=True)
    return p


def model_path(key: str) -> Path:
    return user_data_dir() / MODELS[key]["file"]


def model_available(key: str) -> bool:
    p = model_path(key)
    return p.is_file() and p.stat().st_size > 1_000_000


def install_model_file(key: str, src: str) -> Path:
    """Install (and verify) an .onnx file chosen by the user."""
    dst = model_path(key)
    tmp = dst.with_suffix(".check")
    shutil.copyfile(src, tmp)
    try:
        DepthModel(key, str(tmp), use_gpu=False)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise
    os.replace(tmp, dst)
    return dst


def download_model(key: str, progress=None, is_cancelled=None) -> Path:
    """Download a model. progress(bytes_done, bytes_total)."""
    dst = model_path(key)
    part = dst.with_suffix(".part")
    req = urllib.request.Request(MODELS[key]["url"], headers={"User-Agent": APP_NAME})
    with urllib.request.urlopen(req, timeout=60) as resp, open(part, "wb") as fh:
        total = int(resp.headers.get("Content-Length") or 0)
        done = 0
        while True:
            if is_cancelled and is_cancelled():
                fh.close()
                part.unlink(missing_ok=True)
                raise InterruptedError("Download canceled")
            chunk = resp.read(1 << 16)
            if not chunk:
                break
            fh.write(chunk)
            done += len(chunk)
            if progress:
                progress(done, total)
    try:
        DepthModel(key, str(part), use_gpu=False)
    except Exception:
        part.unlink(missing_ok=True)
        raise
    os.replace(part, dst)
    return dst


_GPU_PROVIDERS = (
    ("DmlExecutionProvider", "DirectML (graphics card)"),
    ("CUDAExecutionProvider", "CUDA (NVIDIA graphics card)"),
    ("CoreMLExecutionProvider", "Core ML (Apple GPU / Neural Engine)"),
)


def gpu_backend() -> str | None:
    """Name of the available graphics card backend, or None."""
    try:
        import onnxruntime as ort
        avail = ort.get_available_providers()
    except Exception:  # noqa: BLE001
        return None
    for prov, label in _GPU_PROVIDERS:
        if prov in avail:
            return label
    return None


class DepthModel:
    """Returns raw inverse depth (larger = nearer) for a BGR image."""

    def __init__(self, key: str, path: str | None = None, use_gpu: bool = True):
        self.key = key
        info = MODELS[key]
        self.name = info["name"]
        self.sharp = info["sharp"]
        self.size = info["input"]
        self.device = "processor (CPU)"
        self._lock = threading.Lock()
        path = str(path or model_path(key))
        self.session = None
        self.net = None
        try:
            import onnxruntime as ort
        except ImportError:
            self.net = cv2.dnn.readNetFromONNX(path)  # fallback if onnxruntime is missing
            self.estimate(np.zeros((64, 64, 3), np.uint8))
            return

        cpu = self._session(ort, path, ["CPUExecutionProvider"])
        self.session = cpu
        self._read_input(cpu)
        test = (np.random.default_rng(1).random((self.size, self.size, 3)) * 255).astype(np.uint8)
        ref = self.estimate(test)  # test run so broken files are detected immediately
        if not use_gpu:
            return
        t_cpu = self._timed(test)
        avail = ort.get_available_providers()
        for prov, label in _GPU_PROVIDERS:
            if prov not in avail:
                continue
            if prov == "CoreMLExecutionProvider" and platform.machine() != "arm64":
                continue  # Intel Macs: no Neural Engine – Core ML is slower than the processor there
            try:
                gpu = self._session(ort, path, [prov, "CPUExecutionProvider"])
                self.session = gpu
                out = self.estimate(test)
                ok = out.shape == ref.shape and np.isfinite(out).all() and \
                    np.corrcoef(out.ravel(), ref.ravel())[0, 1] > 0.98
                ok = ok and self._timed(test) < t_cpu * 0.9  # only if it is really faster
            except Exception:  # noqa: BLE001
                ok = False
            if ok:
                self.device = label
                return
            self.session = cpu  # graphics card wrong or slower -> processor

    def _timed(self, img) -> float:
        t0 = time.perf_counter()
        self.estimate(img)
        return time.perf_counter() - t0

    @staticmethod
    def _session(ort, path, providers):
        opts = ort.SessionOptions()
        opts.log_severity_level = 3
        if providers[0] == "DmlExecutionProvider":
            opts.enable_mem_pattern = False
            opts.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        return ort.InferenceSession(path, sess_options=opts, providers=providers)

    def _read_input(self, session):
        inp = session.get_inputs()[0]
        self.input_name = inp.name
        if len(inp.shape) == 4 and isinstance(inp.shape[2], int):
            self.size = int(inp.shape[2])

    def estimate(self, bgr: np.ndarray) -> np.ndarray:
        h, w = bgr.shape[:2]
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        x = cv2.resize(rgb, (self.size, self.size), interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255.0
        x = (x - _MEAN) / _STD
        blob = np.ascontiguousarray(x.transpose(2, 0, 1)[None])
        with self._lock:
            if self.session is not None:
                out = self.session.run(None, {self.input_name: blob})[0]
            else:
                self.net.setInput(blob)
                out = self.net.forward()
        out = np.squeeze(np.asarray(out, np.float32))
        return cv2.resize(out, (w, h), interpolation=cv2.INTER_CUBIC)
