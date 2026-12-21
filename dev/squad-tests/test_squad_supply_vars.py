"""Run from the kit with python dev/squad-tests/test_squad_supply_vars.py. Uses SQLite in memory."""
import os
import tempfile
import unittest
from unittest.mock import patch

from test_squad_one_name import LAYOUT, block, world
import launcher_passport as pp
import launcher_squad_backup as sb


class SupplyBackup(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.kit = folder.name
        self.db = world()
        self.addCleanup(self.db.close)
        for change in (patch.object(pp, "in_game", return_value=False),
                       patch.object(pp, "squad_layout", return_value=LAYOUT),
                       patch.object(pp, "table_columns", lambda cur, table: LAYOUT[table] + ["charid"])):
            change.start()
            self.addCleanup(change.stop)
        self.db.executescript("""
            INSERT INTO squad_mate (id, charid, slot, name) VALUES (11, 1, 1, 'Mira'), (12, 1, 2, 'Koten'), (50, 2, 1, 'Lyra');
            INSERT INTO char_vars VALUES (1, '[SqM]11:4123', 2), (1, '[SqJ]12:4202', 4), (1, 'SQUAD_FOODU_11', 1),
                                         (1, '[SqM]99:4123', 6), (2, '[SqJ]50:4202', 3);
        """)

    def stock(self):
        return dict(self.db.execute("SELECT varname, value FROM char_vars WHERE charid = 1"))

    def test_file_round_trip_after_ids_change(self):
        data = sb.backup(self.db, self.kit, 1)
        self.assertEqual(dict(data["vars"]), {"[SqM]11:4123": 2, "[SqJ]12:4202": 4})
        again = sb.load(sb.save(os.path.join(self.kit, "test.xisquad"), data))
        self.db.execute("UPDATE char_vars SET value=1 WHERE charid=1 AND varname='[SqM]11:4123'")
        sb.restore(self.db, self.kit, 1, again)
        self.assertEqual(self.stock(), {"[SqM]51:4123": 2, "[SqJ]52:4202": 4, "SQUAD_FOODU_11": 1, "[SqM]99:4123": 6})
        self.assertEqual(self.db.execute("SELECT varname, value FROM char_vars WHERE charid=2").fetchall(),
                         [("[SqJ]50:4202", 3)])

    def test_legacy_file_only_preserves_stock_for_identical_mates(self):
        sb.restore(self.db, self.kit, 1, {"character": "Tester", "version": 1,
                                          "squad": block((11, 1, "Mira"), (12, 2, "Different"))})
        self.assertEqual(self.stock(), {"[SqM]51:4123": 2, "SQUAD_FOODU_11": 1, "[SqM]99:4123": 6})

    def test_empty_supply_snapshot_does_not_gain_items(self):
        sb.restore(self.db, self.kit, 1, {"character": "Tester", "version": sb.VERSION, "vars": [],
                                          "squad": block((11, 1, "Mira"), (12, 2, "Koten"))})
        self.assertEqual(self.stock(), {"SQUAD_FOODU_11": 1, "[SqM]99:4123": 6})


if __name__ == "__main__":
    unittest.main()
