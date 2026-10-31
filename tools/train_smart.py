"""Training of the built-in 3D Smart depth model (knowledge distillation).

A small, fast network (MobileNetV3-small encoder + light decoder, about 1 M parameters)
learns to reproduce the depth maps of the large teacher model Depth Anything V2 Small
(“3D Deep”). The result is a tiny ONNX file that is shipped inside the program, so 3D Smart
needs no download.

Steps (run by .github/workflows/train-smart.yml):
    python tools/train_smart.py prepare --out data --shards 6 --test-images 13000
    python tools/train_smart.py teacher --data data --shard 0
    python tools/train_smart.py train   --data data --out model --minutes 200

Training images: COCO 2017 (val + part of test). Only the images are used, no annotations.
"""
from __future__ import annotations

import argparse
import glob
import io
import json
import math
import os
import random
import sys
import time
import traceback
import urllib.request
import zipfile
from pathlib import Path

import cv2
import numpy as np

SIZE = 256
MEAN = np.array([0.485, 0.456, 0.406], np.float32)
STD = np.array([0.229, 0.224, 0.225], np.float32)
DA2_URL = "https://github.com/fabio-sim/Depth-Anything-ONNX/releases/download/v2.0.0/depth_anything_v2_vits.onnx"
MIDAS_URL = "https://github.com/isl-org/MiDaS/releases/download/v2_1/model-small.onnx"


def notice(title: str, text: str, kind: str = "notice"):
    """Message that shows up in the GitHub Actions summary (annotations)."""
    text = text.replace("%", "%25").replace("\r", "").replace("\n", "%0A")
    print(f"::{kind} title={title}::{text}", flush=True)


def download(url: str, dst: str):
    if os.path.exists(dst) and os.path.getsize(dst) > 0:
        return dst
    print("download", url, flush=True)
    req = urllib.request.Request(url, headers={"User-Agent": "AnaglyphStudio-training"})
    with urllib.request.urlopen(req, timeout=120) as r, open(dst + ".part", "wb") as f:
        while True:
            b = r.read(1 << 20)
            if not b:
                break
            f.write(b)
    os.replace(dst + ".part", dst)
    return dst


def square_crop(img: np.ndarray, size: int = SIZE) -> np.ndarray:
    h, w = img.shape[:2]
    s = size / min(h, w)
    img = cv2.resize(img, (max(size, round(w * s)), max(size, round(h * s))), interpolation=cv2.INTER_AREA)
    h, w = img.shape[:2]
    y, x = (h - size) // 2, (w - size) // 2
    return img[y:y + size, x:x + size]


# ---------------------------------------------------------------------------
# 1. prepare: download COCO images, crop to 256×256, split into shards
# ---------------------------------------------------------------------------
def cmd_prepare(a):
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    zips = [("val2017", "http://images.cocodataset.org/zips/val2017.zip", a.limit or None)]
    if a.test_images > 0:
        zips.append(("test2017", "http://images.cocodataset.org/zips/test2017.zip", a.test_images))
    names = []
    for name, url, limit in zips:
        zp = download(url, f"{name}.zip")
        with zipfile.ZipFile(zp) as z:
            members = sorted(m for m in z.namelist() if m.lower().endswith(".jpg"))
            if limit:
                random.Random(1).shuffle(members)
                members = members[:limit]
            for i, m in enumerate(members):
                img = cv2.imdecode(np.frombuffer(z.read(m), np.uint8), cv2.IMREAD_COLOR)
                if img is None or min(img.shape[:2]) < 160:
                    continue
                img = square_crop(img)
                k = len(names) % a.shards
                d = out / f"shard{k}"
                d.mkdir(exist_ok=True)
                fn = d / f"{name}_{i:06d}.jpg"
                cv2.imwrite(str(fn), img, [cv2.IMWRITE_JPEG_QUALITY, 93])
                names.append(str(fn))
                if len(names) % 2000 == 0:
                    print("prepared", len(names), flush=True)
        os.remove(zp)
    notice("prepare", f"{len(names)} training images in {a.shards} shards")


# ---------------------------------------------------------------------------
# 2. teacher: Depth Anything V2 depth for every image of one shard
# ---------------------------------------------------------------------------
class Teacher:
    def __init__(self, path):
        import onnxruntime as ort
        self.s = ort.InferenceSession(path, providers=["CPUExecutionProvider"])
        self.name = self.s.get_inputs()[0].name
        shp = self.s.get_inputs()[0].shape
        self.size = shp[2] if isinstance(shp[2], int) else 518

    def __call__(self, bgr):
        h, w = bgr.shape[:2]
        x = cv2.resize(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB), (self.size, self.size),
                       interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255.0
        x = ((x - MEAN) / STD).transpose(2, 0, 1)[None]
        o = np.squeeze(self.s.run(None, {self.name: np.ascontiguousarray(x)})[0]).astype(np.float32)
        return cv2.resize(o, (w, h), interpolation=cv2.INTER_AREA)


def to_png16(d: np.ndarray) -> np.ndarray:
    lo, hi = np.percentile(d, [0.5, 99.5])
    d = np.clip((d - lo) / (hi - lo + 1e-6), 0, 1)
    return (d * 65535).astype(np.uint16)


def cmd_teacher(a):
    model = download(DA2_URL, "da2.onnx")
    t = Teacher(model)
    files = sorted(glob.glob(f"{a.data}/shard{a.shard}/*.jpg"))
    if a.limit:
        files = files[:a.limit]
    out = Path(a.data) / f"depth{a.shard}"
    out.mkdir(exist_ok=True)
    t0 = time.time()
    for i, f in enumerate(files):
        img = cv2.imread(f)
        cv2.imwrite(str(out / (Path(f).stem + ".png")), to_png16(t(img)))
        if i % 500 == 0:
            print(f"teacher shard {a.shard}: {i}/{len(files)}  {time.time() - t0:.0f}s", flush=True)
    notice(f"teacher shard {a.shard}", f"{len(files)} depth maps in {time.time() - t0:.0f} s")


# ---------------------------------------------------------------------------
# 3. train: the student network
# ---------------------------------------------------------------------------
def build_model(pretrained=True):
    import torch
    import torch.nn as nn
    import torch.nn.functional as F
    import torchvision

    def dwsep(c):
        return nn.Sequential(
            nn.Conv2d(c, c, 3, padding=1, groups=c, bias=False), nn.BatchNorm2d(c), nn.ReLU(inplace=True),
            nn.Conv2d(c, c, 1, bias=False), nn.BatchNorm2d(c), nn.ReLU(inplace=True))

    class SmartDepthNet(nn.Module):
        """MobileNetV3-small encoder with a light FPN decoder. Output: relative inverse depth."""

        def __init__(self, c=64):
            super().__init__()
            weights = torchvision.models.MobileNet_V3_Small_Weights.IMAGENET1K_V1 if pretrained else None
            f = torchvision.models.mobilenet_v3_small(weights=weights).features
            self.e2, self.e4, self.e8, self.e16, self.e32 = f[0], f[1], f[2:4], f[4:9], f[9:]
            self.l32 = nn.Conv2d(576, c, 1)
            self.l16 = nn.Conv2d(48, c, 1)
            self.l8 = nn.Conv2d(24, c, 1)
            self.l4 = nn.Conv2d(16, c, 1)
            self.l2 = nn.Conv2d(16, c, 1)
            self.r16, self.r8, self.r4, self.r2 = dwsep(c), dwsep(c), dwsep(c), dwsep(c)
            self.r16b, self.r8b = dwsep(c), dwsep(c)
            self.head = nn.Sequential(nn.Conv2d(c, 32, 3, padding=1), nn.ReLU(inplace=True), nn.Conv2d(32, 1, 1))

        def forward(self, x):
            x2 = self.e2(x)
            x4 = self.e4(x2)
            x8 = self.e8(x4)
            x16 = self.e16(x8)
            x32 = self.e32(x16)
            up = lambda t, ref: F.interpolate(t, size=ref.shape[-2:], mode="bilinear", align_corners=False)  # noqa: E731
            y = self.l32(x32)
            y = self.r16b(self.r16(up(y, x16) + self.l16(x16)))
            y = self.r8b(self.r8(up(y, x8) + self.l8(x8)))
            y = self.r4(up(y, x4) + self.l4(x4))
            y = self.r2(up(y, x2) + self.l2(x2))
            y = self.head(y)
            return up(y, x)[:, 0]

    return SmartDepthNet()


def load_dataset(data):
    """All pairs in memory (images uint8, depth uint16) – preallocated to save memory."""
    pairs = []
    for f in sorted(glob.glob(f"{data}/shard*/*.jpg")):
        p = Path(f)
        dpath = p.parent.parent / p.parent.name.replace("shard", "depth") / (p.stem + ".png")
        if dpath.exists():
            pairs.append((f, str(dpath)))
    X = np.zeros((len(pairs), SIZE, SIZE, 3), np.uint8)
    Y = np.zeros((len(pairs), SIZE, SIZE), np.uint16)
    n = 0
    for f, dp in pairs:
        im = cv2.imread(f)
        d = cv2.imread(dp, cv2.IMREAD_UNCHANGED)
        if im is None or d is None or im.shape[:2] != (SIZE, SIZE) or d.shape != (SIZE, SIZE):
            continue
        X[n], Y[n] = im, d
        n += 1
    return X[:n], Y[:n]


def norm_target(t):
    """Scale/shift normalisation per image (median 0, mean absolute deviation 1)."""
    import torch
    b = t.shape[0]
    flat = t.reshape(b, -1)
    med = flat.median(dim=1, keepdim=True).values
    mad = (flat - med).abs().mean(dim=1, keepdim=True) + 1e-6
    return ((flat - med) / mad).reshape_as(t)


def ssi_align(p, t):
    """Least-squares scale and shift of the prediction to the target, per image."""
    import torch
    b = p.shape[0]
    pf, tf = p.reshape(b, -1), t.reshape(b, -1)
    a00 = (pf * pf).sum(1); a01 = pf.sum(1); a11 = torch.full_like(a01, pf.shape[1])
    b0 = (pf * tf).sum(1); b1 = tf.sum(1)
    det = a00 * a11 - a01 * a01 + 1e-6
    s = (a11 * b0 - a01 * b1) / det
    sh = (-a01 * b0 + a00 * b1) / det
    return (pf * s[:, None] + sh[:, None]).reshape_as(p)


def grad_loss(r, scales=4):
    import torch.nn.functional as F
    loss = 0.0
    for k in range(scales):
        rr = r if k == 0 else F.avg_pool2d(r[:, None], 2 ** k)[:, 0]
        loss = loss + (rr[:, :, 1:] - rr[:, :, :-1]).abs().mean() + (rr[:, 1:] - rr[:, :-1]).abs().mean()
    return loss / scales


def spearman(a, b):
    a = cv2.resize(a.astype(np.float32), (96, 64), interpolation=cv2.INTER_AREA).ravel()
    b = cv2.resize(b.astype(np.float32), (96, 64), interpolation=cv2.INTER_AREA).ravel()
    ra = np.argsort(np.argsort(a)); rb = np.argsort(np.argsort(b))
    return float(np.corrcoef(ra, rb)[0, 1])


def holdout_images():
    """Test pictures that are NOT part of the training data (from scikit-image / scikit-learn)."""
    out = {}
    try:
        import skimage.data as sd
        for n in ("astronaut", "chelsea", "coffee", "rocket", "camera"):
            im = getattr(sd, n)()
            im = cv2.cvtColor(im, cv2.COLOR_GRAY2BGR) if im.ndim == 2 else cv2.cvtColor(im, cv2.COLOR_RGB2BGR)
            out[n] = im
        l, r, disp = sd.stereo_motorcycle()
        out["motorcycle"] = cv2.cvtColor(l, cv2.COLOR_RGB2BGR)
    except Exception:  # noqa: BLE001
        traceback.print_exc()
    try:
        from sklearn.datasets import load_sample_images
        for n, im in zip(("china", "flower"), load_sample_images().images):
            out[n] = cv2.cvtColor(im, cv2.COLOR_RGB2BGR)
    except Exception:  # noqa: BLE001
        traceback.print_exc()
    return out


def run_onnx_student(sess, bgr, long_side=384):
    h, w = bgr.shape[:2]
    s = long_side / max(h, w)
    nh, nw = max(32, int(round(h * s / 32)) * 32), max(32, int(round(w * s / 32)) * 32)
    x = cv2.resize(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB), (nw, nh), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    x = ((x - MEAN) / STD).transpose(2, 0, 1)[None]
    o = sess.run(None, {"image": np.ascontiguousarray(x)})[0][0]
    return cv2.resize(o, (w, h), interpolation=cv2.INTER_LINEAR)


def cmd_train(a):
    import torch
    import torch.nn.functional as F
    torch.set_num_threads(max(1, os.cpu_count() or 4))
    torch.manual_seed(0)
    t_start = time.time()
    X, Y = load_dataset(a.data)
    n = len(X)
    idx = np.random.default_rng(0).permutation(n)
    nval = min(300, max(16, n // 10))
    val, tr = idx[:nval], idx[nval:]
    try:
        mem = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1e9
    except (ValueError, OSError, AttributeError):
        mem = 0
    notice("dataset", f"{n} images ({len(tr)} train, {len(val)} validation), loaded in {time.time() - t_start:.0f} s; "
                      f"{os.cpu_count()} CPUs, {mem:.1f} GB RAM")

    model = build_model(pretrained=True)
    params = sum(p.numel() for p in model.parameters())
    opt = torch.optim.AdamW(model.parameters(), lr=a.lr, weight_decay=1e-4)
    mean = torch.tensor(MEAN).view(1, 3, 1, 1); std = torch.tensor(STD).view(1, 3, 1, 1)
    budget = a.minutes * 60.0
    crop = a.crop
    rng = np.random.default_rng(1)

    def batch(ids, train=True):
        xs, ys = [], []
        for i in ids:
            im, d = X[i], Y[i].astype(np.float32) / 65535.0
            if train:
                cs = int(rng.integers(crop, SIZE + 1))
                y0, x0 = rng.integers(0, SIZE - cs + 1), rng.integers(0, SIZE - cs + 1)
                im, d = im[y0:y0 + cs, x0:x0 + cs], d[y0:y0 + cs, x0:x0 + cs]
                if cs != crop:
                    im = cv2.resize(im, (crop, crop), interpolation=cv2.INTER_AREA)
                    d = cv2.resize(d, (crop, crop), interpolation=cv2.INTER_AREA)
                if rng.random() < 0.5:
                    im, d = im[:, ::-1], d[:, ::-1]
                if rng.random() < 0.8:  # mild colour jitter
                    im = np.clip(im.astype(np.float32) * rng.uniform(0.75, 1.25) + rng.uniform(-20, 20), 0, 255)
            xs.append(cv2.cvtColor(np.ascontiguousarray(im).astype(np.uint8), cv2.COLOR_BGR2RGB))
            ys.append(np.ascontiguousarray(d))
        x = torch.from_numpy(np.stack(xs)).permute(0, 3, 1, 2).float() / 255.0
        return (x - mean) / std, torch.from_numpy(np.stack(ys)).float()

    def validate():
        model.eval()
        losses, sp = [], []
        with torch.no_grad():
            for k in range(0, len(val), 32):
                x, y = batch(val[k:k + 32], train=False)
                p = model(x)
                losses.append(float((norm_target(p) - norm_target(y)).abs().mean()))
                for j in range(len(p)):
                    sp.append(spearman(p[j].numpy(), y[j].numpy()))
        model.train()
        return float(np.mean(losses)), float(np.mean(sp))

    step, epoch, log = 0, 0, []
    model.train()
    while time.time() - t_start < budget:
        epoch += 1
        perm = rng.permutation(tr)
        ep_loss, nb = 0.0, 0
        for k in range(0, len(perm) - a.batch + 1, a.batch):
            frac = min(1.0, (time.time() - t_start) / budget)
            if frac >= 1.0:
                break
            lr = a.lr * (0.5 * (1 + math.cos(math.pi * frac))) * min(1.0, (step + 1) / 300)
            for g in opt.param_groups:
                g["lr"] = lr
            x, y = batch(perm[k:k + a.batch])
            p = model(x)
            # scale- and shift-invariant loss (MiDaS): prediction and target are both normalised
            # by median and mean absolute deviation – numerically stable, keeps the sign
            r = norm_target(p) - norm_target(y)
            loss = r.abs().mean() + a.grad_w * grad_loss(r)
            opt.zero_grad()
            loss.backward()
            opt.step()
            ep_loss += float(loss); nb += 1; step += 1
            if step % 100 == 0:
                print(f"epoch {epoch} step {step} loss {ep_loss / nb:.4f} lr {lr:.2e} "
                      f"{(time.time() - t_start) / 60:.0f} min", flush=True)
        vl, vs = validate()
        log.append(dict(epoch=epoch, step=step, train=ep_loss / max(1, nb), val_loss=vl, val_spearman=vs,
                        minutes=(time.time() - t_start) / 60))
        print(json.dumps(log[-1]), flush=True)

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    model.eval()
    onnx_path = out / "smart_depth.onnx"
    dummy = torch.randn(1, 3, 256, 320)
    kw = dict(input_names=["image"], output_names=["depth"], opset_version=17,
              dynamic_axes={"image": {2: "h", 3: "w"}, "depth": {1: "h", 2: "w"}})
    try:
        torch.onnx.export(model, dummy, str(onnx_path), dynamo=False, **kw)
    except TypeError:
        torch.onnx.export(model, dummy, str(onnx_path), **kw)

    # ---- evaluation on pictures that were never used for training
    import onnxruntime as ort
    sess = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
    with torch.no_grad():
        ref = model(dummy).numpy()
    ox = sess.run(None, {"image": dummy.numpy()})[0]
    export_err = float(np.abs(ox - ref).max())
    teacher = Teacher(download(DA2_URL, "da2.onnx"))
    midas = ort.InferenceSession(download(MIDAS_URL, "midas.onnx"), providers=["CPUExecutionProvider"])
    def midas_run(bgr):
        h, w = bgr.shape[:2]
        x = cv2.resize(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB), (256, 256), interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255
        x = ((x - MEAN) / STD).transpose(2, 0, 1)[None]
        o = np.squeeze(midas.run(None, {midas.get_inputs()[0].name: np.ascontiguousarray(x)})[0])
        return cv2.resize(o, (w, h))
    rows, sm, sf = [], [], []
    for name, im in holdout_images().items():
        s = im.shape[1] / 640.0
        if s > 1:
            im = cv2.resize(im, (640, int(im.shape[0] / s)), interpolation=cv2.INTER_AREA)
        ref_d = teacher(im)
        t0 = time.time()
        stu = run_onnx_student(sess, im)
        ms = (time.time() - t0) * 1000
        a1, a2 = spearman(stu, ref_d), spearman(midas_run(im), ref_d)
        sm.append(a1); sf.append(a2)
        rows.append(f"{name}: student {a1:+.2f} | 3D Deep Fast {a2:+.2f} | {ms:.0f} ms")
    size_mb = onnx_path.stat().st_size / 1e6
    report = (f"params {params / 1e6:.2f} M, file {size_mb:.1f} MB, epochs {epoch}, steps {step}, "
              f"export error {export_err:.2e}\n"
              f"HOLDOUT MEAN vs 3D Deep: student {np.mean(sm):+.3f} | 3D Deep Fast {np.mean(sf):+.3f}\n"
              + "\n".join(rows) + "\nlast epochs: " + json.dumps(log[-3:]))
    (out / "report.txt").write_text(report + "\n" + json.dumps(log, indent=1))
    notice("training result", report)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare"); p.add_argument("--out", default="data"); p.add_argument("--shards", type=int, default=6)
    p.add_argument("--test-images", type=int, default=7500); p.add_argument("--limit", type=int, default=0)
    p = sub.add_parser("teacher"); p.add_argument("--data", default="data"); p.add_argument("--shard", type=int, required=True)
    p.add_argument("--limit", type=int, default=0)
    p = sub.add_parser("train"); p.add_argument("--data", default="data"); p.add_argument("--out", default="model")
    p.add_argument("--minutes", type=float, default=200); p.add_argument("--batch", type=int, default=24)
    p.add_argument("--crop", type=int, default=224); p.add_argument("--lr", type=float, default=1e-3)
    p.add_argument("--grad-w", type=float, default=0.5)
    a = ap.parse_args()
    try:
        {"prepare": cmd_prepare, "teacher": cmd_teacher, "train": cmd_train}[a.cmd](a)
    except Exception:
        notice(f"{a.cmd} failed", traceback.format_exc()[-3000:], "error")
        raise


if __name__ == "__main__":
    main()
