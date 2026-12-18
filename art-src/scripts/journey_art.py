"""Rebuild Home's 11 scrolling scenes with Pillow. Run python art-src/scripts/journey_art.py."""
import math
import random
from pathlib import Path

from PIL import Image, ImageColor, ImageDraw, ImageOps

import bit_buttons as bit
from journey_gate import gate
from journey_rider import rider_sheet

KIT = Path(__file__).resolve().parents[2]
SOURCE = KIT / 'art-src' / 'journey'
OUT = KIT / 'assets' / 'loading' / 'journey'
# Background, ink, highlight, detail, road, weather, optional colour ramp.
THEMES = {
    'default': ('twilight', '#19152f', '#ffd474', '#87dfff', 'stone', 'star', None),
    'starlight': ('snow', '#0c1451', '#ffe08c', '#ee4163', 'snow', 'snow', None),
    '8bit': ('twilight', '#1420a3', '#fcfcfc', '#ffcc32', 'brick', 'coin', None),
    'plume': ('spring', '#482018', '#ffdb78', '#52ccf1', 'field', 'feather', None),
    'chronicle': ('twilight', '#281410', '#eabc6b', '#b33d24', 'cobble', 'leaf',
                  ('#261429','#653034','#bd7548','#f5cd82','#fff3ce')),
    'vows': ('spring', '#5f1532', '#ffe6a2', '#ec4560', 'rose', 'petal',
             ('#351324','#924064','#da7894','#ffc4b5','#fff5e4')),
    'vaporwave': ('twilight', '#1e0741', '#f94bbf', '#4dfcf9', 'grid', 'diamond',
                  ('#0d063e','#41169a','#b22bb5','#ff6ab4','#ffe39f')),
    'vsr_original': ('radio', '#10141c', '#ccff32', '#00e8ff', 'street', 'note', None),
    'vsr_after_dark': ('radio', '#1b0638', '#fc4ec0', '#30f1ff', 'club', 'note',
                       ('#0c0621','#380961','#9b23dd','#ff4eb8','#4dffff')),
    'vsr_remix': ('radio', '#25123e', '#ff7435', '#bfff3e', 'remix', 'beat',
                  ('#130827','#522292','#fa347b','#ff8c27','#fff668')),
    'vsr_underground': ('radio', '#201d1c', '#ccf35e', '#ef6a32', 'tunnel', 'bolt',
                        ('#16151a','#383334','#7b7161','#c6b698','#f2e5ca')),
}
ZONES = ('BASTOK', 'GUSTABERG', 'KONSCHTAT', 'TO JEUNO', 'JEUNO')


def rgb(c):
    return ImageColor.getrgb(c) if isinstance(c, str) else c


def mix(a, b, t):
    return tuple(round(x*(1-t) + y*t) for x, y in zip(rgb(a), rgb(b)))


def landscape(key, source, tones):
    panorama = Image.new('RGB', (896, 504))
    # Trim the seams and the old ground. A separately tiled path moves under the feet.
    with Image.open(SOURCE / (source + '.png')) as strips:
        for i, top in enumerate((0, 254, 509, 765)):
            row = strips.crop((0, top+3, 1536, top+229)).convert('RGB')
            panorama.paste(row.resize((896, 126), Image.Resampling.LANCZOS), (0, 126*i))
    if key == '8bit':
        panorama = panorama.resize((448, 252), Image.Resampling.BOX).quantize(36)
        return panorama.resize((896, 504), Image.Resampling.NEAREST).convert('RGB')
    if tones:
        lut = []
        for i in range(256):
            n = min(i // 64, 3)
            lut.extend(mix(tones[n], tones[n+1], (i - n*64)/63))
        light = ImageOps.autocontrast(panorama.convert('L'), cutoff=1)
        tinted = light.convert('P')
        tinted.putpalette(lut)
        panorama = Image.blend(panorama, tinted.convert('RGB'), .92 if key != 'vows' else .8)
    d = ImageDraw.Draw(panorama, 'RGBA')
    if key == 'vaporwave':
        for i, (x, y) in enumerate(((704,23), (705,17), (704,16), (582,16))):
            for h in range(-min(y, 26), 27):
                if h > -3 and h % 5 < 2:
                    continue
                w = round(math.sqrt(26**2-h*h))
                d.line((x-w, i*126+y+h, x+w, i*126+y+h), mix('#fffb79', '#ff448e', (h+26)/52))
        for y in range(0, 504, 3):
            d.line((0, y, 895, y), (17, 11, 79, 53))
    elif key == 'chronicle' or key == 'vsr_underground':
        # Fine stippling on parchment and worn concrete.
        pitch = 3 if key == 'chronicle' else 4
        for y in range(0, 504, pitch):
            for x in range(y % (2*pitch)//2, 896, pitch):
                d.point((x, y), (32, 11, 8, 66))
    return panorama


def ground(kind, ink, gold, accent):
    """One seamless 896 px strip. The running surface is at y=26."""
    out = Image.new('RGBA', (896, 48))
    d = ImageDraw.Draw(out)
    rng = random.Random(kind)
    if kind in ('grid', 'street', 'tunnel', 'club', 'remix'):
        d.rectangle((0, 15, 895, 47), ink)
        for y, c in [(16, accent), (17, gold), (30, mix(accent, ink, .4)), (43, gold)]:
            d.line((0, y, 895, y), c)
        for x in range(0, 896, 56):
            if kind == 'grid':
                d.line((x, 15, x-23, 47), accent, 2)
                d.line((x+28, 15, x+5, 47), gold)
            else:
                d.line((x, 24, x+24, 24), mix(ink, gold, .65), 2)
                if kind == 'tunnel':
                    for z in range(x, x+56, 14):
                        d.line((z, 42, z+8, 33), accent, 5)
                elif kind == 'street':
                    for z in [x+3, x+11, x+19]:
                        d.line((z, 33, z+5, 37, z, 41), gold, 2)
                else:
                    for z in range(x, x+56, 4):
                        h = rng.randint(3, 11)
                        c = mix(accent, gold, h/11 if kind == 'club' else rng.random())
                        d.rectangle((z, 43-h, z+2, 42), c)
        return out
    dark, mid, pale, edge = {
        'snow': ('#263780','#7c85e0','#c3cfff','#fcfaff'),
        'field': ('#395939','#83b83f','#df995f','#ffe6a5'),
        'stone': ('#342444','#84577d','#c59196','#ffdda2'),
        'cobble': ('#3e2420','#96532e','#cf9453','#f9d698'),
        'rose': ('#8c345e','#d27786','#ffc5b1','#fff4d5'),
        'brick': ('#130d4f','#4931a6','#7e5bf2','#ffbf68'),
    }[kind]
    d.rectangle((0, 16, 895, 47), dark)
    d.rectangle((0, 16, 895, 31), pale)
    d.line((0, 16, 895, 16), edge, 2)
    if kind == 'snow':
        # Small snowbanks and ice in stepped pixel clusters, with a level
        # strip between them for the courier's foot contacts.
        for x in range(0, 896, 2):
            lip = round(15+1.9*math.sin(x*math.pi/32)+math.sin(x*math.pi/14))
            bank = round(36+2.5*math.sin(x*math.pi/56)+1.5*math.sin(x*math.pi/16))
            for y, color in [(lip-1,mid), (lip,edge), (lip+3,pale), (bank-4,edge),
                             (bank-2,'#a8b4fd'), (bank,mid), (bank+4, '#5361ac')]:
                d.rectangle((x, y, x+1, 47), color)
        for _ in range(240):
            x,y = rng.randrange(896), rng.randint(18,41)
            if y in (25,26,27,28):
                continue
            d.line((x,y,x+rng.randint(2,12),y), rng.choice([edge,'#a7affe']) if y<31 else pale)
        return out
    for x in range(0, 896, 28):
        d.rectangle((x+1, 32, x+26, 42), mid)
        d.line((x+1, 32, x+26, 32), pale, 2)
        d.line((x+1, 34, x+1, 41), pale)
        if kind == 'brick':
            d.rectangle((x+3, 34, x+5, 36), edge)
            d.line((x+6, 39, x+22, 39), dark)
        elif kind in ('field', 'rose'):
            for p in range(x, x+28, 4):
                top = rng.randint(28, 37)
                d.line((p, 45, p-3, top), dark, 3)
                d.line((p+1, 42, p+3, top), mid, 2)
                if rng.random() < .4:
                    d.rectangle((p+1, top-1, p+4, top+2), rng.choice([gold, edge, accent]))
        else:
            d.line((x+12, 17, x+3, 30), mid)
            d.line((x+13, 18, x+5, 30), edge)
    for _ in range(125):
        x, y = rng.randrange(896), rng.randint(19, 29)
        d.line((x, y, x+rng.randint(1, 9), y), rng.choice([edge, mix(pale, mid, .46)]))
    if kind in ('field','rose'):
        for _ in range(120):
            x, y = rng.randrange(896), rng.randint(8, 17)
            d.line((x,y,x+3,17),dark,2)
            d.line((x+4,y+1,x+2,18),mid,2)
            if rng.random() < .35:
                d.rectangle((x-1,y-1,x+2,y+1),rng.choice([accent,edge,'#fffad6']))
    elif kind in ('stone','cobble'):
        for _ in range(340):
            x, y = rng.randrange(896), rng.randrange(33, 42)
            d.line((x, y, x+rng.randint(0,5), y), mix(mid, rng.choice([dark, pale]), .42))
    return out


def badge(text, ink, gold, accent):
    width = bit.text_size(text, scale=2)[0] + 38
    item = Image.new('RGBA', (width, 30))
    draw = ImageDraw.Draw(item)
    for j, col in enumerate(('#0d0923', gold, ink)):
        r, b = width-j-1, 29-j
        draw.polygon([(j+4,j), (r-4,j), (r,j+4), (r,b-4), (r-4,b), (j+4,b), (j,b-4), (j,j+4)], col)
    draw.line((5, 3, width-6, 3), mix(ink, gold, .36))
    draw.polygon([(15,5), (18,12), (23,15), (18,17), (15,24), (12,17), (7,15), (12,12)], gold)
    draw.polygon([(15,9), (19,15), (15,20), (11,15)], accent)
    draw.rectangle((14, 13, 15, 15), '#ffffff')
    bit.draw_text(item, 28, 8, text, (255, 250, 225), scale=2)
    return item


def spark(kind, gold, accent):
    image = Image.new('RGBA', (13,13))
    d = ImageDraw.Draw(image)
    if kind in ('beat','note'):
        d.ellipse((1,8,6,11), gold)
        d.line((6,10,6,2,10,4,10,6), accent, 2)
        if kind == 'beat':
            d.rectangle((8,7,11,9), gold)
    elif kind == 'petal':
        d.polygon([(1,3),(4,2),(6,4),(8,2),(11,3),(11,6),(6,11),(1,6)], '#ff6188')
        d.line((2,4,4,3), '#fff8eb', 2)
    elif kind == 'coin':
        d.ellipse((3,1,10,11), gold, '#733a14')
        d.ellipse((5,3,8,9), accent)
    elif kind in ('leaf', 'feather'):
        d.polygon([(1,11),(4,4),(11,1),(10,5),(7,6),(9,6),(6,9)], '#ffffed' if kind=='feather' else gold)
        d.line((1,11,9,3), accent)
    elif kind == 'bolt':
        d.polygon([(6,1),(11,1),(7,5),(10,5),(2,12),(5,7),(2,7)], gold)
    elif kind == 'diamond':
        d.polygon([(6,0),(11,6),(6,12),(1,6)], outline=accent)
        d.polygon([(6,3),(9,6),(6,9),(3,6)], gold)
    else:
        if kind == 'snow':
            d.line((3,3,9,9), '#b8dfff')
            d.line((3,9,9,3), '#b8dfff')
        d.line((6,1,6,11), '#fefaff')
        d.line((2,6,10,6), '#fefaff')
        d.rectangle((5,5,7,7), '#fefaff' if kind=='snow' else gold)
    return image


def decorate(ink, gold, accent):
    border = Image.new('RGBA', (450,150))
    d = ImageDraw.Draw(border)
    d.rectangle((0,0,449,149), outline=ink, width=3)
    d.rectangle((1,1,448,148), outline=mix(ink, gold, .7))
    for x, hx in [(0,1),(449,-1)]:
        for y, hy in [(0,1),(149,-1)]:
            d.line((x, y+hy*13, x, y, x+hx*23, y), gold, 3)
            d.line((x+hx*2,y+hy*7,x+hx*7,y+hy*2), ink, 3)
            d.line((x+hx*2,y+hy*7,x+hx*7,y+hy*2), gold)
            d.point((x+hx*2,y+hy*2), accent)
    return border


def build(key):
    source, ink, gold, accent, road, effect, tones = THEMES[key]
    atlas = Image.new('RGBA', (896, 702))
    atlas.paste(landscape(key, source, tones))
    atlas.paste(ground(road, ink, gold, accent), (0, 504))
    atlas.paste(decorate(ink, gold, accent), (0, 552))
    for row, text in enumerate(ZONES):
        atlas.paste(badge(text, ink, gold, accent), (450, 552+30*row))
    for i in range(2):
        atlas.paste(gate(accent, gold, ink, bool(i)), (670+100*i, 552))
    atlas.paste(spark(effect, gold, accent), (670, 680))
    atlas.paste(spark('star', gold, accent), (690, 680))
    # Reserve the last palette entry for cutouts so the full set is small on disk.
    packed = atlas.convert('RGB').quantize(255, dither=Image.Dither.NONE)
    packed.putpalette((packed.getpalette() + [0]*768)[:768])
    packed.paste(255, mask=atlas.getchannel('A').point(lambda a: 255 if a==0 else 0))
    packed.save(OUT / (key + '.png'), transparency=255)


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    with Image.open(SOURCE / 'rider.png') as courier:
        rider_sheet(courier).save(OUT / 'courier.png')
    for name in THEMES:
        build(name)
