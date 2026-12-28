"""(0.21.0) Boss Chronicles' own skull on the in-game icon's boss badge, for the four looks.

boss_mark.png is J-NULL and NØX's series mark (Boss_Chronicles_Skull_Master.png of their Vol. 01 delivery) with the dark
tile taken away; its shape and colours are not redrawn. It takes the place of the drawn skull inside each look's own disc;
Crayon NOX has no disc, so the mark gets a pencil-dark edge there. Needs Pillow. Run after make_skin_art.py, which draws the
discs:  python dev/vanasync/make_boss_badges.py"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
ADDON = HERE.parents[1] / "addons-src" / "vanasync"
MARK = Image.open(HERE / "boss_mark.png").convert("RGBA")
S = 8                                       # drawn this many times larger, then made small once
# look: badge file, centre and radius of the disc's inside (of 64), its colour, the mark's width (of 64)
DISCS = {"badges": ((32, 32), 24.5, (45, 30, 18), 39), "skins/crystal/badges": ((32, 32), 23.5, (10, 24, 41), 37),
         "skins/vsr/badges": ((31, 31), 18.5, (20, 20, 20), 30)}


def mark(width):
    return MARK.resize((round(width * S), round(width * S * MARK.height / MARK.width)), Image.LANCZOS)


def disc_badge(path, centre, radius, colour, width):
    badge = Image.open(path).convert("RGBA").resize((64 * S, 64 * S), Image.LANCZOS)
    x, y = centre[0] * S, centre[1] * S
    ImageDraw.Draw(badge).ellipse((x - radius * S, y - radius * S, x + radius * S, y + radius * S), fill=colour + (255,))
    skull = mark(width)
    badge.alpha_composite(skull, (round(x - skull.width / 2), round(y - skull.height / 2 - S)))
    return badge.resize((64, 64), Image.LANCZOS)


def crayon_badge():
    out = Image.new("RGBA", (64 * S, 64 * S))
    skull = mark(50)
    at = ((64 * S - skull.width) // 2, (64 * S - skull.height) // 2)
    shape = Image.new("L", out.size)
    solid = Image.new("L", skull.size)       # eyes and nose filled: they are dark, not holes
    draw = ImageDraw.Draw(solid)
    alpha = skull.getchannel("A")
    solid.paste(alpha)
    w, h = skull.size
    draw.rectangle((w * .2, h * .55, w * .8, h * .84), fill=255)
    shape.paste(solid, at)
    paper = shape.filter(ImageFilter.MaxFilter(2 * S + S - 1)).filter(ImageFilter.GaussianBlur(S * .4))
    edge = shape.filter(ImageFilter.MaxFilter(S + S // 2 * 2 - 1))
    out.paste((244, 240, 232, 255), (0, 0), paper)
    out.paste((38, 38, 40, 255), (0, 0), edge)
    out.alpha_composite(skull, at)
    return out.resize((64, 64), Image.LANCZOS)


if __name__ == "__main__":
    for folder, (centre, radius, colour, width) in DISCS.items():
        disc_badge(ADDON / folder / "boss.png", centre, radius, colour, width).save(ADDON / folder / "boss.png", optimize=True)
    crayon_badge().save(ADDON / "skins/nox/badges/boss.png", optimize=True)
