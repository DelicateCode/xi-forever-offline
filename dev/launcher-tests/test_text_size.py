"""The launcher's text size (OPTIONS > Theme, config.json "text_size"; launcher_theme.py; 2026-12-23, Discord Quaiton:
"a way to increase the font / ui size", the user: "a slider for text size in the launcher").
  python test_text_size.py
Every font the launcher's windows name in points is made bigger on its way into Tk; sizes in pixels (fitted to a picture)
stay. The first two parts need no screen; the last one makes windows and is skipped without tkinter or a display.
Nothing of the real install is read or changed: config.json is a stand-in in a temporary folder."""
import json
import os
import sys
import tempfile
import unittest

KIT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, KIT)
import launcher_theme as theme  # noqa: E402


class Sizes(unittest.TestCase):
    def setUp(self):
        self.addCleanup(setattr, theme, "_TEXT", theme._TEXT)

    def test_the_pick_stays_between_100_and_the_most(self):
        self.assertEqual(theme.TEXT_MOST, 150)
        for given, want in ((100, 100), (125, 125), (150, 150), (400, 150), (60, 100), ("130", 130), ("big", 100),
                            (0, 100), (None, 100), (112.6, 113), ([], 100)):
            self.assertEqual(theme.text_size({"text_size": given}), want, given)
        self.assertEqual(theme.text_size({}), 100)

    def test_points_grow_and_pixels_stay(self):
        theme._TEXT = 1.5
        self.assertEqual([theme.sized(n) for n in (7, 8, 9, 10, 11, 19, 24)], [11, 12, 14, 15, 17, 29, 36])
        self.assertEqual(theme.sized(-12), -12)                   # pixels: lettering fitted to a picture
        self.assertEqual(theme.sized(0), 0)
        self.assertEqual(theme.sized("9"), "9")
        self.assertIs(theme.sized(True), True)
        theme._TEXT = 1.25
        self.assertEqual([theme.sized(n) for n in (8, 9, 10, 11)], [10, 11, 13, 14])
        theme._TEXT = 1.0
        self.assertEqual(theme.sized(10), 10)

    def test_a_font_as_the_files_write_it(self):
        theme._TEXT = 1.5
        self.assertEqual(theme.sized_font(("Segoe UI", 10)), ("Segoe UI", 15))
        self.assertEqual(theme.sized_font(("Segoe UI", 8, "bold")), ("Segoe UI", 12, "bold"))
        self.assertEqual(theme.sized_font(["Georgia", 20, "bold", "italic"]), ("Georgia", 30, "bold", "italic"))
        pixels = ("Segoe UI", -13, "bold")
        self.assertIs(theme.sized_font(pixels), pixels)
        for other in ("TkDefaultFont", ("Segoe UI",), None, 12, ("Segoe UI", "9")):
            self.assertEqual(theme.sized_font(other), other)
        theme._TEXT = 1.0
        usual = ("Segoe UI", 10)
        self.assertIs(theme.sized_font(usual), usual)


class FakeApp:
    def __init__(self):
        self.running, self.rebuilt = False, 0

    def rebuild_for_theme(self):
        self.rebuilt += 1


class Picking(unittest.TestCase):
    """The slider's own work: the pick is kept in config.json, and the window is made again (never while the world runs)."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        for name in ("HERE", "_TEXT", "SHOW_TEXT_ROW"):
            self.addCleanup(setattr, theme, name, getattr(theme, name))
        self.addCleanup(setattr, theme.messagebox, "showinfo", theme.messagebox.showinfo)
        theme.HERE = self.folder.name
        self.said = []
        theme.messagebox.showinfo = lambda *a, **k: self.said.append(a)
        self.write({"game_user": "player1", "theme_volume": 0.4})
        theme.load_text_size()
        self.app = FakeApp()
        self.c = theme.Controls(self.app)

    def write(self, cfg):
        with open(os.path.join(self.folder.name, "config.json"), "w", encoding="utf-8") as f:
            json.dump(cfg, f)

    def cfg(self):
        with open(os.path.join(self.folder.name, "config.json"), encoding="utf-8") as f:
            return json.load(f)

    def test_a_new_size_is_kept_and_the_window_is_made_again(self):
        self.assertEqual((self.c.text_worn, self.c.text_pick), (100, 100))
        self.c.set_text_size(125)
        self.assertEqual(self.cfg().get("text_size"), 125)
        self.assertEqual(self.cfg().get("theme_volume"), 0.4)          # the rest of the file is kept
        self.assertEqual(self.app.rebuilt, 1)
        self.assertTrue(theme.SHOW_TEXT_ROW)                           # the new window opens on the Text row again
        self.assertEqual(theme.load_text_size(), 1.25)                 # what switch_live reads for the new window

    def test_100_takes_the_key_out(self):
        self.write({"game_user": "player1", "text_size": 140})
        theme.load_text_size()
        c = theme.Controls(self.app)
        self.assertEqual((c.text_worn, c.text_pick), (140, 140))
        c.set_text_size(100)
        self.assertNotIn("text_size", self.cfg())
        self.assertEqual(self.app.rebuilt, 1)
        self.assertEqual(theme.load_text_size(), 1.0)

    def test_the_size_it_has_already_changes_nothing(self):
        self.c.set_text_size(100)
        self.assertEqual(self.app.rebuilt, 0)
        self.assertNotIn("text_size", self.cfg())

    def test_out_of_range_and_junk(self):
        self.c.set_text_size(900)
        self.assertEqual(self.cfg().get("text_size"), 150)
        self.c.set_text_size("what")
        self.assertEqual(self.cfg().get("text_size"), 150)
        self.assertEqual(self.app.rebuilt, 1)

    def test_while_the_world_runs_it_waits_for_the_next_start(self):
        self.app.running = True
        self.c.set_text_size(130)
        self.assertEqual(self.cfg().get("text_size"), 130)
        self.assertEqual(self.app.rebuilt, 0)
        self.assertEqual(len(self.said), 1)
        self.assertIn("130%", self.said[0][1])


def screen():
    try:
        import tkinter
        root = tkinter.Tk()
        root.destroy()
        return True
    except Exception:
        return False


@unittest.skipUnless(screen(), "no tkinter or no display here")
class Windows(unittest.TestCase):
    def setUp(self):
        self.addCleanup(setattr, theme, "_TEXT", theme._TEXT)
        theme._text_size_hooks()
        self.roots = []

    def tearDown(self):
        for root in self.roots:
            try:
                root.destroy()
            except Exception:
                pass

    def root(self, factor):
        import tkinter as tk
        theme._TEXT = factor
        root = tk.Tk()
        root.withdraw()
        self.roots.append(root)
        return root

    def default_size(self, root):
        return int(root.tk.call("font", "configure", "TkDefaultFont", "-size"))

    def test_every_way_a_font_reaches_tk(self):
        import tkinter as tk
        from tkinter import font as tkfont
        from tkinter import ttk
        usual = self.default_size(self.root(1.0))
        root = self.root(1.5)
        grown = self.default_size(root)
        self.assertEqual(abs(grown), int(abs(usual) * 1.5 + 0.5))                   # Tk's own default fonts
        self.assertEqual(grown > 0, usual > 0)
        label = tk.Label(root, text="x", font=("Helvetica", 10))
        self.assertEqual(str(label.cget("font")), "Helvetica 15")                   # a widget's options
        label.configure(font=("Helvetica", 20, "bold"))
        self.assertEqual(str(label.cget("font")), "Helvetica 30 bold")              # ... changed later
        label["font"] = ("Helvetica", -13)
        self.assertEqual(str(label.cget("font")), "Helvetica -13")                  # pixels stay
        canvas = tk.Canvas(root)
        item = canvas.create_text(0, 0, text="x", font=("Helvetica", 8, "bold"))
        self.assertEqual(canvas.itemcget(item, "font"), "Helvetica 12 bold")        # a canvas text
        canvas.itemconfigure(item, font=("Helvetica", 9))
        self.assertEqual(canvas.itemcget(item, "font"), "Helvetica 14")
        text = tk.Text(root)
        text.tag_configure("big", font=("Helvetica", 12))
        self.assertEqual(str(text.tag_cget("big", "font")), "Helvetica 18")         # a text tag
        made = tkfont.Font(root=root, family="Helvetica", size=10)
        self.assertEqual(made.cget("size"), 15)                                     # a font object
        made.configure(size=12)
        self.assertEqual(made.cget("size"), 18)
        self.assertEqual(made.copy().cget("size"), 18)                              # a copy is not grown twice
        self.assertEqual(tkfont.Font(root, font=("Helvetica", 10)).cget("size"), 15)
        self.assertEqual(tkfont.Font(root=root, family="Helvetica", size=-14).cget("size"), -14)
        named = tk.Label(root, text="x", font=made)
        self.assertEqual(str(named.cget("font")), str(made))                        # a font object passed on: as it is
        style = ttk.Style(root)
        style.configure("Sized.TLabel", font=("Helvetica", 10))
        self.assertEqual(str(style.lookup("Sized.TLabel", "font")), "Helvetica 15")  # a ttk style

    def test_at_100_nothing_changes(self):
        import tkinter as tk
        from tkinter import font as tkfont
        root = self.root(1.0)
        label = tk.Label(root, text="x", font=("Helvetica", 10))
        self.assertEqual(str(label.cget("font")), "Helvetica 10")
        self.assertEqual(tkfont.Font(root=root, family="Helvetica", size=10).cget("size"), 10)

    def test_the_hooks_go_in_once(self):
        import tkinter as tk
        theme._text_size_hooks()
        theme._text_size_hooks()
        root = self.root(1.5)
        self.assertEqual(str(tk.Label(root, text="x", font=("Helvetica", 10)).cget("font")), "Helvetica 15")

    def test_a_new_window_after_the_size_changed(self):
        """As the launcher does it (App.rebuild_for_theme): the old window closes, the next one is made at the new size."""
        import tkinter as tk
        first = self.root(1.0)
        usual = self.default_size(first)
        first.destroy()
        second = self.root(1.25)
        self.assertEqual(abs(self.default_size(second)), int(abs(usual) * 1.25 + 0.5))
        self.assertEqual(str(tk.Label(second, text="x", font=("Helvetica", 10)).cget("font")), "Helvetica 13")
        second.destroy()
        third = self.root(1.0)
        self.assertEqual(self.default_size(third), usual)
        self.assertEqual(str(tk.Label(third, text="x", font=("Helvetica", 10)).cget("font")), "Helvetica 10")


if __name__ == "__main__":
    unittest.main(verbosity=1)
