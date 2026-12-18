"""Graphics choices are kept per PC (2026-12-17, Kiltnodi: one install on an SD card, used in a Steam Machine and a
Steam Deck). graphics-devices.json holds one set per device; graphics.json stays the last saved set.
python dev/launcher-tests/test_graphics_devices.py"""
import json
import os
import shutil
import sys
import tempfile
import unittest

KIT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, KIT)
import launcher_core as core  # noqa: E402


class Devices(unittest.TestCase):
    def setUp(self):
        self.here = tempfile.mkdtemp()
        self.real = core.device_id
        self.on("Steam Machine")

    def tearDown(self):
        core.device_id = self.real
        shutil.rmtree(self.here, ignore_errors=True)

    def on(self, name):
        core.device_id = lambda: name

    def test_nothing_saved_yet_gives_the_defaults(self):
        self.assertEqual(core.load_graphics(self.here), core.GRAPHICS_DEFAULTS)

    def test_each_device_gets_its_own_set_back(self):
        big = dict(core.GRAPHICS_DEFAULTS, screen_w=3840, screen_h=2160, menu_w=3840, menu_h=2160)
        core.save_graphics(self.here, big)
        self.on("Jupiter / steamdeck")                     # the card moves to the Deck
        self.assertEqual(core.load_graphics(self.here)["screen_w"], 3840, "a new PC starts from the last choices")
        small = dict(big, screen_w=1280, screen_h=800, menu_w=1280, menu_h=800)
        core.save_graphics(self.here, small)
        self.assertEqual(core.load_graphics(self.here)["screen_w"], 1280)
        self.on("Steam Machine")                           # and back
        self.assertEqual(core.load_graphics(self.here)["screen_w"], 3840)
        self.assertEqual(core.load_graphics(self.here)["screen_h"], 2160)
        self.on("Jupiter / steamdeck")
        self.assertEqual(core.load_graphics(self.here)["screen_h"], 800)

    def test_the_old_file_is_still_written_and_read(self):
        core.save_graphics(self.here, dict(core.GRAPHICS_DEFAULTS, screen_w=1600, screen_h=900))
        with open(core.graphics_path(self.here), encoding="utf-8") as handle:
            self.assertEqual(json.load(handle)["screen_w"], 1600)
        os.remove(core.graphics_devices_path(self.here))   # an install from before: only graphics.json
        self.assertEqual(core.load_graphics(self.here)["screen_w"], 1600)

    def test_a_broken_devices_file_is_ignored(self):
        core.save_graphics(self.here, dict(core.GRAPHICS_DEFAULTS, screen_w=1600, screen_h=900))
        with open(core.graphics_devices_path(self.here), "w", encoding="utf-8") as handle:
            handle.write("not json")
        self.assertEqual(core.load_graphics(self.here)["screen_w"], 1600)
        core.save_graphics(self.here, dict(core.GRAPHICS_DEFAULTS, screen_w=1024, screen_h=768))
        self.assertEqual(core.load_graphics(self.here)["screen_w"], 1024)

    def test_this_pc_has_a_name(self):
        core.device_id = self.real
        self.assertTrue(core.device_id())


if __name__ == "__main__":
    unittest.main()
