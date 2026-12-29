"""PLAY with a game older than the server needs, when the project's own game files release is no newer (2026-12-17: the
December server with the November game files; PLAY checked 66381 files at every press, said the game was up to date and
never started it). It must say what is wrong instead.
The real methods of launcher_gui.pyw, taken out of the file and run with stand-ins: no window, no download.
Run from the kit:  python dev/launcher-tests/test_play_old_game_files.py"""
import ast
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

KIT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, KIT)
import launcher_game as lg            # noqa: E402
import launcher_gamefiles as gf       # noqa: E402

MIN = lg.MIN_GAME_BUILD
OLD, OLDER, NEW = (MIN[0] - 1, 11, 2), (MIN[0] - 2, 4, 1), MIN


class Box:
    """tkinter.messagebox: every question answered No."""
    def __init__(self):
        self.asked, self.errors = [], []

    def askyesno(self, title, text, **_kw):
        self.asked.append(text)
        return False

    def showerror(self, title, text, **_kw):
        self.errors.append(text)


class Started:
    """threading.Thread: counts, runs nothing."""
    count = 0

    def __init__(self, **_kw):
        Started.count += 1

    def start(self):
        pass


def methods(names, scope):
    with open(os.path.join(KIT, "launcher_gui.pyw"), encoding="utf-8") as handle:
        tree = ast.parse(handle.read())
    found = {n.name: n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name in names}
    body = ast.Module(body=[found[n] for n in names], type_ignores=[])
    exec(compile(body, "launcher_gui.pyw", "exec"), scope)
    return {n: scope[n] for n in names}


class PlayOldGame(unittest.TestCase):
    def app(self, game, release, retail=None):
        box, Started.count = Box(), 0
        scope = {"os": os, "HERE": KIT, "linux": None, "messagebox": box, "filedialog": None,
                 "tp": types.SimpleNamespace(ssl_context=lambda: None), "threading": types.SimpleNamespace(Thread=Started)}
        taken = methods(["game_too_old", "offer_game_files", "client_mismatch"], scope)
        app = types.SimpleNamespace(said=[], box=box, cfg={"ffxi_client_dir": tempfile.gettempdir(), "pol_dir": tempfile.gettempdir()})
        app.say = app.said.append
        app.play_btn = app.progress = mock.MagicMock()
        for name, func in taken.items():
            setattr(app, name, types.MethodType(func, app))
        manifest = {"game_build": list(release) if release else None, "bundles": [{"size": 1}], "files": [], "tag": "t"}
        info = {"build": game, "too_old": lg.too_old(game), "copy": True, "retail": ("x", "y") if retail else None,
                "retail_build": retail, "retail_ok": bool(retail)}
        with mock.patch.object(gf, "fetch_manifest", return_value=manifest), \
                mock.patch.object(lg, "game_build", return_value=game), mock.patch.object(lg, "game_check", return_value=info), \
                mock.patch.object(lg, "viewer_dir", return_value=tempfile.gettempdir()):
            app.waits = app.game_too_old()
        return app

    def test_release_as_old_as_the_game_says_what_is_wrong(self):
        app = self.app(OLD, OLD)
        self.assertTrue(app.waits, "the game is not started")
        self.assertEqual(Started.count, 0, "no check of the game files that cannot help")
        self.assertEqual(len(app.box.errors), 1)
        for part in ("Client version does not match server version", "%04d-%02d-%02d" % OLD, "%04d-%02d-%02d" % MIN,
                     "#crashes-and-launcher"):
            self.assertIn(part, app.box.errors[0])
        self.assertIn("Client version does not match server version", app.said[-1], "in launcher.log too")
        self.assertNotIn("\n", app.said[-1])
        self.assertFalse(app.age_checked, "the next PLAY looks again")

    def test_newer_regular_game_is_still_offered(self):
        app = self.app(OLD, OLD, retail=NEW)
        self.assertEqual((app.box.errors, len(app.box.asked), Started.count), ([], 1, 0))

    def test_newer_release_still_updates_the_game(self):
        app = self.app(OLD, NEW)
        self.assertTrue(app.waits)
        self.assertEqual(Started.count, 1)

    def test_old_release_still_helps_an_older_game(self):
        app = self.app(OLDER, OLD)
        self.assertTrue(app.waits)
        self.assertEqual(Started.count, 1)

    def test_release_without_a_build_is_used_as_before(self):
        app = self.app(OLD, None)
        self.assertTrue(app.waits)

    def test_play_rechecks_changed_build_or_new_folder_only(self):
        # Stop before any launch work. A prior supported build must not skip
        # version checks after Steam replaces it or the folder is changed.
        start = methods(["start"], {"IS_WINDOWS": False})["start"]
        app = self.app(NEW, NEW)
        app.running, app.visit, app.coop_tab = False, None, None
        app.rates_tab = mock.Mock()
        app.rates_tab.collect.side_effect = RuntimeError("after age check")
        old = {"build": OLD, "too_old": True, "copy": True, "retail_ok": False}
        with mock.patch.object(gf, "update_pending", return_value=False), \
                mock.patch.object(lg, "game_build", return_value=NEW) as build, \
                mock.patch.object(lg, "game_check", return_value=old) as check, \
                mock.patch.object(app, "offer_game_files", return_value=True):
            with self.assertRaisesRegex(RuntimeError, "after age check"):
                start(app)
            check.assert_not_called()
            build.return_value = OLD
            start(app)
            self.assertEqual(check.call_count, 1)
            app.cfg["ffxi_client_dir"] = "other-install"
            start(app)
            self.assertEqual(check.call_count, 2)

    def test_old_client_refresh_is_retryable(self):
        app = self.app(NEW, NEW)
        sync = methods(["refresh_game_copy"], {"threading": types.SimpleNamespace(Thread=Started)})["refresh_game_copy"]
        sync(app, ("retail", None))
        self.assertFalse(app.age_checked)

    def test_new_game_is_never_asked(self):
        app = self.app(NEW, OLD)
        self.assertFalse(app.waits)
        self.assertEqual((Started.count, app.box.asked, app.box.errors), (0, [], []))


if __name__ == "__main__":
    unittest.main()
