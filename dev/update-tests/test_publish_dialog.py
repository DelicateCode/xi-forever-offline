"""Exercise the real Publish dialog logic without Tk, Git, network, or builds."""
import ast
from pathlib import Path
import queue
from types import SimpleNamespace
import unittest
from unittest.mock import Mock


def load_dialog():
    source = Path(__file__).resolve().parents[2] / "launcher_gui.pyw"
    tree = ast.parse(source.read_text(encoding="utf-8-sig"), str(source))
    tree.body = [node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "PublishDialog"]
    scope = dict(tk=SimpleNamespace(Toplevel=object), HERE="kit", queue=queue, GOLD="gold")
    exec(compile(tree, str(source), "exec"), scope)
    return scope


class DialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scope = load_dialog()

    def setUp(self):
        self.scope["threading"] = SimpleNamespace(Thread=Mock())
        self.scope["messagebox"] = self.box = Mock()
        self.box.askyesno.return_value = True
        self.thread = self.scope["threading"].Thread
        self.d = d = object.__new__(self.scope["PublishDialog"])
        d.q, d.server, d.lpub, d.busy = queue.Queue(), "server", Mock(), False
        d.app, d.checks = SimpleNamespace(running=False), Mock()
        d._set_busy = lambda value: setattr(d, "busy", value)
        d.version, d.prerelease, d.include_app, d.notes = Mock(), Mock(), Mock(), Mock()
        d.version.get.return_value, d.notes.get.return_value = "v0.5.6", "Notes"
        d.prerelease.get.return_value, d.include_app.get.return_value = False, True
        d.plan = SimpleNamespace(tag="v2.2.10", summary=lambda: "XIFO v2.2.10 (Android 38)")

    def run_worker(self):
        self.thread.assert_called_once()
        self.thread.return_value.start.assert_called_once()
        for widget in (self.d.prerelease, self.d.include_app, self.d.version, self.d.notes):
            widget.get.side_effect = AssertionError("Worker read a Tk variable")
        self.thread.call_args.kwargs["target"]()
        self.d.lpub.publish.assert_called_once()
        return self.d.lpub.publish.call_args

    def test_cancel_does_nothing(self):
        self.box.askyesno.return_value = False
        self.d.publish()
        self.box.askyesno.assert_called_once()
        self.thread.assert_not_called()
        self.assertFalse(self.d.busy)

    def test_server_started_after_checks(self):
        self.d.app.running = True
        self.d.publish()
        self.box.askyesno.assert_not_called()
        self.thread.assert_not_called()

    def test_unchanged_app_is_skipped(self):
        self.d.plan = SimpleNamespace(tag="", summary=lambda: "XIFO unchanged")
        self.d.publish()
        self.assertIsNone(self.run_worker().kwargs["app_plan"])
        self.assertIn("XIFO unchanged", self.box.askyesno.call_args.args[1])

    def test_invalid_version_does_not_offer_publish(self):
        self.d.version.get.return_value = "latest"
        self.d.publish()
        self.box.askyesno.assert_not_called()
        self.thread.assert_not_called()

    def test_confirm_once_and_publish_only_the_previewed_plan(self):
        plan = self.d.plan
        self.d.publish()
        self.d.publish()
        self.box.askyesno.assert_called_once()
        message = self.box.askyesno.call_args.args[1]
        self.assertIn("v0.5.6", message)
        self.assertIn("v2.2.10", message)
        self.d.plan = None
        call = self.run_worker()
        self.assertEqual(call.args, ("kit", "server", "v0.5.6", "Notes", False))
        self.assertIs(call.kwargs["app_plan"], plan)

    def test_test_build_ignores_stale_app_plan(self):
        self.d.prerelease.get.return_value = True
        self.d.publish()
        call = self.run_worker()
        self.assertTrue(call.args[4])
        self.assertIsNone(call.kwargs.get("app_plan"))
        self.assertNotIn("v2.2.10", self.box.askyesno.call_args.args[1])

    def test_opt_out_ignores_stale_app_plan(self):
        self.d.include_app.get.return_value = False
        self.d.publish()
        call = self.run_worker()
        self.assertFalse(call.args[4])
        self.assertIsNone(call.kwargs.get("app_plan"))
        self.assertNotIn("v2.2.10", self.box.askyesno.call_args.args[1])


if __name__ == "__main__":
    unittest.main()
