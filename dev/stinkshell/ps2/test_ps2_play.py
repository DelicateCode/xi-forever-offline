"""Exercise the launcher's actual local Play and cleanup hooks without starting Tk, a map or a client."""
import ast
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

KIT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(KIT))
from dev.stinkshell.ps2 import ps2_stinkshell as bridge


def launcher_hooks():
    # Exercise the visit return and the tail of App.launch with harmless
    # substitutes for the existing map and game, as in test_start_world.py.
    path = KIT / "launcher_gui.pyw"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    app = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "App")
    methods = {n.name: n for n in app.body if isinstance(n, ast.FunctionDef)}
    launch = methods["launch"]
    visit = next(i for i, n in enumerate(launch.body) if isinstance(n, ast.If)
                 and "self.launch_visit(" in ast.unparse(n))
    wait = next(i for i, n in enumerate(launch.body) if ast.unparse(n) == "self.wait_for_map()")
    assert visit < wait
    launch.body = [launch.body[0], launch.body[visit - 1], launch.body[visit],
                   *ast.parse("hosting = False").body, *launch.body[wait:]]
    cleanup = methods["cleanup"]
    cleanup.body = cleanup.body[:next(i for i, n in enumerate(cleanup.body)
                                    if ast.unparse(n).startswith("had_servers ="))]
    assert "self.cleanup()" in ast.unparse(methods["worker"])
    assert "self.cleanup()" in ast.unparse(methods["on_close"])
    env = dict(core=Mock(), LOGS=None, time=Mock())
    env["core"].needs_ai.return_value = False
    exec(compile(ast.Module(body=[launch, cleanup], type_ignores=[]), str(path), "exec"), env)
    return env["launch"], env["cleanup"]


class Play(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        launch, cleanup = launcher_hooks()
        cls.launch, cls.cleanup = staticmethod(launch), staticmethod(cleanup)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.world = Path(temp.name) / "my test world"
        self.module = self.world / "modules/custom/late/ps2_menu.lua"
        self.module.parent.mkdir(parents=True)
        self.module.touch()
        self.spool = self.world / "ps2chat"
        self.ready = self.spool / "ready.txt"
        self.map = Mock()
        self.map.poll.return_value = None
        self.app = Mock(cfg={"server_dir": str(self.world)}, procs={"xi_map": self.map},
                        rates={}, pending_visit=None, world_only=False, ps2_chat=None)
        block = patch("http.client.HTTPSConnection", side_effect=AssertionError("unexpected HTTP"))
        self.network = block.start()
        self.addCleanup(block.stop)
        self.addCleanup(self.network.assert_not_called)
        self.addCleanup(self.cleanup, self.app)

    def wait(self, test):
        end = time.monotonic() + 4
        while not test():
            if time.monotonic() > end:
                self.fail("worker did not reach expected state")
            time.sleep(0.01)

    def test_local_play_stop_and_replay(self):
        for _ in range(2):
            self.launch(self.app)
            self.wait(self.ready.exists)
            thread = self.app.ps2_chat.thread
            self.assertTrue(thread.is_alive())
            self.assertFalse(list((self.spool / "keys").iterdir()))
            self.cleanup(self.app)
            self.cleanup(self.app)
            self.assertFalse(thread.is_alive())
            self.assertFalse(self.ready.exists())
        self.assertEqual(self.app.start_game.call_count, 2)

    def test_world_only_tracks_map_exit(self):
        self.app.world_only = True
        self.launch(self.app)
        self.app.run_world_only.assert_called_once()
        self.app.start_game.assert_not_called()
        self.wait(self.ready.exists)
        self.map.poll.return_value = 1
        self.wait(lambda: not self.app.ps2_chat.thread.is_alive())
        self.assertFalse(self.ready.exists())

    def test_remote_visit_skips_worker(self):
        self.app.pending_visit = "friend"
        self.launch(self.app)
        self.app.launch_visit.assert_called_once_with("friend")
        self.app.wait_for_map.assert_not_called()
        self.assertFalse(self.spool.exists())
        self.assertIsNone(self.app.ps2_chat)

    def test_old_server_and_missing_map_are_skipped(self):
        self.module.unlink()
        self.launch(self.app)
        self.assertIsNone(self.app.ps2_chat)
        self.module.touch()
        self.app.procs.clear()
        self.launch(self.app)
        self.assertIsNone(self.app.ps2_chat)
        self.assertEqual(self.app.start_game.call_count, 2)
        self.assertFalse(self.spool.exists())

    def test_manual_owner_is_untouched(self):
        self.spool.mkdir()
        with bridge.singleton(self.spool):
            self.ready.write_text("other worker")
            self.launch(self.app)
            self.wait(lambda: not self.app.ps2_chat.thread.is_alive())
            self.cleanup(self.app)
            self.assertEqual(self.ready.read_text(), "other worker")
            self.assertIn("already has a worker", str(self.app.q.put.call_args))

    def test_automatic_service_needs_a_fresh_join(self):
        self.spool.mkdir()
        old = self.spool / "req-123-17999999990000000001-1.txt"
        bridge.atomic(old, f"{int(time.time())}|join|Hero|123456|")
        call = Mock(return_value={"error": "Test room closed"})
        worker = bridge.Worker
        with patch.object(bridge, "Worker", lambda spool: worker(spool, call=call)):
            self.launch(self.app)
            self.wait(self.ready.exists)
            self.assertFalse(old.exists())
            call.assert_not_called()
            new = self.spool / "req-123-17999999990000000002-1.txt"
            bridge.atomic(new, f"{int(time.time())}|join|Hero|123456|")
            self.wait(lambda: (self.spool / "resp-123-17999999990000000002.txt").exists())
            self.assertEqual(call.call_count, 1)
            self.assertEqual(call.call_args.args[1:], ("/hello", {"name": "Hero"}))

    def test_failure_never_blocks_play(self):
        self.spool.write_text("unrelated file")
        self.launch(self.app)
        self.wait(lambda: not self.app.ps2_chat.thread.is_alive())
        self.assertIn("unavailable", str(self.app.q.put.call_args))
        self.assertEqual(self.spool.read_text(), "unrelated file")
        self.cleanup(self.app)
        with patch.object(bridge, "start_for_world", side_effect=OSError("failed")):
            self.launch(self.app)
        self.assertEqual(self.app.start_game.call_count, 2)


if __name__ == "__main__":
    unittest.main()
