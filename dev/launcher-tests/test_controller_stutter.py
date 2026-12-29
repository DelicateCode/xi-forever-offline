"""(2026-12-20) The controller search's micro-stutter: at PLAY the player is asked to switch the search off when it is on
and no controller is connected (launcher_gamepad.stutter_ask, launcher_gui.pyw App.ask_controller_stutter)."""
import ast
import os
import shutil
import sys
import tempfile
import textwrap
import types
import unittest

KIT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, KIT)
import launcher_gamepad as g   # noqa: E402

BOOT = """[ashita.boot]
command   = .\\bootloader\\xiloader.exe --server 127.0.0.1

[ashita.input]
gamepad.allowbackground         = 0
gamepad.disableenumeration      = %s
keyboard.windowskeyenabled      = 0

[ffxi.registry]
padmode000 = -1
"""


class Logic(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.ini = os.path.join(self.dir, "xiforever.ini")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def boot(self, value):
        with open(self.ini, "w", encoding="utf-8") as f:
            f.write(BOOT % value)

    def test_read_input(self):
        self.boot("0")
        self.assertEqual(g.read_input(self.ini, g.STUTTER_KEY), "0")
        self.boot("1")
        self.assertEqual(g.read_input(self.ini, g.STUTTER_KEY), "1")
        self.assertIsNone(g.read_input(self.ini, "gamepad.nothing"))
        self.assertIsNone(g.read_input(os.path.join(self.dir, "missing.ini"), g.STUTTER_KEY))

    def test_disabled_scan_with_inline_comment_does_not_prompt(self):
        for value in ("1 ; disabled", "1  # old pad"):
            self.boot(value)
            actual = g.read_input(self.ini, "gamepad.disableenumeration")
            self.assertFalse(g.search_on({}, actual))
            self.assertFalse(g.stutter_ask({}, actual, False))
        for value in ("10", "1wrong", "", None):
            self.assertTrue(g.search_on({}, value))

    def test_disable_applies_to_repeated_flags_and_merged_input_sections(self):
        from pathlib import Path
        source = (BOOT % "0" + "\n[ashita.input]\nGamepad.DisableEnumeration=0 # dock\n"
                  "gamepad.disableenumeration=0\n[other]\ngamepad.disableenumeration=0\n")
        Path(self.ini).write_text(source)
        disabled = g.turn_search_off({})
        self.assertTrue(g.apply(self.ini, disabled)[0])
        text = Path(self.ini).read_text()
        self.assertIn("Gamepad.DisableEnumeration=1 # dock\ngamepad.disableenumeration=1", text)
        self.assertIn("[other]\ngamepad.disableenumeration=0", text)
        self.assertEqual(g.read_input(self.ini, g.STUTTER_KEY), "1")
        self.assertFalse(g.apply(self.ini, disabled)[0])
        self.assertEqual(Path(self.ini + ".before-gamepad").read_text(), source)

    def test_all_live_flags_must_agree_before_suppressing_the_prompt(self):
        from pathlib import Path
        for first, last in (("1", "0"), ("0", "1"), ("1 ; disabled", "0 # stale")):
            base = BOOT % first
            Path(self.ini).write_text(base + "\n[Ashita.Input]\nGamepad.DisableEnumeration=" + last + "\n")
            self.assertTrue(g.stutter_ask({}, g.read_input(self.ini, g.STUTTER_KEY), False))
            self.assertFalse(g.stutter_ask({}, g.read_input(self.ini, g.STUTTER_KEY), True))
        Path(self.ini).write_text(BOOT % "1" + "\n[ASHITA.INPUT]\ngamepad.disableenumeration=1 # off\n"
                                  "[plugin]\ngamepad.disableenumeration=0\n")
        self.assertFalse(g.stutter_ask({}, g.read_input(self.ini, g.STUTTER_KEY), False))

    def test_search_on(self):
        fresh = g.clean({})
        self.assertTrue(g.search_on(fresh, "0"))                 # a fresh install: the game's own setting, search on
        self.assertTrue(g.search_on(fresh, None))
        self.assertFalse(g.search_on(fresh, "1"))                # someone set it off in the boot file
        self.assertTrue(g.search_on({"managed": True, "enabled": True}, "1"))
        self.assertFalse(g.search_on({"managed": True, "enabled": False}, "0"))
        self.assertTrue(g.search_on({"managed": False, "applied": True}, "1"))   # given back to the game: 0 again

    def test_asks_only_with_search_on_and_no_controller(self):
        fresh = g.clean({})
        self.assertTrue(g.stutter_ask(fresh, "0", False))
        self.assertFalse(g.stutter_ask(fresh, "0", True))        # a controller connected: never asked
        self.assertFalse(g.stutter_ask(fresh, "0", None))        # cannot tell: never asked
        self.assertFalse(g.stutter_ask(fresh, "1", False))       # the search is already off
        self.assertFalse(g.stutter_ask({"managed": True, "enabled": False}, "0", False))
        self.assertTrue(g.stutter_ask({"managed": True, "enabled": True}, "1", False))
        self.assertFalse(g.stutter_ask({"stutter_ask_off": True}, "0", False))   # "Don't ask again"
        self.assertTrue(g.stutter_ask(fresh, "0", lambda: False))  # a function: called only when needed
        self.assertFalse(g.stutter_ask({"stutter_ask_off": True}, "0", lambda: 1 / 0))

    def test_turn_it_off_writes_the_search_off(self):
        self.boot("0")
        values = g.turn_search_off({"type": "ps4", "vibration": False, "buttons": {"7": 1}})
        self.assertTrue(values["managed"])
        self.assertFalse(values["enabled"])
        self.assertEqual(values["type"], "ps4")                  # the rest of the page as the player left it
        self.assertFalse(values["vibration"])
        changed, values = g.apply(self.ini, values)
        self.assertTrue(changed)
        self.assertEqual(g.read_input(self.ini, g.STUTTER_KEY), "1")
        self.assertFalse(g.stutter_ask(values, g.read_input(self.ini, g.STUTTER_KEY), False))

    def test_dont_ask_again_is_kept(self):
        values = g.clean({"stutter_ask_off": True})
        self.assertTrue(values["stutter_ask_off"])
        self.assertTrue(g.clean(dict(values))["stutter_ask_off"])
        self.assertFalse(g.clean({})["stutter_ask_off"])
        self.assertFalse(g.clean({"stutter_ask_off": 0})["stutter_ask_off"])

    def test_cannot_tell_off_windows(self):
        if os.name == "nt":
            self.assertIn(g.controller_connected(), (True, False))   # (this PC: whatever is plugged in)
        else:
            self.assertIsNone(g.controller_connected())


def _method():
    """App.ask_controller_stutter from launcher_gui.pyw, and the start() lines around it (no window is opened)."""
    with open(os.path.join(KIT, "launcher_gui.pyw"), encoding="utf-8") as f:
        source = f.read()
    tree = ast.parse(source)
    app = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "App")
    found = {n.name: ast.get_source_segment(source, n) for n in app.body if isinstance(n, ast.FunctionDef)}
    return source, textwrap.dedent(found["ask_controller_stutter"]), found["start"]


class Play(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source, cls.text, cls.start = _method()

    def run_ask(self, answer, connected=False, boot_value="0", values=None, windows=True, gm=None, no_dialogs=False):
        asked = []

        class Var:
            def __init__(self, value):
                self.value = value

            def set(self, value):
                self.value = value

            def get(self):
                return self.value

        tab = types.SimpleNamespace(managed=Var(False), enabled=Var(True), stutter_ask_off=False, refreshed=0)
        tab.refresh = lambda: setattr(tab, "refreshed", tab.refreshed + 1)
        said = []
        app = types.SimpleNamespace(pad_tab=tab, boot_ini="boot.ini", gamepad=g.clean(values or {}), say=said.append,
                                    launch_boot=gm)
        looked = []
        fake_gp = types.SimpleNamespace(**{k: getattr(g, k) for k in dir(g) if not k.startswith("__")})
        fake_gp.read_input = lambda ini, key: boot_value
        fake_gp.controller_connected = lambda: looked.append(1) or connected
        self.looked = looked

        def ask(title, text, buttons, **kw):
            asked.append((title, text, [b[0] for b in buttons], kw))
            return answer

        space = {"IS_WINDOWS": windows, "gp": fake_gp,
                 "dialogs": None if no_dialogs else types.SimpleNamespace(ask=ask, _game_mode=lambda: False)}
        exec(self.text, space)
        space["ask_controller_stutter"](app)
        return app, tab, asked, said

    def test_turn_it_off(self):
        app, tab, asked, said = self.run_ask("off")
        self.assertEqual(len(asked), 1)
        title, text, buttons, kw = asked[0]
        self.assertEqual(buttons, ["Don't ask again", "Turn it off", "Keep it on"])
        self.assertIn("No controller is connected", text)
        self.assertIn("OPTIONS > Controller", text)
        self.assertEqual(kw.get("default"), "keep")              # (review) Enter never takes a controller away
        self.assertIn("wireless controller", text)
        self.assertEqual(kw.get("cancel"), "keep")
        self.assertTrue(app.gamepad["managed"])
        self.assertFalse(app.gamepad["enabled"])
        self.assertTrue(tab.managed.get())                       # the page shows it too
        self.assertFalse(tab.enabled.get())
        self.assertEqual(tab.refreshed, 1)
        self.assertTrue(any("Controller search off" in s for s in said))

    def test_keep_it_on_changes_nothing(self):
        app, tab, asked, _ = self.run_ask("keep")
        self.assertEqual(len(asked), 1)
        self.assertFalse(app.gamepad["managed"])
        self.assertTrue(app.gamepad["enabled"])
        self.assertFalse(app.gamepad["stutter_ask_off"])

    def test_dont_ask_again(self):
        app, tab, asked, _ = self.run_ask("never")
        self.assertTrue(app.gamepad["stutter_ask_off"])
        self.assertTrue(tab.stutter_ask_off)                     # kept by the page's collect() at the next PLAY
        self.assertFalse(app.gamepad["managed"])

    def test_not_asked(self):
        self.assertEqual(self.run_ask("off", connected=True)[2], [])        # a controller connected
        self.assertEqual(self.run_ask("off", connected=None)[2], [])        # cannot tell
        self.assertEqual(self.run_ask("off", boot_value="1")[2], [])        # the search is off already
        self.assertEqual(self.run_ask("off", values={"stutter_ask_off": True})[2], [])
        self.assertEqual(self.run_ask("off", windows=False)[2], [])
        self.assertEqual(self.run_ask("off", gm="xiforever-gm.ini")[2], [])   # the GM game: its own boot file
        self.assertEqual(self.run_ask("off", no_dialogs=True)[2], [])

    def test_no_controller_look_when_not_needed(self):
        self.run_ask("off", values={"stutter_ask_off": True})
        self.assertEqual(self.looked, [])                        # (review) the ~0.1 s look only when it would ask
        self.run_ask("off", boot_value="1")
        self.assertEqual(self.looked, [])
        self.run_ask("keep")
        self.assertEqual(self.looked, [1])

    def test_start_asks_before_saving_and_the_world_starts(self):
        at = self.start.index("self.pad_tab.collect()")
        ask = self.start.index("self.ask_controller_stutter()", at)
        save = self.start.index("gp.save(HERE, self.gamepad)", at)
        thread = self.start.index("threading.Thread(target=self.worker")
        self.assertLess(at, ask)
        self.assertLess(ask, save)
        self.assertLess(save, thread)

    def test_the_page_keeps_dont_ask_again(self):
        self.assertIn('"stutter_ask_off": self.stutter_ask_off}', self.source)
        self.assertIn('self.stutter_ask_off = values["stutter_ask_off"]', self.source)

    def test_plain_ascii(self):
        self.assertTrue(all(ord(c) < 128 for c in self.text))


if __name__ == "__main__":
    unittest.main()
