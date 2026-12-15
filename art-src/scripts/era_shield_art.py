"""The Era shield (2026-12-15, Era mode): old bronze and gold, a crystal hourglass whose sand glows blue, faint rays
of a passing age engraved behind it. Drawn at 1024 pixels and scaled down, so the edges stay clean.
Writes assets/ui/hc_icon_era.png (128x128).  Run:  python art-src/scripts/era_shield_art.py [kit] [--big FILE]
"""
import math
import os
import random
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter

BIG = sys.argv[sys.argv.index("--big") + 1] if "--big" in sys.argv else None     # also keep the 1024 picture here
ARGS = [a for a in sys.argv[1:] if not a.startswith("--") and a != BIG]
KIT = ARGS[0] if ARGS else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
DST = os.path.join(KIT, "assets", "ui", "hc_icon_era.png")
N = 1024
CX = N / 2

INK = (18, 11, 6)
SAND = (110, 205, 255)


def mix(a, b, t):
    return tuple(int(x + (y - x) * t) for x, y in zip(a, b))


def shield_points(inset=0.0):
    """A heater shield: an arched top, straight sides, then curving in to a point. inset in pixels."""
    half, top, waist, tip = 372 - inset, 70 + inset, 430, 992 - inset * 1.9
    pts = []
    for i in range(61):                                   # the top, arched up in the middle
        t = i / 60
        pts.append((CX - half + 2 * half * t, top + 30 * (1 - math.sin(math.pi * t))))
    side = []
    for i in range(81):                                   # the right side, from the waist to the point
        t = i / 80
        side.append((CX + half * math.cos(t * math.pi / 2) ** 0.85, waist + (tip - waist) * t ** 1.05))
    pts += side
    pts += [(2 * CX - x, y) for x, y in reversed(side[:-1])]
    return pts


def mask_of(points):
    m = Image.new("L", (N, N), 0)
    ImageDraw.Draw(m).polygon(points, fill=255)
    return m


def diagonal(c1, c2):
    """A gradient from the top left (c1) to the bottom right (c2)."""
    g = Image.linear_gradient("L").resize((N, N)).rotate(-35, resample=Image.BICUBIC, fillcolor=128)
    return Image.composite(Image.new("RGB", (N, N), c2), Image.new("RGB", (N, N), c1), g)


def brushed(base, amount, seed):
    """Metal: fine horizontal grain over a colour."""
    random.seed(seed)
    noise = Image.effect_noise((N // 16, N), 64).resize((N, N), Image.BICUBIC)
    grain = noise.point(lambda v: 128 + int((v - 128) * amount / 64))
    return ImageChops.overlay(base, Image.merge("RGB", (grain, grain, grain)))


def bulb_width(u, half, neck):
    """The glass's half width, u = 0 at a cap and 1 at the neck."""
    return neck + (half - neck) * max(0.0, 1 - u ** 2.4) ** 0.55


def hourglass(img):
    top, bottom, neck_y = 230, 770, 500
    half, neck = 140, 16

    # the light of the sand round the glass
    halo = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    ImageDraw.Draw(halo).ellipse((CX - 230, neck_y - 250, CX + 230, neck_y + 250), fill=SAND + (90,))
    img.alpha_composite(halo.filter(ImageFilter.GaussianBlur(70)))

    def outline(y0, y1, upper):
        left, right = [], []
        for i in range(61):
            y = y0 + (y1 - y0) * i / 60
            u = (y - y0) / (y1 - y0) if upper else (y1 - y) / (y1 - y0)
            w = bulb_width(u, half, neck)
            left.append((CX - w, y))
            right.append((CX + w, y))
        return left, right

    lt, rt = outline(top + 30, neck_y, True)
    lb, rb = outline(neck_y, bottom - 30, False)
    glass = lt + lb + rb[::-1] + rt[::-1]
    clip = mask_of(glass)

    # the glass: dark and see-through
    inside = Image.new("RGBA", (N, N), (16, 30, 46, 235))
    inside.putalpha(clip.point(lambda v: v * 235 // 255))
    img.alpha_composite(inside)

    def shaded(polygon, y0, y1, c0, c1):
        """Sand: a polygon filled from c0 at y0 to c1 at y1, kept inside the glass."""
        g = Image.new("RGBA", (N, N))
        gd = ImageDraw.Draw(g)
        for y in range(N):
            t = min(1.0, max(0.0, (y - y0) / max(1, y1 - y0)))
            gd.line([(0, y), (N, y)], fill=mix(c0, c1, t) + (255,))
        g.putalpha(ImageChops.multiply(mask_of(polygon), clip))
        return g

    surface = top + 30 + (neck_y - top - 30) * 0.40                       # the top half: sand down to the neck
    w = bulb_width(0.40, half, neck)
    dip = [(CX - w + (2 * w) * i / 40, surface + 22 * math.sin(math.pi * i / 40)) for i in range(41)]
    upper = dip + [p for p in rt if p[1] > surface] + [(CX, neck_y)] + [p for p in lt if p[1] > surface][::-1]
    sand = shaded(upper, surface, neck_y, (190, 238, 255), (40, 130, 230))
    heap = bottom - 30 - (bottom - 30 - neck_y) * 0.40                     # the bottom half: a heap with a peak
    mound = [(CX - w + (2 * w) * i / 40, heap + 70 - 70 * math.sin(math.pi * i / 40) ** 1.6) for i in range(41)]
    lower = mound + [p for p in rb if p[1] > heap + 70] + [p for p in lb if p[1] > heap + 70][::-1]
    sand.alpha_composite(shaded(lower, heap, bottom - 30, (200, 242, 255), (30, 100, 210)))
    sd = ImageDraw.Draw(sand)
    sd.line([(CX, neck_y - 6), (CX, heap + 6)], fill=(170, 230, 255, 255), width=8)      # the stream
    random.seed(11)
    for _ in range(18):                                                    # grains in the air
        y = random.uniform(neck_y + 20, heap - 10)
        x = CX + random.gauss(0, 9)
        sd.ellipse((x - 3, y - 3, x + 3, y + 3), fill=(230, 248, 255, 255))
    glow = sand.filter(ImageFilter.GaussianBlur(18))
    glow.putalpha(glow.split()[3].point(lambda v: v * 3 // 5))
    img.alpha_composite(glow)
    img.alpha_composite(sand)

    # the glass's edge and its gleam
    d = ImageDraw.Draw(img)
    d.line(glass + [glass[0]], fill=INK + (255,), width=12)
    d.line(glass + [glass[0]], fill=(196, 228, 246, 255), width=5)
    gleam = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    gd = ImageDraw.Draw(gleam)
    gd.line([(x + 34, y) for x, y in lt[8:48]], fill=(255, 255, 255, 170), width=10)
    gd.line([(x + 30, y) for x, y in lb[14:50]], fill=(255, 255, 255, 110), width=8)
    img.alpha_composite(gleam.filter(ImageFilter.GaussianBlur(2)))

    # two turned gold posts, then the two caps
    d = ImageDraw.Draw(img)

    def post(x, width):
        for i in range(width):
            shade = math.sin(math.pi * i / max(1, width - 1)) ** 0.6
            d.line([(x - width / 2 + i, top + 40), (x - width / 2 + i, bottom - 40)], fill=mix((92, 52, 18), (255, 226, 150), shade) + (255,))
        d.rectangle((x - width / 2 - 3, top + 40, x + width / 2 + 3, bottom - 40), outline=INK + (255,), width=4)
        for y in (top + 70, bottom - 70, (top + bottom) / 2):                 # turned rings
            d.ellipse((x - width / 2 - 8, y - 10, x + width / 2 + 8, y + 10), fill=INK + (255,))
            d.ellipse((x - width / 2 - 4, y - 6, x + width / 2 + 4, y + 6), fill=(244, 206, 120, 255))

    for x in (CX - half - 34, CX + half + 34):
        post(x, 30)

    def cap(y0, y1):
        d.rounded_rectangle((CX - half - 76, y0 - 6, CX + half + 76, y1 + 6), radius=22, fill=INK + (255,))
        for y in range(int(y0), int(y1) + 1):
            t = (y - y0) / (y1 - y0)
            inset = 14 * (1 - math.sin(math.pi * t))
            d.line([(CX - half - 70 + inset, y), (CX + half + 70 - inset, y)], fill=mix((255, 232, 160), (120, 70, 24), t ** 0.8) + (255,))
        d.line([(CX - half - 50, y0 + 6), (CX + half + 50, y0 + 6)], fill=(255, 248, 220, 255), width=4)
        ym = (y0 + y1) / 2
        for x in (CX - half - 34, CX, CX + half + 34):                         # crystal studs
            r = 11
            d.ellipse((x - r - 3, ym - r - 3, x + r + 3, ym + r + 3), fill=INK + (255,))
            d.ellipse((x - r, ym - r, x + r, ym + r), fill=SAND + (255,))
            d.ellipse((x - r + 4, ym - r + 3, x - 1, ym - 2), fill=(230, 248, 255, 255))

    cap(top - 6, top + 46)
    cap(bottom - 46, bottom + 6)


def make():
    outer = mask_of(shield_points(0))
    rim_in = mask_of(shield_points(44))
    field = mask_of(shield_points(54))
    ink = outer.filter(ImageFilter.GaussianBlur(9)).point(lambda v: 255 if v > 20 else 0)

    img = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    img.paste(INK + (255,), (0, 0), ink)

    # the rim: polished gold, light at the top left, with a bright edge
    img.paste(brushed(diagonal((255, 230, 156), (132, 78, 26)), 18, 3), (0, 0), outer)
    edge = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    pts = shield_points(8)
    ImageDraw.Draw(edge).line(pts + [pts[0]], fill=(255, 250, 226, 200), width=6)
    img.alpha_composite(edge.filter(ImageFilter.GaussianBlur(1.5)))
    img.paste(INK + (255,), (0, 0), rim_in)

    # the field: dark old bronze with a grain, lighter at the top
    img.paste(brushed(diagonal((150, 92, 40), (54, 26, 10)), 30, 5), (0, 0), field)

    # rays of light engraved from the middle, faint
    rays = Image.new("L", (N, N), 0)
    rd = ImageDraw.Draw(rays)
    for k in range(24):
        a, w = k * math.pi * 2 / 24, 0.045
        rd.polygon([(CX, 500), (CX + 900 * math.cos(a - w), 500 + 900 * math.sin(a - w)),
                    (CX + 900 * math.cos(a + w), 500 + 900 * math.sin(a + w))], fill=40)
    rays = ImageChops.multiply(rays.filter(ImageFilter.GaussianBlur(3)), field)
    img = Image.composite(Image.new("RGBA", (N, N), (255, 214, 140, 255)), img, rays)

    # the field darker at its edges, and an engraved line inside the rim
    vign = ImageChops.subtract(field, field.filter(ImageFilter.GaussianBlur(60)).point(lambda v: 255 if v > 250 else v))
    img = Image.composite(Image.new("RGBA", (N, N), (20, 8, 2, 255)), img, vign.point(lambda v: v * 2 // 3))
    line = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    ld = ImageDraw.Draw(line)
    pts = shield_points(84)
    ld.line(pts + [pts[0]], fill=(20, 10, 4, 200), width=6)
    pts = shield_points(89)
    ld.line(pts + [pts[0]], fill=(236, 190, 110, 130), width=3)
    img.alpha_composite(line)

    # a soft sheen from the top left
    sheen = Image.new("L", (N, N), 0)
    ImageDraw.Draw(sheen).ellipse((-200, -380, 640, 420), fill=90)
    sheen = ImageChops.multiply(sheen.filter(ImageFilter.GaussianBlur(90)), outer)
    img = Image.composite(Image.new("RGBA", (N, N), (255, 240, 205, 255)), img, sheen)

    hourglass(img)

    # domed rivets
    d = ImageDraw.Draw(img)
    for x, y in ((210, 190), (814, 190), (206, 520), (818, 520), (512, 900)):
        r = 20
        d.ellipse((x - r - 5, y - r - 5, x + r + 5, y + r + 5), fill=INK + (255,))
        for i in range(r, 0, -1):
            t = i / r
            o = 4 * (1 - t)
            d.ellipse((x - i - o, y - i - o, x + i - o, y + i - o), fill=mix((255, 240, 190), (130, 76, 26), t) + (255,))

    img.putalpha(ImageChops.multiply(img.split()[3], ink))
    if BIG:
        img.save(BIG)
    small = img.resize((128, 128), Image.LANCZOS).filter(ImageFilter.UnsharpMask(radius=0.8, percent=60, threshold=2))
    small.save(DST)
    print("wrote", DST)


if __name__ == "__main__":
    make()
