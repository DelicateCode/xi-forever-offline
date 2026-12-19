"""Six mode shields and the original new-player question mark, in both nameplate sizes.

    python art-src/scripts/mode_marks_art.py --atlas   -> launcher, hcicons and native nameplates
    python art-src/scripts/mode_marks_art.py           -> native nameplates from existing launcher PNGs

mode_marks.json holds each picture already compressed (DXT3, the game's format) with the cell of the game's icon
sheet it goes in; launcher_client.py writes them at PLAY. Since 2026-12-18 the six shields have cells of their own
in "ustatshd" ("own", with the letter of the name font that draws each), and only the new-player "?" is painted
over one of the game's own marks.
"""
import argparse, json, os, struct
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageChops

KIT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
# (2026-12-18) The six shields no longer sit in the game's own marks' cells: they have cells and letters of their own
# (OWN_CELLS below), and the launcher gives the borrowed cells back ("lent" in mode_marks.json: each cell with the
# hashes of every shield picture that was ever shipped for it, kept as they are by this script). Until then:
# iron = the trial-account leaf (3, 1), steel = the PlayOnline orb (0, 0), silver = the mentor globe (2, 5),
# random = the "accepting party requests" goblet (0, 3), random_perma = the away mark (0, 2), era = the link-dead
# mark (0, 1); in "ustatshd" (2, 5), (1, 7), (3, 2), (2, 2), (2, 3), (3, 0).
# Still painted over the game's own: the new-player "?" (1, 1), and (0, 7) in the high-resolution sheet "ustatshd"
# (256x256, 32x32 cells; its top-left 128x64 holds the 16x16 sheet again).
CELLS = {"newplayer": (1, 1)}
HD_CELLS = {"newplayer": (0, 7)}
# (2026-12-18) cells of the marks' own: "ustatshd" has 22 empty 32x32 cells (row 5 from column 2, rows 6 and 7), and
# launcher_client.py adds one letter of the name font for each (0xB2 to 0xC7, MARK_LETTER_CELLS, in this order). The
# six shields take the first six; the rest are free for new marks. Written as "own" under "hd", with the letter.
OWN_CELLS = [(5, col) for col in range(2, 8)] + [(6, col) for col in range(8)] + [(7, col) for col in range(8)]
OWN_FIRST_LETTER = 0xB2
# (2026-12-18) era_plus: the Era+ shield (assets/ui/hc_icon_era_plus.png from era_plus_art.py), letter 0xB8
OWN_MARKS = ("iron", "steel", "silver", "random", "random_perma", "era", "era_plus")


def export_atlas():
    """Pack the six transparent 512px cells, centring each on its visible shield."""
    root = Path(KIT)
    names = ("iron", "steel", "silver", "random", "random_perma", "era")
    with Image.open(root / "art-src/mode-shields.png") as atlas:
        if atlas.size != (1536, 1024) or atlas.mode != "RGBA":
            raise ValueError("Expected a 3 by 2 shield atlas with alpha")
        for i, name in enumerate(names):
            x, y = 512 * (i % 3), 512 * (i // 3)
            tile = atlas.crop((x, y, x + 512, y + 512))
            # Ignore stray low-alpha texels when measuring the rim, keep the antialiasing.
            left, top, right, bottom = tile.getchannel("A").point(lambda a: 255 if a >= 32 else 0).getbbox()
            tile = tile.crop((left-2, top-2, right+2, bottom+2))
            for size, path in [(128, root / f"assets/ui/hc_icon_{name}.png"),
                               (64, root / f"addons-src/hcicons/icons/{name}.png")]:
                # The party add-on receives mode 4 for both kinds of Randomized player.
                if size == 64 and name == "random_perma":
                    continue
                h = size - (4 if size == 128 else 2)
                w = round(h * tile.width / tile.height)
                out = Image.new("RGBA", (size, size))
                out.paste(tile.resize((w, h), Image.LANCZOS), ((size-w)//2, (size-h)//2))
                out.save(path, optimize=True)


# At 16px, even a rivet competes with the emblem. Give the centre ten pixels
# for the symbol and keep the same enamel colours and rim as the large art.
# . = enamel, # = recess, + = highlight, * = body, o = jewel or flame.
MINI = {
    "iron": ("393644", "e7d3ba", "fff7d8", "b0b5c9", "ffc652", [
        "..o..o..o.", "...o.o.o..", "....ooo...", "++++++++++", "#*********",
        ".#*******#", "..##***##.", "...#***#..", "..#*****#.", "..+++++++.",
    ]),
    "steel": ("07309e", "c4e6ff", "fffaaf", "ffb224", "ff5a21", [
        "+...++...+", "*+..+...+*", ".*+.**.+*.", "+**++++**+", ".o**++**o.",
        "...o++o...", "....**....", "...o**o...", "..o.**.o..", "....oo....",
    ]),
    "silver": ("970c2c", "e9e9ff", "ffffff", "b7d2ff", "9b0028", [
        "....++....", "....*+....", "...**++...", "..***+++..", ".***oo+++.",
        ".***oo+++.", "..***+++..", "...**++...", "....*+....", "....++....",
    ]),
    "random": ("582590", "ffe275", "fff198", "ffc52e", "fffca7", [
        "..######..", ".##++++##.", "##++##++##", "######++##", "#####++###",
        "####++####", "####**####", "..######..", "...#oo#...", "....##....",
    ]),
    "random_perma": ("861024", "ff5539", "fff5ca", "ffd496", "f32e1d", [
        "...++++...", ".++++++++.", ".++++++++.", "++##++##++", "+###++###+",
        ".+#o++o#+.", ".+++##+++.", "..******..", "...+*+*...", "...+.+....",
    ]),
    "era": ("743603", "ffcc64", "fff3ac", "469eff", "69e4ff", [
        "++++++++++", "+########+", "+#******#+", "+##****##+", "+###oo###+",
        "+###oo###+", "+##*oo*##+", "+#******#+", "+########+", "++++++++++",
    ]),
}


def miniature(name):
    base, rim, light, middle, accent, symbol = MINI[name]
    palette = {"#": "#150f23", "+": "#"+light, "*": "#"+middle, "o": "#"+accent}
    if name == "era":
        palette["#"] = "#02123f"
    icon = Image.new("RGBA", (16, 16))
    d = ImageDraw.Draw(icon)
    for y, inset in enumerate([4, 1, 1, 1, 1, 1, 1, 1, 1, 2, 2, 3, 4, 5, 6, 7]):
        d.line((inset, y, 15-inset, y), fill="#"+rim)
        if 1 < y < 14:
            d.line((inset+1, y, 14-inset, y), fill="#"+base)
            if name == "random":
                a, b = ("#f53d99", "#139aff") if y < 8 else ("#ffa31d", "#13c975")
                d.line((inset+1, y, 7, y), fill=a)
                d.line((8, y, 14-inset, y), fill=b)
    for y, row in enumerate(symbol, 3):
        for x, pixel in enumerate(row, 3):
            if pixel in palette:
                d.point((x, y), fill=palette[pixel])
    if name == "random":
        # Each DXT block only carries two colour endpoints, so keep the
        # quartered enamel at the corners free of the central dark outline.
        for x, y, hue in [(1, 1, "#ff4998"), (12, 1, "#27bfff"), (2, 8, "#ffac0f"), (12, 8, "#12d180")]:
            d.rectangle((x, y, x+(1 if y == 8 else 2), y+2), fill=hue)
        d.line((12, 11, 13, 11), fill="#12d180")
    return icon


def shield(name, size=16):
    if size == 16:
        return miniature(name)
    im = Image.open(os.path.join(KIT, "assets", "ui", f"hc_icon_{name}.png")).convert("RGBA")
    im = im.crop(im.getbbox())
    side = max(im.size)
    sq = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    sq.paste(im, ((side - im.width) // 2, (side - im.height) // 2))
    small = sq.resize((size * 2, size * 2), Image.LANCZOS).resize((size, size), Image.LANCZOS)
    return ImageEnhance.Contrast(ImageEnhance.Sharpness(small).enhance(1.8)).enhance(1.15)


def question_mark(size16=16):
    size = 96
    font = None
    for path in ("C:/Windows/Fonts/arialbd.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if os.path.exists(path):
            font = ImageFont.truetype(path, 92)
            break
    mask = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(mask)
    box = draw.textbbox((0, 0), "?", font=font)
    draw.text(((size - (box[2] - box[0])) // 2 - box[0], (size - (box[3] - box[1])) // 2 - box[1]), "?", font=font, fill=255)
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    im.paste((24, 12, 48, 255), (0, 0), mask.filter(ImageFilter.MaxFilter(13)))
    grad = Image.new("RGBA", (size, size))
    for y in range(size):
        t = y / size
        grad.paste((int(150 + 20 * t), int(235 - 125 * t), 255, 255), (0, y, size, y + 1))
    im.paste(grad, (0, 0), mask)
    shine = ImageChops.subtract(mask, mask.transform(mask.size, Image.AFFINE, (1, 0, 5, 0, 1, 5)))
    im.paste((245, 255, 255, 255), (0, 0), shine.point(lambda v: 255 if v > 128 else 0))
    return ImageEnhance.Sharpness(im.resize((size16 * 2, size16 * 2), Image.LANCZOS).resize((size16, size16), Image.LANCZOS)).enhance(1.5)


def dxt3_encode(img):
    """RGBA -> DXT3 blocks (the same approach as forever_beta_shirt.py: brightest / darkest visible pixel as ends)."""
    w, h = img.size
    px = img.convert("RGBA").tobytes()
    out = bytearray()
    for by in range(0, h, 4):
        for bx in range(0, w, 4):
            pts = []
            for y in range(by, by + 4):
                o = (y * w + bx) * 4
                pts += [px[o + i * 4:o + i * 4 + 4] for i in range(4)]
            alpha = 0
            for i, p in enumerate(pts):
                alpha |= (p[3] >> 4) << (4 * i)
            seen = [p for p in pts if p[3] >= 32] or pts
            lum = [p[0] * 2 + p[1] * 5 + p[2] for p in seen]
            hi, lo = seen[lum.index(max(lum))], seen[lum.index(min(lum))]
            c0 = ((hi[0] >> 3) << 11) | ((hi[1] >> 2) << 5) | (hi[2] >> 3)
            c1 = ((lo[0] >> 3) << 11) | ((lo[1] >> 2) << 5) | (lo[2] >> 3)
            if c0 < c1:
                c0, c1 = c1, c0

            def rgb(c):
                r, g, b = (c >> 11) & 31, (c >> 5) & 63, c & 31
                return ((r << 3) | (r >> 2), (g << 2) | (g >> 4), (b << 3) | (b >> 2))

            e0, e1 = rgb(c0), rgb(c1)
            pal = [e0, e1, tuple((2 * x + y) // 3 for x, y in zip(e0, e1)), tuple((x + 2 * y) // 3 for x, y in zip(e0, e1))]
            idx = 0
            for i, p in enumerate(pts):
                dist = [(p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 + (p[2] - q[2]) ** 2 for q in pal]
                idx |= dist.index(min(dist)) << (2 * i)
            out += struct.pack("<QHHI", alpha, c0, c1, idx)
    return bytes(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--atlas", action="store_true", help="Rebuild launcher and party icons from mode-shields.png first")
    if parser.parse_args().atlas:
        export_atlas()
    out_dir = os.path.join(KIT, "art-src", "marks")
    os.makedirs(out_dir, exist_ok=True)
    target = os.path.join(KIT, "client-patches", "mode_marks.json")
    with open(target, encoding="utf-8") as handle:
        before = json.load(handle)
    # "lent" is history (what the borrowed cells held), not something to draw again: it is carried over as it is
    data = {"texture": "ustats", "file": "ROM/0/1.DAT", "size": [128, 64], "cells": [], "lent": before.get("lent", [])}
    data["hd"] = {"texture": "ustatshd", "size": [256, 256], "cells": [], "lent": before.get("hd", {}).get("lent", [])}
    for size, positions, sheet in ((16, CELLS, data), (32, HD_CELLS, data["hd"])):
        for name, (row, col) in positions.items():
            path = Path(out_dir) / f"{name}{size}.png"
            # Keep the shipped question mark identical regardless of host font availability.
            if name == "newplayer" and path.exists():
                with Image.open(path) as old:
                    img = old.convert("RGBA")
            else:
                img = question_mark(size) if name == "newplayer" else shield(name, size)
                img.save(path)
            if img.size != (size, size):
                raise ValueError(f"Wrong size for {path}")
            sheet["cells"].append({"name": name, "row": row, "col": col, "dxt3": dxt3_encode(img).hex()})
    data["hd"]["own"] = []
    for i, name in enumerate(OWN_MARKS):
        img = shield(name, 32)
        img.save(Path(out_dir) / f"{name}32.png")
        data["hd"]["own"].append({"name": name, "letter": OWN_FIRST_LETTER + i, "row": OWN_CELLS[i][0], "col": OWN_CELLS[i][1],
                                  "dxt3": dxt3_encode(img).hex()})
    with open(target, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(data, handle, indent=1)
    print("written", len(data["cells"]) + len(data["hd"]["own"]), "marks")


if __name__ == "__main__":
    main()
