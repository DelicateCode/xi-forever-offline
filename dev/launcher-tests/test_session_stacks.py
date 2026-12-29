"""Exercise session-only stack rules with a synthetic DAT and an in-memory item table."""
import ast
import sqlite3
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

KIT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KIT))
import launcher_client as client
import launcher_core as core
import launcher_hardcore as hc
import stack_mode as stacks


class SessionStacks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.kit = Path(tmp.name)
        self.saved = dict(core.RATE_DEFAULTS, modern_stacks=True, bots_head_start=True)
        core.save_rates(self.kit, self.saved)
        self.gui = ast.parse((KIT / "launcher_gui.pyw").read_text(encoding="utf-8-sig"))

    def test_normal_era_and_era_plus_use_the_same_sizes_on_both_sides(self):
        sql = self.kit / stacks.SQL_REL
        sql.parent.mkdir(parents=True)
        sql.write_text(stacks.SECTION + "\nUPDATE `item_basic` SET `stackSize` = 1 WHERE `itemid` = 1; -- (retail 12 -> 1)")
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("CREATE TABLE item_basic (itemid INTEGER, stackSize INTEGER)")
        db.execute("INSERT INTO item_basic VALUES (1, 12)")
        path = self.kit / stacks.DATS[0][0]
        path.parent.mkdir(parents=True)
        data = bytearray(0x2800)
        struct.pack_into("<IIH", data, 0x1400, 1, 0, 12)
        encoded = stacks._rot_enc(data)
        path.write_bytes(encoded)

        def only_stacks(steps, game, log):
            dict(steps)["Item stacks"]()
            return []

        with mock.patch.object(client, "run_steps", only_stacks):
            for mode, plus, want in ((hc.ERA, False, 1), (0, False, 12), (hc.ERA, True, 1)):
                active = hc.session_rates(str(self.kit), self.saved, mode, plus)
                stacks.apply_db(db, stacks.overrides(self.kit), active["modern_stacks"])
                client.apply_all(str(self.kit), self.kit, self.kit, modern_stacks=active["modern_stacks"])
                self.assertEqual(db.execute("SELECT stackSize FROM item_basic").fetchone(), (want,))
                self.assertEqual(struct.unpack_from("<H", stacks._rot_dec(path.read_bytes()), 0x1408)[0], want)
                self.assertTrue(core.load_rates(self.kit)["modern_stacks"])
            client.apply_all(str(self.kit), self.kit, self.kit)
        self.assertEqual(path.read_bytes(), encoded)

    def test_play_passes_the_active_switch_only_to_local_preparation(self):
        calls = [n for n in ast.walk(self.gui) if isinstance(n, ast.Call)
                 and ast.unparse(n.func) == "launcher_client.apply_all"]
        self.assertEqual(len(calls), 2)
        local = next(n for n in calls if ast.unparse(n.args[2]) == "cfg['server_dir']")
        self.assertEqual(ast.unparse(next(k.value for k in local.keywords if k.arg == "modern_stacks")),
                         "self.rates.get('modern_stacks', True)")
        self.assertFalse(any(k.arg == "modern_stacks" for n in calls if n is not local for k in n.keywords))

    def test_migration_and_head_start_keep_original_player_choices(self):
        fn = next(n for n in ast.walk(self.gui) if isinstance(n, ast.FunctionDef) and n.name == "save_play_choices")
        scope = {"core": core, "HERE": self.kit}
        exec(compile(ast.Module([fn], []), "launcher_gui.pyw", "exec"), scope)
        app = SimpleNamespace(saved_play_rates=dict(self.saved), rates=hc.session_rates(str(self.kit), self.saved, hc.ERA))
        app.rates["squad_chat_written"] = True
        scope["save_play_choices"](app, port_window=True)
        scope["save_play_choices"](app, bots_head_start=False, bots_head_start_done=True)
        saved = core.load_rates(self.kit)
        self.assertTrue(saved["port_window"] and saved["bots_head_start_done"])
        self.assertFalse(saved["bots_head_start"] or saved["squad_chat_written"])
        self.assertTrue(saved["modern_stacks"])
        self.assertFalse(app.rates["modern_stacks"])


if __name__ == "__main__":
    unittest.main()
