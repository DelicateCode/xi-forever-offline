"""Synthetic DATs and in-memory tables only. Run with python dev/launcher-tests/test_custom_inventory.py."""
import sqlite3
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

KIT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KIT))
import launcher_setup as setup
import launcher_hd as hd
import launcher_client as client
import install_crystalboy_items as items


class CustomInventory(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.execute("CREATE TABLE item_basic (itemid INTEGER PRIMARY KEY)")
        self.db.execute("CREATE TABLE char_inventory (itemId INTEGER, location INTEGER, slot INTEGER)")
        self.ids = (8110, 8111, 8112, 23033, 23867, 23868, 23869, 23875, 25723)
        self.calls = []

    def run_sql(self, cmd, **kw):
        self.assertIn("test_world", cmd)
        query = cmd[cmd.index("-e") + 1]
        self.assertTrue(query.startswith("SELECT "))
        self.calls.append(query)
        result = "".join(str(row[0]) + "\n" for row in self.db.execute(query))
        return SimpleNamespace(returncode=0, stdout=result)

    def check_inventory(self, pending=None, run=None):
        trove = SimpleNamespace(restore_pending=lambda: pending)
        cfg = dict(mariadb_dir="unused", db_pass="", db_name="test_world")
        with patch.dict(sys.modules, launcher_trove=trove):
            return setup.custom_inventory_problem(cfg, run=run or self.run_sql, log=lambda *_: None)

    def test_missing_definitions_only_block_when_owned(self):
        self.db.execute("INSERT INTO char_inventory VALUES (9999, 5, 24)")
        self.assertIsNone(self.check_inventory())
        self.db.executemany("INSERT INTO char_inventory VALUES (?, 5, ?)", [(n, i) for i, n in enumerate(self.ids)])
        before = self.db.total_changes
        problem = self.check_inventory()
        self.assertIn("Repair", problem)
        for item in self.ids:
            self.assertIn(str(item), problem)
        self.assertNotIn("9999", problem)
        self.assertEqual(self.db.total_changes, before)

    def test_repaired_world_and_no_inventory_scan_when_complete(self):
        self.db.execute("INSERT INTO char_inventory VALUES (8110, 5, 24)")
        self.assertIn("8110", self.check_inventory())
        self.db.executemany("INSERT INTO item_basic VALUES (?)", [(n,) for n in self.ids])
        self.calls.clear()
        self.assertIsNone(self.check_inventory())
        self.assertEqual(len(self.calls), 1)
        self.assertNotIn("char_inventory", self.calls[0])

    def test_restore_pending_and_unavailable_database(self):
        self.assertIsNone(self.check_inventory(pending={}))
        self.assertEqual(self.calls, [])
        self.assertIsNone(self.check_inventory(run=lambda *a, **kw: SimpleNamespace(returncode=1, stderr="offline")))


class ItemNames(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.kit = Path(tmp.name)
        self.game = self.kit / "game"
        self.ashita = self.kit / "ashita"
        self.pack = Path(hd.dats_dir(self.ashita)) / "EraDATs"
        self.backup = self.kit / "backups/hd-hidden/EraDATs" / items.DAT_REL

    def make(self, root, placeholder=None):
        size = 128
        data = bytearray(size * 4096)
        for it in items.ITEMS:
            name = placeholder if placeholder and it["id"] == 8110 else it["name"]
            offset = (it["id"] - items.FIRST_ID) * size
            record = bytearray(size)
            struct.pack_into("<III", record, 0x1C, 1, 12, 0)
            record[68:68 + len(name)] = name.encode("ascii")
            data[offset:offset + size] = items.rot_enc(record)
        path = root / items.DAT_REL
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def check_names(self):
        return client.hide_blank_recollections(str(self.kit), str(self.game), str(self.ashita), log=lambda *_: None)

    def test_move_only_conflicting_table_and_preserve_prior_backup(self):
        canonical = self.make(self.game)
        pack = self.make(self.pack, ".")
        other = pack.with_name("108.DAT")
        other.write_bytes(b"unrelated")
        old = pack.read_bytes()
        good = canonical.read_bytes()
        self.backup.parent.mkdir(parents=True)
        self.backup.write_bytes(b"prior")
        self.assertTrue(self.check_names())
        self.assertFalse(pack.exists())
        self.assertEqual(self.backup.read_bytes(), b"prior")
        self.assertEqual(Path(str(self.backup) + ".1").read_bytes(), old)
        self.assertEqual(other.read_bytes(), b"unrelated")
        self.assertEqual(canonical.read_bytes(), good)
        self.assertFalse(self.check_names())

    def test_keep_valid_malformed_and_custom_packs(self):
        self.make(self.game)
        for name in (None, "Custom name"):
            pack = self.make(self.pack, name)
            self.assertFalse(self.check_names())
            self.assertTrue(pack.exists())
        pack.write_bytes(b"bad")
        self.assertFalse(self.check_names())
        self.assertTrue(pack.exists())

    def test_keep_pack_when_base_labels_unavailable(self):
        pack = self.make(self.pack, ".")
        self.assertFalse(self.check_names())
        self.make(self.game, ".")
        self.assertFalse(self.check_names())
        self.assertTrue(pack.exists())


if __name__ == "__main__":
    unittest.main()
