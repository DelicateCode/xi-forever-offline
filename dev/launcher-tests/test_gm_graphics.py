"""launcher_gm_graphics: the GM game's own window settings (2026-11-30, Stanjoly). Run from the kit:
    python dev/launcher-tests/test_gm_graphics.py"""
import os
import sys
import tempfile
import unittest

KIT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, KIT)
import launcher_core as core          # noqa: E402
import launcher_gm_graphics as gmg    # noqa: E402

PAGE = core.clean_graphics({**core.GRAPHICS_DEFAULTS, "window_mode": 3, "screen_w": 2560, "screen_h": 1440,
                            "menu_w": 2560, "menu_h": 1440, "textures": 1, "bg_w": 2048})


class GmGraphics(unittest.TestCase):
    def test_default_copies_the_graphics_page(self):
        self.assertEqual(gmg.merge(PAGE, {}), PAGE)
        self.assertEqual(gmg.merge(PAGE, {"gm_graphics": {"own": False, "window_mode": 1, "screen_w": 800}}), PAGE)
        self.assertFalse(gmg.stored({})["own"])

    def test_own_window_settings(self):
        cfg = {"gm_graphics": {"own": True, "window_mode": 1, "screen_w": 1280, "screen_h": 720, "menu_w": 1280, "menu_h": 720}}
        out = gmg.merge(PAGE, cfg)
        self.assertEqual((out["window_mode"], out["screen_w"], out["screen_h"], out["menu_w"], out["menu_h"]), (1, 1280, 720, 1280, 720))
        self.assertEqual((out["textures"], out["bg_w"]), (1, 2048))       # quality still from the Graphics page
        self.assertEqual(PAGE["window_mode"], 3)                            # the page's values are not changed

    def test_bad_values_are_cleaned(self):
        cfg = {"gm_graphics": {"own": True, "window_mode": 2, "screen_w": "abc", "screen_h": 99999}}
        out = gmg.merge(PAGE, cfg)
        self.assertEqual(out["window_mode"], core.GRAPHICS_DEFAULTS["window_mode"])
        self.assertEqual(out["screen_w"], core.GRAPHICS_DEFAULTS["screen_w"])
        self.assertEqual(out["screen_h"], core.GRAPHICS_KEYS["screen_h"][3])
        self.assertEqual(gmg.stored({"gm_graphics": "nonsense"})["own"], False)

    def test_gm_launch_uses_the_live_display_unless_own_size_is_selected(self):
        import ast
        from types import SimpleNamespace
        source = os.path.join(KIT, "launcher_gui.pyw")
        with open(source, encoding="utf-8") as f:
            method = next(n for n in ast.walk(ast.parse(f.read())) if isinstance(n, ast.FunctionDef) and n.name == "gm_graphics")
        ns = {"os": os, "core": core}
        exec(compile(ast.Module(body=[method], type_ignores=[]), source, "exec"), ns)
        page = SimpleNamespace(collect=lambda at_play=False: dict(PAGE, screen_w=1280, screen_h=800) if at_play else PAGE)
        with tempfile.TemporaryDirectory() as root:
            app = SimpleNamespace(ashita=root, graphics_tab=page, cfg={})
            folder = os.path.join(root, "config", "boot")
            os.makedirs(folder)
            ini = os.path.join(folder, "gm.ini")
            with open(ini, "w", encoding="utf-8") as f:
                f.write("[ffxi.registry]\n0001 = 1920\n0002 = 1080\n")
            ns["gm_graphics"](app, "gm.ini")
            self.assertEqual(core.read_boot_graphics(ini)["screen_w"], 1280)
            app.cfg = {"gm_graphics": {"own": True, "screen_w": 1024, "screen_h": 768}}
            ns["gm_graphics"](app, "gm.ini")
            self.assertEqual(core.read_boot_graphics(ini)["screen_w"], 1024)

    def test_written_into_a_boot_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            ini = os.path.join(tmp, "gm.ini")
            with open(ini, "w", encoding="utf-8") as f:
                f.write("[ffxi.registry]\n0001 = 1920\n0002 = 1080\n0034 = 3\n\n[ashita.window.startpos]\nx = 0\ny = 0\n")
            cfg = {"gm_graphics": {"own": True, "window_mode": 1, "screen_w": 1280, "screen_h": 720, "menu_w": 1280, "menu_h": 720}}
            core.apply_graphics(ini, gmg.merge(PAGE, cfg), None)
            with open(ini, encoding="utf-8") as f:
                text = f.read()
            self.assertIn("0001 = 1280", text)
            self.assertIn("0034 = 1", text)
            self.assertIn("x = -1", text)                                   # a window is centred, not at 0,0


if __name__ == "__main__":
    unittest.main()
