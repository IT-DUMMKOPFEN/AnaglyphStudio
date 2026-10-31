"""Image processing: create stereo views and combine them into anaglyphs.

This module is completely independent of the user interface (no Qt) and
works with OpenCV images in BGR format (numpy uint8, H x W x 3).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, asdict

import cv2
import numpy as np

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
SOURCE_2D = "2d"            # regular image / video
SOURCE_SBS = "sbs"          # side-by-side, left | right
SOURCE_SBS_CROSS = "sbs_x"  # side-by-side crossed, right | left
SOURCE_OU = "ou"            # over/under, top = left
STEREO_SOURCES = (SOURCE_SBS, SOURCE_SBS_CROSS, SOURCE_OU)

DEPTH_CLASSIC = "classic"          # constant offset (Photoshop/GIMP method)
DEPTH_SMART = "smart"              # 3D Smart: depth from classical cues, no AI, no download
DEPTH_PERSPECTIVE = "perspective"  # older name, now handled as 3D Smart
DEPTH_AI = "ai"                    # 3D Deep: AI depth estimation (Depth Anything V2)
DEPTH_AI_FAST = "ai_fast"          # 3D Deep Fast: AI depth estimation (MiDaS v2.1 small)
AI_METHODS = (DEPTH_AI, DEPTH_AI_FAST)
MAP_METHODS = (DEPTH_SMART, DEPTH_AI, DEPTH_AI_FAST)   # methods with a depth map

LAYOUT_ANAGLYPH = "anaglyph"       # one picture for red-cyan glasses
LAYOUT_SBS = "sbs"                 # full side-by-side, left | right (VR headsets, double width)
LAYOUT_HSBS = "hsbs"               # half side-by-side (3D TVs, same size)
LAYOUT_HOU = "hou"                 # half over/under, left on top (3D TVs, same size)
LAYOUTS = (LAYOUT_ANAGLYPH, LAYOUT_SBS, LAYOUT_HSBS, LAYOUT_HOU)

GLASSES_RED_CYAN = "red_cyan"
GLASSES_RED_BLUE = "red_blue"
GLASSES_RED_GREEN = "red_green"

COLOR_DUBOIS = "dubois"
COLOR_HALF = "half"
COLOR_FULL = "color"
COLOR_OPTIMIZED = "optimized"
COLOR_GRAY = "gray"

# target resolution = length of the short side (portrait videos are handled correctly)
RESOLUTIONS = {
    "original": None,
    "720p": 720,
    "1080p": 1080,
    "2k": 1440,
    "4k": 2160,
}
MIN_VIDEO_SHORT_SIDE = 720


@dataclass
class Settings:
    source_type: str = SOURCE_2D
    depth_method: str = DEPTH_SMART
    strength: float = 2.5        # maximum offset in % of the image width
    plane: int = 20              # screen plane -100 … +100
    glasses: str = GLASSES_RED_CYAN
    color_mode: str = COLOR_HALF
    swap_eyes: bool = False
    crop_edges: bool = True
    resolution: str = "1080p"
    container: str = "mp4"
    codec: str = "h264"
    quality: str = "high"
    keep_audio: bool = True
    chroma444: bool = False
    image_format: str = "png"
    output_layout: str = LAYOUT_ANAGLYPH
    hw_encode: bool = True       # hardware video encoder, if available
    use_gpu: bool = True         # graphics card for 3D Deep, if available
    # 3D effect (all methods with a depth map)
    emphasis: int = 0            # -100 = depth differences in the background … +100 = in the foreground
    layering: int = 0            # 0 = natural … 100 = clearly separated layers
    softness: int = 20           # 0 = crisp cut-out edges … 100 = very soft transitions
    # 3D Smart only
    scene: str = "auto"          # auto, landscape, subject, indoor, general
    subject: int = 50            # 0 … 100: how much the main subject pops out

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Settings":
        s = cls()
        for k, v in (d or {}).items():
            if hasattr(s, k):
                try:
                    setattr(s, k, type(getattr(s, k))(v))
                except (TypeError, ValueError):
                    pass
        if s.depth_method == DEPTH_PERSPECTIVE:
            s.depth_method = DEPTH_SMART
        return s


# ---------------------------------------------------------------------------
# Sizes
# ---------------------------------------------------------------------------
def _even(v: float) -> int:
    return max(2, int(round(v / 2.0)) * 2)


def stereo_view_size(w: int, h: int, source_type: str) -> tuple[int, int]:
    """Logical size of ONE view of a stereo image.

    Full SBS (e.g. 3840x1080) -> 1920x1080, half SBS (1920x1080) -> 1920x1080.
    """
    if source_type in (SOURCE_SBS, SOURCE_SBS_CROSS):
        return (w // 2, h) if w / max(h, 1) >= 2.5 else (w, h)
    if source_type == SOURCE_OU:
        return (w, h // 2) if h / max(w, 1) >= 0.9 else (w, h)
    return w, h


def target_size(w: int, h: int, resolution: str, is_video: bool) -> tuple[int, int]:
    """Output size keeping the aspect ratio.

    For videos the short side is always brought to at least 720 pixels
    and both sides are made even (required for H.264/H.265).
    """
    short = min(w, h)
    t = RESOLUTIONS.get(resolution)
    if t is None:
        if not is_video:
            return w, h
        t = max(short, MIN_VIDEO_SHORT_SIDE)
    elif is_video:
        t = max(t, MIN_VIDEO_SHORT_SIDE)
    scale = t / float(short)
    long_side = max(w, h) * scale
    # snap near-standard ratios (16:9, 4:3, 21:9 …) to exact values, e.g. 3840 instead of 3844
    ratio = max(w, h) / float(short)
    for std in (16 / 9, 4 / 3, 3 / 2, 21 / 9, 1.0):
        if abs(ratio - std) / std < 0.01:
            long_side = t * std
            break
    lw, lh = (long_side, t) if w >= h else (t, long_side)
    if is_video:
        return _even(lw), _even(lh)
    return max(1, int(round(lw))), max(1, int(round(lh)))


def packed_size(view_size: tuple[int, int], layout: str) -> tuple[int, int]:
    """Size of the finished frame for the output layout (full SBS doubles the width)."""
    w, h = view_size
    return (w * 2, h) if layout == LAYOUT_SBS else (w, h)


def resize_to(img: np.ndarray, size: tuple[int, int]) -> np.ndarray:
    w, h = size
    ih, iw = img.shape[:2]
    if (iw, ih) == (w, h):
        return img
    interp = cv2.INTER_AREA if (w < iw and h < ih) else cv2.INTER_CUBIC
    return cv2.resize(img, (w, h), interpolation=interp)


def split_stereo(frame: np.ndarray, source_type: str) -> tuple[np.ndarray, np.ndarray]:
    h, w = frame.shape[:2]
    if source_type in (SOURCE_SBS, SOURCE_SBS_CROSS):
        half = w // 2
        a, b = frame[:, :half], frame[:, half:half * 2]
        return (a, b) if source_type == SOURCE_SBS else (b, a)
    if source_type == SOURCE_OU:
        half = h // 2
        return frame[:half], frame[half:half * 2]
    return frame, frame


# ---------------------------------------------------------------------------
# Depth maps (1.0 = near, 0.0 = far)
# ---------------------------------------------------------------------------
def guided_filter(guide: np.ndarray, src: np.ndarray, radius: int, eps: float) -> np.ndarray:
    """Edge-preserving filter (He et al.) – aligns the depth map with image edges."""
    k = (2 * radius + 1, 2 * radius + 1)
    box = lambda x: cv2.boxFilter(x, -1, k, borderType=cv2.BORDER_REFLECT)  # noqa: E731
    m_i, m_p = box(guide), box(src)
    cov = box(guide * src) - m_i * m_p
    var = box(guide * guide) - m_i * m_i
    a = cov / (var + eps)
    b = m_p - a * m_i
    return box(a) * guide + box(b)


def normalize_depth(d: np.ndarray, lo_pct: float = 2.0, hi_pct: float = 98.0) -> np.ndarray:
    lo, hi = np.percentile(d, [lo_pct, hi_pct])
    if hi - lo < 1e-6:
        return np.full_like(d, 0.5, dtype=np.float32)
    return np.clip((d - lo) / (hi - lo), 0.0, 1.0).astype(np.float32)


_WORK_WIDTH = 640


def _work_image(img: np.ndarray) -> tuple[np.ndarray, float]:
    h, w = img.shape[:2]
    scale = min(1.0, _WORK_WIDTH / float(w))
    if scale < 1.0:
        img = cv2.resize(img, (max(8, int(w * scale)), max(8, int(h * scale))), interpolation=cv2.INTER_AREA)
    return img, scale


def refine_depth(depth_small: np.ndarray, work_bgr: np.ndarray, sharp: bool = False) -> np.ndarray:
    """Align depth with object edges and smooth it (at working resolution).

    sharp=True is used for models that already deliver crisp edges (Depth Anything V2):
    only a very light smoothing is applied there so the edges stay sharp."""
    gray = cv2.cvtColor(work_bgr, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    h, w = gray.shape
    if depth_small.shape != gray.shape:
        depth_small = cv2.resize(depth_small, (w, h), interpolation=cv2.INTER_CUBIC)
    if sharp:
        d = guided_filter(gray, depth_small.astype(np.float32), max(1, w // 320), 1e-3)
        return np.clip(cv2.GaussianBlur(d, (0, 0), 0.6), 0.0, 1.0)
    r = max(2, w // 64)
    d = guided_filter(gray, depth_small.astype(np.float32), r, 1e-2)
    d = cv2.GaussianBlur(d, (0, 0), max(1.0, w / 300.0))
    return np.clip(d, 0.0, 1.0)


def dilate_edges(depth: np.ndarray, amount: float = 0.005) -> np.ndarray:
    """Grow the foreground slightly beyond its outline (amount = fraction of the width).

    When the views are created, the pixels at depth edges get stretched. Growing the
    foreground a little keeps the edge pixels of an object together with the object and
    moves the stretching into the (usually blurry) background, where it is hardly visible."""
    r = max(1, int(round(depth.shape[1] * amount)))
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
    d = cv2.dilate(depth, k)
    return cv2.GaussianBlur(d, (0, 0), r * 0.5)


def shape_depth(d: np.ndarray, emphasis: int = 0, layering: int = 0, softness: int = 0) -> np.ndarray:
    """3D effect: reshape a depth map (1 = near).

    emphasis  -100 … +100: where the depth differences are – in the background (−) or in the
              foreground (+); applied as a gamma curve.
    layering  0 … 100: S-curve around the median – near and far parts separate into clearly
              distinct layers (pop-up book look).
    softness  0 … 100: blur of the depth map – soft transitions instead of crisp cut-out edges.
    """
    d = np.clip(d.astype(np.float32), 0, 1)
    if emphasis:
        d = d ** float(2.0 ** (emphasis / 50.0))
    if layering > 0:
        # blend towards an S-curve around the median: near and far parts drift apart
        a = layering / 100.0
        m = float(np.median(d))
        g = 6.0 + 6.0 * a
        lo, hi = 1 / (1 + np.exp(g * m)), 1 / (1 + np.exp(-g * (1 - m)))
        sig = ((1 / (1 + np.exp(-g * (d - m)))) - lo) / (hi - lo + 1e-6)
        d = (1 - a) * d + a * sig
    if softness > 0:
        d = cv2.GaussianBlur(d, (0, 0), max(0.3, softness / 100.0 * d.shape[1] / 50.0))
    return np.clip(d, 0, 1).astype(np.float32)


class DepthSmoother:
    """Temporal smoothing of depth in videos (prevents flicker).
    Resets automatically on scene cuts."""

    def __init__(self, alpha: float = 0.65, cut_threshold: float = 0.12):
        self.alpha = alpha
        self.cut_threshold = cut_threshold
        self.prev_depth = None
        self.prev_thumb = None

    def apply(self, depth: np.ndarray, frame: np.ndarray) -> np.ndarray:
        thumb = cv2.resize(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), (64, 36), interpolation=cv2.INTER_AREA)
        thumb = thumb.astype(np.float32) / 255.0
        cut = self.prev_thumb is None or float(np.mean(np.abs(thumb - self.prev_thumb))) > self.cut_threshold
        if cut or self.prev_depth is None or self.prev_depth.shape != depth.shape:
            out = depth
        else:
            out = self.alpha * self.prev_depth + (1.0 - self.alpha) * depth
        self.prev_depth, self.prev_thumb = out, thumb
        return out


# ---------------------------------------------------------------------------
# Creating the views
# ---------------------------------------------------------------------------
_grid_cache: dict = {}


def _grid(w: int, h: int):
    key = (w, h)
    g = _grid_cache.get(key)
    if g is None:
        xs = np.tile(np.arange(w, dtype=np.float32), (h, 1))
        ys = np.tile(np.arange(h, dtype=np.float32)[:, None], (1, w))
        if len(_grid_cache) > 8:
            _grid_cache.clear()
        g = _grid_cache[key] = (xs, ys)
    return g


def plane_to_focus(plane: int) -> float:
    """Screen plane (-100 … +100) -> depth value that lies on the screen."""
    return (max(-100, min(100, plane)) + 100) / 200.0


def views_from_depth(img: np.ndarray, depth: np.ndarray, strength_px: float, plane: int):
    """Left/right view from image + depth map (positive disparity = in front of the screen)."""
    h, w = img.shape[:2]
    if depth.shape[:2] != (h, w):
        depth = cv2.resize(depth, (w, h), interpolation=cv2.INTER_LINEAR)
    disp = (depth.astype(np.float32) - plane_to_focus(plane)) * float(strength_px)
    xs, ys = _grid(w, h)
    half = disp * 0.5
    left = cv2.remap(img, xs - half, ys, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    right = cv2.remap(img, xs + half, ys, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    return left, right


def translate(img: np.ndarray, dx: float) -> np.ndarray:
    if abs(dx) < 1e-3:
        return img
    m = np.float32([[1, 0, dx], [0, 1, 0]])
    return cv2.warpAffine(img, m, (img.shape[1], img.shape[0]), flags=cv2.INTER_LINEAR,
                          borderMode=cv2.BORDER_REPLICATE)


# ---------------------------------------------------------------------------
# Anaglyph color mixing
# ---------------------------------------------------------------------------
_G = [0.299, 0.587, 0.114]
_Z = [0.0, 0.0, 0.0]
# matrices in RGB order: output = ML·left + MR·right
_MATRICES = {
    COLOR_FULL: ([[1, 0, 0], _Z, _Z], [_Z, [0, 1, 0], [0, 0, 1]]),
    COLOR_HALF: ([_G, _Z, _Z], [_Z, [0, 1, 0], [0, 0, 1]]),
    COLOR_OPTIMIZED: ([[0, 0.7, 0.3], _Z, _Z], [_Z, [0, 1, 0], [0, 0, 1]]),
    COLOR_GRAY: ([_G, _Z, _Z], [_Z, _G, _G]),
    # Eric Dubois, least-squares projection for red-cyan
    COLOR_DUBOIS: (
        [[0.437, 0.449, 0.164], [-0.062, -0.062, -0.024], [-0.048, -0.050, -0.017]],
        [[-0.011, -0.032, -0.007], [0.377, 0.761, 0.009], [-0.026, -0.093, 1.234]],
    ),
}
_GLASSES_MATRICES = {
    GLASSES_RED_BLUE: ([_G, _Z, _Z], [_Z, _Z, _G]),
    GLASSES_RED_GREEN: ([_G, _Z, _Z], [_Z, _G, _Z]),
}
_P = np.array([[0, 0, 1], [0, 1, 0], [1, 0, 0]], np.float32)


def _bgr(m) -> np.ndarray:
    return _P @ np.asarray(m, np.float32) @ _P


def anaglyph_matrices(glasses: str, color_mode: str):
    if glasses in _GLASSES_MATRICES:
        ml, mr = _GLASSES_MATRICES[glasses]
    else:
        ml, mr = _MATRICES.get(color_mode, _MATRICES[COLOR_HALF])
    return _bgr(ml), _bgr(mr)


def compose_anaglyph(left: np.ndarray, right: np.ndarray, glasses: str, color_mode: str) -> np.ndarray:
    ml, mr = anaglyph_matrices(glasses, color_mode)
    if (ml >= 0).all() and (mr >= 0).all():
        # fast path: every output channel comes from only ONE eye -> directly in uint8
        return cv2.add(cv2.transform(left, ml), cv2.transform(right, mr))
    out = cv2.transform(left.astype(np.float32), ml) + cv2.transform(right.astype(np.float32), mr)
    return np.clip(out, 0, 255).astype(np.uint8)


def crop_zoom(img: np.ndarray, margin_x: int) -> np.ndarray:
    """Crop the edges created by the offset and scale back to the original size."""
    if margin_x <= 0:
        return img
    h, w = img.shape[:2]
    margin_x = min(margin_x, w // 8)
    margin_y = int(round(margin_x * h / float(w)))
    crop = img[margin_y:h - margin_y, margin_x:w - margin_x]
    return cv2.resize(crop, (w, h), interpolation=cv2.INTER_CUBIC)


def pack_views(left: np.ndarray, right: np.ndarray, s: Settings) -> np.ndarray:
    """Combine the two views into the chosen output layout."""
    layout = s.output_layout
    if layout == LAYOUT_SBS:
        return np.hstack([left, right])
    h, w = left.shape[:2]
    if layout == LAYOUT_HSBS:
        hw = w // 2
        sq = lambda v: cv2.resize(v, (hw, h), interpolation=cv2.INTER_AREA)  # noqa: E731
        out = np.hstack([sq(left), sq(right)])
        return out if out.shape[1] == w else cv2.copyMakeBorder(out, 0, 0, 0, w - out.shape[1], cv2.BORDER_REPLICATE)
    if layout == LAYOUT_HOU:
        hh = h // 2
        sq = lambda v: cv2.resize(v, (w, hh), interpolation=cv2.INTER_AREA)  # noqa: E731
        out = np.vstack([sq(left), sq(right)])
        return out if out.shape[0] == h else cv2.copyMakeBorder(out, 0, h - out.shape[0], 0, 0, cv2.BORDER_REPLICATE)
    return compose_anaglyph(left, right, s.glasses, s.color_mode)


def depth_to_color(depth: np.ndarray) -> np.ndarray:
    d8 = np.clip(depth * 255.0, 0, 255).astype(np.uint8)
    return cv2.applyColorMap(d8, cv2.COLORMAP_INFERNO)


# ---------------------------------------------------------------------------
# Complete processing of a single frame
# ---------------------------------------------------------------------------
class FrameProcessor:
    """Processes images/video frames according to the chosen settings.

    out_size: size of the result (width, height).
    ai: object with .estimate(bgr) -> raw inverse depth (or None).
    temporal: temporal smoothing of the depth (for videos).
    """

    def __init__(self, settings: Settings, out_size: tuple[int, int], ai=None, temporal: bool = False):
        self.s = settings
        self.out_size = out_size
        self.ai = ai
        self.smoother = DepthSmoother() if temporal else None
        from .depth_smart import SmartState
        self.smart_state = SmartState() if temporal else None

    # -- Steps ------------------------------------------------------------
    @property
    def is_stereo(self) -> bool:
        return self.s.source_type in STEREO_SOURCES

    def strength_px(self, width: int) -> float:
        return self.s.strength / 100.0 * width

    def prepare(self, frame: np.ndarray):
        """Scale to output size. 2D -> image, stereo -> (left, right)."""
        if self.is_stereo:
            l, r = split_stereo(frame, self.s.source_type)
            return resize_to(l, self.out_size), resize_to(r, self.out_size)
        return resize_to(frame, self.out_size)

    @property
    def method(self) -> str:
        """The depth method that is really used (3D Smart if a 3D Deep model is missing)."""
        m = self.s.depth_method
        if m == DEPTH_PERSPECTIVE or (m in AI_METHODS and self.ai is None):
            return DEPTH_SMART
        return m

    def raw_depth(self, img: np.ndarray) -> np.ndarray | None:
        """Depth map at working resolution before the 3D effect is applied
        (None for stereo sources and the classic offset)."""
        if self.is_stereo or self.s.depth_method == DEPTH_CLASSIC:
            return None
        work, _ = _work_image(img)
        if self.method in AI_METHODS:
            raw = self.ai.estimate(work)
            return refine_depth(normalize_depth(raw), work, sharp=getattr(self.ai, "sharp", False))
        from .depth_smart import smart_depth
        return smart_depth(work, self.s.scene, self.s.subject / 100.0, self.smart_state)

    def finish_depth(self, raw: np.ndarray | None) -> np.ndarray | None:
        """Apply the 3D effect settings and keep object edges together."""
        if raw is None:
            return None
        d = shape_depth(raw, self.s.emphasis, self.s.layering, self.s.softness)
        return dilate_edges(d)

    def compute_depth(self, img: np.ndarray) -> np.ndarray | None:
        """Finished depth map at working resolution (None for stereo/classic)."""
        d = self.finish_depth(self.raw_depth(img))
        if d is not None and self.smoother is not None:
            d = self.smoother.apply(d, img)
        return d

    def max_disparity(self, width: int) -> float:
        sp = self.strength_px(width)
        if self.is_stereo:
            return abs(self.s.plane) / 100.0 * sp
        f = plane_to_focus(self.s.plane)
        if self.s.depth_method == DEPTH_CLASSIC:
            return f * sp
        return max(f, 1.0 - f) * sp

    def render(self, prepared, depth: np.ndarray | None) -> np.ndarray:
        if self.is_stereo:
            left, right = prepared
            w = left.shape[1]
            # shift the screen plane (horizontal image translation)
            shift = -(self.s.plane / 100.0) * self.strength_px(w)
            left, right = translate(left, shift / 2.0), translate(right, -shift / 2.0)
        else:
            img = prepared
            w = img.shape[1]
            if depth is None:  # classic: whole picture plane, like in Photoshop/GIMP
                shift = -plane_to_focus(self.s.plane) * self.strength_px(w)
                left, right = translate(img, shift / 2.0), translate(img, -shift / 2.0)
            else:
                left, right = views_from_depth(img, depth, self.strength_px(w), self.s.plane)
        if self.s.swap_eyes:
            left, right = right, left
        if self.s.crop_edges:
            margin = int(math.ceil(self.max_disparity(w) / 2.0)) + 1
            left, right = crop_zoom(left, margin), crop_zoom(right, margin)
        return pack_views(left, right, self.s)

    def process(self, frame: np.ndarray) -> np.ndarray:
        prepared = self.prepare(frame)
        depth = None if self.is_stereo else self.compute_depth(prepared)
        return self.render(prepared, depth)
