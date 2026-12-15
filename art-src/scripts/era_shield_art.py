"""The Era shield (2026-12-15, Era mode): the Iron shield's outline and rivets (assets/ui/hc_icon_iron.png) in old
bronze and gold, with an hourglass whose sand is a glowing crystal blue: an age kept as it was.
Writes assets/ui/hc_icon_era.png (128x128).  Run:  python art-src/scripts/era_shield_art.py
"""
import os
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter

KIT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
SRC = os.path.join(KIT, "assets", "ui", "hc_icon_iron.png")
DST = os.path.join(KIT, "assets", "ui", "hc_icon_era.png")
S = 4                                    # drawn at 4x, scaled down at the end

INK = (16, 10, 6, 255)
RIM = (236, 196, 112, 255)
TOP = (150, 92, 38)
BOTTOM = (70, 36, 16)
GLASS = (210, 230, 240, 255)
SAND = (120, 210, 255)


def vgrad(size, top, bottom):
    g = Image.new("RGBA", size)
    d = ImageDraw.Draw(g)
    for y in range(size[1]):
        t = y / max(1, size[1] - 1)
        d.line([(0, y), (size[0], y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(top, bottom)) + (255,))
    return g


def shrink(mask, px):
    return mask.filter(ImageFilter.MinFilter(px * 2 + 1))


def make():
    base = Image.open(SRC).convert("RGBA")
    W, H = base.width * S, base.height * S
    outline = base.split()[3].resize((W, H), Image.LANCZOS).point(lambda v: 255 if v > 128 else 0)
    rim = shrink(outline, 7)
    face = shrink(rim, 6)

    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    img.paste(INK, (0, 0), outline)
    img.paste(vgrad((W, H), (250, 218, 140), (160, 104, 40)), (0, 0), rim)
    img.paste(vgrad((W, H), TOP, BOTTOM), (0, 0), face)

    # a soft light from the top left, as on the other shields
    box = face.getbbox()
    shine = Image.new("L", (W, H), 0)
    ImageDraw.Draw(shine).ellipse((box[0] - W * 0.3, box[1] - H * 0.45, box[0] + W * 0.55, box[1] + H * 0.35), fill=70)
    shine = ImageChops.multiply(shine.filter(ImageFilter.GaussianBlur(40)), face)
    img = Image.composite(Image.new("RGBA", (W, H), (255, 236, 190, 255)), img, shine)

    # rivets where the Iron shield has them: its small light dots inside the face
    d = ImageDraw.Draw(img)
    for x, y in ((0.22, 0.2), (0.78, 0.2), (0.2, 0.6), (0.8, 0.6), (0.5, 0.86)):
        cx, cy, r = W * x, H * y, 11
        if face.getpixel((int(cx), int(cy))):
            d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=INK)
            d.ellipse((cx - r + 3, cy - r + 3, cx + r - 4, cy + r - 4), fill=RIM)

    # the hourglass: two gold bars, a glass of two triangles, crystal sand running down
    cx, top, bottom, half = W * 0.5, H * 0.2, H * 0.76, W * 0.2
    neck = H * 0.49
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    y = neck + (bottom - neck) * 0.45                 # the sand that has run down: a heap with a peak
    w = half * (y - neck) / (bottom - 14 - neck) - 12
    gd.polygon([(cx - w, y + 10), (cx, y - 14), (cx + w, y + 10), (cx + half - 16, bottom - 14),
                (cx - half + 16, bottom - 14)], fill=SAND + (255,))
    y = top + (neck - top) * 0.45                    # the sand left in the top half, down to the neck
    w = half * (1 - (y - top - 14) / (neck - top - 14)) - 14
    gd.polygon([(cx - w, y), (cx + w, y), (cx, neck - 6)], fill=SAND + (255,))
    gd.line([(cx, neck - 6), (cx, neck + 30)], fill=SAND + (255,), width=6)
    halo = glow.filter(ImageFilter.GaussianBlur(22))
    img = Image.alpha_composite(img, ImageChops.multiply(halo, Image.new("RGBA", (W, H), (255, 255, 255, 170))))

    glass = [(cx - half, top + 14), (cx + half, top + 14), (cx + 10, neck), (cx + half, bottom - 14),
             (cx - half, bottom - 14), (cx - 10, neck)]
    d = ImageDraw.Draw(img)
    d.polygon(glass, fill=(30, 44, 60, 255), outline=INK, width=10)
    img = Image.alpha_composite(img, glow)
    d = ImageDraw.Draw(img)
    d.line(glass + [glass[0]], fill=GLASS, width=5)
    d.line([(cx - half * 0.7, top + 30), (cx - 16, neck - 20)], fill=(255, 255, 255, 150), width=5)   # the glass's gleam
    for y in (top, bottom - 18):
        d.rounded_rectangle((cx - half - 22, y - 4, cx + half + 22, y + 22), radius=8, fill=INK)
        d.rounded_rectangle((cx - half - 16, y + 1, cx + half + 16, y + 17), radius=6, fill=RIM)
    for x in (cx - half - 4, cx + half - 6):
        d.rectangle((x, top + 18, x + 10, bottom - 18), fill=INK)
        d.rectangle((x + 3, top + 18, x + 7, bottom - 18), fill=RIM)

    img.resize((base.width, base.height), Image.LANCZOS).save(DST)
    print("wrote", DST)


if __name__ == "__main__":
    make()
