def gate(accent, gold, shadow, opened):
    """The two 100x124 Jeuno gate cels share the same towers and vaulted entrance."""
    from PIL import Image, ImageColor, ImageDraw, ImageOps

    def mix(a, b, t):
        a, b = (ImageColor.getrgb(c) if isinstance(c, str) else c for c in (a, b))
        return tuple(round(x + (y - x) * t) for x, y in zip(a, b))

    ink = mix(shadow, '#110a2a', .69)
    deep = mix(shadow, '#392869', .74)
    dim = mix(shadow, '#62589c', .88)
    rock, lit, ice = '#857cc1', '#bdb1ed', '#fbf1ff'
    brass, amber, sun = '#844533', mix(gold, '#ffac3b', .63), '#fff6bb'
    cloth, glint = mix(accent, ink, .45), mix(accent, ice, .54)
    image = Image.new('RGBA', (100, 124))
    draw = ImageDraw.Draw(image)

    def box(x, y, r, b, c):
        draw.rectangle((x, y, r, b), c)

    def poly(c, *points):
        draw.polygon(points, fill=c)

    def line(c, *points):
        draw.line(points, fill=c)

    def gem(x, y, w, h, c):
        poly(c, (x, y - h), (x + w, y), (x, y + h), (x - w, y))

    # Build the left half including the portal. The lowest row stays clear under the arch.
    box(10, 44, 49, 122, ink)
    box(15, 45, 49, 121, dim)
    for x in range(22, 50, 9):
        box(x, 38, x + 6, 47, ink)
        box(x + 1, 39, x + 5, 45, rock)
        box(x, 39, x + 6, 39, ice)
        box(x + 1, 41, x + 1, 45, lit)
        box(x + 5, 41, x + 5, 45, dim)
        box(x + 2, 41, x + 4, 41, deep)
    box(17, 46, 49, 49, deep)
    box(17, 46, 49, 46, lit)
    box(17, 48, 49, 48, gold)
    for y in range(51, 119, 5):
        box(17, y, 49, y, deep)
        for x in range(19 + (y % 2) * 5, 50, 10):
            box(x, y, x, y + 4, deep)
            box(x + 1, y + 1, x + 7, y + 1, rock)
    # Nested stone voussoirs around a pointed arch.
    def arch(left, top, c):
        poly(c, (left, 123), (left, top + 26), (left + 1, top + 20), (left + 4, top + 14),
             (left + 9, top + 8), (left + 15, top + 4), (49, top), (49, 123))

    for x, y, c in ((17, 49, ink), (18, 50, ice), (19, 52, rock), (21, 55, dim), (22, 56, deep),
                    (23, 57, gold), (24, 58, brass), (25, 59, ink), (27, 61, dim), (28, 62, deep),
                    (29, 64, ink)):
        arch(x, y, c)
    for x, y, u, v in [(32, 54, 35, 59), (25, 58, 29, 63), (21, 64, 25, 68), (19, 70, 23, 73)]:
        line(deep, (x, y), (u, v))
        line(lit, (x - 1, y + 1), (u - 1, v))
    if opened:
        for i, color in enumerate((amber, gold, '#ffcf62', '#ffe481', sun, '#ffffea')):
            arch(30 + i * 2, 65 + i * 3, color)
        poly('#fffced', (35, 88), (49, 75), (49, 123), (30, 123))
        poly('#ffe587', (30, 123), (30, 110), (48, 88))
        poly('#fff4a6', (30, 99), (30, 92), (42, 83))
        poly(ice, (32, 121), (46, 98), (42, 121))
        box(30, 121, 49, 123, '#ffffea')
        for x, y in ((32, 88), (36, 81), (41, 78), (33, 107), (44, 73)):
            gem(x, y, 1, 2, 'white')
    else:
        # Shut iron lattice. A few low-lit windows are visible through the bars.
        arch(30, 65, '#2b1736')
        for x, y in ((33, 83), (39, 76), (45, 70)):
            for j in range(86, 118, 8):
                box(x, j + 3, x + 3, j + 7, '#48223c')
                if (x + j) % 7 in (0, 1, 3):
                    box(x + 1, j + 4, x + 2, j + 7, brass)
                    box(x + 1, j + 5, x + 2, j + 7, amber)
            box(x - 3, y, x - 1, 119, ink)
            box(x - 3, y, x - 3, 117, dim)
            poly(dim, (x - 3, 117), (x - 1, 117), (x - 2, 121))
        for x, y in ((36, 78), (30, 86), (30, 94), (30, 102), (30, 110), (30, 118)):
            box(x, y, 49, y + 2, ink)
            box(x, y, 49, y, dim)
            for j in range(x, 49, 6):
                box(j, y, j, y, lit)
        box(48, 68, 49, 123, ink)
        box(48, 69, 48, 119, rock)
        gem(49, 99, 7, 9, ink)
        gem(49, 99, 6, 8, amber)
        gem(49, 99, 5, 7, brass)
        gem(49, 99, 4, 6, deep)
        gem(49, 98, 2, 3, gold)
        box(48, 99, 49, 102, gold)

    # Buttresses, lower steps, coloured silk and lanterns.
    box(2, 49, 20, 119, ink)
    for x, r, c in ((3, 5, lit), (6, 12, rock), (13, 16, dim), (17, 19, deep)):
        box(x, 47, r, 117, c)
    for y in range(57, 114, 6):
        box(3, y, 19, y, dim)
        box(3, y + 1, 6, y + 1, ice)
        box(11, y + 1, 15, y + 1, rock)
        box(16, y, 19, y, ink)
    for x, y, r in ((2, 109, 21), (1, 114, 23), (0, 119, 25)):
        box(x, y, r, y + 4, ink)
        box(x + 1, y + 1, r - 1, y + 3, deep)
        box(x + 1, y + 1, r - 1, y + 1, rock)
        box(x + 1, y + 1, x + 7, y + 1, lit)
        box(x + 1, y + 2, x + 3, y + 3, dim)
    poly(ink, (5, 62), (17, 62), (17, 97), (11, 105), (5, 97))
    poly(gold, (6, 62), (16, 62), (16, 96), (11, 102), (6, 96))
    poly(cloth, (7, 62), (15, 62), (15, 95), (11, 100), (7, 95))
    poly(accent, (7, 62), (12, 62), (12, 93), (10, 97), (7, 94))
    box(7, 67, 7, 93, glint)
    gem(11, 81, 4, 8, cloth)
    gem(11, 81, 3, 7, sun)
    gem(11, 81, 2, 4, cloth)
    gem(11, 81, 1, 2, gold)
    gem(11, 92, 1, 2, gold)
    box(1, 60, 21, 64, ink)
    box(2, 61, 20, 62, brass)
    box(2, 61, 20, 61, gold)
    box(1, 60, 9, 60, sun)
    for y in (80, 113):
        box(19, y, 27, y + 4, ink)
        box(20, y + 1, 26, y + 1, lit)
        box(20, y + 2, 25, y + 2, dim)
    box(21, 89, 25, 105, ink)
    box(20, 93, 26, 101, ink)
    gem(23, 96, 4, 9, ink)
    gem(23, 96, 3, 7, amber)
    box(20, 93, 26, 93, brass)
    box(20, 100, 26, 100, brass)
    box(21, 94, 25, 99, gold)
    box(22, 94, 24, 98, sun)
    box(23, 94, 23, 97, ice)
    box(22, 90, 24, 90, sun)

    # High spires with stepped slate eaves and glowing lancet windows.
    box(2, 32, 20, 55, ink)
    for x, r, c in ((3, 5, lit), (6, 12, rock), (13, 16, dim), (17, 19, deep)):
        box(x, 35, r, 54, c)
    for x in (6, 11, 16):
        poly(ink, (x - 2, 51), (x - 2, 42), (x, 39), (x + 2, 42), (x + 2, 51))
        box(x - 1, 43, x + 1, 49, amber)
        box(x, 42, x, 47, sun)
        box(x - 1, 50, x + 1, 50, brass)
    for y in (34, 52):
        box(0, y, 22, y + 4, ink)
        box(1, y + 1, 21, y + 3, deep)
        box(1, y + 1, 21, y + 1, lit)
        box(1, y + 1, 10, y + 1, ice)
        box(1, y + 2, 9, y + 3, dim)
        box(1, y + 3, 3, y + 4, rock)
    for x, y in ((3, 55), (11, 55), (19, 55)):
        gem(x, y, 2, 3, ink)
        gem(x, y, 1, 2, gold)
    poly(ink, (0, 34), (6, 22), (11, 5), (16, 22), (22, 34))
    poly(deep, (2, 33), (7, 22), (11, 9), (15, 23), (20, 33))
    poly(cloth, (3, 32), (11, 10), (14, 32))
    poly(accent, (3, 32), (11, 10), (9, 32))
    line(glint, (4, 30), (7, 23), (10, 15))
    for y, x in ((19, 8), (25, 6), (32, 2)):
        line(ink, (x, y), (11, y - 2), (22 - x, y))
        line(amber, (x, y + 1), (11, y - 1), (22 - x, y + 1))
        line(sun, (x, y + 1), (11, y - 1))
    gem(11, 5, 3, 5, ink)
    gem(11, 5, 2, 5, amber)
    gem(11, 4, 1, 3, sun)
    line(sun, (7, 5), (15, 5))

    # A gilded keystone with a faceted crystal.
    poly(ink, (33, 47), (40, 41), (49, 29), (49, 66), (43, 58))
    poly(gold, (35, 47), (41, 42), (49, 32), (49, 63), (43, 56))
    poly(deep, (38, 47), (42, 43), (49, 35), (49, 60), (44, 55))
    poly(glint, (43, 47), (49, 38), (49, 56))
    poly(accent, (43, 47), (49, 48), (49, 56))
    line(ice, (43, 47), (49, 38))
    line(sun, (38, 45), (48, 34))
    gem(49, 29, 2, 6, gold)
    gem(49, 29, 1, 4, sun)
    image.paste(ImageOps.mirror(image.crop((0, 0, 50, 124))), (50, 0))
    return image
