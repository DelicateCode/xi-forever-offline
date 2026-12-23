"""The in-game Weather window (addons-src/weather) without the game:
    python3 dev/weather/test_weather_addon.py
The add-on's own Lua runs under LuaJIT with stand-ins for Ashita and ImGui (weather_window.py). Needs lupa, Pillow and
numpy; the data and pictures must have been built (dev/weather/build_weather_addon.py).
"""
import os
import random
import struct
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
try:
    import weather_window as WW
except Exception as e:                                # pragma: no cover
    WW, WHY = None, e

ADDON = os.path.join(os.path.abspath(os.path.join(HERE, "..", "..")), "addons-src", "weather")
BASE = 1009810800


def ref_tables():
    with open(os.path.join(ADDON, "tables.bin"), "rb") as f:
        raw = f.read()
    n = len(raw) // (2160 * 2)
    return [struct.unpack("<2160H", raw[i * 4320:(i + 1) * 4320]) for i in range(n)]


def ref_odds(table, day, hour=None, town=True):
    """The server's rule, written out again here: 50 / 35 / 15, merged; fog outside towns 2:00-7:00."""
    v = table[day % 2160]
    add = {}
    for w, p in ((v >> 10, 50), ((v >> 5) & 31, 35), (v & 31, 15)):
        add[w] = add.get(w, 0) + p
    if hour is not None and not town and 2 <= hour < 7:
        fog = sum(p for w, p in add.items() if w < 4)
        add = {w: p for w, p in add.items() if w >= 4}
        if fog:
            add[3] = fog
    return sorted(add.items(), key=lambda kv: (-kv[1], kv[0]))


@unittest.skipIf(WW is None, "the stand-ins could not start (lupa, Pillow)")
class WeatherWindow(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.w = WW.Window(self.dir)

    def lua_odds(self, fn, zone_index, day, hour=None):
        zone = self.w.mod.D.zones[zone_index]
        got = fn(zone, day) if hour is None else fn(zone, day, hour)
        return [(int(c.wx), int(c.pct)) for c in got.values()], zone

    def test_odds_match_the_server_rule(self):
        tables = ref_tables()
        rnd = random.Random(5)
        zones = self.w.mod.D.zones
        for _ in range(400):
            zi = rnd.randrange(1, len(zones) + 1)
            day = rnd.randrange(200000, 260000)
            got, zone = self.lua_odds(self.w.mod.oddsFor, zi, day)
            self.assertEqual(got, ref_odds(tables[int(zone.table)], day), (zone.name, day))
            hour = rnd.randrange(0, 24)
            got, zone = self.lua_odds(self.w.mod.oddsAt, zi, day, hour)
            self.assertEqual(got, ref_odds(tables[int(zone.table)], day, hour, bool(zone.town)), (zone.name, day, hour))
            self.assertEqual(sum(p for _, p in got), 100)

    def test_vanadiel_clock(self):
        t = 1_800_000_000
        vc = self.w.mod.vanaClock(t)
        vmin = (t - BASE) / 60 * 25
        self.assertEqual(int(vc.dayNo), int(vmin // 1440))
        self.assertEqual(int(vc.hour), int((vmin % 1440) // 60))
        self.assertEqual(int(vc.weekday), int(vmin // 1440) % 8)

    def test_opens_and_shuts(self):
        self.w.frame()
        self.assertFalse(self.w.has("VANA'DIEL WEATHER"))
        self.assertTrue(self.w.command("/weather"))
        self.w.frame()
        self.assertTrue(self.w.has("VANA'DIEL WEATHER"))
        self.assertTrue(self.w.has("5-day forecast: Windurst"))
        self.assertTrue(self.w.has("Weather hunt"))
        self.assertIn("map.png", self.w.images())
        self.assertIn("icons.png", self.w.images())
        self.assertIn("newsdog.png", self.w.images())
        self.assertTrue(self.w.has("BISCUIT: "))
        self.w.command("/weather hide")
        self.w.frame()
        self.assertFalse(self.w.has("VANA'DIEL WEATHER"))
        self.w.command("/weather show")
        self.w.click_x()
        self.w.frame()
        self.w.frame()
        self.assertFalse(self.w.has("VANA'DIEL WEATHER"))

    def test_other_lines_go_to_the_game(self):
        self.assertFalse(self.w.command("/wave"))
        self.assertFalse(self.w.command("/weatherman"))
        self.assertTrue(self.w.command("/wx"))

    def test_live_weather_from_the_game(self):
        self.w.command("/weather")
        self.w.zone_in(104, 6)                  # Jugner Forest, rain
        self.w.frame()
        self.assertTrue(self.w.has("Here in Jugner Forest: Rain (live)"))
        self.w.weather_change(14)               # thunder
        self.w.frame()
        self.assertTrue(self.w.has("Here in Jugner Forest: Thunder (live)"))
        self.w.zone = 245
        self.w.zone_in(245, 2)                  # Jeuno, clouds
        self.w.frame()
        self.assertTrue(self.w.has("Here in Jeuno: Clouds (live)"))
        # a zone with no forecast still shows what the game says
        self.w.zone_in(196, 3)
        self.w.frame()
        self.assertTrue(self.w.has("Here in Zone 196: Fog (live)"))
        # nonsense is ignored
        self.w.weather_change(99)
        self.w.frame()
        self.assertTrue(self.w.has("Here in Zone 196: Fog (live)"))

    def test_before_any_packet(self):
        self.w.command("/weather")
        self.w.frame()
        self.assertTrue(any(t.startswith("Here in Jugner Forest: likeliest") for t in self.w.texts()))
        self.w.zone = 0
        self.w.frame()
        self.assertTrue(self.w.has("Log in to see the weather where you are."))

    def test_here_command(self):
        self.w.zone_in(104, 14)
        self.w.command("/weather here")
        line = self.w.printed()[-1]
        self.assertIn("Jugner Forest: Thunder now (live); today ", line)

    def test_clicking_a_place_and_the_lists(self):
        self.w.command("/weather")
        self.w.frame()
        self.w.press("Bastok")                       # the area chip
        self.w.press("Konschtat Highlands")          # a place in it
        self.w.frame()
        self.assertTrue(self.w.has("5-day forecast: Konschtat Highlands"))
        self.w.press("Ice")
        self.w.frame()
        texts = self.w.texts()
        # a hunt row opens that place's forecast
        rows = [t for t in texts if t.startswith("Blizzards") or t.startswith("Snow")]
        if rows:
            name_y = self.w.find(rows[0])[1] - 15
            hit = [c for c in self.w.cmds if c[0] == "text" and abs(c[2] - name_y) < 3 and c[4] in {z.name for z in self.w.mod.D.zones.values()}]
            if hit:
                self.w.press(hit[0][4])
                self.w.frame()
                self.assertTrue(self.w.has("5-day forecast: " + hit[0][4]))
        # remembered for next time
        with open(os.path.join(self.dir, "config", "addons", "weather", "settings.txt")) as f:
            saved = f.read()
        self.assertIn("element = 4", saved)

    def test_map_stations_are_clickable(self):
        self.w.command("/weather")
        self.w.frame()
        before = [i for i in self.w.items]
        self.assertGreaterEqual(len(before), 22)
        # the first station (San d'Oria): click its box
        st = self.w.mod.D.stations[1]
        box = [i for i in self.w.items if i[0] == "##wx1"][0]
        self.w.frame(click=(box[1] + 2, box[2] + 2))
        self.w.frame(advance=2.0)
        self.assertTrue(self.w.has("5-day forecast: San d'Oria"))
        self.assertTrue(any(t.startswith("San d'Oria: ") for t in self.w.texts()))
        self.assertEqual(int(st.zone), 230)

    def test_button(self):
        self.w.frame()
        self.assertFalse(self.w.has("Weather"))
        self.w.command("/weather button")
        self.w.frame()
        self.assertTrue(self.w.has("Weather"))
        self.assertFalse(self.w.has("VANA'DIEL WEATHER"))
        self.w.press("Weather")
        self.w.frame()
        self.assertTrue(self.w.has("VANA'DIEL WEATHER"))
        # the window's own chip turns the button off
        self.w.press("Weather button on screen: on")
        self.w.frame()
        self.assertTrue(self.w.has("Weather button on screen: off"))
        # kept across a reload
        w2 = WW.Window(self.dir)
        w2.command("/weather button on")
        w3 = WW.Window(self.dir)
        w3.frame()
        self.assertTrue(w3.has("Weather"))

    def test_sizes(self):
        for size, width in (("1.5", 500), ("2", 620), ("2.5", 760), ("3", 920)):
            w = WW.Window(tempfile.mkdtemp(), width=width)
            w.command("/weather size " + size)
            w.frame()
            img = [c for c in w.cmds if c[0] == "image" and w.textures[c[1]].endswith("map.png")][0]
            self.assertAlmostEqual(img[4] - img[2], 288 * float(size), delta=0.6)
            self.assertFalse(w.printed()[-1:] and "problem" in w.printed()[-1])

    def test_many_frames_no_errors(self):
        self.w.command("/weather button on")
        self.w.command("/weather")
        rnd = random.Random(9)
        labels = ["Fire", "Water", "Earth", "Wind", "Ice", "Lightning", "Light", "Dark", "Double only", "Northlands", "Kuzotz", "Elshimo",
                  "Tavnazia", "Aht Urhgan", "Jeuno", "Windurst"]
        for i in range(600):
            click = None
            r = rnd.random()
            if r < 0.15:
                label = rnd.choice(labels)
                if any(c[0] == "text" and c[4] == label for c in self.w.cmds):
                    c = [c for c in self.w.cmds if c[0] == "text" and c[4] == label][0]
                    click = (c[1] + 3, c[2] + 3)
            elif r < 0.25 and self.w.items:
                it = rnd.choice(self.w.items)
                click = (it[1] + 1, it[2] + 1)
            if rnd.random() < 0.02:
                self.w.weather_change(rnd.randrange(0, 20))
            if rnd.random() < 0.01:
                self.w.zone = rnd.choice([104, 245, 230, 196, 0])
                self.w.zone_in(self.w.zone, rnd.randrange(0, 20))
            self.w.frame(click=click, advance=rnd.choice([0.03, 0.5, 4.0, 60.0, 3456.0]))
        self.assertFalse([p for p in self.w.printed() if "problem" in p])

    def test_report_lines(self):
        z = self.w.mod.D.zones[6]       # Jugner Forest
        line = self.w.mod.report(z, 227462, 12, 3)
        self.assertTrue(line.startswith("Jugner Forest: "))
        self.assertNotIn("kupo", line.lower())

    def test_biscuit_talks_points_and_cheers(self):
        """Compare the rendered UVs and hop heights to the shared samples, including the wand and sign-off."""
        from PIL import Image
        with Image.open(os.path.join(ADDON, "assets", "newsdog.png")) as sheet:
            self.assertEqual(sheet.size, (2048, 1024))
        self.w.command("/weather")
        self.w.frame()
        motion = self.w.lua.eval("dofile")(os.path.join(ADDON, "motion.lua"))
        line = "Biscuit is reporting. " * 6
        spoken = len(line) * motion.typeMs / 1000
        seen = set()
        for clip in ("talk", "point", "hold", "idle", "cheer"):
            jump = self.w.lua.table_from({"text": line, "outro": clip == "cheer"})
            if clip in ("point", "hold"):
                jump.station = 1
            self.w.mod.W.jump = jump
            frames = motion[clip]
            for tick in range(len(frames) + (8 if clip in ("point", "talk") else 0)):
                age = (tick + 0.5) / motion.fps
                if clip not in ("talk", "point"):
                    age += spoken
                jump.at = self.w.time - age
                self.w.frame()
                images = {os.path.basename(self.w.textures[c[1]]): c for c in self.w.cmds if c[0] == "image"}
                dog, chart = images["newsdog.png"], images["map.png"]
                frame = int(dog[6] * 2048 // 256) + 8 * int(dog[7] * 1024 // 320)
                # A long report loops the speaking cycle, never the opening wand flourish.
                pose = frames[tick + 1 if tick < len(frames) else tick + 1 - len(frames) // 2]
                self.assertEqual(frame, pose[1], (clip, tick))
                self.assertAlmostEqual(chart[5] - dog[5], pose[2] * (chart[4] - chart[2]) / 288, places=4)
                seen.add(frame)
        self.assertEqual(seen, set(range(24)))


if __name__ == "__main__":
    unittest.main(verbosity=1)
