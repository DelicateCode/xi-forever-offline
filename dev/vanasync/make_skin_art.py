"""VanaSync in-game icon art for the 0.6.0 looks (J's Crystal Resonance, NOX Has Concerns and VSR handoffs).

Original drawings, made here in code; nothing is traced or taken from a game or another product. Each look gets the same set
as the Music Box one (dev/vanasync/make_hud_art.py), same names and sizes, so the add-on finds them by name:
    <out>/skins/<look>/icons/{sync,radio,playlist,manual,dormant,unknown,glow}.png   128 px
    <out>/skins/<look>/badges/{battle,fishing,mount,venture,mog,pause,warning}.png   64 px
Looks: crystal (navy medallion, silver rim, a glyph in the mode colour), nox (graphite and crayon on nothing, NOX himself for
not started / paused / not connected), vsr (sticker cut-outs: white border, ink outline, acid lime, spray orange, cyan).
Drawn 4x larger and scaled down. Also writes skin-preview.png beside this script (every picture at 64, 48, 32 and 24 px on a light and a
dark ground) for checking.  Run:  python dev/vanasync/make_skin_art.py addons-src/vanasync"""
import math
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageChops

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "hud-art")
S = 4
ICON, BADGE = 128, 64

MODE = {"sync": (81, 201, 255), "radio": (234, 182, 79), "playlist": (177, 138, 255), "manual": (85, 219, 161)}
VSR = {"sync": (35, 213, 237), "radio": (199, 248, 62), "playlist": (193, 138, 255), "manual": (255, 103, 43)}
GREY = (160, 168, 181)
CRIMSON = (238, 104, 104)
NAVY, NAVY_L, SILVER = (11, 24, 41), (23, 58, 99), (201, 214, 230)
GRAPHITE, PAPER, CYAN_C = (46, 46, 46), (247, 243, 234), (43, 183, 214)
LIME, ORANGE, CYAN, INK, STICKER = (199, 248, 62), (255, 103, 43), (35, 213, 237), (25, 25, 25), (238, 234, 224)


def canvas(size):
    return Image.new("RGBA", (size * S, size * S), (0, 0, 0, 0))


def finish(img, size):
    return img.resize((size, size), Image.LANCZOS)


def P(pts):
    return [(x * S, y * S) for x, y in pts]


def rim(img, radius, colour=(8, 8, 8), alpha=150):
    """A soft dark edge behind a drawing so it reads on bright and dark scenes."""
    a = img.split()[3].filter(ImageFilter.MaxFilter(radius * S // 2 * 2 + 1)).filter(ImageFilter.GaussianBlur(radius * S / 2))
    out = Image.new("RGBA", img.size, colour + (0,))
    out.putalpha(a.point(lambda v: min(alpha, v)))
    out.alpha_composite(img)
    return out


# ------------------------------------------------------------------ glyphs (in a 0..1 box, scaled by callers)
def crystal_v(d, box, fill, light, dark, edge, width):
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    pt = lambda u, v: (x0 + u * w, y0 + v * h)
    out = [pt(0, 0), pt(.32, 0), pt(.5, .45), pt(.68, 0), pt(1, 0), pt(.5, 1)]
    d.polygon(P(out), fill=fill)
    d.polygon(P([pt(0, 0), pt(.32, 0), pt(.5, .45), pt(.5, 1)]), fill=light)
    d.polygon(P([pt(.68, 0), pt(1, 0), pt(.5, 1), pt(.5, .45)]), fill=dark)
    d.line(P(out + [out[0]]), fill=edge, width=int(width * S), joint="curve")


def headphones(d, box, colour, cups, width):
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    d.arc(P([(x0 + .08 * w, y0 + .05 * h), (x1 - .08 * w, y0 + 1.15 * h)]), 180, 360, fill=colour, width=int(width * S))
    for cx in (x0 + .12 * w, x1 - .12 * w):
        d.rounded_rectangle(P([(cx - .11 * w, y0 + .52 * h), (cx + .11 * w, y0 + .98 * h)]), radius=int(.06 * w * S), fill=cups,
                            outline=colour, width=int(width * .6 * S))


def checklist(d, box, colour, tick, width):
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    for i in range(3):
        y = y0 + (.18 + i * .32) * h
        d.rectangle(P([(x0, y - .09 * h), (x0 + .2 * w, y + .09 * h)]), outline=colour, width=int(width * .7 * S))
        d.line(P([(x0 + .32 * w, y), (x1, y)]), fill=colour, width=int(width * S))
        if i < 2:
            d.line(P([(x0 + .03 * w, y), (x0 + .09 * w, y + .07 * h), (x0 + .24 * w, y - .14 * h)]), fill=tick, width=int(width * .8 * S))


def play_button(d, box, colour, edge, width):
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    d.polygon(P([(x0 + .22 * w, y0 + .1 * h), (x1 - .08 * w, y0 + .5 * h), (x0 + .22 * w, y1 - .1 * h)]), fill=colour, outline=edge,
              width=int(width * S))


# ------------------------------------------------------------------ Crystal Resonance: navy medallion, silver rim
def crystal_medallion(size, colour, glyph, dim=False):
    img = canvas(size)
    d = ImageDraw.Draw(img)
    c = size / 2
    r = size * .44
    if not dim:
        halo = canvas(size)
        ImageDraw.Draw(halo).ellipse(P([(c - r * 1.05, c - r * 1.05), (c + r * 1.05, c + r * 1.05)]), fill=colour + (90,))
        img.alpha_composite(halo.filter(ImageFilter.GaussianBlur(size * .06 * S)))
        d = ImageDraw.Draw(img)
    hexagon = [(c + r * math.cos(math.radians(a)), c + r * math.sin(math.radians(a))) for a in range(-90, 270, 60)]
    d.polygon(P(hexagon), fill=NAVY + (240,))
    inner = [(c + r * .86 * math.cos(math.radians(a)), c + r * .86 * math.sin(math.radians(a))) for a in range(-90, 270, 60)]
    d.polygon(P(inner), fill=NAVY_L + (235,))
    d.polygon(P(hexagon), outline=SILVER, width=int(size * .035 * S))
    d.line(P([hexagon[5], hexagon[0], hexagon[1]]), fill=(244, 252, 255), width=int(size * .02 * S))
    col = GREY if dim else colour
    lt = tuple(min(255, v + 90) for v in col)
    dk = tuple(int(v * .5) for v in col)
    g = size * .26
    box = (c - g, c - g * .9, c + g, c + g * 1.05)
    w = size * .035
    if glyph == "sync":
        crystal_v(d, box, col, lt, dk, (244, 252, 255), w * .8)
    elif glyph == "radio":
        headphones(d, (c - g, c - g * .85, c + g, c + g * .9), col, dk, w * 1.4)
    elif glyph == "playlist":
        checklist(d, (c - g * .9, c - g * .8, c + g * .9, c + g * .85), col, lt, w * 1.1)
    elif glyph == "manual":
        play_button(d, box, col, (244, 252, 255), w * .6)
    elif glyph == "dormant":
        crystal_v(d, box, (96, 104, 114), (150, 160, 170), (52, 58, 66), SILVER, w * .6)
    elif glyph == "unknown":
        d.text((c * S, c * S), "?", fill=SILVER, anchor="mm", font=font(int(size * .42 * S)))
    return rim(img, 2, alpha=130)


def font(px):
    from PIL import ImageFont
    for name in ("DejaVuSans-Bold.ttf", "arialbd.ttf", "Arial Bold.ttf"):
        try:
            return ImageFont.truetype(name, px)
        except OSError:
            continue
    return ImageFont.load_default()


def crystal_badge(kind):
    size = BADGE
    img = canvas(size)
    d = ImageDraw.Draw(img)
    c = size / 2
    r = size * .42
    colour = {"battle": (255, 120, 90), "warning": CRIMSON, "pause": GREY}.get(kind, (81, 201, 255))
    if kind == "boss":
        colour = NAVY
    d.ellipse(P([(c - r, c - r), (c + r, c + r)]), fill=NAVY + (245,), outline=SILVER, width=int(size * .05 * S))
    draw_badge_glyph(d, kind, c, size * .25, colour, (244, 252, 255), size * .06)
    return rim(img, 2, alpha=140)


def draw_badge_glyph(d, kind, c, g, colour, light, w):
    """Simple glyphs shared by Crystal and VSR badges (centre c, half size g)."""
    W = int(w * S)
    if kind == "battle":            # two crossed blades
        for s in (-1, 1):
            d.line(P([(c - g * s, c - g), (c + g * .7 * s, c + g * .7)]), fill=colour, width=W)
            d.line(P([(c + g * .45 * s, c + g * .2), (c + g * .95 * s, c + g * .7)]), fill=light, width=W)
    elif kind == "fishing":         # rod, line, hook
        d.line(P([(c - g, c + g), (c + g * .8, c - g)]), fill=colour, width=W)
        d.line(P([(c + g * .8, c - g), (c + g * .8, c + g * .4)]), fill=light, width=max(1, W // 2))
        d.arc(P([(c + g * .4, c + g * .2), (c + g * .9, c + g * .8)]), 0, 180, fill=light, width=max(1, W // 2))
    elif kind == "mount":           # a bird's head and a feather
        d.ellipse(P([(c - g * .8, c - g * .7), (c + g * .5, c + g * .6)]), fill=colour)
        d.polygon(P([(c + g * .4, c - g * .2), (c + g, c), (c + g * .4, c + g * .2)]), fill=light)
        d.ellipse(P([(c - g * .1, c - g * .35), (c + g * .15, c - g * .1)]), fill=(20, 20, 20))
        d.line(P([(c - g * .6, c - g * .6), (c - g * .2, c - g * 1.1), (c, c - g * .6)]), fill=colour, width=W)
    elif kind == "venture":         # compass
        d.ellipse(P([(c - g, c - g), (c + g, c + g)]), outline=colour, width=W)
        d.polygon(P([(c, c - g * .8), (c + g * .25, c), (c, c + g * .8), (c - g * .25, c)]), fill=light)
        d.polygon(P([(c, c - g * .8), (c + g * .25, c), (c - g * .25, c)]), fill=colour)
    elif kind == "mog":             # a round face with a pompom on a stalk
        d.ellipse(P([(c - g * .85, c - g * .4), (c + g * .85, c + g)]), fill=light)
        d.line(P([(c, c - g * .4), (c, c - g * .9)]), fill=colour, width=max(1, W // 2))
        d.ellipse(P([(c - g * .28, c - g * 1.25), (c + g * .28, c - g * .7)]), fill=colour)
        d.ellipse(P([(c - g * .4, c + g * .1), (c - g * .2, c + g * .3)]), fill=(20, 20, 20))
        d.ellipse(P([(c + g * .2, c + g * .1), (c + g * .4, c + g * .3)]), fill=(20, 20, 20))
    elif kind == "boss":            # (0.8.0) a skull: the bone in the light colour, eyes and nose in the other
        d.rounded_rectangle(P([(c - g * .55, c + g * .2), (c + g * .55, c + g)]), radius=int(g * .15 * S), fill=light)
        d.ellipse(P([(c - g, c - g), (c + g, c + g * .65)]), fill=light)
        for x in (-.45, .45):
            d.ellipse(P([(c + g * (x - .28), c - g * .28), (c + g * (x + .28), c + g * .28)]), fill=colour)
        d.polygon(P([(c, c + g * .25), (c + g * .17, c + g * .55), (c - g * .17, c + g * .55)]), fill=colour)
        for x in (-.18, .18):
            d.line(P([(c + g * x, c + g * .7), (c + g * x, c + g)]), fill=colour, width=max(1, W // 3))
    elif kind == "pause":
        for x in (-.45, .15):
            d.rectangle(P([(c + g * x, c - g * .8), (c + g * (x + .3), c + g * .8)]), fill=colour)
    elif kind == "warning":         # a broken signal: two arcs and a gap
        d.arc(P([(c - g, c - g * .6), (c + g, c + g * 1.4)]), 205, 255, fill=colour, width=W)
        d.arc(P([(c - g, c - g * .6), (c + g, c + g * 1.4)]), 285, 335, fill=colour, width=W)
        d.line(P([(c - g * .5, c + g * .9), (c + g * .5, c - g * .1)]), fill=light, width=W)
        d.ellipse(P([(c - g * .15, c + g * .55), (c + g * .15, c + g * .85)]), fill=colour)


# ------------------------------------------------------------------ Crayon NOX: graphite and crayon
def wobble(points, amount, rng, steps=6):
    out = []
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        for i in range(steps):
            t = i / steps
            out.append((x0 + (x1 - x0) * t + rng.uniform(-amount, amount), y0 + (y1 - y0) * t + rng.uniform(-amount, amount)))
    out.append(points[-1])
    return out


def crayon_layer(size, draw, colour, seed, texture=True):
    """Draw with `draw(d)` in white on a mask, then fill with the colour through a grainy crayon texture."""
    mask = Image.new("L", (size * S, size * S), 0)
    draw(ImageDraw.Draw(mask))
    if texture:
        rng = random.Random(seed)
        grain = Image.effect_noise((size * S, size * S), 60).point(lambda v: 255 if v > 70 else 110)
        streak = Image.new("L", grain.size, 255)
        sd = ImageDraw.Draw(streak)
        for _ in range(size * 2):
            x, y = rng.uniform(0, size * S), rng.uniform(0, size * S)
            sd.line([(x, y), (x + 9 * S, y - 5 * S)], fill=rng.choice((150, 190)), width=S)
        mask = ImageChops.multiply(mask, ImageChops.multiply(grain, streak))
    layer = Image.new("RGBA", mask.size, colour + (0,))
    layer.putalpha(mask)
    return layer


def graphite(points, size, seed, width=2.2, closed=False):
    rng = random.Random(seed)
    pts = points + ([points[0]] if closed else [])

    def draw(d):
        for k in range(2):                 # two passes, slightly apart: a pencil line
            line = wobble(pts, size * .008, rng)
            d.line(P(line), fill=255, width=int(width * S * (1 - .25 * k)), joint="curve")
    return crayon_layer(size, draw, GRAPHITE, seed + 9)


def nox_face(size, mood, seed):
    """NOX himself: an uneven round head, spiky hair, one big and one small eye, a flat mouth."""
    img = canvas(size)
    c = size / 2
    r = size * .34
    head = [(c + r * math.cos(t) * (1 + .05 * math.sin(3 * t)), c + 4 + r * math.sin(t) * .95) for t in
            [i * math.pi / 12 for i in range(24)]]
    img.alpha_composite(crayon_layer(size, lambda d: d.polygon(P(head), fill=255), PAPER, seed, texture=False))
    img.alpha_composite(graphite(head, size, seed, 2.4, closed=True))
    hair = [(c - r * .8, c - r * .55), (c - r * .55, c - r * 1.3), (c - r * .25, c - r * .8), (c, c - r * 1.4), (c + r * .3, c - r * .85),
            (c + r * .6, c - r * 1.3), (c + r * .75, c - r * .6)]
    img.alpha_composite(graphite(hair, size, seed + 1, 2.2))
    eye_l, eye_r = (c - r * .38, c + 2), (c + r * .36, c - 1)
    if mood == "sleep":
        img.alpha_composite(graphite([(eye_l[0] - 6, eye_l[1]), (eye_l[0] + 6, eye_l[1])], size, seed + 2))
        img.alpha_composite(graphite([(eye_r[0] - 4, eye_r[1]), (eye_r[0] + 4, eye_r[1])], size, seed + 3))
        z = crayon_layer(size, lambda d: d.text(((c + r) * S, (c - r * 1.1) * S), "z", fill=255, font=font(int(size * .2 * S))),
                         CYAN_C, seed + 4)
        img.alpha_composite(z)
    elif mood == "lost":
        spiral = [(eye_l[0] + 5 * math.cos(t) * t / 7, eye_l[1] + 5 * math.sin(t) * t / 7) for t in [i * .45 for i in range(16)]]
        img.alpha_composite(graphite(spiral, size, seed + 2, 1.8))
        img.alpha_composite(crayon_layer(size, lambda d: d.ellipse(P([(eye_r[0] - 2.5, eye_r[1] - 2.5), (eye_r[0] + 2.5, eye_r[1] + 2.5)]),
                                                                       fill=255), GRAPHITE, seed + 3, texture=False))
        q = crayon_layer(size, lambda d: d.text(((c + r * .95) * S, (c - r * 1.15) * S), "?", fill=255, font=font(int(size * .26 * S))),
                         CYAN_C, seed + 4)
        img.alpha_composite(q)
    else:
        img.alpha_composite(crayon_layer(size, lambda d: (
            d.ellipse(P([(eye_l[0] - 4.5, eye_l[1] - 4.5), (eye_l[0] + 4.5, eye_l[1] + 4.5)]), fill=255),
            d.ellipse(P([(eye_r[0] - 2.8, eye_r[1] - 2.8), (eye_r[0] + 2.8, eye_r[1] + 2.8)]), fill=255)), GRAPHITE, seed + 2, texture=False))
    img.alpha_composite(graphite([(c - r * .3, c + r * .5), (c + r * .25, c + r * .48)], size, seed + 5, 2.0))
    if mood == "arms":
        img.alpha_composite(graphite([(c - r * 1.1, c + r * 1.05), (c + r * .6, c + r * .7)], size, seed + 6, 2.6))
        img.alpha_composite(graphite([(c + r * 1.1, c + r * 1.05), (c - r * .6, c + r * .7)], size, seed + 7, 2.6))
    return img


def nox_icon(kind, seed=11):
    size = ICON
    c = size / 2
    if kind == "dormant":
        return rim(nox_face(size, "sleep", seed), 3, PAPER, 190)
    if kind == "unknown":
        return rim(nox_face(size, "lost", seed), 3, PAPER, 190)
    img = canvas(size)
    col = MODE.get(kind, CYAN_C)
    if kind == "sync":     # the crystal, drawn in crayon in the mode colour
        pts = [(c - 34, 22), (c - 12, 22), (c, 56), (c + 12, 22), (c + 34, 22), (c, 108)]
        img.alpha_composite(crayon_layer(size, lambda d: d.polygon(P(pts), fill=255), col, seed))
        img.alpha_composite(crayon_layer(size, lambda d: d.polygon(P([pts[0], pts[1], pts[2], pts[5]]), fill=255),
                                         tuple(min(255, v + 70) for v in col), seed + 1))
        img.alpha_composite(graphite(pts, size, seed + 2, 2.6, closed=True))
    elif kind == "radio":  # headphones
        img.alpha_composite(graphite([(c - 38 + 76 * i / 20, 62 - 40 * math.sin(math.pi * i / 20)) for i in range(21)], size, seed, 4))
        for x in (c - 40, c + 26):
            box = [(x, 58), (x + 14, 58), (x + 14, 92), (x, 92)]
            img.alpha_composite(crayon_layer(size, lambda d, b=box: d.polygon(P(b), fill=255), col, seed + int(x)))
            img.alpha_composite(graphite(box, size, seed + int(x) + 1, 2.4, closed=True))
    elif kind == "playlist":  # a checklist on a scrap of paper
        sheet = [(c - 32, 18), (c + 30, 22), (c + 34, 110), (c - 30, 106)]
        img.alpha_composite(crayon_layer(size, lambda d: d.polygon(P(sheet), fill=255), PAPER, seed, texture=False))
        img.alpha_composite(graphite(sheet, size, seed + 1, 2.2, closed=True))
        for i, y in enumerate((40, 64, 88)):
            img.alpha_composite(graphite([(c - 22, y - 6), (c - 12, y - 6), (c - 12, y + 4), (c - 22, y + 4)], size, seed + 10 + i, 1.8, True))
            img.alpha_composite(graphite([(c - 4, y), (c + 24, y + 1)], size, seed + 20 + i, 2.0))
            if i < 2:
                img.alpha_composite(crayon_layer(size, lambda d, yy=y: d.line(P([(c - 24, yy - 2), (c - 17, yy + 4), (c - 8, yy - 12)]),
                                                                                  fill=255, width=4 * S), col, seed + 30 + i))
    elif kind == "manual":  # a big round button
        img.alpha_composite(crayon_layer(size, lambda d: d.ellipse(P([(c - 36, c - 30), (c + 36, c + 38)]), fill=255), col, seed))
        ring = [(c + 37 * math.cos(t), c + 4 + 34 * math.sin(t)) for t in [i * math.pi / 10 for i in range(20)]]
        img.alpha_composite(graphite(ring, size, seed + 1, 2.6, closed=True))
        img.alpha_composite(graphite([(c - 10, c - 12), (c + 16, c + 4), (c - 10, c + 20), (c - 10, c - 12)], size, seed + 2, 2.6))
    elif kind == "glow":
        halo = canvas(size)
        ImageDraw.Draw(halo).ellipse(P([(14, 14), (114, 114)]), fill=(43, 183, 214, 110))
        return halo.filter(ImageFilter.GaussianBlur(14 * S))
    return rim(img, 3, PAPER, 190)   # a paper edge: graphite reads on dark scenes too


def nox_badge(kind, seed=31):
    size = BADGE
    c = size / 2
    if kind == "pause":    # NOX with his arms folded
        return rim(finish(nox_face(ICON, "arms", seed), ICON).resize((size * S, size * S)), 2, PAPER, 190)
    if kind == "warning":  # confused NOX
        return rim(finish(nox_face(ICON, "lost", seed), ICON).resize((size * S, size * S)), 2, PAPER, 190)
    img = canvas(size)
    if kind == "battle":   # a wooden sword
        blade = [(c - 3, 6), (c + 3, 6), (c + 3, 40), (c - 3, 40)]
        img.alpha_composite(crayon_layer(size, lambda d: d.polygon(P(blade), fill=255), (176, 122, 66), seed))
        img.alpha_composite(graphite(blade, size, seed + 1, 1.6, closed=True))
        img.alpha_composite(graphite([(c - 12, 41), (c + 12, 41)], size, seed + 2, 2.6))
        img.alpha_composite(graphite([(c, 42), (c, 56)], size, seed + 3, 3.0))
    elif kind == "fishing":
        img.alpha_composite(graphite([(8, 56), (50, 10)], size, seed, 2.6))
        img.alpha_composite(graphite([(50, 10), (52, 40), (46, 46), (42, 42)], size, seed + 1, 1.4))
        img.alpha_composite(crayon_layer(size, lambda d: d.ellipse(P([(48, 30), (56, 38)]), fill=255), (226, 80, 80), seed + 2))
    elif kind == "mount":  # a badly drawn chocobo
        body = [(14, 40), (20, 28), (34, 26), (44, 30), (48, 40), (36, 46), (20, 46)]
        img.alpha_composite(crayon_layer(size, lambda d: d.polygon(P(body), fill=255), (246, 205, 60), seed))
        img.alpha_composite(graphite(body, size, seed + 1, 1.8, closed=True))
        img.alpha_composite(graphite([(40, 28), (44, 12), (52, 10), (56, 14), (48, 16), (46, 30)], size, seed + 2, 1.8))
        img.alpha_composite(graphite([(24, 46), (22, 58)], size, seed + 3, 1.8))
        img.alpha_composite(graphite([(36, 46), (38, 58)], size, seed + 4, 1.8))
    elif kind == "venture":
        ring = [(c + 22 * math.cos(t), c + 22 * math.sin(t)) for t in [i * math.pi / 8 for i in range(16)]]
        img.alpha_composite(graphite(ring, size, seed, 2.2, closed=True))
        img.alpha_composite(crayon_layer(size, lambda d: d.polygon(P([(c, c - 18), (c + 6, c), (c - 6, c)]), fill=255), (226, 80, 80), seed + 1))
        img.alpha_composite(graphite([(c, c - 18), (c + 6, c), (c, c + 18), (c - 6, c), (c, c - 18)], size, seed + 2, 1.6))
    elif kind == "mog":    # a moogle doodle: round face, little wings, a pompom
        face = [(c + 18 * math.cos(t), c + 8 + 15 * math.sin(t)) for t in [i * math.pi / 8 for i in range(16)]]
        img.alpha_composite(crayon_layer(size, lambda d: d.polygon(P(face), fill=255), PAPER, seed, texture=False))
        img.alpha_composite(graphite(face, size, seed + 1, 1.8, closed=True))
        img.alpha_composite(graphite([(c, c - 7), (c + 2, c - 18)], size, seed + 2, 1.4))
        img.alpha_composite(crayon_layer(size, lambda d: d.ellipse(P([(c - 3, c - 27), (c + 7, c - 17)]), fill=255), (226, 80, 80), seed + 3))
        for x in (c - 7, c + 7):
            img.alpha_composite(crayon_layer(size, lambda d, xx=x: d.ellipse(P([(xx - 2, c + 6), (xx + 2, c + 10)]), fill=255), GRAPHITE,
                                             seed + 4, texture=False))
        img.alpha_composite(graphite([(c - 18, c), (c - 28, c - 8), (c - 22, c + 6)], size, seed + 5, 1.4))
        img.alpha_composite(graphite([(c + 18, c), (c + 28, c - 8), (c + 22, c + 6)], size, seed + 6, 1.4))
    elif kind == "boss":   # (0.8.0) a skull NOX drew
        bone = [(14, 28), (17, 15), (31, 9), (46, 14), (51, 27), (46, 39), (42, 42), (42, 54), (23, 54), (22, 42), (17, 38)]
        img.alpha_composite(crayon_layer(size, lambda d: d.polygon(P(bone), fill=255), PAPER, seed, texture=False))
        img.alpha_composite(graphite(bone, size, seed + 1, 2.0, closed=True))
        for i, x in enumerate((25, 40)):
            img.alpha_composite(crayon_layer(size, lambda d, xx=x: d.ellipse(P([(xx - 5, 24), (xx + 5, 34)]), fill=255), GRAPHITE,
                                             seed + 2 + i, texture=False))
        img.alpha_composite(graphite([(32, 35), (30, 40), (34, 40)], size, seed + 4, 1.4))
        for i, x in enumerate((29, 35)):
            img.alpha_composite(graphite([(x, 46), (x, 54)], size, seed + 5 + i, 1.4))
    return rim(img, 2, PAPER, 190)


# ------------------------------------------------------------------ VSR: sticker cut-outs
def sticker(size, shape_fn, tilt, seed):
    """shape_fn(d) draws the art on a canvas; the sticker is its silhouette grown into a white border with an ink edge."""
    art = canvas(size)
    shape_fn(ImageDraw.Draw(art))
    a = art.split()[3]
    border = a.filter(ImageFilter.MaxFilter(int(size * .1 * S) // 2 * 2 + 1))
    edge = border.filter(ImageFilter.MaxFilter(int(size * .035 * S) // 2 * 2 + 1))
    out = Image.new("RGBA", art.size, INK + (0,))
    out.putalpha(edge)
    white = Image.new("RGBA", art.size, STICKER + (0,))
    white.putalpha(border)
    out.alpha_composite(white)
    out.alpha_composite(art)
    shadow = Image.new("RGBA", art.size, (0, 0, 0, 0))
    sh = Image.new("RGBA", art.size, ORANGE + (0,))
    sh.putalpha(edge)
    shadow.alpha_composite(sh, (int(size * .04 * S), int(size * .04 * S)))
    shadow.alpha_composite(out)
    return shadow.rotate(tilt, resample=Image.BICUBIC, center=(size * S / 2, size * S / 2))


def vsr_icon(kind):
    size = ICON
    c = size / 2
    col = VSR.get(kind, LIME)

    def art(d):
        if kind == "sync":
            crystal_v(d, (c - 34, c - 30, c + 34, c + 36), col, (200, 248, 255), (16, 120, 140), INK, 3.2)
        elif kind == "radio":      # a record with headphones over it
            d.ellipse(P([(c - 34, c - 26), (c + 34, c + 42)]), fill=INK)
            for rr in (26, 18):
                d.ellipse(P([(c - rr, c + 8 - rr), (c + rr, c + 8 + rr)]), outline=(70, 70, 70), width=int(1.5 * S))
            d.ellipse(P([(c - 9, c - 1), (c + 9, c + 17)]), fill=col)
            headphones(d, (c - 42, c - 40, c + 42, c + 14), STICKER, ORANGE, 6)
        elif kind == "playlist":   # a record crate
            d.polygon(P([(c - 38, c - 6), (c + 38, c - 6), (c + 34, c + 38), (c - 34, c + 38)]), fill=col, outline=INK, width=int(3 * S))
            for i in range(3):
                d.rectangle(P([(c - 30 + i * 22, c - 32 + i * 3), (c - 12 + i * 22, c - 4)]), fill=INK, outline=STICKER, width=int(1.5 * S))
            d.line(P([(c - 30, c + 14), (c + 30, c + 14)]), fill=INK, width=int(3 * S))
        elif kind == "manual":
            d.ellipse(P([(c - 38, c - 38), (c + 38, c + 38)]), fill=INK)
            play_button(d, (c - 24, c - 28, c + 30, c + 28), col, INK, 2)
        elif kind == "dormant":
            crystal_v(d, (c - 32, c - 28, c + 32, c + 34), (110, 116, 124), (170, 176, 184), (60, 64, 70), INK, 3)
            d.text(((c + 30) * S, (c - 30) * S), "z", fill=STICKER, anchor="mm", font=font(int(22 * S)), stroke_width=int(2 * S), stroke_fill=INK)
        elif kind == "unknown":
            d.ellipse(P([(c - 34, c - 34), (c + 34, c + 34)]), fill=INK)
            d.text((c * S, c * S), "?", fill=LIME, anchor="mm", font=font(int(50 * S)))
        elif kind == "glow":
            pass
    if kind == "glow":
        halo = canvas(size)
        ImageDraw.Draw(halo).ellipse(P([(12, 12), (116, 116)]), fill=LIME + (120,))
        return halo.filter(ImageFilter.GaussianBlur(14 * S))
    tilt = {"sync": -6, "radio": 5, "playlist": -4, "manual": 7, "dormant": -3, "unknown": 4}[kind]
    return sticker(size, art, tilt, 0)


def vsr_badge(kind):
    size = BADGE
    c = size / 2

    def art(d):
        if kind == "battle":      # an orange starburst with crossed blades
            pts = [(c + (20 if i % 2 == 0 else 11) * math.cos(i * math.pi / 8), c + (20 if i % 2 == 0 else 11) * math.sin(i * math.pi / 8))
                   for i in range(16)]
            d.polygon(P(pts), fill=ORANGE, outline=INK, width=int(2 * S))
            draw_badge_glyph(d, "battle", c, 9, INK, STICKER, 3)
        elif kind == "pause":
            d.rectangle(P([(c - 16, c - 16), (c + 16, c + 16)]), fill=INK)
            draw_badge_glyph(d, "pause", c, 13, LIME, STICKER, 3)
        elif kind == "warning":
            d.ellipse(P([(c - 18, c - 18), (c + 18, c + 18)]), fill=INK)
            draw_badge_glyph(d, "warning", c, 12, CRIMSON, STICKER, 3)
        elif kind == "boss":
            d.ellipse(P([(c - 18, c - 18), (c + 18, c + 18)]), fill=INK)
            draw_badge_glyph(d, "boss", c, 13, INK, LIME, 4)
        else:
            d.ellipse(P([(c - 18, c - 18), (c + 18, c + 18)]), fill={"fishing": CYAN, "mount": LIME, "venture": ORANGE, "mog": (193, 138, 255)}[kind],
                      outline=INK, width=int(2 * S))
            draw_badge_glyph(d, kind, c, 11, INK, STICKER, 3)
    return sticker(size, art, {"battle": 8, "pause": 0, "warning": -6}.get(kind, -5), 0)


# ------------------------------------------------------------------ everything
ICONS = ["sync", "radio", "playlist", "manual", "dormant", "unknown", "glow"]
BADGES = ["battle", "fishing", "mount", "venture", "mog", "pause", "warning", "boss"]


def crystal_icon(kind):
    if kind == "glow":
        halo = canvas(ICON)
        ImageDraw.Draw(halo).ellipse(P([(14, 14), (114, 114)]), fill=(81, 201, 255, 120))
        return halo.filter(ImageFilter.GaussianBlur(14 * S))
    return crystal_medallion(ICON, MODE.get(kind, GREY), kind, dim=kind in ("dormant", "unknown"))


MAKERS = {"crystal": (crystal_icon, crystal_badge), "nox": (nox_icon, nox_badge), "vsr": (vsr_icon, vsr_badge)}


def main():
    made = {}
    for skin, (icon, badge) in MAKERS.items():
        for kind in ICONS:
            path = OUT / "skins" / skin / "icons" / (kind + ".png")
            path.parent.mkdir(parents=True, exist_ok=True)
            image = finish(icon(kind), ICON)
            image.save(path, optimize=True)
            made[(skin, "i", kind)] = image
        for kind in BADGES:
            path = OUT / "skins" / skin / "badges" / (kind + ".png")
            path.parent.mkdir(parents=True, exist_ok=True)
            image = finish(badge(kind), BADGE)
            image.save(path, optimize=True)
            made[(skin, "b", kind)] = image
    # a preview sheet: every picture at 64 / 48 / 32 / 24 px on a light and a dark ground
    sizes = (64, 48, 32, 24)
    cols = len(ICONS) + len(BADGES)
    cell = 70
    sheet = Image.new("RGBA", (cols * cell + 120, len(MAKERS) * len(sizes) * 2 * cell // 1 + 10), (40, 40, 40, 255))
    d = ImageDraw.Draw(sheet)
    y = 4
    for skin in MAKERS:
        for ground in ((200, 196, 186), (22, 26, 34)):
            for px in sizes:
                d.rectangle([0, y, sheet.width, y + px + 6], fill=ground)
                d.text((4, y + 2), f"{skin} {px}", fill=(255, 80, 80))
                x = 110
                for kind in ICONS:
                    sheet.alpha_composite(made[(skin, "i", kind)].resize((px, px), Image.LANCZOS), (x, y + 3))
                    x += cell
                for kind in BADGES:
                    b = made[(skin, "b", kind)].resize((px * 46 // 100 * 2, px * 46 // 100 * 2), Image.LANCZOS)
                    sheet.alpha_composite(b, (x, y + 3))
                    x += cell
                y += px + 8
    sheet = sheet.crop((0, 0, sheet.width, y + 4))
    preview = Path(__file__).resolve().parent / "skin-preview.png"     # beside this script, never in the add-on
    sheet.save(preview)
    print("made", len(made), "pictures; preview:", preview)


if __name__ == "__main__":
    main()
