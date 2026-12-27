"""Offline Squad gear information checks using an in-memory database."""
from pathlib import Path
import sqlite3
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import launcher_squad as squad


class GearInfo(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.executescript("""
            CREATE TABLE item_equipment (itemId, level, jobs);
            CREATE TABLE item_mods (itemId, modId, value);
            CREATE TABLE item_mods_pet (itemId, modId, value, petType);
            CREATE TABLE item_weapon (itemId, dmg, delay);
            INSERT INTO item_equipment VALUES (12384,69,192), (14228,52,16384);
            INSERT INTO item_mods VALUES (14228,5,15);
            INSERT INTO item_mods_pet VALUES (14228,25,10,1), (14228,27,-2,1);
        """)

    def details(self, item):
        with patch.object(squad, "load_mod_names", return_value={5: "MP", 25: "ACC", 27: "ENMITY"}):
            return squad.item_stats(self.db, item)

    def test_admiral_world_mask(self):
        self.assertEqual(self.details(12384), ["Lv69  Server jobs: PLD DRK"])
        self.db.execute("UPDATE item_equipment SET jobs = 193 WHERE itemId = 12384")
        self.assertEqual(self.details(12384), ["Lv69  Server jobs: WAR PLD DRK"])

    def test_nearly_all_jobs(self):
        all_jobs = (1 << len(squad.JOBS)) - 1
        self.db.execute("UPDATE item_equipment SET jobs = ?", (all_jobs - 1,))
        self.assertIn("Server jobs: MNK WHM", self.details(12384)[0])
        self.db.execute("UPDATE item_equipment SET jobs = ?", (all_jobs,))
        self.assertIn("All squad jobs", self.details(12384)[0])

    def test_avatar_bonus_separate(self):
        self.assertEqual(self.details(14228), [
            "Lv52  Server jobs: SMN", "MP+15",
            "Avatar (outside auto-equip score): Accuracy+10 Enmity-2",
        ])

    def test_older_schema(self):
        self.db.execute("DROP TABLE item_mods_pet")
        self.assertEqual(self.details(14228)[-1], "MP+15")


if __name__ == "__main__":
    unittest.main()
