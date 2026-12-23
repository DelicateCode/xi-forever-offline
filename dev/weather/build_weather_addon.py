"""Makes the in-game Weather add-on's data and pictures from the XIFO app (2026-11-28).

    python dev/weather/build_weather_addon.py [--app C:\\xifo-app]

Reads   <app>/src/weather/data.ts    the zones' 2160-day weather tables (made from the server's sql/zone_weather.sql
                                     by the app's scripts/make-weather-data.py)
        <app>/src/weather/art.ts     the map's size, the inset and the station spots
        <app>/assets/weather/map.png, icons.png   (drawn 4x by the app's art/make_pixel_weather.py)
Writes  addons-src/weather/tables.bin   every table, one after another: 2160 little-endian uint16 each
        addons-src/weather/data.lua     the zones, the stations, sizes and the pictures' layout
        addons-src/weather/assets/map.png, icons.png   on power-of-two canvases (Direct3D 8 takes them as they are),
                                     the see-through edges of the icons bled so no dark fringe shows when scaled
For Biscuit, run node art/make_biscuit.cjs --kit PATH in xifo-app. Run it again when the app's weather data or art changes. Needs Pillow + numpy.
"""
import base64
import os
import re
import sys

import numpy as np
from PIL import Image

KIT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
OUT = os.path.join(KIT, "addons-src", "weather")
CYCLE = 2160


def pot(n):
    p = 1
    while p < n:
        p *= 2
    return p


def bleed(img):
    """See-through pixels take the colour of an opaque neighbour (alpha stays 0), a few rounds."""
    a = np.array(img.convert("RGBA")).astype(np.int32)
    op = a[:, :, 3] > 0
    for _ in range(4):
        grown = op.copy()
        acc = np.zeros(a.shape[:2] + (3,), np.int32)
        cnt = np.zeros(a.shape[:2], np.int32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            src = np.roll(np.roll(op, dy, 0), dx, 1)
            col = np.roll(np.roll(a[:, :, :3], dy, 0), dx, 1)
            take = src & ~op
            acc[take] += col[take]
            cnt[take] += 1
            grown |= take
        new = grown & ~op
        a[new, :3] = acc[new] // np.maximum(cnt[new], 1)[:, None]
        op = grown
    return Image.fromarray(a.astype(np.uint8), "RGBA")


def on_canvas(img):
    w, h = img.size
    canvas = Image.new("RGBA", (pot(w), pot(h)), (0, 0, 0, 0))
    canvas.paste(img, (0, 0))
    return canvas


def lua_str(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def main(argv):
    app = argv[argv.index("--app") + 1] if "--app" in argv else os.path.join(KIT, "..", "xifo-app")
    data_ts = open(os.path.join(app, "src", "weather", "data.ts"), encoding="utf-8").read()
    art_ts = open(os.path.join(app, "src", "weather", "art.ts"), encoding="utf-8").read()
    tables = re.findall(r"^\s*'([A-Za-z0-9+/=]+)',\s*$", data_ts, re.M)
    raw = b""
    for t in tables:
        b = base64.b64decode(t)
        assert len(b) == CYCLE * 2, "a table is not 2160 days"
        raw += b
    zones = re.findall(r'\{ id: (\d+), name: "([^"]+)", area: "([^"]+)", town: (true|false), table: (\d+) \}', data_ts)
    assert zones and tables, "no weather data in " + app
    stations = re.findall(r"\{ key: '([a-z]+)', zone: (\d+), x: (\d+), y: (\d+) \}", art_ts)
    mw, mh = map(int, re.search(r"MAP_W = (\d+), MAP_H = (\d+)", art_ts).groups())
    icon = int(re.search(r"ICON = (\d+)", art_ts).group(1))
    inset = re.search(r"INSET = \{ x0: (\d+), y0: (\d+), x1: (\d+), y1: (\d+) \}", art_ts).groups()

    os.makedirs(os.path.join(OUT, "assets"), exist_ok=True)
    with open(os.path.join(OUT, "tables.bin"), "wb") as f:
        f.write(raw)
    src = Image.open(os.path.join(app, "assets", "weather", "map.png")).convert("RGBA")
    up = src.width // mw
    m = on_canvas(src)
    m.save(os.path.join(OUT, "assets", "map.png"))
    ic = Image.open(os.path.join(app, "assets", "weather", "icons.png")).convert("RGBA")
    icv = on_canvas(bleed(ic))
    icv.save(os.path.join(OUT, "assets", "icons.png"))

    with open(os.path.join(OUT, "data.lua"), "w", encoding="utf-8", newline="\n") as f:
        f.write("-- Made by dev/weather/build_weather_addon.py from the XIFO app's weather data and art. Do not edit by hand.\n")
        f.write("-- tables.bin: %d tables of %d days, little-endian uint16 (normal << 10 | common << 5 | rare).\n" % (len(tables), CYCLE))
        f.write("return {\n")
        f.write("    cycle = %d, tables = %d,\n" % (CYCLE, len(tables)))
        f.write("    zones = {\n")
        for zid, name, area, town, t in zones:
            f.write("        { id = %s, name = %s, area = %s, town = %s, table = %s },\n" % (zid, lua_str(name), lua_str(area), town, t))
        f.write("    },\n")
        f.write("    map = { w = %d, h = %d, up = %d, texW = %d, texH = %d },\n" % (mw, mh, up, m.width, m.height))
        f.write("    inset = { x0 = %s, y0 = %s, x1 = %s, y1 = %s },\n" % inset)
        f.write("    icon = { grid = %d, w = %d, h = %d, fw = %d, fh = %d, cols = 2, cw = %d, ch = %d, ox = 0, oy = 0 },\n"
                % (icon, icv.width, icv.height, icon * up, icon * up, icon * up, icon * up))
        f.write("    stations = {\n")
        for k, z, x, y in stations:
            f.write("        { key = '%s', zone = %s, x = %s, y = %s },\n" % (k, z, x, y))
        f.write("    },\n}\n")
    print("weather add-on: %d zones, %d tables, %d stations, map %dx%d on %dx%d" % (len(zones), len(tables), len(stations), src.width,
                                                                                 src.height, m.width, m.height))


if __name__ == "__main__":
    main(sys.argv)
