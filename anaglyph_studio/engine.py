"""Bildverarbeitung: Stereo-Ansichten erzeugen und zu Anaglyphen kombinieren.

Dieses Modul ist komplett unabhängig von der Oberfläche (kein Qt) und
arbeitet mit OpenCV-Bildern im BGR-Format (numpy uint8, H x W x 3).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, asdict

import cv2
import numpy as np

# ---------------------------------------------------------------------------
# Konstanten
# ---------------------------------------------------------------------------
SOURCE_2D = "2d"            # normales Bild / Video
SOURCE_SBS = "sbs"          # Side-by-Side, links | rechts
SOURCE_SBS_CROSS = "sbs_x"  # Side-by-Side gekreuzt, rechts | links
SOURCE_OU = "ou"            # Over/Under, oben = links
STEREO_SOURCES = (SOURCE_SBS, SOURCE_SBS_CROSS, SOURCE_OU)

DEPTH_CLASSIC = "classic"          # konstanter Versatz (Photoshop/GIMP-Methode)
DEPTH_PERSPECTIVE = "perspective"  # schnelle Tiefen-Näherung ohne KI
DEPTH_AI = "ai"                    # KI-Tiefenschätzung (MiDaS)

GLASSES_RED_CYAN = "red_cyan"
GLASSES_RED_BLUE = "red_blue"
GLASSES_RED_GREEN = "red_green"

COLOR_DUBOIS = "dubois"
COLOR_HALF = "half"
COLOR_FULL = "color"
COLOR_OPTIMIZED = "optimized"
COLOR_GRAY = "gray"

# Ziel-Auflösung = Länge der kurzen Bildseite (Hochkant-Videos werden korrekt behandelt)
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
    depth_method: str = DEPTH_PERSPECTIVE
    strength: float = 2.5        # maximaler Versatz in % der Bildbreite
    plane: int = 20              # Bildschirmebene -100 … +100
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
        return s


# ---------------------------------------------------------------------------
# Größen
# ---------------------------------------------------------------------------
def _even(v: float) -> int:
    return max(2, int(round(v / 2.0)) * 2)


def stereo_view_size(w: int, h: int, source_type: str) -> tuple[int, int]:
    """Logische Größe EINER Ansicht eines Stereo-Bildes.

    Full-SBS (z.B. 3840x1080) -> 1920x1080, Half-SBS (1920x1080) -> 1920x1080.
    """
    if source_type in (SOURCE_SBS, SOURCE_SBS_CROSS):
        return (w // 2, h) if w / max(h, 1) >= 2.5 else (w, h)
    if source_type == SOURCE_OU:
        return (w, h // 2) if h / max(w, 1) >= 0.9 else (w, h)
    return w, h


def target_size(w: int, h: int, resolution: str, is_video: bool) -> tuple[int, int]:
    """Ausgabegröße unter Beibehaltung des Seitenverhältnisses.

    Bei Videos wird die kurze Seite immer mindestens auf 720 Pixel gebracht
    und beide Seiten werden gerade gemacht (nötig für H.264/H.265).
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
    # Fast-Standardformate (16:9, 4:3, 21:9 …) auf exakte Werte einrasten, z.B. 3840 statt 3844
    ratio = max(w, h) / float(short)
    for std in (16 / 9, 4 / 3, 3 / 2, 21 / 9, 1.0):
        if abs(ratio - std) / std < 0.01:
            long_side = t * std
            break
    lw, lh = (long_side, t) if w >= h else (t, long_side)
    if is_video:
        return _even(lw), _even(lh)
    return max(1, int(round(lw))), max(1, int(round(lh)))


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
# Tiefenkarten (1.0 = nah, 0.0 = fern)
# ---------------------------------------------------------------------------
def guided_filter(guide: np.ndarray, src: np.ndarray, radius: int, eps: float) -> np.ndarray:
    """Kantenerhaltender Filter (He et al.) – richtet die Tiefenkarte an Bildkanten aus."""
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


_WORK_WIDTH = 512


def _work_image(img: np.ndarray) -> tuple[np.ndarray, float]:
    h, w = img.shape[:2]
    scale = min(1.0, _WORK_WIDTH / float(w))
    if scale < 1.0:
        img = cv2.resize(img, (max(8, int(w * scale)), max(8, int(h * scale))), interpolation=cv2.INTER_AREA)
    return img, scale


def refine_depth(depth_small: np.ndarray, work_bgr: np.ndarray) -> np.ndarray:
    """Tiefe an Objektkanten ausrichten und glätten (auf Arbeitsauflösung)."""
    gray = cv2.cvtColor(work_bgr, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    h, w = gray.shape
    if depth_small.shape != gray.shape:
        depth_small = cv2.resize(depth_small, (w, h), interpolation=cv2.INTER_CUBIC)
    r = max(2, w // 64)
    d = guided_filter(gray, depth_small.astype(np.float32), r, 1e-2)
    d = cv2.GaussianBlur(d, (0, 0), max(1.0, w / 300.0))
    return np.clip(d, 0.0, 1.0)


def perspective_depth(img: np.ndarray) -> np.ndarray:
    """Schnelle Tiefen-Näherung ohne KI (auf Arbeitsauflösung).

    Annahmen: unten im Bild ist näher als oben (Boden/Horizont), die Bildmitte
    ist oft das Motiv, und detailreiche/kontrastreiche Bereiche liegen eher vorn.
    """
    work, _ = _work_image(img)
    h, w = work.shape[:2]
    ramp = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None].repeat(w, axis=1) ** 1.3
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    center = np.exp(-(((xx - w / 2) / (0.45 * w)) ** 2 + ((yy - h * 0.55) / (0.5 * h)) ** 2))
    gray = cv2.cvtColor(work, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    detail = np.abs(gray - cv2.GaussianBlur(gray, (0, 0), w / 30.0))
    detail = cv2.GaussianBlur(detail, (0, 0), w / 25.0)
    detail = normalize_depth(detail, 5, 95)
    d = 0.6 * ramp + 0.25 * center + 0.15 * detail
    d = normalize_depth(d, 1, 99)
    return refine_depth(d, work)


class DepthSmoother:
    """Zeitliche Glättung der Tiefe bei Videos (verhindert Flackern).
    Bei Szenenwechseln wird automatisch zurückgesetzt."""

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
# Ansichten erzeugen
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
    """Bildschirmebene (-100 … +100) -> Tiefenwert, der auf dem Bildschirm liegt."""
    return (max(-100, min(100, plane)) + 100) / 200.0


def views_from_depth(img: np.ndarray, depth: np.ndarray, strength_px: float, plane: int):
    """Linke/rechte Ansicht aus Bild + Tiefenkarte (positive Disparität = vor dem Bildschirm)."""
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
# Anaglyphen-Farbmischung
# ---------------------------------------------------------------------------
_G = [0.299, 0.587, 0.114]
_Z = [0.0, 0.0, 0.0]
# Matrizen in RGB-Reihenfolge: Ausgabe = ML·links + MR·rechts
_MATRICES = {
    COLOR_FULL: ([[1, 0, 0], _Z, _Z], [_Z, [0, 1, 0], [0, 0, 1]]),
    COLOR_HALF: ([_G, _Z, _Z], [_Z, [0, 1, 0], [0, 0, 1]]),
    COLOR_OPTIMIZED: ([[0, 0.7, 0.3], _Z, _Z], [_Z, [0, 1, 0], [0, 0, 1]]),
    COLOR_GRAY: ([_G, _Z, _Z], [_Z, _G, _G]),
    # Eric Dubois, Least-Squares-Projektion für Rot-Cyan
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
        # schneller Weg: jeder Ausgabekanal stammt nur aus EINEM Auge -> direkt in uint8
        return cv2.add(cv2.transform(left, ml), cv2.transform(right, mr))
    out = cv2.transform(left.astype(np.float32), ml) + cv2.transform(right.astype(np.float32), mr)
    return np.clip(out, 0, 255).astype(np.uint8)


def crop_zoom(img: np.ndarray, margin_x: int) -> np.ndarray:
    """Ränder, die durch den Versatz entstehen, abschneiden und wieder auf Originalgröße bringen."""
    if margin_x <= 0:
        return img
    h, w = img.shape[:2]
    margin_x = min(margin_x, w // 8)
    margin_y = int(round(margin_x * h / float(w)))
    crop = img[margin_y:h - margin_y, margin_x:w - margin_x]
    return cv2.resize(crop, (w, h), interpolation=cv2.INTER_CUBIC)


def depth_to_color(depth: np.ndarray) -> np.ndarray:
    d8 = np.clip(depth * 255.0, 0, 255).astype(np.uint8)
    return cv2.applyColorMap(d8, cv2.COLORMAP_INFERNO)


# ---------------------------------------------------------------------------
# Komplette Verarbeitung eines Einzelbildes
# ---------------------------------------------------------------------------
class FrameProcessor:
    """Verarbeitet Einzelbilder/Videoframes nach den gewählten Einstellungen.

    out_size: Größe des Ergebnisses (Breite, Höhe).
    ai: Objekt mit .estimate(bgr) -> rohe inverse Tiefe (oder None).
    temporal: zeitliche Glättung der Tiefe (für Videos).
    """

    def __init__(self, settings: Settings, out_size: tuple[int, int], ai=None, temporal: bool = False):
        self.s = settings
        self.out_size = out_size
        self.ai = ai
        self.smoother = DepthSmoother() if temporal else None

    # -- Schritte ------------------------------------------------------------
    @property
    def is_stereo(self) -> bool:
        return self.s.source_type in STEREO_SOURCES

    def strength_px(self, width: int) -> float:
        return self.s.strength / 100.0 * width

    def prepare(self, frame: np.ndarray):
        """Skaliert auf Ausgabegröße. 2D -> Bild, Stereo -> (links, rechts)."""
        if self.is_stereo:
            l, r = split_stereo(frame, self.s.source_type)
            return resize_to(l, self.out_size), resize_to(r, self.out_size)
        return resize_to(frame, self.out_size)

    def compute_depth(self, img: np.ndarray) -> np.ndarray | None:
        """Tiefenkarte in Arbeitsauflösung (None bei Stereo/klassisch)."""
        if self.is_stereo or self.s.depth_method == DEPTH_CLASSIC:
            return None
        if self.s.depth_method == DEPTH_AI and self.ai is not None:
            work, _ = _work_image(img)
            raw = self.ai.estimate(work)
            d = refine_depth(normalize_depth(raw), work)
        else:
            d = perspective_depth(img)
        if self.smoother is not None:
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
            # Bildschirmebene verschieben (horizontal image translation)
            shift = -(self.s.plane / 100.0) * self.strength_px(w)
            left, right = translate(left, shift / 2.0), translate(right, -shift / 2.0)
        else:
            img = prepared
            w = img.shape[1]
            if depth is None:  # klassisch: ganze Bildebene, wie in Photoshop/GIMP
                shift = -plane_to_focus(self.s.plane) * self.strength_px(w)
                left, right = translate(img, shift / 2.0), translate(img, -shift / 2.0)
            else:
                left, right = views_from_depth(img, depth, self.strength_px(w), self.s.plane)
        if self.s.swap_eyes:
            left, right = right, left
        out = compose_anaglyph(left, right, self.s.glasses, self.s.color_mode)
        if self.s.crop_edges:
            out = crop_zoom(out, int(math.ceil(self.max_disparity(w) / 2.0)) + 1)
        return out

    def process(self, frame: np.ndarray) -> np.ndarray:
        prepared = self.prepare(frame)
        depth = None if self.is_stereo else self.compute_depth(prepared)
        return self.render(prepared, depth)
