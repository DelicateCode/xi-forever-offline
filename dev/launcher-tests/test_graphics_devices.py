"""Graphics choices are kept per PC (2026-12-17, Kiltnodi: one install on an SD card, used in a Steam Machine and a
Steam Deck). graphics-devices.json holds one set per device; graphics.json stays the last saved set.
python dev/launcher-tests/test_graphics_devices.py"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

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

    def test_auto_survives_an_undock_restart_and_the_old_file(self):
        auto = dict(core.GRAPHICS_DEFAULTS, window_mode=3, screen_w=" ", screen_h="", menu_w="", menu_h="")
        ini = os.path.join(self.here, "test.ini")
        with open(ini, "w", encoding="utf-8") as handle:
            handle.write("[ffxi.registry]\n0001 = 1920\n0002 = 1080\n")
        core.save_graphics(self.here, auto)
        for size in [(1360, 768), (1280, 800)]:
            choices = core.load_graphics(self.here, ini)
            self.assertEqual((choices["screen_w"], choices["screen_h"], choices["menu_w"], choices["menu_h"]), ("",) * 4)
            core.apply_graphics(ini, core.display_graphics(choices, size))
            game = core.read_boot_graphics(ini)
            self.assertEqual((game["screen_w"], game["screen_h"], game["menu_w"], game["menu_h"]), size * 2)
            self.assertEqual(choices["screen_w"], "")
        os.remove(core.graphics_devices_path(self.here))
        self.assertEqual(core.load_graphics(self.here)["screen_w"], "")

    def test_manual_menu_and_partial_or_non_borderless_input(self):
        fields = dict(window_mode=3, screen_w="", screen_h="", menu_w=1024, menu_h=640)
        resolved = core.display_graphics(core.graphics_choices(fields), (1280, 800))
        self.assertEqual((resolved["screen_w"], resolved["screen_h"], resolved["menu_w"], resolved["menu_h"]),
                         (1280, 800, 1024, 640))
        for changes in ({"window_mode": 0}, {"window_mode": 1}, {"screen_w": 1280},
                        {"screen_w": 1360, "screen_h": 768}, {"screen_w": "bad"}):
            case = dict(fields, **changes)
            self.assertEqual(core.graphics_choices(case), core.clean_graphics(case))
        self.assertEqual(core.graphics_choices({"window_mode": 3})["screen_w"], 1920)
        self.assertEqual(core.display_graphics(core.graphics_choices(fields), (0, 0)), core.clean_graphics(fields))

    def test_docking_queries_the_active_output_each_time(self):
        tk = (1280, 800)
        with mock.patch.object(core, "IS_LINUX", True), mock.patch.object(core.subprocess, "run") as run:
            run.return_value.stdout = "DP-1 connected primary 1360x768+0+0\nDP-2 connected 1920x1080+1360+0"
            self.assertEqual(core.borderless_size(tk), (1360, 768))
            run.return_value.stdout = "eDP connected 1280x800+0+0 (normal)"
            self.assertEqual(core.borderless_size((1360, 768)), (1280, 800))
            run.return_value.stdout = "DP-1 disconnected"
            self.assertEqual(core.borderless_size(tk), tk)
            run.side_effect = FileNotFoundError()
            self.assertEqual(core.borderless_size(tk), tk)
            run.side_effect = core.subprocess.TimeoutExpired("xrandr", 0.75)
            self.assertEqual(core.borderless_size(tk), tk)
        with mock.patch.object(core, "IS_LINUX", False), mock.patch.object(core.subprocess, "run") as run:
            self.assertEqual(core.borderless_size(tk), tk)
            run.assert_not_called()

    def test_this_pc_has_a_name(self):
        core.device_id = self.real
        self.assertTrue(core.device_id())


if __name__ == "__main__":
    unittest.main()
