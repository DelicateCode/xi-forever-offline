"""Draws assets/crystalboy/cart_pompop.png: the Courier Recollection (Pom Pop), in the shell of the other cartridges
(cart_flappy.png), recoloured ivory, with the red-headband courier holding up a heart bubble at dusk on its label."""
import os
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, '..', '..', 'assets', 'crystalboy')
im = Image.open(os.path.join(ASSETS, 'cart_flappy.png')).convert('RGBA')
px = im.load()
for y in range(32):                            # the shell: its light and shade kept, blue to ivory
    for x in range(32):
        r, g, b, a = px[x, y]
        if a and (y == 22 or not (8 <= x <= 23 and 9 <= y <= 27)):
            k = (r + g + b) / 3
            px[x, y] = (min(255, int(k * 1.30 + 14)), min(255, int(k * 1.18 + 8)), min(255, int(k * 0.92)), a)
K = {'.': (52, 58, 122, 255), ':': (104, 96, 168, 255), '-': (232, 158, 146, 255), '*': (255, 238, 170, 255),
     'r': (226, 40, 82, 255), 'R': (142, 20, 58, 255), 'l': (255, 160, 178, 255),
     'w': (255, 253, 246, 255), 's': (216, 204, 206, 255), 'e': (58, 36, 52, 255), 'n': (236, 84, 104, 255),
     'v': (190, 120, 216, 255)}
LABEL = ("..*..rrrr.....",
         ".....rllrrr..*",
         ".*...rlrrrR...",
         ".....rrrrrR...",
         "...w..rRRR.w..",
         ":::wwwwwwwww::",
         ":v:rrrrrrrrr:v",
         "vvvwewwwwwewvv",
         "-vvwewwnwwewv-",
         "---wwwwnwwww--",
         "----sswwwss---")
for dy, row in enumerate(LABEL):
    for dx, c in enumerate(row):
        px[9 + dx, 10 + dy] = K[c]
im.save(os.path.join(ASSETS, 'cart_pompop.png'))
