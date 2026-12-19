"""The Era+ shield (2026-12-18, Hurami: "should look even cooler but similar to the current era regular mark").

    python art-src/scripts/era_plus_art.py            -> assets/ui/hc_icon_era_plus.png

Made from the Era shield alone (assets/ui/hc_icon_era.png): polished gold where Era is bronze, the hourglass's sand
lit, a thin crystal-blue glow round the rim, and a four-point star at the top right. mode_marks_art.py then makes the
32x32 picture for the game from it, like the other shields ("era_plus" in OWN_MARKS).
"""
import os
import sys, colorsys
import numpy as np
from PIL import Image, ImageFilter, ImageDraw

KIT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PAD = 8          # room for the glow, so the rim's light is not cut off at the picture's edge


def make(src_path, out_path):
    first = Image.open(src_path).convert("RGBA")
    size = first.size
    src = Image.new("RGBA", (size[0] + 2 * PAD, size[1] + 2 * PAD), (0, 0, 0, 0))
    src.paste(first, (PAD, PAD))
    a = np.asarray(src).astype(np.float32) / 255.0
    rgb, alpha = a[..., :3], a[..., 3]
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    mx, mn = rgb.max(-1), rgb.min(-1)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    warm = (r >= g) & (g >= b * 0.9) & (sat > 0.18)            # the bronze and gold of the frame
    cool = (b > r * 1.15) & (b > g * 0.95)                      # the blue sand and glass
    out = rgb.copy()
    # bronze -> polished gold: lift the mid-tones, pull the hue toward yellow, keep the dark lines dark
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    lift = np.clip((lum - 0.12) / 0.5, 0, 1)
    gold = np.stack([np.clip(r * 1.18 + 0.10 * lift, 0, 1), np.clip(g * 1.22 + 0.13 * lift, 0, 1), np.clip(b * 0.80, 0, 1)], -1)
    out = np.where(warm[..., None], gold, out)
    # the sand and glass: brighter, a little toward cyan
    lit = np.stack([np.clip(r * 1.05 + 0.06, 0, 1), np.clip(g * 1.22 + 0.10, 0, 1), np.clip(b * 1.15 + 0.10, 0, 1)], -1)
    out = np.where(cool[..., None], lit, out)
    body = Image.fromarray((np.dstack([out, alpha]) * 255).astype(np.uint8), "RGBA")
    # a thin glow round the rim, crystal blue
    mask = src.getchannel("A")
    halo = mask.filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.GaussianBlur(2.2))
    glow = Image.new("RGBA", src.size, (110, 215, 255, 0))
    glow.putalpha(halo.point(lambda v: int(v * 0.85)))
    canvas = Image.alpha_composite(glow, body)
    # a four-point star at the top right of the shield
    star = Image.new("RGBA", src.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(star)
    cx, cy, long_, short = 94 + PAD, 24 + PAD, 15, 4
    d.polygon([(cx, cy - long_), (cx + short, cy - short), (cx + long_, cy), (cx + short, cy + short),
               (cx, cy + long_), (cx - short, cy + short), (cx - long_, cy), (cx - short, cy - short)], fill=(255, 252, 235, 255))
    soft = star.filter(ImageFilter.GaussianBlur(2.5))
    tint = Image.new("RGBA", src.size, (150, 225, 255, 0)); tint.putalpha(soft.getchannel("A").point(lambda v: min(255, int(v * 1.4))))
    canvas = Image.alpha_composite(canvas, tint)
    canvas = Image.alpha_composite(canvas, star.filter(ImageFilter.GaussianBlur(0.6)))
    canvas = canvas.resize(size, Image.LANCZOS)
    canvas.save(out_path)
    return canvas

if __name__ == "__main__":
    ui = os.path.join(KIT, "assets", "ui")
    make(sys.argv[1] if len(sys.argv) > 2 else os.path.join(ui, "hc_icon_era.png"),
         sys.argv[2] if len(sys.argv) > 2 else os.path.join(ui, "hc_icon_era_plus.png"))
    print("written hc_icon_era_plus.png")
