"""The kit's change to the bundled World Monitor (2026-12-27): the quest guide's "how to get this item" still works on a
server whose monster drop tables are gone (Phoenix moved drop lists into the zone data in December 2026). Offline:
a stand-in database, the World map's own drops.json. Never loads a player's server or configuration."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

KIT = Path(__file__).resolve().parents[2]
MONITOR = KIT / "world-monitor"
sys.path.insert(0, str(MONITOR))
import world_monitor as wm  # noqa: E402


class GoneTable(Exception):
    pass


class StandIn(wm.Database):
    """A Database whose queries are answered here. tables: whether mob_droplist and mob_groups exist."""

    def __init__(self, tables, drop_rows=()):
        super().__init__({})
        self.tables, self.drop_rows, self.asked = tables, list(drop_rows), []

    def query(self, sql, params=()):
        self.asked.append(sql)
        if "information_schema.tables" in sql:
            return [(2 if self.tables else 0,)]
        if "mob_droplist" in sql:
            if not self.tables:
                raise GoneTable("Table 'xidb.mob_droplist' doesn't exist")
            return list(self.drop_rows)
        if "synth_recipes" in sql:
            return []
        if "auction_house" in sql:
            return [(0, None)]
        raise AssertionError("unexpected query: " + sql)


class DropsWithoutTables(unittest.TestCase):
    def setUp(self):
        wm._DROPS["key"], wm._DROPS["by_id"] = None, {}

    def write(self, data):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        path = os.path.join(temp.name, "drops.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        return path

    def test_file_drops_reads_the_world_maps_file(self):
        path = self.write({"v": 1,
                           "items": {"beehive_chip": ["Beehive Chip", "", {"id": 912}], "no_id": ["x", "", {}]},
                           "drops": {"beehive_chip": [[101, "Giant Bee", 240], [107, "Death Wasp", 0.67]], "no_id": [[1, "x", 5]]}})
        self.assertEqual(wm.file_drops(912, path), [("Giant Bee", 101, 24.0), ("Death Wasp", 107, 0.067)])
        self.assertEqual(wm.file_drops(913, path), [])

    def test_file_drops_survives_a_missing_or_broken_file(self):
        self.assertEqual(wm.file_drops(912, os.path.join(tempfile.gettempdir(), "no-such-drops.json")), [])
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        broken = os.path.join(temp.name, "drops.json")
        with open(broken, "w", encoding="utf-8") as f:
            f.write("{not json")
        self.assertEqual(wm.file_drops(912, broken), [])

    def test_file_drops_reads_again_when_the_file_changes(self):
        path = self.write({"items": {"a": ["A", "", {"id": 1}]}, "drops": {"a": [[5, "One", 100]]}})
        self.assertEqual(wm.file_drops(1, path), [("One", 5, 10.0)])
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"items": {"a": ["A", "", {"id": 1}]}, "drops": {"a": [[5, "One", 100], [6, "Another", 50]]}}, f)
        self.assertEqual(len(wm.file_drops(1, path)), 2)

    def test_without_the_tables_the_guide_gets_drops_from_the_file(self):
        self.assertTrue(os.path.exists(wm.DROPS_FILE), "the bundle has atlas/public/game/drops.json")
        data = json.loads(Path(wm.DROPS_FILE).read_text(encoding="utf-8"))
        slug = max(data["drops"], key=lambda k: len(data["drops"][k]))
        item_id = data["items"][slug][2]["id"]
        db = StandIn(tables=False)
        got = db.item_sources(item_id)
        self.assertFalse(any("FROM mob_droplist" in sql for sql in db.asked), "the gone table is never asked for")
        self.assertTrue(0 < len(got["drops"]) <= 10)
        for row in got["drops"]:
            self.assertEqual(set(row), {"mob", "zone", "kind", "rate"})
            self.assertEqual(row["kind"], "drop")
        zones = {r[0] for r in data["drops"][slug]}
        self.assertTrue({d["zone"] for d in got["drops"]} <= zones)
        # only where the player can go
        keep = sorted(zones)[0]
        only = db.item_sources(item_id, zone_ok=lambda z: z == keep)
        self.assertTrue(only["drops"] and all(d["zone"] == keep for d in only["drops"]))
        # the table check is not repeated for every item
        self.assertEqual(sum("information_schema" in sql for sql in db.asked), 1)

    def test_with_the_tables_the_database_is_still_asked(self):
        db = StandIn(tables=True, drop_rows=[("Giant_Bee", 101, 240, 0, 1000), ("Giant_Bee", 101, 100, 0, 1000),
                                             ("Thief_Bee", 102, 0, 2, 1000), ("Grouped", 103, 500, 1, 500)])
        got = db.item_sources(912)["drops"]
        self.assertIn({"mob": "Giant Bee", "zone": 101, "kind": "drop", "rate": 24.0}, got)
        self.assertIn({"mob": "Thief Bee", "zone": 102, "kind": "steal", "rate": 0.0}, got)
        self.assertIn({"mob": "Grouped", "zone": 103, "kind": "drop", "rate": 25.0}, got)
        self.assertEqual(len(got), 3)


if __name__ == "__main__":
    unittest.main()
