"""Normal creation must not apply a stale name-only Era reservation."""
import ast
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

KIT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KIT))
import launcher_hardcore as hc


class PendingEra(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.server = self.root / "server"
        self.lua = self.server / "modules/custom/lua/hardcore_pending.lua"
        self.lua.parent.mkdir(parents=True)
        self.enterContext(patch.object(hc, "_SESSION", list(hc._SESSION)))
        hc.add_pending(self.root, None, "Aster", hc.ERA)
        hc.add_pending(self.root, None, "Bran", hc.ERA, plus=True)
        hc.add_pending(self.root, None, "Flint", 4, charid=42, rsquad=True)
        hc.add_pending(self.root, None, "Holly", 2)
        self.original = (self.root / "hardcore.json").read_bytes()

    def write(self, mode, hub=False):
        self.assertEqual([], hc.write_server_files(self.root, self.server, is_open=hub, session=mode))
        return self.lua.read_text(encoding="utf8")

    def test_normal_card_reusing_an_era_name(self):
        tree = ast.parse((KIT / "launcher_charcards_gui.py").read_text(encoding="utf-8-sig"))
        fn = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "begin_normal")
        scope = {}
        exec(compile(ast.Module([fn], type_ignores=[]), "launcher_charcards_gui.py", "exec"), scope)
        app = SimpleNamespace(running=False, hardcore_mode=hc.ERA, autologin_slot=1, say=lambda text: None)
        app.start = lambda: self.write(app.hardcore_mode)
        scope["begin_normal"](SimpleNamespace(app=app, choice={}, close=lambda: None))
        self.assertEqual(app.hardcore_mode, 0)
        self.assertNotIn("Aster", self.lua.read_text(encoding="utf8"))
        self.assertNotIn("Bran", self.lua.read_text(encoding="utf8"))
        self.assertEqual((self.root / "hardcore.json").read_bytes(), self.original)

    def test_matching_era_session_keeps_both_kinds(self):
        self.write(0)
        text = self.write(hc.ERA)
        self.assertIn("name = 'Aster', mode = 6 }", text)
        self.assertIn("name = 'Bran', mode = 6, plus = 1", text)

    def test_other_modes_unaffected(self):
        text = self.write(0)
        self.assertIn("name = 'Flint', mode = 4, rsquad = 1", text)
        self.assertIn("name = 'Holly', mode = 2", text)

    def test_menu_refresh_cannot_restore_a_hidden_era_reservation(self):
        self.write(0)
        self.assertNotIn("Bran", self.write(None))
        hc.add_pending(self.root, self.server, "Poppy", 3)
        self.assertIn("Poppy", self.lua.read_text(encoding="utf8"))
        self.assertNotIn("Aster", self.lua.read_text(encoding="utf8"))

    def test_era_request_during_normal_play_is_saved_for_the_restart(self):
        self.write(0)
        hc.add_pending(self.root, self.server, "Juniper", hc.ERA, plus=True)
        self.assertNotIn("Juniper", self.lua.read_text(encoding="utf8"))
        self.assertIn("name = 'Juniper', mode = 6, plus = 1", self.write(hc.ERA))

    def test_open_world_keeps_its_existing_behavior(self):
        self.assertIn("Aster", self.write(0, hub=True))
        hc.add_pending(self.root, self.server, "Poppy", hc.ERA)
        self.assertIn("Poppy", self.lua.read_text(encoding="utf8"))
        self.assertNotIn("Aster", self.write(0))


if __name__ == "__main__":
    unittest.main()
