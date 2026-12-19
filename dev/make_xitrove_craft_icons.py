"""XITrove's craft pictures in the style of the menu bar's: 32x32 pixels, lit from the upper left, gold trim, a tinted dark
outline, a glint. Drawn 8x larger and averaged down. usage: make_xitrove_craft_icons.py <out folder>"""
import math, os, sys
from PIL import Image, ImageChops, ImageDraw, ImageFilter
OUT = sys.argv[1]
K, N = 8, 32
GH, G, GD, GX = "fff2a6", "ffc547", "cf8a2c", "7d4b1c"      # gold: light, plain, dark, deepest
h = lambda c: tuple(bytes.fromhex(c)) + (255,)


Z, M = .875, 16      # everything a little smaller, around the middle
ux = lambda v: (M + (v - M) * Z) * K


class Pic:
    def __init__(s, edge):
        s.edge, s.glints, s.layers = edge, [], []
        s.new()

    def new(s):   # a new part: it gets a dark seam against what lies under it
        s.im = Image.new("RGBA", (N * K, N * K))
        s.d = ImageDraw.Draw(s.im)
        s.d.fontmode = "1"
        s.layers.append(s.im)

    def poly(s, c, *p):
        s.d.polygon([(ux(x), ux(y)) for x, y in p], fill=h(c))

    def rect(s, c, x0, y0, x1, y1):
        s.d.rectangle((ux(x0), ux(y0), ux(x1) - 1, ux(y1) - 1), fill=h(c))

    def oval(s, c, x0, y0, x1, y1):
        s.d.ellipse((ux(x0), ux(y0), ux(x1) - 1, ux(y1) - 1), fill=h(c))

    def line(s, c, w, *p):
        s.d.line([(ux(x), ux(y)) for x, y in p], fill=h(c), width=max(K, int(w * Z * K)), joint="curve")

    def glint(s, x, y, r):
        s.glints.append((round(M + (x - M) * Z), round(M + (y - M) * Z), r))

    def done(s):
        dark = h(s.edge)
        base = {}
        for im in s.layers:
            px, part = im.load(), {}
            for y in range(N):
                for x in range(N):
                    n = {}
                    for j in range(K):
                        for i in range(K):
                            c = px[x * K + i, y * K + j]
                            n[c] = n.get(c, 0) + 1
                    clear = sum(v for c, v in n.items() if not c[3])
                    if clear <= K * K // 2:
                        part[x, y] = max((v, c) for c, v in n.items() if c[3])[1]
            for (x, y) in part:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    q = (x + dx, y + dy)
                    if q in base and q not in part:
                        o = base[q]
                        base[q] = tuple((p + 2 * e) // 3 for p, e in zip(o[:3], dark[:3])) + (255,)
            base.update(part)
        out = Image.new("RGBA", (N, N))
        ring = lambda cells, diag: {(x + dx, y + dy) for x, y in cells for dx in (-1, 0, 1) for dy in (-1, 0, 1) if diag or not (dx and dy)}
        one = ring(base, True)
        two = ring(one, False)
        three = ring(two, False)
        for cells, al in ((three, 45), (two, 150), (one, 255)):
            for x, y in cells:
                if 0 <= x < N and 0 <= y < N:
                    out.putpixel((x, y), dark[:3] + (al,))
        for (x, y), c in base.items():
            out.putpixel((x, y), c)
        star = (255, 252, 224)
        for x, y, r in s.glints:
            for dx in range(-r, r + 1):
                for dy in range(-r, r + 1):
                    d = abs(dx) + abs(dy)
                    if dx and dy and d > 2:
                        continue
                    if 0 <= x + dx < N and 0 <= y + dy < N:
                        c = star if not (dx and dy) and d < r else (255, 226, 140)
                        out.putpixel((x + dx, y + dy), c + (255,))
        return out


def crystals():
    p = Pic("0d2238")
    for x, y, w, b, c in ((9.5, 15, 3.5, 27, ("a6ecff", "4aa8e0", "245f9e")), (22.5, 16, 3.5, 27, ("7fd6f5", "3a90cc", "1d4f88"))):
        p.poly(c[0], (x, y - 4), (x - w, y), (x - w, b - 3), (x, b)); p.poly(c[2], (x, y - 4), (x + w, y), (x + w, b - 3), (x, b))
        p.poly(c[1], (x, y - 4), (x - 1, y), (x - 1, b - 3), (x, b), (x + 1.5, b - 3), (x + 1.5, y))
    p.new(); p.poly("c9f6ff", (16, 2), (10, 9), (10, 23), (13, 25), (13, 10)); p.poly("62c6f2", (16, 2), (13, 10), (13, 25), (16, 29), (19, 25), (19, 10))
    p.poly("2c74bb", (16, 2), (19, 10), (19, 25), (16, 29), (22, 23), (22, 9)); p.poly("9be6fb", (16, 4), (14, 10), (14, 18), (16, 18), (17, 10))
    p.poly("1f5797", (19, 25), (16, 29), (22, 23)); p.rect("ffffff", 11, 10, 12, 17)
    p.glint(22, 6, 3)
    return p


def woodworking():
    p = Pic("2a160c")
    p.poly("2f7a35", (15, 10), (17, 4), (25, 2), (24, 8), (19, 11)); p.poly("7ed35c", (16, 9), (18, 4.5), (25, 2), (20, 7)); p.line("d5f7a0", .7, (17, 9), (23, 3.5))
    p.new(); p.oval("6a3d1e", 2, 10, 12, 28); p.rect("a9683a", 7, 10, 22, 28); p.rect("cf8c53", 7, 11, 22, 14); p.rect("e6ad74", 7, 12, 20, 13)
    p.rect("8a5029", 6, 20, 22, 24); p.rect("6a3d1e", 6, 24, 22, 28); p.oval("a9683a", 2, 11, 12, 25)
    p.rect("8a5029", 4, 17, 10, 18); p.rect("8a5029", 9, 21, 14, 22); p.rect("6a3d1e", 13, 16, 18, 17)
    for x in (5, 14):
        p.new()
        p.rect(GD, x, 10, x + 3, 28); p.rect(G, x, 10, x + 2, 24); p.rect(GH, x, 10, x + 2, 14); p.rect(GX, x, 26, x + 3, 28)
    p.new(); p.oval("8a5029", 17, 10, 30, 28); p.oval("f4d7a0", 18, 11, 29, 27); p.oval("d3a363", 20, 14, 27.5, 24.5); p.oval("f4d7a0", 21, 15, 26.5, 23); p.oval("b98145", 22.5, 17.5, 25.5, 21)
    p.glint(8, 11, 2)
    return p


def smithing():
    p = Pic("171a2b")
    p.poly("8b96ab", (1, 11), (8, 10), (8, 17)); p.rect("9aa6bb", 7, 10, 29, 17); p.rect("eef4fb", 2, 10, 29, 12); p.rect("c6d0df", 5, 12, 29, 14); p.rect("6d788f", 8, 15, 29, 17)
    p.poly("7f8aa1", (10, 17), (26, 17), (21, 20), (21, 23), (13, 23), (13, 20)); p.poly("aab5c8", (10, 17), (14, 17), (16, 20), (16, 23), (13, 23), (13, 20)); p.poly("525c73", (26, 17), (22, 17), (19, 20), (19, 23), (21, 23), (21, 20))
    p.poly("8b96ab", (12, 23), (22, 23), (27, 26), (27, 29), (7, 29), (7, 26)); p.poly("c6d0df", (12, 23), (16, 23), (14, 26), (7, 26)); p.new(); p.rect(GD, 7, 27, 27, 29); p.rect(G, 7, 26.5, 22, 28); p.rect(GH, 7, 26.5, 15, 27.5)
    p.new(); p.poly("ffb03b", (11, 10), (13, 5), (24, 5), (26, 10)); p.poly("fff0a0", (13, 5), (24, 5), (23, 7.5), (12.5, 7.5)); p.poly("f0622d", (20, 10), (24, 5), (26, 10))
    p.glint(13, 5, 3)
    return p


def goldsmithing():
    p = Pic("33170c")
    p.oval(GD, 5, 11, 27, 31); p.oval(G, 5, 11, 26, 30); p.oval(GX, 9, 15, 23.5, 28); p.oval(GD, 10, 16, 24, 28.5)
    p.d.ellipse((ux(10), ux(16), ux(22.5), ux(27)), fill=(0, 0, 0, 0))
    p.line(GH, 1.6, (6.6, 23), (6.3, 20), (7.4, 16.5), (9.5, 14)); p.line(GX, 1.2, (25.8, 23), (24, 27), (20, 29.8))
    p.poly(GD, (9, 8), (23, 8), (20, 16), (12, 16)); p.poly(GH, (9, 8), (12, 16), (14, 16), (11, 8))
    p.new(); p.poly("ff6f9f", (12, 2), (20, 2), (24, 7), (16, 14), (8, 7)); p.poly("ffc4d9", (12, 2), (16, 2), (12.5, 7), (8, 7)); p.poly("ff94b8", (16, 2), (20, 2), (19.5, 7), (12.5, 7))
    p.poly("d8336f", (20, 2), (24, 7), (19.5, 7)); p.poly("e84a82", (12.5, 7), (19.5, 7), (16, 14)); p.poly("a11e53", (19.5, 7), (24, 7), (16, 14)); p.poly("ff88b0", (8, 7), (12.5, 7), (16, 14))
    p.glint(22, 4, 3)
    return p


def clothcraft():
    p = Pic("20102f")
    p.rect("7b3fb4", 8, 7, 23, 26)
    for y in range(7, 26, 3):
        p.poly("a866e0", (7, y + 1), (24, y), (24, y + 2), (7, y + 3)); p.poly("dcaaff", (7, y + 1), (14, y + .6), (14, y + 2.4), (7, y + 3)); p.poly("8a49c6", (20, y + .2), (24, y), (24, y + 2), (20, y + 2.2))
    for y in (3, 25):
        p.new()
        p.rect(GD, 5, y, 26, y + 4); p.rect(G, 5, y, 22, y + 3); p.rect(GH, 5, y, 25, y + 1.2); p.rect(GX, 6, y + 3, 26, y + 4)
    p.new(); p.line("8a49c6", 1.6, (22, 22), (27, 20), (29, 23), (27, 27), (29, 30)); p.line("dcaaff", .8, (22, 21.7), (27, 19.8), (28.6, 22.5))
    p.new(); p.line("8b96ab", 1.8, (28, 3), (17, 20)); p.line("f4f9ff", 1.1, (27.6, 2.8), (16.8, 19.6)); p.rect("3a3350", 26.3, 4.4, 27.3, 5.8)
    p.glint(8, 4, 3)
    return p


def leathercraft():
    p = Pic("2a140a")
    p.poly("a8602f", (8, 6), (20, 6), (20, 16), (28, 20), (29, 25), (7, 25)); p.poly("d58b4e", (8, 6), (12, 6), (12, 18), (17, 22), (7, 25)); p.poly("edb27a", (8.5, 8), (10.5, 8), (10.5, 17), (8.5, 19))
    p.poly("7c421d", (17, 6), (20, 6), (20, 16), (28, 20), (29, 25), (22, 25), (21, 20), (17, 17)); p.poly("c47a41", (19, 17), (21, 17), (27, 20.5), (24, 21))
    p.new(); p.rect("4a2611", 6, 25, 30, 29); p.rect("6e3d1d", 6, 25, 29, 26.5); p.rect("2a140a", 14, 27.5, 18, 29)
    p.new(); p.rect("e2bb84", 6, 3, 22, 8); p.rect("fff0cf", 6, 3, 18, 5); p.rect("b98a55", 6, 7, 22, 8.3); p.rect("b98a55", 19, 4, 22, 8)
    p.new(); p.rect(GX, 7, 13, 20, 16.5); p.rect(G, 7, 13, 20, 15.5); p.rect(GH, 7, 13, 14, 14); p.rect(GD, 16, 13, 20, 16)
    p.new(); p.rect(GX, 11, 11.5, 17, 18); p.rect(GH, 11, 11.5, 16, 17); p.rect("7c421d", 12.5, 13, 14.7, 15.5)
    p.glint(8, 4, 2)
    return p


def bonecraft():
    p = Pic("2b2014")
    a, b = (9, 23), (23, 9)
    for c, w, o in (("a98f62", 7, .8), ("f3e7c8", 6, 0)):
        p.line(c, w, (a[0] + o, a[1] + o), (b[0] + o, b[1] + o))
        for x, y in ((6, 20), (12, 26), (20, 6), (26, 12)):
            p.oval(c, x - 4 + o, y - 4 + o, x + 4 + o, y + 4 + o)
    p.line("fffdf2", 2, (9, 20.5), (21, 8.5)); p.oval("fffdf2", 3.5, 17.5, 7, 21); p.oval("fffdf2", 17.5, 3.5, 21, 7); p.line("cdb88a", 1.4, (12, 24.5), (24.5, 12)); p.oval("cdb88a", 11.5, 26, 14.5, 29); p.oval("cdb88a", 26, 11.5, 29, 14.5)
    p.new(); p.line(GX, 5.4, (12.6, 12.6), (19.6, 19.6)); p.line(G, 4, (12.4, 12.4), (19, 19)); p.line(GH, 4, (12.4, 12.4), (14.6, 14.6)); p.line(GD, 4, (17.4, 17.4), (19.2, 19.2)); p.oval("e23b4e", 14.4, 14.4, 17.8, 17.8); p.oval("ffb0b4", 14.8, 14.8, 16.2, 16.2)
    p.glint(27, 5, 3)
    return p


def alchemy():
    p = Pic("0c2422")
    p.oval("b9dbe8", 4, 11, 28, 31); p.rect("b9dbe8", 12, 7, 20, 14); p.oval("5b8a9c", 6, 13, 28, 31); p.oval("dff5fb", 4.5, 11.5, 25, 29); p.oval("2c5b60", 6, 13, 26, 29)
    p.rect("dff5fb", 12, 7, 14, 15); p.rect("8fbccb", 14, 7, 18, 15); p.rect("5b8a9c", 18, 7, 20, 15)
    liquid = Image.new("L", p.im.size); ImageDraw.Draw(liquid).ellipse((ux(6.5), ux(13.5), ux(25.5), ux(28.5)), fill=255); ImageDraw.Draw(liquid).rectangle((0, 0, N * K, ux(18)), fill=0)
    fill = Image.new("RGBA", p.im.size, h("3fc06a")); q = ImageDraw.Draw(fill)
    q.ellipse((ux(15), ux(12), ux(34), ux(34)), fill=h("238a4d")); q.ellipse((ux(5), ux(15), ux(20), ux(27)), fill=h("6fe58c")); q.rectangle((0, ux(18), N * K, ux(19.4)), fill=h("d4ffcf"))
    p.im.paste(fill, (0, 0), liquid)
    p.oval("eaffdf", 10, 21, 12.2, 23.2); p.oval("d4ffcf", 15, 23, 18, 26); p.oval("a6f7b0", 20, 20.5, 22, 22.5); p.oval("ffffff", 7.3, 17, 9.3, 22)
    p.new(); p.rect(GD, 11, 8.5, 21, 11.5); p.rect(G, 11, 8.5, 18, 11); p.rect(GH, 11, 8.5, 15, 9.8)
    p.new(); p.rect("8a5029", 12, 2, 20, 7.5); p.rect("c98a52", 12, 2, 17, 7.5); p.rect("efc08a", 12, 2, 15, 4.5)
    p.glint(22, 15, 3)
    return p


def cooking():
    p = Pic("2c0f10")
    for x0, x1, c in ((1, 8, G), (24, 31, GD)):
        p.rect(c, x0, 14, x1, 20); p.rect("2c0f10", x0 + 2, 16, x1 - 2, 18.4)
    p.rect(GH, 1, 14, 7, 15.2)
    p.new(); p.poly("d8402f", (4, 13), (28, 13), (28, 22), (24, 29), (8, 29), (4, 22)); p.poly("ff7d5c", (4, 13), (12, 13), (12, 26), (9, 28), (4, 22)); p.poly("ffb79b", (6, 16), (8, 16), (8, 23), (6, 21)); p.poly("8d1f27", (22, 13), (28, 13), (28, 22), (24, 29), (19, 29), (22, 24))
    p.new(); p.rect(GD, 3, 12, 29, 15); p.rect(G, 3, 12, 24, 14.4); p.rect(GH, 3, 12, 16, 13.2); p.rect(GD, 9, 27.5, 23, 29.2); p.rect(G, 9, 27.5, 17, 28.6)
    p.new(); p.poly("a9b6ca", (5, 12), (8, 7), (24, 7), (27, 12)); p.poly("f1f7fd", (5, 12), (8, 7), (14, 7), (12, 12)); p.poly("6f7c95", (21, 7), (24, 7), (27, 12), (22, 12))
    p.new(); p.oval(GD, 12.5, 2.5, 19.5, 8); p.oval(G, 12.5, 2.5, 18, 7); p.oval(GH, 13.4, 3, 16, 5)
    p.glint(25, 7, 3)
    return p


ALL = [crystals, woodworking, smithing, goldsmithing, clothcraft, leathercraft, bonecraft, alchemy, cooking]
os.makedirs(OUT, exist_ok=True)
pics = []
for f in ALL:
    im = f().done()
    im.resize((64, 64), Image.NEAREST).save(os.path.join(OUT, f.__name__ + ".png"))
    pics.append(im)
print(len(pics), "pictures")
