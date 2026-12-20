"""Offline regression tests for PLAY. No process is launched."""
import ast
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

KIT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KIT))
import launcher_core as core
import launcher_ports


class Startup(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.logs = Path(folder.name)
        self.proc = Mock()
        self.proc.poll.return_value = None
        self.servers = {"xi_connect": self.proc}

    def failure(self, status, log):
        self.proc.poll.return_value = status
        (self.logs / "xi_connect.log").write_text(log, encoding="utf-8")
        with self.assertRaises(RuntimeError) as error:
            core.check_server_start(self.servers, self.logs)
        return str(error.exception)

    def test_running(self):
        core.check_server_start(self.servers, self.logs)

    def test_admin_line_is_a_warning_and_exit_code_survives(self):
        log = "You are running as the root superuser or admin.\n[connect][info] Build type: Release"
        with patch.object(core, "IS_WINDOWS", True):
            text = self.failure(3221225477, log)
        self.assertIn("xi_connect stopped unexpectedly.", text)
        self.assertIn("0xC0000005", text)
        self.assertIn("five-second pause", text)
        self.assertIn("Bundle for devs", text)
        self.assertTrue(text.endswith(log))

    def test_busy_port_routing(self):
        text = self.failure(1, "[critical] bind: Address already in use")
        self.assertEqual(launcher_ports.failed_server(text), "xi_connect")
        self.assertNotIn("before logging a cause", text)

    def test_clean_exit_before_ready_is_also_a_failure(self):
        self.assertIn("Exit code 0.", self.failure(0, ""))

    def test_unix_signal(self):
        with patch.object(core, "IS_WINDOWS", False):
            text = self.failure(-11, "")
        self.assertIn("Exit code -11.", text)
        self.assertNotIn("0x", text)

    def wait(self, ready):
        tree = ast.parse((KIT / "launcher_gui.pyw").read_text(encoding="utf-8-sig"))
        fn, = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "wait_for_map"]
        clock = Mock()
        clock.time.return_value = 1
        env = dict(core=core, LOGS=self.logs, time=clock)
        exec(compile(ast.Module(body=[fn], type_ignores=[]), "launcher_gui.pyw", "exec"), env)
        if ready:
            (self.logs / "xi_map.log").write_text("The map-server is ready to work")
        view = SimpleNamespace(cfg={"map_max_wait_seconds": 5 if ready else 0},
                               say=Mock(), check=Mock(), procs=self.servers)
        env["wait_for_map"](view)
        return view.say.call_args[0][0]

    def test_confirmed(self):
        self.assertIn("world is ready", self.wait(True))

    def test_no_false_confirmation_at_timeout(self):
        self.assertNotIn("world is ready", self.wait(False))

    def test_exit_during_readiness_check(self):
        self.proc.poll.side_effect = [None, 2]
        with self.assertRaisesRegex(RuntimeError, "Exit code 2"):
            self.wait(True)


if __name__ == "__main__":
    unittest.main()
