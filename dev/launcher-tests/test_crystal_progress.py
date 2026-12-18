"""Home progress states. No window, servers, network or installed game needed."""
import ast
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

KIT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KIT))
import launcher_percent as pct


class CrystalProgress(unittest.TestCase):
    def setUp(self):
        self.now = 10
        self.launch = pct.LaunchPercent(clock=lambda: self.now)
        self.app = SimpleNamespace(running=False, launch_pct=self.launch)

    def test_launch_stalls_below_ready_and_hides_on_stop(self):
        self.assertIsNone(pct.reading(self.app))
        self.app.running = True
        self.launch.start()
        self.assertEqual(pct.reading(self.app), ("Loading world", 1))
        self.launch.note("Loading the world...")
        self.now += 6000
        self.assertLess(pct.reading(self.app)[1], 93)
        self.launch.note("Starting the game...")
        self.assertEqual(pct.reading(self.app), ("Starting game", 96))
        self.launch.note("Game is running.")
        self.assertEqual(pct.reading(self.app), ("World ready", 100))
        self.app.stop_requested = True
        self.assertIsNone(pct.reading(self.app))
        self.app.running = False
        self.assertIsNone(pct.reading(self.app))

    def test_world_only_and_cancel(self):
        self.app.running = True
        self.launch.start()
        self.launch.note("The world is running without the game.")
        self.assertEqual(pct.reading(self.app), ("World ready", 100))
        self.launch.note("Servers stopped.")
        self.assertIsNone(pct.reading(self.app))
        self.launch.start()
        self.launch.note("Stopping...")
        self.assertIsNone(pct.reading(self.app))

    def test_progress_cannot_finish_early_or_after_a_failure(self):
        job = self.app.file_progress = pct.FileProgress("Retail sync", clock=lambda: self.now)
        self.assertEqual(pct.reading(self.app), ("Retail sync", 1))
        job.report(.64)
        job.report(.12)
        self.assertEqual(pct.reading(self.app), ("Retail sync", 64))
        job.report(1)
        self.assertEqual(pct.reading(self.app)[1], 99)
        job.finish(False)
        job.report(1)
        self.assertIsNone(pct.reading(self.app))

    def test_release_download_install_and_brief_completion(self):
        job = self.app.release_progress = pct.FileProgress("Preparing update", clock=lambda: self.now)
        first = job.release("server", 0, 2)
        first(100, 200)
        self.assertEqual(pct.reading(self.app), ("Server update", 22))
        first(None, None)
        self.assertEqual(pct.reading(self.app), ("Installing server", 45))
        second = job.release("launcher", 1, 2)
        second(100, 0)
        self.assertEqual(pct.reading(self.app), ("Launcher update", 50))
        second(None, None)
        job.report(.99, "Finishing update")
        job.finish(True)
        self.assertEqual(pct.reading(self.app), ("Update complete", 100))
        self.now += 5
        self.assertIsNone(pct.reading(self.app))

    def test_new_job_overrides_the_previous_completion(self):
        self.app.file_progress = pct.FileProgress("Game update")
        self.app.file_progress.finish(True)
        self.app.release_progress = pct.FileProgress("Server update")
        self.assertEqual(pct.reading(self.app), ("Server update", 1))
        self.app.release_progress.finish(False)
        self.assertIsNone(pct.reading(self.app))

    def test_retail_ui_waits_for_the_copy_and_resets_after_error(self):
        tree = ast.parse((KIT / "launcher_gui.pyw").read_text(encoding="utf8"))
        method = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "refresh_game_copy")
        thread = lambda target, daemon: SimpleNamespace(start=target)
        scope = dict(HERE="mock", threading=SimpleNamespace(Thread=thread))
        exec(compile(ast.Module(body=[method], type_ignores=[]), "launcher_gui.pyw", "exec"), scope)
        self.app.play_btn, self.app.progress, self.app.say = Mock(), Mock(), Mock()
        self.app.cfg = {}
        self.app.after = lambda _, fn: fn()
        seen = []

        def copy(*args, progress, **kwargs):
            progress(1)
            seen.append(pct.reading(self.app))

        with patch("launcher_game.refresh_copy", side_effect=copy):
            scope["refresh_game_copy"](self.app, ("game", "viewer"))
        self.assertEqual(seen, [("Retail sync", 99)])
        self.assertEqual(pct.reading(self.app), ("Retail sync", 100))
        with patch("launcher_game.refresh_copy", side_effect=OSError("full")):
            scope["refresh_game_copy"](self.app, ("game", "viewer"))
        self.assertIsNone(pct.reading(self.app))
        self.app.play_btn.configure.assert_called_with(state="normal")


if __name__ == "__main__":
    unittest.main()
