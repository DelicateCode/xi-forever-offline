"""Offline Valkurm checks. Run python dev/launcher-tests/test_valkurm_theme.py.

Use the real theme picker and banner logic with a disposable config. No window,
audio playback, player configuration, server, or network connection is needed.
"""
import ast
from contextlib import ExitStack
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import tkinter as tk
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from PIL import Image


KIT = Path(__file__).resolve().parents[2]
PRESS = KIT / "assets" / "press"
EVENT = "starlight__until-2026-12-31"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def banner_api():
    # Load just the real image functions. Importing the complete .pyw also
    # initializes dialogs and unrelated game modules.
    path = KIT / "launcher_gui.pyw"
    tree = ast.parse(path.read_text(encoding="utf-8-sig"))
    constants = {"PRESS_ANCHOR", "PRESS_FORMATS", "ONCE_TAG", "UNTIL_TAG", "THEME_TAG"}
    functions = {"fit_picture", "press_anchor", "press_picture", "press_until",
                 "press_limited_on", "press_theme", "press_worn", "press_names"}
    tree.body = [n for n in tree.body if
                 (isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") in constants)
                 or (isinstance(n, ast.FunctionDef) and n.name in functions)]
    module = ModuleType("banner_test")
    module.os = os
    exec(compile(tree, str(path), "exec"), vars(module))
    return module


class Valkurm(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        stack = ExitStack()
        cls.addClassCleanup(stack.close)
        home = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        cls.config = home / "config.json"
        # launcher_theme reads config beside its own file at import time.
        shutil.copyfile(KIT / "launcher_theme.py", home / "launcher_theme.py")
        stack.enter_context(patch.object(sys, "frozen", False, create=True))
        stack.enter_context(patch.object(tk.Misc._options, "xifo_text", True, create=True))
        stack.enter_context(patch.object(tk, "PhotoImage", tk.PhotoImage))
        core = SimpleNamespace(KIT_DIR=str(KIT), ui_fonts=lambda: ("Helvetica", "Courier"))
        stack.enter_context(patch.dict(sys.modules, launcher_core=core))
        for name in list(sys.modules):
            if name.startswith("launcher_") and name != "launcher_core":
                del sys.modules[name]
        cls.theme = load("launcher_theme", home / "launcher_theme.py")
        cls.theme.PRESS = str(PRESS)
        cls.widgets = load("launcher_widgets", KIT / "launcher_widgets.py")
        cls.gui = banner_api()
        cls.names = [p.name for p in PRESS.iterdir()]
        cls.banners = sorted(n for n in cls.names if cls.gui.press_theme(n) == "valkurm")

    def setUp(self):
        self.config.write_text(json.dumps({"theme_music": False, "other": 123}), encoding="utf-8")
        self.day("2027-01-01")

    def day(self, date):
        self.theme.today = self.gui.press_today = lambda: date
        return self.theme.switch_live()

    def pick(self, key):
        rebuild = Mock(side_effect=self.theme.switch_live)
        picker = self.theme.Controls(SimpleNamespace(running=False, rebuild_for_theme=rebuild))
        worn = self.theme.worn()
        picker.set_theme(key)
        self.assertEqual(rebuild.call_count, int(worn != ("" if key == "default" else key)))     # worn already: nothing to redo
        self.assertEqual(self.theme.worn(), "" if key == "default" else key)
        self.assertEqual(self.theme.config()["other"], 123)
        self.assertFalse(self.theme.config()["theme_music"])

    def test_the_standard_look_and_its_song(self):
        # (2026-12-27, Hurami: "make this the new default theme") worn when nothing is picked
        self.assertEqual([t["key"] for t in self.theme.looks() if t.get("standard") is True], ["valkurm"])
        self.assertEqual(self.theme.standard_look()["key"], "valkurm")
        song = self.theme.standard_look()["sound"]
        self.assertTrue((PRESS / song).is_file() and (PRESS / song).with_suffix(".wav").is_file())
        self.assertIn(song, json.loads((PRESS / "music.json").read_text(encoding="utf-8"))["songs"])
        self.config.write_text(json.dumps({"theme": "8bit", "theme_event": EVENT}), encoding="utf-8")
        self.assertEqual(self.day("2027-01-01"), "valkurm")

    def test_everyone_gets_it_once_and_a_later_pick_stays(self):
        # (2026-12-27, Hurami: yes, switch everyone over once, also those who picked another theme)
        self.assertEqual(self.theme.standard_look()["takeover"], "valkurm-2026-12")
        for before in ({"theme": "8bit", "theme_event": EVENT}, {"theme": "default"}, {"limited_look": False}):
            self.config.write_text(json.dumps({"other": 123, "theme_music": False, "theme_takeover": "vows", **before}), encoding="utf-8")
            self.assertEqual(self.day("2026-12-28"), "valkurm")
            self.assertEqual(self.theme.config()["theme_takeover"], "valkurm-2026-12")
        self.pick("8bit")
        self.assertEqual(self.day("2026-12-29"), "8bit")
        self.assertEqual(self.day("2027-01-01"), "8bit")

    def test_discovery_and_live_palette(self):
        self.pick("plume")
        choices = [t for t in self.theme.themes() if t["key"] == "valkurm"]
        self.assertEqual(len(choices), 1)
        look = choices[0]
        self.assertEqual((look["name"], look["file"], look["until"]), ("Valkurm Dunes", "valkurm.json", ""))
        self.assertFalse(any(look.get(k) for k in ("needs_addon",)))
        self.assertEqual(set(look["colours"]), set(self.theme.PALETTE))
        self.assertEqual(look["art"]["folder"], "valkurm-ui")
        plume_bg = self.widgets.BG
        self.pick("valkurm")
        self.assertIs(tk.PhotoImage, self.theme.TintedPhotoImage)
        self.assertNotEqual(self.widgets.BG, plume_bg)
        for name in ("BG", "PANEL", "GOLD", "FG", "DIM"):
            self.assertEqual(getattr(self.widgets, name), look["colours"][name])
        self.pick("default")
        self.assertIs(tk.PhotoImage, self.theme._RealPhotoImage)
        self.pick("plume")
        self.assertEqual(self.widgets.BG, plume_bg)
        self.assertEqual(self.theme.config()["theme"], "plume")
        self.pick("valkurm")                               # the standard look: nothing to keep
        self.assertNotIn("theme", self.theme.config())

    def test_starlight_can_be_picked_and_does_not_turn_itself_on(self):
        # "auto": false in its .json: the new standard look shows at once, not from January
        self.assertEqual(self.day("2026-12-27"), "valkurm")
        self.assertIn("starlight", [t["key"] for t in self.theme.themes()])
        self.pick("starlight")
        self.assertEqual(self.day("2026-12-31"), "starlight")
        self.assertEqual(self.day("2027-01-01"), "valkurm")

    def test_another_limited_time_theme_still_turns_itself_on(self):
        real = self.theme.looks
        def looks():
            found = real()
            for look in found:
                look.pop("auto", None)
            return found
        with patch.object(self.theme, "looks", looks):
            self.assertEqual(self.day("2026-12-27"), "starlight")
            self.assertEqual(self.day("2027-01-01"), "valkurm")
            self.pick("plume")
            self.assertEqual(self.day("2026-12-31"), "starlight")
            self.pick("plume")
            self.assertEqual(self.theme.config()["theme_event"], EVENT)
            self.assertEqual(self.day("2026-12-31"), "plume")
            self.assertEqual(self.day("2027-01-01"), "plume")

    def test_exclusive_banners_in_home_layouts(self):
        self.assertEqual(len(self.banners), 7)
        names = self.names + ["generic.jpg", "event__until-2026-12-31.jpg",
                              "sun__theme-plume.jpg", "moon__theme-starlight.jpg",
                              "skip__once__theme-valkurm.jpg", "old__until-2020-01-01__theme-valkurm.jpg"]
        self.assertEqual({self.gui.press_theme(n) for n in self.gui.press_names(names)}, {"valkurm"})
        self.day("2026-12-27")
        self.pick("starlight")
        self.assertEqual({self.gui.press_theme(n) for n in self.gui.press_names(names)}, {"starlight"})
        self.pick("valkurm")
        self.assertEqual(self.gui.press_names(names), self.banners)
        self.gui.BG = self.widgets.BG
        scenes = set()
        for name in self.banners:
            with self.subTest(name=name):
                self.assertFalse(self.gui.press_until(name))
                # Short Mac, standard, classic and both tall layouts in launcher_pages.prepare.
                for size in ((660, 264), (800, 320), (920, 368), (936, 374), (1056, 422)):
                    self.gui.GALLERY_W, self.gui.GALLERY_H = size
                    with self.gui.press_picture(PRESS / name) as image:
                        self.assertEqual((image.size, image.mode), (size, "RGB"))
                        if size == (800, 320):
                            scenes.add(image.tobytes())
        self.assertEqual(len(scenes), len(self.banners))
        self.day("2027-01-01")                             # the made-up dated banner has had its day
        self.pick("default")
        self.assertTrue(set(self.banners).isdisjoint(self.gui.press_names(names)))
        self.assertIn("generic.jpg", self.gui.press_names(names))

    def test_complete_control_set_and_button_variants(self):
        self.pick("valkurm")
        art = self.theme.LOOK["art"]
        base, target = PRESS / "plume-ui", PRESS / "valkurm-ui"
        expected = {p.name for p in base.glob("*.png")}
        self.assertIn("start_world.png", expected)
        self.assertEqual({p.name for p in target.glob("*.png")}, expected)
        for name in sorted(expected):
            with self.subTest(name=name):
                replacement = self.theme.swapped(KIT / "assets/ui" / name, art)
                self.assertEqual(Path(replacement), target / name)
                with Image.open(base / name) as reference, Image.open(replacement) as picture:
                    picture.load()
                    self.assertEqual((picture.format, picture.size), ("PNG", reference.size))
        for folder, stem in (("play", "play"), ("stop", "stop"), ("dual", "dualbox")):
            for state in ("", "_hover", "_off"):
                variant = KIT / "assets/buttons" / folder / f"variant{state}.png"
                self.assertEqual(Path(self.theme.swapped(variant, art)), target / f"{stem}{state}.png")

    def test_character_cards_follow_the_current_look(self):
        cards = load("launcher_charcards", KIT / "launcher_charcards.py")
        self.pick("valkurm")
        self.assertEqual(cards.look_key(), "valkurm")
        self.assertEqual(set(cards.METALS["valkurm"]), set(cards.KINDS))
        self.assertEqual(cards.LOOK_PANELS["valkurm"][1], (8, 31, 41))
        self.pick("default")
        self.assertEqual(cards.look_key(), "classic")

    def test_small_screen_scales_the_selected_start_world_images(self):
        # Run the real method with the PNG data supplied by a stand-in Tk interpreter.
        path = KIT / "launcher_pages.py"
        tree = ast.parse(path.read_text(encoding="utf-8-sig"))
        page = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "PlayPage")
        tree.body = [n for n in page.body if isinstance(n, ast.FunctionDef) and n.name == "quick_fit"]
        api = {}
        exec(compile(tree, str(path), "exec"), api)
        buttons = {}
        for state, suffix in (("normal", ""), ("hover", "_hover"), ("off", "_off")):
            data = (PRESS / "valkurm-ui" / f"start_world{suffix}.png").read_bytes()
            buttons[state] = SimpleNamespace(tk=SimpleNamespace(call=Mock(return_value=data)))
        obj = SimpleNamespace(app=SimpleNamespace(_images=[]), quick_scale=lambda: .72)
        with patch("PIL.ImageTk.PhotoImage", side_effect=lambda image: image):
            result = api["quick_fit"](obj, buttons, 270)
        self.assertEqual({im.size for im in result.values()}, {(194, 52)})
        self.assertEqual(len({im.tobytes() for im in result.values()}), 3)
        for photo in buttons.values():
            photo.tk.call.assert_called_once_with(str(photo), "data", "-format", "png")

    def test_loader_selects_valkurm_journey(self):
        self.pick("valkurm")
        route = self.widgets.SceneLoader.load(None)
        self.assertIsInstance(route, self.widgets.Journey)
        self.assertEqual(route.border.getpixel((225, 75))[3], 0)
        self.assertEqual(len({im.tobytes() for im in route.names}), 5)
        frames = [route.render(percent, 0) for percent in (1, 25, 50, 75, 99, 100)]
        self.assertTrue(all(im.size == (450, 150) and im.mode == "RGB" for im in frames))
        self.assertEqual(len({im.tobytes() for im in frames}), len(frames))
        # Resize the actual scene without creating a Tk window.
        loader = object.__new__(self.widgets.SceneLoader)
        loader.journey, loader.percent, loader.index = route, 50, 0
        loader.natural_width = loader.display_width = 450
        loader.photo, loader.configure = None, Mock()
        with patch("PIL.ImageTk.PhotoImage") as photo:
            loader.fit(250)
            self.assertEqual(photo.call_args.args[0].size, (250, 83))


if __name__ == "__main__":
    unittest.main()
