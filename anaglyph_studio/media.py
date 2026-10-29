"""Reading and writing images and videos (via FFmpeg)."""
from __future__ import annotations

import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

import cv2
import numpy as np

from .engine import FrameProcessor, Settings, packed_size, stereo_view_size, target_size

VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".avi"}
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}

CONTAINERS = {
    "mp4": {"label": "MP4", "codecs": ["h264", "h265"]},
    "mov": {"label": "MOV", "codecs": ["h264", "h265", "prores"]},
    "mkv": {"label": "MKV", "codecs": ["h264", "h265", "ffv1"]},
}
CODECS = {
    "h264": "H.264 / AVC",
    "h265": "H.265 / HEVC",
    "prores": "Apple ProRes 422 HQ",
    "ffv1": "FFV1 (lossless)",
}
QUALITY_CRF = {"max": 14, "high": 18, "standard": 22, "small": 26}

_NO_WINDOW = subprocess.CREATE_NO_WINDOW if sys.platform.startswith("win") else 0


class ConversionError(Exception):
    pass


class Cancelled(Exception):
    pass


# ---------------------------------------------------------------------------
# Finding FFmpeg
# ---------------------------------------------------------------------------
_ffmpeg_cache: str | None = None


def ffmpeg_exe() -> str:
    global _ffmpeg_cache
    if _ffmpeg_cache:
        return _ffmpeg_cache
    exe = None
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        exe = None
    if not exe or not os.path.isfile(exe):
        exe = shutil.which("ffmpeg")
    if not exe:
        raise ConversionError(
            "FFmpeg was not found. Please install 'imageio-ffmpeg' "
            "or install FFmpeg system-wide.")
    _ffmpeg_cache = exe
    return exe


def _run(args, timeout=60) -> subprocess.CompletedProcess:
    return subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          timeout=timeout, creationflags=_NO_WINDOW)


# ---------------------------------------------------------------------------
# Images
# ---------------------------------------------------------------------------
def is_video(path: str) -> bool:
    return Path(path).suffix.lower() in VIDEO_EXTENSIONS


def is_image(path: str) -> bool:
    return Path(path).suffix.lower() in IMAGE_EXTENSIONS


def load_image(path: str) -> np.ndarray:
    """Reads an image (also with non-ASCII characters in the path on Windows)."""
    data = np.fromfile(path, dtype=np.uint8)
    img = cv2.imdecode(data, cv2.IMREAD_UNCHANGED)
    if img is None:
        raise ConversionError(f"The image could not be read:\n{path}")
    if img.dtype != np.uint8:
        img = cv2.convertScaleAbs(img, alpha=255.0 / max(1.0, float(img.max())))
    if img.ndim == 2:
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    elif img.shape[2] == 4:
        img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
    return img


def save_image(path: str, img: np.ndarray) -> None:
    ext = Path(path).suffix.lower() or ".png"
    params = [cv2.IMWRITE_JPEG_QUALITY, 95] if ext in (".jpg", ".jpeg") else []
    ok, buf = cv2.imencode(ext, img, params)
    if not ok:
        raise ConversionError("The image could not be saved.")
    buf.tofile(path)


# ---------------------------------------------------------------------------
# Video information
# ---------------------------------------------------------------------------
@dataclass
class MediaInfo:
    path: str
    kind: str                 # "image" | "video"
    width: int
    height: int
    fps: Fraction | None = None
    duration: float = 0.0
    frames: int = 0
    vcodec: str = ""
    has_audio: bool = False
    acodec: str = ""

    @property
    def fps_float(self) -> float:
        return float(self.fps) if self.fps else 0.0

    def fps_text(self) -> str:
        if not self.fps:
            return "–"
        f = float(self.fps)
        return f"{f:.3f}".rstrip("0").rstrip(".")


def _fps_fraction(value: float) -> Fraction:
    for base in (24, 30, 48, 60, 120, 240):
        ntsc = base * 1000 / 1001
        if abs(value - ntsc) < 0.006:
            return Fraction(base * 1000, 1001)
    return Fraction(value).limit_denominator(1000)


def probe(path: str) -> MediaInfo:
    if is_image(path):
        img = load_image(path)
        return MediaInfo(path, "image", img.shape[1], img.shape[0])
    if not os.path.isfile(path):
        raise ConversionError(f"File not found:\n{path}")
    res = _run([ffmpeg_exe(), "-hide_banner", "-i", path])
    err = res.stderr.decode("utf-8", "replace")
    vline = next((l for l in err.splitlines() if re.search(r"Stream #\S+.*: Video:", l)), None)
    if not vline:
        raise ConversionError("No video track was found in the file.")
    m = re.search(r"Video: ([\w-]+)", vline)
    vcodec = m.group(1) if m else ""
    m = re.search(r", (\d{2,5})x(\d{2,5})", vline)
    w, h = (int(m.group(1)), int(m.group(2))) if m else (0, 0)
    m = re.search(r"SAR (\d+):(\d+)", vline)
    if m and int(m.group(2)) and m.group(1) != m.group(2):
        w = int(w * int(m.group(1)) / int(m.group(2))) // 2 * 2
    rot = re.search(r"rotation of (-?[\d.]+) degrees", err)
    if rot and int(round(abs(float(rot.group(1))))) % 180 == 90:
        w, h = h, w
    m = re.search(r"([\d.]+) fps", vline) or re.search(r"([\d.]+) tbr", vline)
    fps = _fps_fraction(float(m.group(1))) if m else Fraction(25)
    m = re.search(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)", err)
    duration = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0.0
    aline = next((l for l in err.splitlines() if re.search(r"Stream #\S+.*: Audio:", l)), None)
    acodec = ""
    if aline:
        m = re.search(r"Audio: ([\w-]+)", aline)
        acodec = m.group(1) if m else ""
    info = MediaInfo(path, "video", w, h, fps, duration, int(round(duration * float(fps))),
                     vcodec, aline is not None, acodec)
    # check the actual frame size on the first frame (rotation, SAR etc.)
    first = grab_frame(path, 0.0)
    if first is not None:
        info.height, info.width = first.shape[:2]
    return info


_VF_NORMALIZE = "scale=trunc(iw*sar/2)*2:trunc(ih/2)*2,setsar=1"


def grab_frame(path: str, t: float) -> np.ndarray | None:
    args = [ffmpeg_exe(), "-hide_banner", "-loglevel", "error"]
    if t > 0:
        args += ["-ss", f"{t:.3f}"]
    args += ["-i", path, "-map", "0:v:0", "-frames:v", "1", "-vf", _VF_NORMALIZE,
             "-f", "image2pipe", "-c:v", "png", "-"]
    res = _run(args, timeout=60)
    if res.returncode != 0 or not res.stdout:
        return None
    return cv2.imdecode(np.frombuffer(res.stdout, np.uint8), cv2.IMREAD_COLOR)


def preview_frames(info: MediaInfo, count: int = 4, start: float | None = None,
                   end: float | None = None) -> list[tuple[float, np.ndarray]]:
    """Evenly spread frames for the preview (time in seconds, image),
    optionally only from the part between start and end."""
    out = []
    if info.duration <= 0:
        f = grab_frame(info.path, 0)
        return [(0.0, f)] if f is not None else []
    a, dur = clip_range(info, start, end)
    if dur <= 0:
        dur = info.duration - a
    for i in range(count):
        t = a + dur * (0.1 + 0.8 * i / max(1, count - 1))
        f = grab_frame(info.path, t)
        if f is None and t > 1:
            f = grab_frame(info.path, max(0.0, t - 1.0))
        if f is not None:
            out.append((t, f))
    return out


def format_time(sec: float) -> str:
    sec = max(0, int(round(sec)))
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{h:d}:{m:02d}:{s:02d}" if h else f"{m:d}:{s:02d}"


# ---------------------------------------------------------------------------
# FFmpeg arguments for the output
# ---------------------------------------------------------------------------
# Hardware encoders that are tried, per system (name, label)
_HW_CANDIDATES = {
    "win32": {"h264": [("h264_nvenc", "NVIDIA NVENC"), ("h264_qsv", "Intel Quick Sync"), ("h264_amf", "AMD AMF")],
              "h265": [("hevc_nvenc", "NVIDIA NVENC"), ("hevc_qsv", "Intel Quick Sync"), ("hevc_amf", "AMD AMF")]},
    "darwin": {"h264": [("h264_videotoolbox", "Apple VideoToolbox")],
               "h265": [("hevc_videotoolbox", "Apple VideoToolbox")]},
    "linux": {"h264": [("h264_nvenc", "NVIDIA NVENC"), ("h264_qsv", "Intel Quick Sync")],
              "h265": [("hevc_nvenc", "NVIDIA NVENC"), ("hevc_qsv", "Intel Quick Sync")]},
}
_HW_MAX_WIDTH = {"h264": 4096, "h265": 8192}
_hw_cache: dict | None = None
_hw_lock = threading.Lock()


def detect_hw_encoders() -> dict:
    """Finds working hardware video encoders: {"h264": (name, label), "h265": (...)}.
    Each candidate is tested with a short trial encode; the result is cached."""
    global _hw_cache
    with _hw_lock:
        if _hw_cache is not None:
            return _hw_cache
        found: dict = {}
        try:
            ff = ffmpeg_exe()
            listed = _run([ff, "-hide_banner", "-encoders"], timeout=30).stdout.decode("utf-8", "replace")
            plat = "win32" if sys.platform.startswith("win") else ("darwin" if sys.platform == "darwin" else "linux")
            for codec, cands in _HW_CANDIDATES[plat].items():
                for name, label in cands:
                    if f" {name} " not in listed:
                        continue
                    res = _run([ff, "-hide_banner", "-loglevel", "error", "-f", "lavfi",
                                "-i", "color=c=gray:size=640x360:rate=25", "-frames:v", "8",
                                "-c:v", name, "-b:v", "2M", "-pix_fmt", "nv12" if "qsv" in name else "yuv420p",
                                "-f", "null", "-"], timeout=30)
                    if res.returncode == 0:
                        found[codec] = (name, label)
                        break
        except Exception:  # noqa: BLE001
            found = {}
        _hw_cache = found
        return found


def hw_encoder_for(s: Settings, frame_size: tuple[int, int]):
    """Hardware encoder (name, label) to use for these settings, or None."""
    if not s.hw_encode or s.chroma444 or s.codec not in ("h264", "h265"):
        return None
    enc = detect_hw_encoders().get(s.codec)
    if enc is None or max(frame_size) > _HW_MAX_WIDTH[s.codec]:
        return None
    return enc


_QUALITY_BPP = {"max": 0.22, "high": 0.14, "standard": 0.09, "small": 0.06}


def video_encode_args(s: Settings, frame_size: tuple[int, int] = (1920, 1080),
                      fps: float = 30.0, hw: str | None = None) -> list[str]:
    crf = QUALITY_CRF.get(s.quality, 18)
    container = s.container if s.container in CONTAINERS else "mp4"
    codec = s.codec if s.codec in CONTAINERS[container]["codecs"] else "h264"
    if hw:
        # hardware encoders: average bit rate derived from size, frame rate and quality
        bpp = _QUALITY_BPP.get(s.quality, 0.14) * (0.65 if codec == "h265" else 1.0)
        rate = max(1_000_000, int(bpp * frame_size[0] * frame_size[1] * max(fps, 1.0)))
        args = ["-c:v", hw, "-b:v", str(rate), "-maxrate", str(int(rate * 1.5)), "-bufsize", str(rate * 2)]
        if "nvenc" in hw:
            args += ["-preset", "p5", "-rc", "vbr"]
        elif "amf" in hw:
            args += ["-quality", "quality", "-rc", "vbr_peak"]
        elif "qsv" in hw:
            args += ["-preset", "medium"]
        args += ["-pix_fmt", "nv12" if "qsv" in hw else "yuv420p"]
        if codec == "h265" and container in ("mp4", "mov"):
            args += ["-tag:v", "hvc1"]
    elif codec == "h264":
        args = ["-c:v", "libx264", "-preset", "medium", "-crf", str(crf),
                "-pix_fmt", "yuv444p" if s.chroma444 else "yuv420p"]
        if max(frame_size) > 4096:
            args += ["-level", "6.1"]
    elif codec == "h265":
        args = ["-c:v", "libx265", "-preset", "medium", "-crf", str(crf + 4),
                "-x265-params", "log-level=error",
                "-pix_fmt", "yuv444p" if s.chroma444 else "yuv420p"]
        if container in ("mp4", "mov"):
            args += ["-tag:v", "hvc1"]  # so Apple devices play HEVC
    elif codec == "prores":
        if s.chroma444:
            args = ["-c:v", "prores_ks", "-profile:v", "4", "-pix_fmt", "yuv444p10le"]
        else:
            args = ["-c:v", "prores_ks", "-profile:v", "3", "-pix_fmt", "yuv422p10le"]
        args += ["-vendor", "apl0"]
    else:  # ffv1
        args = ["-c:v", "ffv1", "-level", "3", "-g", "1", "-slicecrc", "1", "-pix_fmt", "yuv444p"]
    if container in ("mp4", "mov"):
        args += ["-movflags", "+faststart"]
    return args


def audio_encode_args(s: Settings, copy: bool) -> list[str]:
    if copy:
        return ["-c:a", "copy"]
    if s.codec == "prores" or s.codec == "ffv1":
        return ["-c:a", "pcm_s16le"] if s.container == "mov" else ["-c:a", "flac"]
    return ["-c:a", "aac", "-b:a", "192k"]


# ---------------------------------------------------------------------------
# Conversion
# ---------------------------------------------------------------------------
def output_size_for(info: MediaInfo, s: Settings) -> tuple[int, int]:
    """Size of ONE view (left or right eye)."""
    vw, vh = stereo_view_size(info.width, info.height, s.source_type)
    return target_size(vw, vh, s.resolution, info.kind == "video")


def frame_size_for(info: MediaInfo, s: Settings) -> tuple[int, int]:
    """Size of the finished output frame (full side-by-side has double width)."""
    return packed_size(output_size_for(info, s), s.output_layout)


def clip_range(info: MediaInfo, start: float | None, end: float | None) -> tuple[float, float]:
    """Valid (start, duration) of the part to convert; duration 0 = until the end."""
    st = max(0.0, float(start or 0.0))
    if info.duration > 0:
        st = min(st, max(0.0, info.duration - 0.05))
    if end is None or end <= 0:
        return st, 0.0
    if info.duration > 0:
        end = min(end, info.duration)
    return st, max(0.05, end - st)


def convert_file(info: MediaInfo, dst: str, s: Settings, ai=None, progress=None, is_cancelled=None,
                 start: float | None = None, end: float | None = None) -> str:
    if info.kind == "image":
        return convert_image(info, dst, s, ai)
    return convert_video(info, dst, s, ai, progress, is_cancelled, start, end)


def convert_image(info: MediaInfo, dst: str, s: Settings, ai=None) -> str:
    img = load_image(info.path)
    proc = FrameProcessor(s, output_size_for(info, s), ai=ai)  # size of one view
    save_image(dst, proc.process(img))
    return ""


class _StderrDrain(threading.Thread):
    def __init__(self, stream):
        super().__init__(daemon=True)
        self.stream = stream
        self.lines: list[str] = []

    def run(self):
        for raw in iter(self.stream.readline, b""):
            self.lines.append(raw.decode("utf-8", "replace").rstrip())
            if len(self.lines) > 60:
                del self.lines[:20]

    def text(self) -> str:
        return "\n".join(self.lines[-12:])


def convert_video(info: MediaInfo, dst: str, s: Settings, ai=None, progress=None, is_cancelled=None,
                  start: float | None = None, end: float | None = None) -> str:
    """Converts a video (or the part from start to end, in seconds).
    progress(frames_done, frames_total, processing_fps). Returns a warning text or ""."""
    fsize = frame_size_for(info, s)
    hw = hw_encoder_for(s, fsize)
    if hw is not None:
        try:
            return _convert_video(info, dst, s, ai, progress, is_cancelled, start, end, hw[0])
        except ConversionError as exc:
            if "encod" not in str(exc).lower():
                raise
        warn = _convert_video(info, dst, s, ai, progress, is_cancelled, start, end, None)
        return ((warn + "\n") if warn else "") + \
            f"The hardware encoder ({hw[1]}) did not work – the software encoder was used instead."
    return _convert_video(info, dst, s, ai, progress, is_cancelled, start, end, None)


def _convert_video(info, dst, s, ai, progress, is_cancelled, start, end, hw) -> str:
    ff = ffmpeg_exe()
    view_w, view_h = output_size_for(info, s)
    out_w, out_h = packed_size((view_w, view_h), s.output_layout)
    in_w, in_h = info.width, info.height
    fps = info.fps or Fraction(25)
    fps_str = f"{fps.numerator}/{fps.denominator}"
    dst_path = Path(dst)
    tmp_video = dst_path.with_name(dst_path.stem + ".video_tmp" + dst_path.suffix)
    clip_start, clip_dur = clip_range(info, start, end)
    seek = (["-ss", f"{clip_start:.3f}"] if clip_start > 0 else []) + \
        (["-t", f"{clip_dur:.3f}"] if clip_dur > 0 else [])

    dec = subprocess.Popen(
        [ff, "-hide_banner", "-loglevel", "error", *seek, "-i", info.path, "-map", "0:v:0",
         "-vf", _VF_NORMALIZE, "-fps_mode", "passthrough",
         "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL,
        creationflags=_NO_WINDOW, bufsize=0)
    enc = subprocess.Popen(
        [ff, "-hide_banner", "-loglevel", "error", "-y",
         "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{out_w}x{out_h}", "-r", fps_str, "-i", "-",
         *video_encode_args(s, (out_w, out_h), float(fps), hw), "-r", fps_str, "-an", str(tmp_video)],
        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        creationflags=_NO_WINDOW)
    dec_err, enc_err = _StderrDrain(dec.stderr), _StderrDrain(enc.stderr)
    dec_err.start()
    enc_err.start()

    frame_bytes = in_w * in_h * 3
    frames_q: queue.Queue = queue.Queue(maxsize=6)
    stop = threading.Event()

    def reader():
        try:
            while not stop.is_set():
                buf = bytearray(frame_bytes)
                view, got = memoryview(buf), 0
                while got < frame_bytes:
                    n = dec.stdout.readinto(view[got:])
                    if not n:
                        break
                    got += n
                if got < frame_bytes:
                    break
                frames_q.put(np.frombuffer(buf, np.uint8).reshape(in_h, in_w, 3))
        finally:
            frames_q.put(None)

    t_reader = threading.Thread(target=reader, daemon=True)
    t_reader.start()

    proc = FrameProcessor(s, (view_w, view_h), ai=ai, temporal=True)
    total = max(1, int(round(clip_dur * float(fps))) if clip_dur > 0 else
                int(round((info.duration - clip_start) * float(fps))))
    done, t0, error = 0, time.time(), None
    workers = max(1, min(4, (os.cpu_count() or 2)))
    pool = ThreadPoolExecutor(max_workers=workers)
    pending: deque = deque()

    def write_oldest():
        nonlocal done
        out = pending.popleft().result()
        try:
            enc.stdin.write(np.ascontiguousarray(out).tobytes())
        except (BrokenPipeError, OSError):
            raise ConversionError("The video encoder stopped unexpectedly:\n" + enc_err.text())
        done += 1
        if progress and (done % 3 == 0 or done == 1):
            progress(done, max(total, done), done / max(1e-6, time.time() - t0))

    try:
        while True:
            if is_cancelled and is_cancelled():
                raise Cancelled()
            frame = frames_q.get()
            if frame is None:
                break
            # depth in order (temporal smoothing), rendering in parallel
            prepared = proc.prepare(frame)
            depth = None if proc.is_stereo else proc.compute_depth(prepared)
            pending.append(pool.submit(proc.render, prepared, depth))
            while len(pending) > workers * 2 or (pending and pending[0].done()):
                write_oldest()
        while pending:
            if is_cancelled and is_cancelled():
                raise Cancelled()
            write_oldest()
        if done == 0:
            dec.wait(timeout=10)
            raise ConversionError("No frames could be read from the video.\n" + dec_err.text())
    except BaseException as exc:
        error = exc
    finally:
        stop.set()
        for f in pending:
            f.cancel()
        pool.shutdown(wait=True)
        try:
            enc.stdin.close()
        except Exception:
            pass
        if error is not None:
            for p in (dec, enc):
                try:
                    p.kill()
                except Exception:
                    pass
        # release the reader in case it is waiting on the queue
        try:
            while True:
                frames_q.get_nowait()
        except queue.Empty:
            pass
        try:
            dec.kill()
        except Exception:
            pass
        enc.wait()
        dec.wait()

    if error is not None:
        tmp_video.unlink(missing_ok=True)
        raise error
    if enc.returncode != 0:
        tmp_video.unlink(missing_ok=True)
        raise ConversionError("Error while encoding the video:\n" + enc_err.text())
    if progress:
        progress(done, done, done / max(1e-6, time.time() - t0))

    warning = ""
    if s.keep_audio and info.has_audio:
        warning = _mux_audio(tmp_video, info.path, dst_path, s, seek)
    else:
        os.replace(tmp_video, dst_path)
    tmp_video.unlink(missing_ok=True)
    return warning


def _mux_audio(tmp_video: Path, src: str, dst: Path, s: Settings, seek: list[str] | None = None) -> str:
    ff = ffmpeg_exe()
    # MKV keeps the original audio unchanged when possible – but not for a cut-out part,
    # because copied audio can't be cut exactly
    attempts = [True, False] if (s.container == "mkv" and not seek) else [False]
    last = ""
    for copy in attempts:
        args = [ff, "-hide_banner", "-loglevel", "error", "-y", "-i", str(tmp_video), *(seek or []), "-i", src,
                "-map", "0:v:0", "-map", "1:a?", "-c:v", "copy", *audio_encode_args(s, copy),
                "-shortest"]
        if s.container in ("mp4", "mov"):
            args += ["-movflags", "+faststart"]
        args.append(str(dst))
        res = _run(args, timeout=3600)
        if res.returncode == 0:
            return ""
        last = res.stderr.decode("utf-8", "replace")[-400:]
    os.replace(tmp_video, dst)
    return "The audio track could not be kept – the video was saved without sound.\n" + last
