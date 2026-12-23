"""Biscuit, the Weather add-on's newscaster: a chubby fawn pitbull in a navy blazer and a red tie (original pixel art).

    python dev/weather/make_newsdog.py [--preview FILE]

Legacy preview only. Build shipping sprites from xifo-app with node art/make_biscuit.cjs --kit PATH.
Draws 7 frames of 64x80 in a row (idle0, idle1, talk0, talk1, point0, point1,
cheer), drawn at 1x with shading and "selective outlines" (each outline pixel a darker shade of what it borders), blown
up 4x nearest-neighbour and put on a power-of-two canvas for Direct3D 8. Pillow + numpy; it borrows the drawing
helpers of the XIFO app's art/make_pixel_weather.py when the app is beside the kit, else its own copies below.
"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(KIT, "addons-src", "weather", "assets")
UP = 4
W, H = 64, 80
FRAMES = ["idle0", "idle1", "talk0", "talk1", "point0", "point1", "cheer"]


def hexc(s, a=255):
    s = s.lstrip("#")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16), a)


def ell(w, h, cx, cy, rx, ry):
    yy, xx = np.mgrid[0:h, 0:w]
    return ((xx + 0.5 - cx) / rx) ** 2 + ((yy + 0.5 - cy) / ry) ** 2 <= 1


def ball(a, cx, cy, rx, ry, base, shade, deep=None, hi=None):
    """A shaded ellipse, light from above: shade at the bottom, a thin deep rim, a highlight up left."""
    m = ell(W, H, cx, cy, rx, ry)
    a[m] = base
    a[m & ~ell(W, H, cx, cy - ry * 0.22, rx * 0.97, ry * 0.95)] = shade
    if deep is not None:
        a[m & ~ell(W, H, cx, cy - ry * 0.12, rx * 0.99, ry * 1.0)] = deep
    if hi is not None:
        a[ell(W, H, cx - rx * 0.4, cy - ry * 0.45, max(1.2, rx * 0.22), max(1.0, ry * 0.16))] = hi
    return m


def selout(img, k=0.42):
    a = np.array(img)
    op = a[:, :, 3] > 0
    out = a.copy()
    h, w = op.shape
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        src = np.zeros_like(op)
        nb = np.zeros_like(a)
        ys, yd = slice(max(dy, 0), h + min(dy, 0)), slice(max(-dy, 0), h + min(-dy, 0))
        xs, xd = slice(max(dx, 0), w + min(dx, 0)), slice(max(-dx, 0), w + min(-dx, 0))
        src[yd, xd] = op[ys, xs]
        nb[yd, xd] = a[ys, xs]
        take = src & ~op & (out[:, :, 3] == 0)
        out[take, :3] = (nb[take, :3] * k).astype(np.uint8)
        out[take, 3] = 255
    return Image.fromarray(out)


# palette: a fawn pitbull with a cream blaze
FUR, FUR_S, FUR_D, FUR_H = hexc("#E0A468"), hexc("#C2834C"), hexc("#9E6436"), hexc("#F2C48E")
CREAM, CREAM_S = hexc("#FBEEDA"), hexc("#E6CFAE")
EAR, EAR_IN = hexc("#B2723E"), hexc("#E8988C")
NOSE, NOSE_H = hexc("#3A2A30"), hexc("#8A7078")
EYE, EYE_H = hexc("#2A1A22"), hexc("#FFFFFF")
TONGUE, TONGUE_D = hexc("#FF7A90"), hexc("#D24A64")
MOUTH = hexc("#5A2A32")
BLUSH = hexc("#FF9AAA")
SUIT, SUIT_S, SUIT_H = hexc("#2C3E7A"), hexc("#1E2C5C"), hexc("#4A62A8")
SHIRT = hexc("#FFFFFF")
TIE, TIE_D = hexc("#E2323C"), hexc("#A81E2A")
MIC, MIC_H, MIC_D = hexc("#5A5A70"), hexc("#FFFFFF"), hexc("#2A2A38")
STICK, STICK_D = hexc("#A8723E"), hexc("#6E4622")
STAR, STAR_H = hexc("#FFD84A"), hexc("#FFF8C8")
HEART = hexc("#FF6A8A")


def dog(frame):
    a = np.zeros((H, W, 4), np.uint8)
    sq = {"idle0": 0, "idle1": 1, "talk0": 0, "talk1": 1, "point0": 0, "point1": 1, "cheer": -1}[frame]
    hop = -2 if frame == "cheer" else 0
    talk = frame in ("talk0", "point0", "cheer")
    wag = {"idle0": -1, "idle1": 1, "talk0": 0, "talk1": 1, "point0": -1, "point1": 1, "cheer": 2}[frame]
    cx = 32
    body_cy = 64 + hop + sq * 0.5
    head_cy = 36 + hop + sq

    img = Image.fromarray(a)
    d = ImageDraw.Draw(img)
    # tail (behind), wagging
    tx, ty = cx + 15, int(body_cy) + 4
    d.line([(tx, ty), (tx + 5, ty - 3), (tx + 8 + wag, ty - 8), (tx + 9 + wag * 2, ty - 13)], fill=FUR_S, width=3)
    a = np.array(img)
    # back paws peeking out
    for fx in (cx - 10, cx + 10):
        ball(a, fx, 76 + hop * 0, 6, 3.5, FUR, FUR_S, FUR_D)
        a[ell(W, H, fx, 76.5, 4, 2) & ell(W, H, fx, 78, 5, 2)] = CREAM_S
    # body in a blazer
    ball(a, cx, body_cy, 16 + sq * 0.5, 12.5 - sq * 0.5, SUIT, SUIT_S, None, SUIT_H)
    # shirt V and tie
    img = Image.fromarray(a)
    d = ImageDraw.Draw(img)
    top = int(body_cy - 12 + sq * 0.5)
    d.polygon([(cx - 6, top), (cx + 6, top), (cx, top + 12)], fill=SHIRT)
    d.polygon([(cx - 2, top + 1), (cx + 2, top + 1), (cx + 1, top + 3), (cx - 1, top + 3)], fill=TIE)
    d.polygon([(cx - 1, top + 3), (cx + 1, top + 3), (cx + 2, top + 10), (cx, top + 12), (cx - 2, top + 10)], fill=TIE)
    d.line([(cx + 1, top + 4), (cx + 2, top + 9)], fill=TIE_D)
    # lapels
    d.line([(cx - 6, top), (cx - 1, top + 10)], fill=SUIT_H)
    d.line([(cx + 6, top), (cx + 1, top + 10)], fill=SUIT_S)
    # a pocket square
    d.rectangle([cx + 8, top + 5, cx + 10, top + 6], fill=SHIRT)
    a = np.array(img)
    # front paws / arms
    by = int(body_cy)
    if frame in ("point0", "point1"):
        ball(a, cx + 14, by + 2, 5, 5.5, FUR, FUR_S, FUR_D)                       # right paw on the desk
    elif frame == "cheer":
        pass
    else:
        ball(a, cx - 14, by + 2, 5, 5.5, FUR, FUR_S, FUR_D)
        ball(a, cx + 13, by - 1, 5, 5.5, FUR, FUR_S, FUR_D)                       # holds the microphone
    # head: broad and round, wider than tall (a pittie's big happy head)
    ball(a, cx, head_cy, 24 + sq * 0.3, 16.5 - sq * 0.4, FUR, FUR_S, FUR_D, FUR_H)
    # cheeks puff out low on the sides
    for sx in (-1, 1):
        ball(a, cx + sx * 14, head_cy + 7, 9.5, 7, FUR, FUR_S, None)
    # the cream blaze down the forehead and the muzzle
    a[ell(W, H, cx, head_cy - 9, 2.6, 7)] = CREAM
    ball(a, cx, head_cy + 8, 12.5, 8, CREAM, CREAM_S, None)
    a[ell(W, H, cx, head_cy - 2, 3.4, 4)] = CREAM
    img = Image.fromarray(a)
    d = ImageDraw.Draw(img)
    # rose ears: folded triangles high on the sides
    for sx in (-1, 1):
        # small "rose" ears: a flap that folds over and tips down and out
        ex = cx + sx * 17
        ey = int(head_cy - 12)
        flop = 1 if frame in ("idle1", "talk1", "point1") else 0
        d.polygon([(ex - sx * 5, ey - 1), (ex + sx * 1, ey - 5), (ex + sx * 7, ey - 2), (ex + sx * 9, ey + 3 + flop),
                   (ex + sx * 6, ey + 5 + flop), (ex + sx * 1, ey + 2)], fill=EAR)
        d.polygon([(ex + sx * 1, ey - 3), (ex + sx * 6, ey - 1), (ex + sx * 5, ey + 1), (ex + sx * 1, ey)], fill=EAR_IN)
    if frame in ("point0", "point1"):
        # left paw out towards the map with a pointer, star at the tip
        d.polygon([(cx - 13, by - 6), (cx - 24, by - 11), (cx - 25, by - 5), (cx - 13, by)], fill=FUR)
        d.line([(cx - 13, by - 1), (cx - 24, by - 6)], fill=FUR_S)
        d.ellipse([cx - 29, by - 13, cx - 22, by - 6], fill=FUR)
        for i in range(18):
            x, y = round(cx - 26 - i * 0.12), by - 11 - i
            d.point([(x, y)], fill=STICK)
            d.point([(x + 1, y)], fill=STICK_D)
    if frame == "cheer":
        for sx in (-1, 1):
            d.polygon([(cx + sx * 12, by - 4), (cx + sx * 20, by - 18), (cx + sx * 24, by - 16), (cx + sx * 16, by - 2)], fill=FUR)
            d.ellipse([cx + sx * 22 - 4, by - 23, cx + sx * 22 + 4, by - 15], fill=FUR)
    img = selout(img)
    a = np.array(img)
    # the microphone (after the outline so it sits in front, crisp)
    if frame not in ("point0", "point1", "cheer"):
        mx, my = cx + 13, by - 7
        a[my - 1:my + 6, mx - 1:mx + 2] = MIC_D                                  # the handle
        a[ell(W, H, mx, my - 3, 4, 4)] = hexc("#C8C8D8")                         # the grille
        a[ell(W, H, mx, my - 3, 4, 4) & ~ell(W, H, mx, my - 3.6, 3.6, 3.6)] = MIC
        for gy in (my - 5, my - 3, my - 1):
            a[gy, mx - 2:mx + 3] = hexc("#8A8AA0")
        a[ell(W, H, mx - 1.5, my - 4.5, 1, 0.8)] = MIC_H
        a[my + 1:my + 3, mx - 2:mx + 3] = TIE                                     # the station's red band
        a[ell(W, H, mx, by - 1, 4.5, 4)] = FUR                                    # the paw round it
        a[ell(W, H, mx, by + 0.5, 4.5, 2.5) & ~ell(W, H, mx, by - 1.5, 4.5, 3.6)] = FUR_S
    img = Image.fromarray(a)
    d = ImageDraw.Draw(img)

    # face
    ey = int(head_cy + 1)
    happy = frame == "cheer"
    for ex in (cx - 9, cx + 9):
        if happy:
            d.line([(ex - 3, ey + 1), (ex - 2, ey - 1), (ex - 1, ey - 2), (ex + 1, ey - 2), (ex + 2, ey - 1), (ex + 3, ey + 1)], fill=EYE)
        else:
            d.ellipse([ex - 3, ey - 3, ex + 3, ey + 3], fill=EYE)
            d.point([(ex - 1, ey - 2), (ex - 2, ey - 1), (ex - 1, ey - 1)], fill=EYE_H)
            d.point([(ex + 1, ey + 1)], fill=hexc("#6A5A70"))
    for bx in (cx - 16, cx + 13):
        d.ellipse([bx, ey + 4, bx + 3, ey + 6], fill=BLUSH)
    # nose: a big soft heart-ish nose
    ny = ey + 4
    d.ellipse([cx - 4, ny - 1, cx + 4, ny + 4], fill=NOSE)
    d.point([(cx - 2, ny), (cx - 1, ny)], fill=NOSE_H)
    d.line([(cx, ny + 4), (cx, ny + 6)], fill=MOUTH)
    # mouth: a wide pittie smile, the tongue out when talking
    my = ny + 6
    if talk:
        d.polygon([(cx - 6, my), (cx + 6, my), (cx + 4, my + 4), (cx - 4, my + 4)], fill=MOUTH)
        d.ellipse([cx - 3, my + 1, cx + 3, my + 6], fill=TONGUE)
        d.line([(cx, my + 2), (cx, my + 5)], fill=TONGUE_D)
    else:
        d.line([(cx - 6, my - 1), (cx - 4, my + 1), (cx - 1, my + 1), (cx, my)], fill=MOUTH)
        d.line([(cx, my), (cx + 1, my + 1), (cx + 4, my + 1), (cx + 6, my - 1)], fill=MOUTH)
        d.ellipse([cx + 1, my + 1, cx + 4, my + 4], fill=TONGUE)                 # a little blep
    if frame in ("point0", "point1"):
        sx, sy = cx - 28, by - 31
        star = [(0, -3), (-1, -2), (0, -2), (1, -2), (-3, -1), (-2, -1), (-1, -1), (0, -1), (1, -1), (2, -1), (3, -1), (-2, 0), (-1, 0),
                (0, 0), (1, 0), (2, 0), (-2, 1), (-1, 1), (1, 1), (2, 1), (-2, 2), (2, 2)]
        for px, py in star:
            img.putpixel((sx + px + 1, sy + py + 1), hexc("#B08A20"))
        for px, py in star:
            img.putpixel((sx + px, sy + py), STAR)
        img.putpixel((sx, sy - 1), STAR_H)
    if frame == "cheer":
        for hx, hy in ((6, 14), (54, 10), (58, 24)):
            for px, py in ((0, 0), (2, 0), (-1, 1), (0, 1), (1, 1), (2, 1), (3, 1), (0, 2), (1, 2), (2, 2), (1, 3)):
                img.putpixel((hx + px, hy + py), HEART)
    return img


def main(argv):
    if "--preview" not in argv:
        raise SystemExit("Run node art/make_biscuit.cjs --kit PATH from xifo-app to update both clients.")
    sheet = Image.new("RGBA", (W * len(FRAMES), H), (0, 0, 0, 0))
    for i, f in enumerate(FRAMES):
        sheet.paste(dog(f), (i * W, 0))
    big = sheet.resize((sheet.width * UP, sheet.height * UP), Image.NEAREST)
    pw, ph = 1, 1
    while pw < big.width:
        pw *= 2
    while ph < big.height:
        ph *= 2
    canvas = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    canvas.paste(big, (0, 0))
    if "--preview" in argv:
        p = argv[argv.index("--preview") + 1]
        bg = Image.new("RGBA", (big.width // 2, big.height // 2), (30, 60, 140, 255))
        bg.alpha_composite(sheet.resize((sheet.width * 2, sheet.height * 2), Image.NEAREST))
        bg.save(p)
    print("newsdog: %d frames of %dx%d, canvas %dx%d" % (len(FRAMES), W, H, pw, ph))


if __name__ == "__main__":
    main(sys.argv)
