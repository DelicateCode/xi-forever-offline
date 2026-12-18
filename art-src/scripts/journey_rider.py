"""Build the purple Chocobo's twelve stride poses and standing pose for Home."""
from math import atan2, degrees, hypot
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter


def rider_sheet(source):
    # Registration points on the transparent courier illustration. Work at 3x
    # display scale so rotating a small boot never loses its outlines.
    source = source.convert("RGBA")
    scale = 3
    sample = Image.Resampling.LANCZOS
    sheet = Image.new("RGBA", (128 * 4, 120 * 4))

    def cut(box, w, h):
        return source.crop(box).resize((w * scale, h * scale), sample)

    body = cut((130, 2, 1206, 848), 98, 77)
    shin = cut((435, 845, 564, 1015), 11, 20)
    foot = cut((390, 1014, 669, 1114), 23, 9)
    thigh = cut((422, 727, 568, 852), 15, 13)
    # A planted foot travels at road speed (12 px/frame), then folds as
    # the other foot lands. (toe offset, sole height, toe-up angle, hock x)
    stride = [(22, 0, 5, 2), (10, 0, 0, -3), (-2, 0, 0, -9),
              (-14, 0, -5, -15), (-25, 3, -22, -20), (-32, 9, -42, -23),
              (-32, 17, -57, -22), (-23, 22, -60, -18), (-9, 21, -50, -12),
              (6, 16, -29, -3), (19, 10, -4, 4), (26, 5, 10, 6)]
    for frame in range(13):
        idle = frame == 12
        cell = Image.new("RGBA", (128 * scale, 120 * scale))
        bounce = 0 if idle else (2, 4, 3, 0, -3, -2)[frame % 6]

        def place(part, x, y, angle=0, dim=False):
            if angle:
                part = part.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)
            if dim:
                part = ImageEnhance.Brightness(part).enhance(.63)
            cell.alpha_composite(part, (round(x*scale - part.width/2), round(y*scale - part.height/2)))

        for rear in (True, False):
            dx, lift, toe, joint = stride[(frame + 6 * rear) % 12]
            if idle:
                dx, lift, toe, joint = (14, 0, 0, 9) if rear else (-10, 0, 0, -13)
            hip = 71 if rear else 52
            ankle, heel = 61 + dx, 110 - lift
            hock = 61 + joint + (5 if rear else -4)
            hock_y = 86 + bounce - min(7, lift / 3)
            # Broad feathered upper leg behind the saddle and wing.
            pen = ImageDraw.Draw(cell)
            for width, color in [(15, '#170d2c'), (12, '#572075'), (7, '#8439ae')]:
                pen.line((hip*scale, (72+bounce)*scale, hock*scale, hock_y*scale),
                         fill=color, width=width * scale)
            leg = shin.resize((shin.width, round(scale*(hypot(ankle-hock, heel-hock_y)+5))), sample)
            place(leg, (ankle+hock)/2, (heel+hock_y)/2,
                  degrees(atan2(ankle-hock, heel-hock_y)), rear)
            place(foot, ankle + 2, heel + 3, toe, rear)
            place(thigh, hock, hock_y - 3, 0, rear)

        pitch = 0 if idle else (-3, -4, -3, -2, -1, -2)[frame % 6]
        place(body, 63, (46 if not idle else 47) + bounce, pitch)
        cell = cell.resize((128, 120), sample)
        # Silhouette lighting keeps the purple feathers legible at dusk.
        alpha = cell.getchannel('A').point(lambda a: 0 if a < 80 else min(255, a*2))
        cell.putalpha(alpha)
        key = Image.new('RGBA', cell.size, '#fff3ff')
        key.putalpha(alpha.filter(ImageFilter.MaxFilter(3)).point(lambda a: a * .82))
        key.alpha_composite(ImageEnhance.Contrast(cell).enhance(1.09))
        sheet.paste(key, (128 * (frame % 4), 120 * (frame // 4)))
    return sheet
