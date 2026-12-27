"""Exercise PLAY into an already-running world without Tk, server or database access."""
import ast
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
app = next(n for n in ast.parse((ROOT / "launcher_gui.pyw").read_text(encoding="utf-8-sig")).body
           if isinstance(n, ast.ClassDef) and n.name == "App")
methods = {n.name: n for n in app.body if isinstance(n, ast.FunctionDef)}


class RunningWorld(unittest.TestCase):
    def enter(self, paired, waiting=True, mac=False):
        log = []
        obj = SimpleNamespace(running=True, world_waiting=waiting, world_game=False,
                              app_paired_at_start=paired, say=log.append)
        ctx = {"IS_MAC": mac}
        exec(compile(ast.Module([methods["enter_world"]], []), "launcher_gui.pyw", "exec"), ctx)
        with patch.dict(sys.modules, {"launcher_charcards_gui": SimpleNamespace(before_start=lambda _: None)}):
            ctx["enter_world"](obj, 2, "Fixture")
        return obj, " ".join(log)

    def test_waiting_world_explains_safe_import_without_invoking_it(self):
        obj, text = self.enter(True)
        self.assertTrue(obj.world_game)
        self.assertIn("STOP", text)
        self.assertIn("PLAY", text)
        self.assertIn("log out", text)
        for name in ("enter_world", "run_world_only"):
            self.assertFalse(any(isinstance(n, ast.Attribute) and n.attr == "run_armory"
                                 for n in ast.walk(methods[name])))

    def test_unpaired_entry_stays_quiet(self):
        obj, text = self.enter(False)
        self.assertTrue(obj.world_game)
        self.assertEqual(text, "")

    def test_busy_world_and_mac_guards(self):
        self.assertFalse(self.enter(True, waiting=False)[0].world_game)
        obj, text = self.enter(True, mac=True)
        self.assertFalse(obj.world_game)
        self.assertIn("Mac", text)

    def test_import_stays_on_startup_path(self):
        calls = [n for n in ast.walk(app) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                 and n.func.attr == "run_armory" and n.args and isinstance(n.args[0], ast.Constant)
                 and n.args[0].value == "fish"]
        self.assertEqual(len(calls), 1)
        self.assertIn("app_paired_at_start", ast.unparse(methods["start_ventures"]))


if __name__ == "__main__":
    unittest.main()
