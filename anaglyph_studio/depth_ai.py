"""KI-Tiefenschätzung mit MiDaS (ONNX). Läuft komplett lokal auf dem Rechner.

Das Modell (MiDaS v2.1 small, MIT-Lizenz, Intel ISL) wird beim ersten Benutzen
einmalig heruntergeladen und im Benutzerordner gespeichert. Alternativ kann eine
bereits vorhandene .onnx-Datei ausgewählt werden.
"""
from __future__ import annotations

import os
import shutil
import sys
import urllib.request
from pathlib import Path

import cv2
import numpy as np

from . import APP_NAME, PUBLISHER_ASCII

MODEL_URL = "https://github.com/isl-org/MiDaS/releases/download/v2_1/model-small.onnx"
MODEL_FILENAME = "midas_v21_small.onnx"
MODEL_INFO = "MiDaS v2.1 small (Intel ISL, MIT-Lizenz)"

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


def model_path() -> Path:
    return user_data_dir() / MODEL_FILENAME


def model_available() -> bool:
    p = model_path()
    return p.is_file() and p.stat().st_size > 1_000_000


def install_model_file(src: str) -> Path:
    """Eine vom Benutzer gewählte .onnx-Datei übernehmen (und prüfen)."""
    dst = model_path()
    tmp = dst.with_suffix(".check")
    shutil.copyfile(src, tmp)
    try:
        MidasDepth(str(tmp))
    except Exception:
        tmp.unlink(missing_ok=True)
        raise
    os.replace(tmp, dst)
    return dst


def download_model(progress=None, is_cancelled=None) -> Path:
    """Lädt das Modell herunter. progress(geladen_bytes, gesamt_bytes)."""
    dst = model_path()
    part = dst.with_suffix(".part")
    req = urllib.request.Request(MODEL_URL, headers={"User-Agent": f"{APP_NAME}"})
    with urllib.request.urlopen(req, timeout=60) as resp, open(part, "wb") as fh:
        total = int(resp.headers.get("Content-Length") or 0)
        done = 0
        while True:
            if is_cancelled and is_cancelled():
                fh.close()
                part.unlink(missing_ok=True)
                raise InterruptedError("Download abgebrochen")
            chunk = resp.read(1 << 16)
            if not chunk:
                break
            fh.write(chunk)
            done += len(chunk)
            if progress:
                progress(done, total)
    try:
        MidasDepth(str(part))
    except Exception:
        part.unlink(missing_ok=True)
        raise
    os.replace(part, dst)
    return dst


class MidasDepth:
    """Liefert rohe inverse Tiefe (größer = näher) für ein BGR-Bild."""

    def __init__(self, path: str | None = None):
        path = str(path or model_path())
        self.size = 256
        self.session = None
        self.net = None
        try:
            import onnxruntime as ort  # bevorzugt: schnell und stabil
            opts = ort.SessionOptions()
            opts.log_severity_level = 3
            self.session = ort.InferenceSession(path, sess_options=opts, providers=["CPUExecutionProvider"])
            inp = self.session.get_inputs()[0]
            self.input_name = inp.name
            if len(inp.shape) == 4 and isinstance(inp.shape[2], int):
                self.size = int(inp.shape[2])
        except ImportError:
            self.net = cv2.dnn.readNetFromONNX(path)  # Ersatz, falls onnxruntime fehlt
        # Testlauf, damit defekte Dateien sofort auffallen
        self.estimate(np.zeros((64, 64, 3), np.uint8))

    def estimate(self, bgr: np.ndarray) -> np.ndarray:
        h, w = bgr.shape[:2]
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        x = cv2.resize(rgb, (self.size, self.size), interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255.0
        x = (x - _MEAN) / _STD
        blob = np.ascontiguousarray(x.transpose(2, 0, 1)[None])
        if self.session is not None:
            out = self.session.run(None, {self.input_name: blob})[0]
        else:
            self.net.setInput(blob)
            out = self.net.forward()
        out = np.squeeze(np.asarray(out, np.float32))
        return cv2.resize(out, (w, h), interpolation=cv2.INTER_CUBIC)
