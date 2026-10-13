"""Erzeugt das Programm-Icon (Rot-Grün-3D-Brille vor einem Filmstreifen).

Ausgabe in anaglyph_studio/assets/: icon.png, icon.ico (Windows), icon.icns (macOS)
Aufruf:  python tools/make_icon.py   (benötigt Pillow)
"""
import io
import struct
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

S = 1024
OUT = Path(__file__).resolve().parent.parent / "anaglyph_studio" / "assets"


def rounded_mask(size, radius):
    m = Image.new("L", (size, size), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, size - 1, size - 1), radius, fill=255)
    return m


def draw_icon() -> Image.Image:
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))

    # Hintergrund: dunkles, abgerundetes Quadrat mit leichtem Verlauf
    bg = Image.new("RGBA", (S, S))
    px = ImageDraw.Draw(bg)
    for y in range(S):
        t = y / S
        c = (int(36 - 14 * t), int(40 - 14 * t), int(50 - 16 * t), 255)
        px.line([(0, y), (S, y)], fill=c)
    img.paste(bg, (0, 0), rounded_mask(S, 220))

    # Filmstreifen (schräg)
    band_w, band_h = 1500, 330
    band = Image.new("RGBA", (band_w, band_h), (0, 0, 0, 0))
    d = ImageDraw.Draw(band)
    d.rectangle((0, 0, band_w, band_h), fill=(58, 64, 76, 255))
    hole_w, hole_h, gap = 46, 40, 92
    for x in range(10, band_w, gap):
        d.rounded_rectangle((x, 22, x + hole_w, 22 + hole_h), 9, fill=(225, 229, 235, 255))
        d.rounded_rectangle((x, band_h - 22 - hole_h, x + hole_w, band_h - 22), 9, fill=(225, 229, 235, 255))
    frame_w = 250
    for x in range(-40, band_w, frame_w + 26):
        d.rounded_rectangle((x, 84, x + frame_w, band_h - 84), 14, fill=(86, 94, 110, 255))
    band = band.rotate(-14, resample=Image.BICUBIC, expand=True)
    layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    layer.paste(band, ((S - band.width) // 2, 600 - band.height // 2), band)
    clip = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    clip.paste(layer, (0, 0), rounded_mask(S, 220))
    img = Image.alpha_composite(img, clip)

    # 3D-Brille
    g = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    frame = (244, 246, 249, 255)
    lw, lh, top = 330, 230, 320
    lx1, rx1 = 150, S - 150 - lw
    # Bügel-Ansätze
    gd.rounded_rectangle((70, top + 30, 170, top + 78), 22, fill=frame)
    gd.rounded_rectangle((S - 170, top + 30, S - 70, top + 78), 22, fill=frame)
    # Steg
    gd.rounded_rectangle((lx1 + lw - 20, top + 40, rx1 + 20, top + 96), 26, fill=frame)
    # Rahmen
    gd.rounded_rectangle((lx1 - 26, top - 26, lx1 + lw + 26, top + lh + 26), 70, fill=frame)
    gd.rounded_rectangle((rx1 - 26, top - 26, rx1 + lw + 26, top + lh + 26), 70, fill=frame)
    # Gläser: links rot, rechts grün
    gd.rounded_rectangle((lx1, top, lx1 + lw, top + lh), 50, fill=(229, 57, 70, 255))
    gd.rounded_rectangle((rx1, top, rx1 + lw, top + lh), 50, fill=(36, 178, 98, 255))
    # Glanz (eigene Ebene, damit er sich mit der Glasfarbe mischt)
    shine = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shine)
    sd.rounded_rectangle((lx1 + 34, top + 30, lx1 + 150, top + 62), 16, fill=(255, 255, 255, 80))
    sd.rounded_rectangle((rx1 + 34, top + 30, rx1 + 150, top + 62), 16, fill=(255, 255, 255, 80))
    g = Image.alpha_composite(g, shine)

    shadow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    shadow.paste((0, 0, 0, 150), (0, 0), g.split()[3])
    shadow = shadow.filter(ImageFilter.GaussianBlur(22))
    img = Image.alpha_composite(img, shadow.transform((S, S), Image.AFFINE, (1, 0, 0, 0, 1, -18)))
    img = Image.alpha_composite(img, g)
    return img


def write_icns(img: Image.Image, path: Path):
    entries = [(b"icp4", 16), (b"icp5", 32), (b"icp6", 64), (b"ic07", 128),
               (b"ic08", 256), (b"ic09", 512), (b"ic10", 1024)]
    chunks = b""
    for code, size in entries:
        buf = io.BytesIO()
        img.resize((size, size), Image.LANCZOS).save(buf, "PNG")
        data = buf.getvalue()
        chunks += code + struct.pack(">I", len(data) + 8) + data
    path.write_bytes(b"icns" + struct.pack(">I", len(chunks) + 8) + chunks)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    img = draw_icon()
    img.save(OUT / "icon.png")
    img.resize((256, 256), Image.LANCZOS).save(OUT / "icon_256.png")
    img.save(OUT / "icon.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    write_icns(img, OUT / "icon.icns")
    print("Icons geschrieben nach", OUT)


if __name__ == "__main__":
    main()
