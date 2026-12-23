"""Craftzilla with an established XITrove. Run python dev/armory/test_craft_stock.py from the kit."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

KIT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KIT))
sys.path.insert(0, str(KIT / "dev" / "armory"))
import armory_service as hub
import launcher_armory as launcher
import test_app_trove as fixture


class CraftStock(unittest.TestCase):
    def setUp(self):
        self.catalog = sorted(json.loads((KIT / "craftzilla_items.json").read_text(encoding="utf-8"))["items"])

    def card(self, items):
        db = fixture.world()
        self.addCleanup(db.close)
        db.execute("DELETE FROM char_inventory WHERE itemId = 4096")  # Fire Crystals in XITrove only
        db.execute("CREATE TABLE warehouse_craft (accid INTEGER, owner TEXT, itemid INTEGER, quantity INTEGER)")
        db.executemany("INSERT INTO warehouse_craft VALUES (1000, '', ?, 3)", [(i,) for i in items])
        db.commit()
        craft = dict(fixture.Z.CRAFT_WORLD, items=frozenset(items))

        def has(cur, table):
            return bool(cur.execute("SELECT 1 FROM sqlite_master WHERE name = ?", (table,)).fetchone())

        with patch.object(launcher, "_has", has):
            return launcher.build_card(db, 1, craft=craft, trove=True)

    def test_first_crystal_at_either_side_of_the_old_cutoff(self):
        for n in (399, 400):
            with self.subTest(lower_ids=n):
                card = self.card(self.catalog[:n] + [4096])
                self.assertEqual(dict(card["craft"]["bags"]).get(4096), 15)  # 12 in plain stacks, 3 in craft storage
                self.assertEqual(dict(hub.clean_card(card)["craft"]["bags"]).get(4096), 15)

    def test_entire_catalog_to_owners_phone(self):
        card = self.card(self.catalog)
        self.assertEqual([i for i, _ in card["craft"]["bags"]], self.catalog)
        with tempfile.TemporaryDirectory() as folder:
            arm = hub.Armory(folder)
            body = json.dumps({"cards": [card]}).encode()
            self.assertLess(len(body), hub.MAX_BODY)
            self.assertEqual(arm.sync("owner", json.loads(body))["results"][card["name"]], "ok")
            mine = hub.Armory(folder).me("owner")["cards"][0]
            self.assertEqual(mine["craft"]["bags"], card["craft"]["bags"])
            stock = dict(mine["craft"]["bags"])
            self.assertEqual(stock[640], 98)   # carried + safe + plain + craft storage, signed stack excluded
            self.assertEqual(stock[12432], 4)  # one worn copy excluded
            for i in list(range(4096, 4104)) + list(range(4238, 4246)) + [self.catalog[-1]]:
                self.assertGreater(stock[i], 0)
            self.assertEqual(sum(len(b["items"]) for b in mine["bags"]), hub.BAG_STACKS)
            self.assertNotIn("craft", hub.public_card(mine))
            self.assertFalse(arm.me("other")["cards"])

    def test_hub_accepts_long_stock_on_its_own_and_keeps_report_limits(self):
        rows = [[i, 2] for i in self.catalog]
        self.assertEqual(hub.clean_craft({"bags": rows})["bags"], rows)
        self.assertEqual(hub.clean_craft({"bags": [[0, 1], [65535, 1], [4096, 0], [4097, 100000]]})["bags"], [[4097, 99999]])
        report = hub.clean_craft_report({"used": [{"item": i, "count": 1} for i in self.catalog]})
        self.assertEqual(len(report["used"]), 400)

    def test_max_stock_and_full_bags_fit_separate_requests(self):
        rows = [[10000 + i, 99999] for i in range(8192)]
        self.assertEqual(len(json.dumps(rows)), 128 * 1024)
        items = [[10000 + i, 99, "\u00e9" * 17, 0] for i in range(hub.BAG_STACKS)]
        cards = [dict(name=n, craft={"bags": rows}, bags=[{"bag": "XITrove", "items": items}]) for n in ("One", "Two")]
        parts = launcher.sync_parts(cards)
        self.assertEqual([len(part) for part in parts], [1, 1])
        for part in parts:
            name = part[0]["name"]
            body = json.dumps({"cards": part, "visibility": {name: "public"}, "memorial": []}).encode()
            self.assertLess(len(body), launcher.SYNC_PART)
            self.assertLess(len(body), hub.MAX_BODY)
            self.assertEqual(hub.clean_card(part[0])["craft"]["bags"], rows)
        with self.assertRaisesRegex(ValueError, "too many crafting materials"):
            hub.clean_card(dict(cards[0], craft={"bags": rows + [[4096, 1]]}))
        for item in items:
            item[2] = "\u00e9" * 40
        with self.assertRaisesRegex(ValueError, "card too big"):
            hub.clean_card(cards[0])


if __name__ == "__main__":
    unittest.main()
