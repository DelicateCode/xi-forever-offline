"""(2026-11-30, J's VSR launcher release) The three VSR launcher themes: only offered while the vanasync add-on is switched on
(the user); VSR Remix, made from them, is offered to everyone, each with its song credited in music.json, its banners in assets\\press, and the song a VanaSync album track too.
A PC that had picked one wears the standard look again once VanaSync is off. Runs without a screen: tkinter is stood in for.
    python dev/launcher-tests/test_vsr_themes.py"""
import json
import os
import sys
import tempfile
import types
import unittest

KIT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, KIT)
if "tkinter" not in sys.modules:                      # launcher_theme only needs the names to exist
    tk = types.ModuleType("tkinter")
    tk.PhotoImage = type("PhotoImage", (), {})
    tk.Canvas = type("Canvas", (), {})
    tk.messagebox = types.ModuleType("tkinter.messagebox")
    sys.modules["tkinter"], sys.modules["tkinter.messagebox"] = tk, tk.messagebox
import launcher_theme as theme  # noqa: E402

PRESS = os.path.join(KIT, "assets", "press")
VSR = ("vsr_original", "vsr_after_dark", "vsr_underground")


class KitTest(unittest.TestCase):
    def test_each_vsr_theme_needs_vanasync_and_has_a_credited_song_and_banners(self):
        with open(os.path.join(PRESS, "music.json"), encoding="utf-8-sig") as f:
            songs = json.load(f)["songs"]
        names = os.listdir(PRESS)
        for key in VSR:
            with open(os.path.join(PRESS, key + ".json"), encoding="utf-8") as f:
                look = json.load(f)
            self.assertEqual(look["needs_addon"], "vanasync", key)
            self.assertNotIn("standard", look, key)              # never what a PC wears without picking it
            self.assertTrue(os.path.isfile(os.path.join(PRESS, look["sound"])), key)
            self.assertIn(look["sound"], songs, key)
            self.assertEqual(songs[look["sound"]], {"title": "Straight Outta Vana'diel", "by": "J-NULL × NØX"})
            banners = [n for n in names if n.lower().endswith(("__theme-" + key + ".jpg", "__theme-" + key + ".png"))]
            self.assertGreaterEqual(len(banners), 4, key)
            self.assertTrue(all(theme.is_colour(v) for v in look["colours"].values()), key)
        self.assertFalse(any("jeuno" in n.lower() and n.lower().endswith((".mp3", ".wav")) for n in names))

    def test_vsr_remix_is_for_everyone(self):
        """(2026-11-30, the user) one VSR theme every player can pick, with or without VanaSync"""
        with open(os.path.join(PRESS, "vsr_remix.json"), encoding="utf-8") as f:
            look = json.load(f)
        self.assertNotIn("needs_addon", look)
        self.assertNotIn("standard", look)
        # its song: J-NULL's own Chocobo Drift (Instrumental Remix) (the user, 2026-11-30), credited in music.json
        self.assertEqual(look["sound"], "vsr_chocobo_drift_instrumental_remix.mp3")
        self.assertTrue(os.path.isfile(os.path.join(PRESS, look["sound"])))
        with open(os.path.join(PRESS, "music.json"), encoding="utf-8-sig") as f:
            credit = json.load(f)["songs"][look["sound"]]
        self.assertEqual(credit, {"title": "Chocobo Drift (Instrumental Remix)", "by": "J-NULL × NØX"})
        banners = sorted(n for n in os.listdir(PRESS) if n.lower().endswith("__theme-vsr_remix.jpg"))
        self.assertEqual(len(banners), 6)
        self.assertTrue(banners[0].startswith("vsr_00_chocobo_drift"))      # its own song's cover first


class OfferTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.saved = theme.PRESS, theme.config, dict(theme._ADDON_ON)
        self.addCleanup(self.restore)
        theme.PRESS = self.tmp.name
        for name, body in (("vsr_original.json", {"name": "VSR Original", "needs_addon": "vanasync", "colours": {"BG": "#191919"}}),
                           ("plume.json", {"name": "Plume", "standard": True, "colours": {"BG": "#0f2438"}})):
            with open(os.path.join(self.tmp.name, name), "w", encoding="utf-8") as f:
                json.dump(body, f)

    def restore(self):
        theme.PRESS, theme.config = self.saved[0], self.saved[1]
        theme._ADDON_ON.clear()
        theme._ADDON_ON.update(self.saved[2])

    def keys(self):
        return [look["key"] for look in theme.looks()]

    def test_hidden_while_vanasync_is_off_shown_while_on(self):
        theme._ADDON_ON.clear()
        theme._ADDON_ON["vanasync"] = False
        self.assertEqual(self.keys(), ["plume"])
        theme._ADDON_ON["vanasync"] = True
        self.assertEqual(self.keys(), ["plume", "vsr_original"])

    def test_no_ashita_folder_counts_as_off(self):
        theme._ADDON_ON.clear()
        theme.config = lambda: {}
        self.assertFalse(theme.addon_on("vanasync"))

    def test_a_pick_falls_back_to_the_standard_look_once_vanasync_is_off(self):
        theme.config = lambda: {"theme": "vsr_original"}
        theme._ADDON_ON.clear()
        theme._ADDON_ON["vanasync"] = True
        self.assertEqual(theme.load_look()["key"], "vsr_original")
        theme._ADDON_ON["vanasync"] = False
        self.assertEqual(theme.load_look()["key"], "plume")


if __name__ == "__main__":
    unittest.main()
