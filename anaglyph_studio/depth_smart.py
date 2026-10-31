"""3D Smart: depth estimation without any download.

Main path: a small built-in depth network (assets/smart_depth.onnx, about 1 million
parameters, MobileNetV3-small encoder + FPN decoder). It was trained by distillation:
the large Depth Anything V2 model ("3D Deep") produced depth maps for about 12,000
photos (COCO 2017), and the small network learned to reproduce them. The training
script is tools/train_smart.py, the training runs as GitHub workflow train-smart.yml.

Fallback (network file missing or not loadable): the depth is combined from classical
monocular depth cues, each of which describes how near a part of the picture probably
is (1 = near, 0 = far):

  * ground plane: below the horizon, things further down are nearer
  * sky: smooth, bright or bluish area connected to the top edge = farthest
  * focus: sharp areas are nearer than blurred ones (photos with a blurred background)
  * subject: areas that stand out from the picture border (colour, spectral residual
    saliency) are usually the main subject in front
  * detail: fine textures tend to be nearer
  * haze: distant landscape parts lose contrast and turn bluish (dark channel prior)

How strongly each cue counts depends on the scene type. "Auto" recognises the scene
and blends the matching weightings softly, so videos do not jump between profiles.
Both paths snap the result to the object edges of the picture with a guided filter.
"""
from __future__ import annotations

import threading
from pathlib import Path

import cv2
import numpy as np

SCENE_AUTO = "auto"
SCENE_LANDSCAPE = "landscape"
SCENE_SUBJECT = "subject"
SCENE_INDOOR = "indoor"
SCENE_GENERAL = "general"
SCENES = (SCENE_AUTO, SCENE_LANDSCAPE, SCENE_SUBJECT, SCENE_INDOOR, SCENE_GENERAL)

# weights: ground, focus, subject, detail, haze
_WEIGHTS = {
    SCENE_GENERAL: (2.0, 1.0, 2.0, 0.5, 0.5),
    SCENE_LANDSCAPE: (3.0, 0.5, 1.0, 0.5, 1.0),
    SCENE_SUBJECT: (0.5, 2.0, 2.5, 0.5, 0.0),
    SCENE_INDOOR: (3.0, 0.3, 1.0, 0.5, 0.0),
}
_CUE_WIDTH = 320


def _norm(d: np.ndarray, lo: float = 2, hi: float = 98) -> np.ndarray:
    a, b = np.percentile(d, [lo, hi])
    return np.clip((d - a) / (b - a + 1e-6), 0, 1).astype(np.float32)


def _gray(img: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0


def _box_guided(guide: np.ndarray, src: np.ndarray, r: int, eps: float) -> np.ndarray:
    k = (2 * r + 1, 2 * r + 1)
    box = lambda x: cv2.boxFilter(x, -1, k, borderType=cv2.BORDER_REFLECT)  # noqa: E731
    mi, mp = box(guide), box(src)
    a = (box(guide * src) - mi * mp) / (box(guide * guide) - mi * mi + eps)
    b = mp - a * mi
    return box(a) * guide + box(b)


# ---------------------------------------------------------------------------
# Single cues (all at small size)
# ---------------------------------------------------------------------------
def sky_mask(img: np.ndarray) -> np.ndarray:
    """Smooth, bluish or whitish area that touches the top edge and is reasonably large."""
    h, w = img.shape[:2]
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV).astype(np.float32)
    g = _gray(img)
    grad = cv2.GaussianBlur(np.abs(cv2.Laplacian(g, cv2.CV_32F, ksize=3)), (0, 0), 1.5)
    smooth = grad < max(0.012, float(np.percentile(grad, 40)))
    hue, sat, val = hsv[..., 0], hsv[..., 1] / 255.0, hsv[..., 2] / 255.0
    bluish = (hue > 88) & (hue < 135) & (sat > 0.08)
    whitish = (val > 0.72) & (sat < 0.25)
    cand = (smooth & (bluish | whitish)).astype(np.uint8)
    cand = cv2.morphologyEx(cand, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n, lab, stats, cent = cv2.connectedComponentsWithStats(cand)
    keep = [i for i in range(1, n)
            if stats[i][1] <= h * 0.04 and stats[i][4] > 0.03 * h * w and cent[i][1] < h * 0.45
            and stats[i][2] > 0.2 * w]
    return np.isin(lab, keep) if keep else np.zeros((h, w), bool)


def ground_cue(shape, sky: np.ndarray) -> np.ndarray:
    """Ground plane: from the horizon (estimated from the sky) downwards things get nearer."""
    h, w = shape
    hz = h * 0.35
    if sky.any():
        rows = sky.mean(axis=1)
        below = np.nonzero(rows < 0.5 * rows.max())[0]
        if below.size:
            hz = float(np.clip(below[0], h * 0.1, h * 0.7))
    y = np.arange(h, dtype=np.float32)
    ramp = np.clip((y - hz) / max(1.0, h - hz), 0, 1) ** 0.8 * 0.85 + 0.15 * y / h
    return np.repeat(ramp[:, None], w, axis=1).astype(np.float32)


def focus_cue(img: np.ndarray) -> tuple[np.ndarray, float]:
    """Sharp = near. Ratio of fine to coarse detail energy, spread from textured areas.
    Also returns how much the sharpness varies (strong variation = blurred background)."""
    g = _gray(img)
    w = g.shape[1]
    l1 = cv2.Laplacian(g, cv2.CV_32F, ksize=3)
    l2 = cv2.Laplacian(cv2.GaussianBlur(g, (0, 0), 2.0), cv2.CV_32F, ksize=3)
    r = max(2.0, w / 60.0)
    e1 = cv2.GaussianBlur(l1 * l1, (0, 0), r)
    e2 = cv2.GaussianBlur(l2 * l2, (0, 0), r)
    tex = cv2.GaussianBlur(np.abs(l2), (0, 0), r)
    conf = np.clip(tex / (np.percentile(tex, 90) + 1e-6), 0, 1)
    k = w / 15.0
    sharp = cv2.GaussianBlur(np.log1p(e1 / (e2 + 1e-5)) * conf, (0, 0), k) / \
        (cv2.GaussianBlur(conf, (0, 0), k) + 1e-4)
    spread = float(np.percentile(sharp, 90) - np.percentile(sharp, 10))
    return _norm(sharp), spread


def subject_cue(img: np.ndarray) -> np.ndarray:
    """Main subject: spectral residual saliency + colour distance to the picture border + centre."""
    h, w = img.shape[:2]
    g = cv2.resize(_gray(img), (64, 64), interpolation=cv2.INTER_AREA)
    f = np.fft.fft2(g)
    amp = np.log(np.abs(f) + 1e-6)
    sr = np.abs(np.fft.ifft2(np.exp(amp - cv2.blur(amp, (3, 3)) + 1j * np.angle(f)))) ** 2
    sr = cv2.resize(_norm(cv2.GaussianBlur(sr.astype(np.float32), (0, 0), 3)), (w, h))
    lab = cv2.GaussianBlur(cv2.cvtColor(img, cv2.COLOR_BGR2LAB).astype(np.float32), (0, 0), 3)
    b = max(2, h // 40)
    border = np.median(np.concatenate([lab[:b].reshape(-1, 3), lab[-b:].reshape(-1, 3),
                                       lab[:, :b].reshape(-1, 3), lab[:, -b:].reshape(-1, 3)]), axis=0)
    cd = _norm(cv2.GaussianBlur(np.linalg.norm(lab - border, axis=2), (0, 0), w / 50.0))
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    center = np.exp(-(((xx - w / 2) / (0.5 * w)) ** 2 + ((yy - h * 0.55) / (0.55 * h)) ** 2))
    return _norm(0.35 * sr + 0.45 * cd + 0.2 * center)


def detail_cue(img: np.ndarray) -> np.ndarray:
    g = _gray(img)
    w = g.shape[1]
    d = np.abs(g - cv2.GaussianBlur(g, (0, 0), w / 30.0))
    return _norm(cv2.GaussianBlur(d, (0, 0), w / 25.0), 5, 95)


def haze_cue(img: np.ndarray) -> np.ndarray:
    """Dark channel prior: hazy (far) parts have a bright minimum channel."""
    i = img.astype(np.float32) / 255.0
    r = max(2, img.shape[1] // 60)
    kern = cv2.getStructuringElement(cv2.MORPH_RECT, (2 * r + 1, 2 * r + 1))
    dc = cv2.erode(i.min(axis=2), kern)
    flat = dc.ravel()
    idx = np.argpartition(flat, -max(1, flat.size // 1000))[-max(1, flat.size // 1000):]
    air = np.maximum(i.reshape(-1, 3)[idx].max(axis=0), 0.3)
    t = np.clip(1 - 0.95 * cv2.erode((i / air).min(axis=2), kern), 0.05, 1)
    return 1.0 - _norm(-np.log(t))


# ---------------------------------------------------------------------------
# Scene recognition and combination
# ---------------------------------------------------------------------------
def scene_weights(scene: str, sky_share: float, focus_spread: float) -> np.ndarray:
    """Cue weights for the scene; "auto" blends the profiles softly."""
    if scene in _WEIGHTS:
        w = np.array(_WEIGHTS[scene], np.float32)
        return w / w.sum()
    p_land = float(np.clip((sky_share - 0.05) / 0.15, 0, 1))
    p_subj = (1 - p_land) * float(np.clip((focus_spread - 1.9) / 0.5, 0, 1))
    p_indoor = (1 - p_land) * float(np.clip((1.2 - focus_spread) / 0.6, 0, 1))
    p_gen = max(0.0, 1 - p_land - p_subj - p_indoor)
    w = np.zeros(5, np.float32)
    for p, k in ((p_land, SCENE_LANDSCAPE), (p_subj, SCENE_SUBJECT), (p_indoor, SCENE_INDOOR),
                 (p_gen, SCENE_GENERAL)):
        v = np.array(_WEIGHTS[k], np.float32)
        w += p * v / v.sum()
    return w


def describe_weights(w: np.ndarray) -> str:
    names = ("ground", "focus", "subject", "detail", "haze")
    return ", ".join(f"{n} {v:.0%}" for n, v in zip(names, w / max(1e-6, w.sum())))


class SmartState:
    """Keeps the scene weights of a video steady (smoothed over time)."""

    def __init__(self, alpha: float = 0.9):
        self.alpha = alpha
        self.weights = None

    def smooth(self, w: np.ndarray) -> np.ndarray:
        if self.weights is None:
            self.weights = w
        else:
            self.weights = self.alpha * self.weights + (1 - self.alpha) * w
        return self.weights


# ---------------------------------------------------------------------------
# Built-in depth network (trained by distillation from Depth Anything V2)
# ---------------------------------------------------------------------------
MODEL_FILE = Path(__file__).resolve().parent / "assets" / "smart_depth.onnx"
_MEAN = np.array([0.485, 0.456, 0.406], np.float32)
_STD = np.array([0.229, 0.224, 0.225], np.float32)
_net = None
_net_failed = False
_net_lock = threading.Lock()


class _SmartNet:
    def __init__(self, path: Path):
        import onnxruntime as ort
        opts = ort.SessionOptions()
        opts.log_severity_level = 3
        self.session = ort.InferenceSession(str(path), sess_options=opts, providers=["CPUExecutionProvider"])
        self.input = self.session.get_inputs()[0].name
        self.lock = threading.Lock()

    def __call__(self, bgr: np.ndarray, long_side: int = 384) -> np.ndarray:
        h, w = bgr.shape[:2]
        s = long_side / float(max(h, w))
        nh = max(32, int(round(h * s / 32)) * 32)
        nw = max(32, int(round(w * s / 32)) * 32)
        x = cv2.resize(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB), (nw, nh), interpolation=cv2.INTER_AREA)
        x = ((x.astype(np.float32) / 255.0 - _MEAN) / _STD).transpose(2, 0, 1)[None]
        with self.lock:
            out = self.session.run(None, {self.input: np.ascontiguousarray(x)})[0][0]
        return cv2.resize(out.astype(np.float32), (w, h), interpolation=cv2.INTER_LINEAR)


def smart_net():
    """The built-in network, or None if it is missing (then the classical cues are used)."""
    global _net, _net_failed
    with _net_lock:
        if _net is None and not _net_failed:
            try:
                if MODEL_FILE.is_file():
                    _net = _SmartNet(MODEL_FILE)
                else:
                    _net_failed = True
            except Exception:  # noqa: BLE001
                _net_failed = True
        return _net


def net_depth(img: np.ndarray) -> np.ndarray | None:
    net = smart_net()
    if net is None:
        return None
    d = _norm(net(img), 1, 99)
    guide = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)[..., 0].astype(np.float32) / 255.0
    d = _box_guided(guide, d, max(1, img.shape[1] // 160), 1e-3)
    return np.clip(d, 0, 1).astype(np.float32)


def smart_depth(img: np.ndarray, scene: str = SCENE_AUTO, subject: float = 0.5,
                state: SmartState | None = None) -> np.ndarray:
    """Depth map (1 = near) in the size of img.

    Uses the built-in depth network when available, otherwise the classical cues.
    subject (0…1) = how much the main subject pops out."""
    d = net_depth(img)
    if d is not None:
        k = float(np.clip(subject, 0, 1)) * 2 - 1
        if abs(k) > 0.01:
            # subject pop-out: emphasise what stands out from the picture border
            sw = min(img.shape[1], _CUE_WIDTH)
            small = cv2.resize(img, (sw, max(8, int(round(img.shape[0] * sw / img.shape[1])))),
                               interpolation=cv2.INTER_AREA)
            sub = cv2.resize(subject_cue(small), (img.shape[1], img.shape[0]))
            d = np.clip(d + 0.35 * k * (sub - 0.5) * d, 0, 1)
        return d.astype(np.float32)
    return classic_depth(img, scene, subject, state)


def classic_depth(img: np.ndarray, scene: str = SCENE_AUTO, subject: float = 0.5,
                  state: SmartState | None = None) -> np.ndarray:
    """Depth map from the classical cues only (fallback without the built-in network)."""
    h, w = img.shape[:2]
    sw = min(w, _CUE_WIDTH)
    small = cv2.resize(img, (sw, max(8, int(round(h * sw / w)))), interpolation=cv2.INTER_AREA) \
        if sw < w else img
    sky = sky_mask(small)
    focus, spread = focus_cue(small)
    cues = (ground_cue(small.shape[:2], sky), focus, subject_cue(small), detail_cue(small), haze_cue(small))
    wts = scene_weights(scene, float(sky.mean()), spread)
    if state is not None:
        wts = state.smooth(wts)
    # the subject slider shifts weight from the ground towards subject and focus
    k = float(np.clip(subject, 0, 1)) * 2 - 1           # -1 … +1
    adj = np.array([1 - 0.5 * k, 1 + 0.5 * k, 1 + 0.8 * k, 1.0, 1.0], np.float32)
    wts = np.maximum(wts * adj, 0)
    d = sum(float(c) * m for c, m in zip(wts, cues)) / max(1e-6, float(wts.sum()))
    d = (d - d.min()) / (d.max() - d.min() + 1e-6)
    d[sky] = 0.0
    d = cv2.resize(d.astype(np.float32), (w, h), interpolation=cv2.INTER_LINEAR)
    # make the depth follow the object edges of the full-size picture
    guide = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)[..., 0].astype(np.float32) / 255.0
    for r in (max(2, w // 40), max(1, w // 120)):
        d = _box_guided(guide, d, r, 2e-3)
    return np.clip(d, 0, 1).astype(np.float32)
