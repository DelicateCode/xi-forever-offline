"""VanaSync in-game icon art (0.4.0): original drawings, made here, matching the Resonance Music Box look (walnut, brass,
parchment, crystal blue). Transparent PNGs. Drawn 4x larger and scaled down for smooth edges.
Out: <out>/icons/*.png (128 px) and <out>/badges/*.png (64 px), plus a preview sheet."""
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "hud-art")
S = 4                      # supersampling
ICON, BADGE = 128, 64

WALNUT, WALNUT_D, WALNUT_L = (92, 56, 30), (52, 30, 15), (128, 82, 46)
BRASS, BRASS_D, BRASS_L = (205, 160, 82), (122, 86, 34), (244, 214, 140)
PARCH, PARCH_D = (241, 227, 196), (196, 164, 110)
CRYSTAL, CRYSTAL_D, CRYSTAL_L = (110, 190, 236), (30, 92, 150), (214, 244, 255)
INK = (60, 36, 16)
AMBER = (242, 170, 44)


def canvas(size):
    return Image.new("RGBA", (size * S, size * S), (0, 0, 0, 0))


def finish(img, size):
    return img.resize((size, size), Image.LANCZOS)


def p(points):
    return [(x * S, y * S) for x, y in points]


def outline_shadow(img, radius=3, alpha=150):
    """A soft dark rim behind the drawing so it reads on bright and dark game scenes."""
    a = img.split()[3].filter(ImageFilter.MaxFilter(radius * S // 2 * 2 + 1)).filter(ImageFilter.GaussianBlur(radius * S / 2))
    rim = Image.new("RGBA", img.size, (10, 6, 2, 0))
    rim.putalpha(a.point(lambda v: min(alpha, v)))
    rim.alpha_composite(img)
    return rim


def crystal(size=ICON, dormant=False):
    img = canvas(size)
    d = ImageDraw.Draw(img)
    c = size / 2
    top, bottom, w, mid = 10, size - 10, size * 0.30, size * 0.42
    light = (150, 160, 170) if dormant else CRYSTAL_L
    body = (96, 104, 114) if dormant else CRYSTAL
    dark = (52, 58, 66) if dormant else CRYSTAL_D
    if not dormant:   # soft halo
        halo = canvas(size)
        ImageDraw.Draw(halo).ellipse(p([(c - 46, c - 46), (c + 46, c + 46)]), fill=(120, 200, 255, 70))
        img.alpha_composite(halo.filter(ImageFilter.GaussianBlur(10 * S)))
        d = ImageDraw.Draw(img)
    outer = [(c, top), (c + w, mid), (c, bottom), (c - w, mid)]
    d.polygon(p(outer), fill=body)
    d.polygon(p([(c, top), (c + w, mid), (c, mid + 8)]), fill=light)       # upper right facet
    d.polygon(p([(c, top), (c - w, mid), (c, mid + 8)]), fill=body)
    d.polygon(p([(c - w, mid), (c, mid + 8), (c, bottom)]), fill=dark)       # lower left facet
    d.polygon(p([(c + w, mid), (c, mid + 8), (c, bottom)]), fill=body)
    d.line(p(outer + [outer[0]]), fill=(20, 40, 60) if not dormant else (40, 44, 50), width=3 * S)
    d.line(p([(c - w, mid), (c, mid + 8), (c + w, mid)]), fill=(255, 255, 255, 110), width=2 * S)
    d.line(p([(c, top), (c, bottom)]), fill=(255, 255, 255, 60), width=1 * S)
    if not dormant:
        d.ellipse(p([(c - 12, top + 18), (c - 4, top + 26)]), fill=(255, 255, 255, 230))
    # brass setting at the bottom: the crystal sits in a music-box mount
    d.rounded_rectangle(p([(c - 26, bottom - 6), (c + 26, bottom + 2)]), radius=3 * S, fill=BRASS if not dormant else (120, 112, 96),
                        outline=BRASS_D, width=2 * S)
    return outline_shadow(finish(img, size) if False else img).resize((size, size), Image.LANCZOS)


def gramophone(size=ICON):
    img = canvas(size)
    d = ImageDraw.Draw(img)
    # base box (walnut)
    d.rounded_rectangle(p([(22, 82), (86, 112)]), radius=5 * S, fill=WALNUT, outline=WALNUT_D, width=3 * S)
    d.rectangle(p([(26, 88), (82, 92)]), fill=WALNUT_L)
    # turntable
    d.ellipse(p([(30, 74), (78, 86)]), fill=(30, 24, 20), outline=BRASS_D, width=2 * S)
    # tone arm
    d.line(p([(76, 80), (68, 54)]), fill=BRASS_D, width=5 * S)
    # horn: a brass bell opening up and to the right
    horn = [(66, 58), (74, 50), (88, 30), (100, 14), (122, 22), (118, 52), (100, 58), (80, 62)]
    d.polygon(p(horn), fill=BRASS)
    d.ellipse(p([(98, 10), (124, 58)]), fill=BRASS_L, outline=BRASS_D, width=3 * S)
    d.ellipse(p([(104, 20), (118, 48)]), fill=(70, 46, 16))
    d.line(p([(70, 56), (100, 16)]), fill=(255, 240, 190, 170), width=2 * S)
    d.line(p(horn + [horn[0]]), fill=BRASS_D, width=2 * S)
    # crystal accent
    d.polygon(p([(54, 96), (58, 92), (62, 96), (58, 102)]), fill=CRYSTAL)
    return outline_shadow(img).resize((size, size), Image.LANCZOS)


def parchment(size=ICON):
    img = canvas(size)
    d = ImageDraw.Draw(img)
    # the sheet with curled ends (rolled at top and bottom)
    d.rounded_rectangle(p([(26, 20), (102, 108)]), radius=6 * S, fill=PARCH, outline=PARCH_D, width=3 * S)
    for y in (14, 104):
        d.rounded_rectangle(p([(18, y), (110, y + 12)]), radius=6 * S, fill=(226, 204, 160), outline=BRASS_D, width=3 * S)
        d.ellipse(p([(14, y), (26, y + 12)]), fill=BRASS, outline=BRASS_D, width=2 * S)
        d.ellipse(p([(102, y), (114, y + 12)]), fill=BRASS, outline=BRASS_D, width=2 * S)
    # a staff and two eighth notes
    for i in range(5):
        y = 40 + i * 7
        d.line(p([(34, y), (94, y)]), fill=(150, 116, 70), width=1 * S + 2)
    for x, y in ((48, 64), (72, 57)):
        d.ellipse(p([(x - 7, y - 5), (x + 5, y + 5)]), fill=INK)
        d.line(p([(x + 4, y), (x + 4, y - 26)]), fill=INK, width=3 * S)
    d.line(p([(52, 38), (76, 31)]), fill=INK, width=5 * S)
    d.line(p([(52, 44), (76, 37)]), fill=INK, width=4 * S)
    # a short ribbon of lines (a list)
    for i in range(3):
        d.line(p([(38, 82 + i * 7), (90 - i * 10, 82 + i * 7)]), fill=(150, 116, 70), width=3 * S)
    return outline_shadow(img).resize((size, size), Image.LANCZOS)


def musicbox(size=ICON):
    img = canvas(size)
    d = ImageDraw.Draw(img)
    # open lid (parchment inside)
    d.polygon(p([(22, 58), (30, 18), (98, 18), (106, 58)]), fill=WALNUT, outline=WALNUT_D)
    d.polygon(p([(30, 54), (36, 24), (92, 24), (98, 54)]), fill=PARCH, outline=PARCH_D)
    d.line(p([(44, 36), (84, 36)]), fill=(170, 140, 90), width=2 * S)
    d.line(p([(48, 44), (80, 44)]), fill=(170, 140, 90), width=2 * S)
    # body
    d.rounded_rectangle(p([(18, 58), (110, 110)]), radius=6 * S, fill=WALNUT, outline=WALNUT_D, width=3 * S)
    d.rectangle(p([(24, 62), (104, 76)]), fill=(70, 120, 150))        # glass window
    # brass cylinder with pins
    d.rounded_rectangle(p([(36, 64), (90, 74)]), radius=4 * S, fill=BRASS, outline=BRASS_D, width=2 * S)
    for x in range(40, 88, 6):
        d.line(p([(x, 66), (x, 72)]), fill=BRASS_D, width=1 * S + 1)
    # wood grain and the brass knob
    for y in (84, 92, 100):
        d.arc(p([(30, y - 4), (98, y + 6)]), 200, 340, fill=WALNUT_L, width=2 * S)
    d.ellipse(p([(56, 88), (72, 104)]), fill=BRASS, outline=BRASS_D, width=2 * S)
    d.ellipse(p([(60, 92), (66, 98)]), fill=BRASS_L)
    return outline_shadow(img).resize((size, size), Image.LANCZOS)


def note(size=ICON):
    img = canvas(size)
    d = ImageDraw.Draw(img)
    d.ellipse(p([(30, 78), (60, 104)]), fill=BRASS, outline=BRASS_D, width=3 * S)
    d.ellipse(p([(70, 70), (100, 96)]), fill=BRASS, outline=BRASS_D, width=3 * S)
    d.line(p([(57, 90), (57, 30)]), fill=BRASS_D, width=6 * S)
    d.line(p([(97, 82), (97, 22)]), fill=BRASS_D, width=6 * S)
    d.polygon(p([(57, 30), (97, 22), (97, 34), (57, 42)]), fill=BRASS_D)
    return outline_shadow(img).resize((size, size), Image.LANCZOS)


def warning(size=BADGE):
    img = canvas(size)
    d = ImageDraw.Draw(img)
    d.polygon(p([(size / 2, 4), (size - 4, size - 6), (4, size - 6)]), fill=AMBER, outline=(90, 50, 0))
    d.line(p([(size / 2, 20), (size / 2, 40)]), fill=(60, 30, 0), width=6 * S)
    d.ellipse(p([(size / 2 - 4, 46), (size / 2 + 4, 54)]), fill=(60, 30, 0))
    return outline_shadow(img, 2).resize((size, size), Image.LANCZOS)


def pause(size=BADGE):
    img = canvas(size)
    d = ImageDraw.Draw(img)
    d.ellipse(p([(4, 4), (size - 4, size - 4)]), fill=(28, 20, 12, 230), outline=BRASS, width=3 * S)
    d.rounded_rectangle(p([(20, 18), (28, 46)]), radius=2 * S, fill=PARCH)
    d.rounded_rectangle(p([(36, 18), (44, 46)]), radius=2 * S, fill=PARCH)
    return img.resize((size, size), Image.LANCZOS)


def badge_base(size=BADGE):
    img = canvas(size)
    d = ImageDraw.Draw(img)
    d.ellipse(p([(3, 3), (size - 3, size - 3)]), fill=(46, 28, 14, 240), outline=BRASS, width=3 * S)
    return img, d


def swords(size=BADGE):
    img, d = badge_base(size)
    for a, b in (((16, 48), (46, 14)), ((48, 48), (18, 14))):
        d.line(p([a, b]), fill=(226, 232, 240), width=5 * S)
        mx, my = a[0] + (b[0] - a[0]) * 0.22, a[1] + (b[1] - a[1]) * 0.22
        d.line(p([(mx - 6, my - 4), (mx + 6, my + 4)]), fill=BRASS, width=4 * S)
    return img.resize((size, size), Image.LANCZOS)


def rod(size=BADGE):
    img, d = badge_base(size)
    d.line(p([(14, 50), (48, 14)]), fill=WALNUT_L, width=4 * S)
    d.line(p([(48, 14), (48, 40)]), fill=(220, 220, 220), width=1 * S + 1)
    d.arc(p([(42, 36), (52, 46)]), 0, 200, fill=(220, 220, 220), width=2 * S)
    d.ellipse(p([(18, 42), (26, 50)]), fill=BRASS)
    return img.resize((size, size), Image.LANCZOS)


def feather(size=BADGE):
    img, d = badge_base(size)
    d.polygon(p([(44, 12), (50, 20), (30, 48), (18, 50), (22, 38)]), fill=(250, 220, 90))
    d.line(p([(46, 15), (18, 50)]), fill=(150, 100, 20), width=2 * S)
    for i in range(4):
        x, y = 40 - i * 6, 22 + i * 6
        d.line(p([(x, y), (x + 6, y + 2)]), fill=(200, 160, 40), width=1 * S + 1)
    return img.resize((size, size), Image.LANCZOS)


def compass(size=BADGE):
    img, d = badge_base(size)
    c = size / 2
    d.ellipse(p([(c - 18, c - 18), (c + 18, c + 18)]), fill=PARCH, outline=BRASS_D, width=2 * S)
    d.polygon(p([(c, c - 16), (c + 5, c), (c, c + 16), (c - 5, c)]), fill=(70, 120, 160))
    d.polygon(p([(c, c - 16), (c + 5, c), (c - 5, c)]), fill=(200, 60, 50))
    d.ellipse(p([(c - 2, c - 2), (c + 2, c + 2)]), fill=INK)
    return img.resize((size, size), Image.LANCZOS)


def mog(size=BADGE):
    """Mog House: a small house with a round pom on a bent stalk above its roof (an original symbol)."""
    img, d = badge_base(size)
    d.polygon(p([(16, 34), (32, 20), (48, 34)]), fill=(180, 70, 60))
    d.rectangle(p([(20, 34), (44, 50)]), fill=PARCH, outline=WALNUT_D)
    d.rectangle(p([(29, 40), (35, 50)]), fill=WALNUT)
    d.line(p([(32, 20), (34, 12), (40, 9)]), fill=INK, width=2 * S)
    d.ellipse(p([(37, 4), (47, 14)]), fill=(214, 50, 70), outline=(110, 20, 30), width=1 * S)
    return img.resize((size, size), Image.LANCZOS)


def skull(size=BADGE):
    """(0.8.0, Boss Chronicles) a registered boss fight: a plain skull, drawn here."""
    img, d = badge_base(size)
    d.rounded_rectangle(p([(23, 36), (41, 50)]), radius=3 * S, fill=PARCH)
    d.ellipse(p([(15, 12), (49, 43)]), fill=PARCH)
    for x in (24.5, 39.5):
        d.ellipse(p([(x - 5, 24), (x + 5, 34)]), fill=INK)
    d.polygon(p([(32, 33), (35, 39), (29, 39)]), fill=INK)
    for x in (29, 35):
        d.line(p([(x, 43), (x, 50)]), fill=INK, width=2 * S)
    return img.resize((size, size), Image.LANCZOS)


def glow(size=ICON):
    img = canvas(size)
    ImageDraw.Draw(img).ellipse(p([(8, 8), (size - 8, size - 8)]), fill=(255, 214, 140, 120))
    return img.filter(ImageFilter.GaussianBlur(14 * S)).resize((size, size), Image.LANCZOS)


def main():
    (OUT / "icons").mkdir(parents=True, exist_ok=True)
    (OUT / "badges").mkdir(parents=True, exist_ok=True)
    icons = {"sync": crystal(), "dormant": crystal(dormant=True), "radio": gramophone(), "playlist": parchment(),
             "manual": musicbox(), "unknown": note(), "glow": glow()}
    badges = {"warning": warning(), "pause": pause(), "battle": swords(), "fishing": rod(), "mount": feather(),
              "venture": compass(), "mog": mog(), "boss": skull()}
    for name, im in icons.items():
        im.save(OUT / "icons" / (name + ".png"))
    for name, im in badges.items():
        im.save(OUT / "badges" / (name + ".png"))
    # preview: each on dark and light ground, at 40 px and full size
    names = list(icons) + list(badges)
    sheet = Image.new("RGBA", (len(names) * 140, 330), (24, 18, 12, 255))
    ImageDraw.Draw(sheet).rectangle([0, 165, sheet.width, 330], fill=(210, 220, 200, 255))
    for i, name in enumerate(names):
        im = icons.get(name) or badges[name]
        for row in (0, 1):
            y = row * 165
            sheet.alpha_composite(im, (i * 140 + 6, y + 6))
            small = im.resize((40, 40), Image.LANCZOS)
            sheet.alpha_composite(small, (i * 140 + 90, y + 110))
    sheet.save(OUT / "preview.png")
    print("written to", OUT)


if __name__ == "__main__":
    main()
