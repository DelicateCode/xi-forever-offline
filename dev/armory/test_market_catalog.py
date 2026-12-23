"""Offline SQLite -> launcher request bodies -> hub -> paired phone. No game or network."""
import json
import os
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
import armory_service as hub
import launcher_armory as armory
import launcher_market as mk


SCARCE = {13952: ("ochiudos_kote", 19), 14259: ("bastokan_subligar", 20), 15405: ("barons_slops", 20)}


def stocked(groups=4000, distinct=False):
    """Every regular group has two offers. The three single offers rank last by count."""
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript("""
            CREATE TABLE auction_house(itemid, stack, price, sale DEFAULT 0, buyer_name, sell_date, seller, date);
            CREATE TABLE item_basic(itemid PRIMARY KEY, name, stackSize, flags, aH);
            CREATE TABLE item_equipment(itemid, level, jobs);
            CREATE TABLE item_weapon(itemid, dmg, delay);
            CREATE TABLE item_mods(itemid, modId, value);
        """)
        kinds = 1 if distinct else 2
        db.executemany("INSERT INTO item_basic VALUES (?,?,12,0,35)",
                       ((i, "some_item_name_%d" % i) for i in range(1, groups // kinds + 2)))
        db.executemany("INSERT INTO auction_house(itemid,stack,price) VALUES (?,?,?)",
                       ((i // kinds + 1, i % kinds, p) for i in range(groups) for p in (200, 100)))
        if distinct:
            db.execute("INSERT INTO auction_house(itemid,stack,price,sale,sell_date) "
                       "SELECT DISTINCT itemid,0,100,90,1700000000 FROM auction_house")
            db.execute("INSERT INTO item_equipment SELECT itemid,75,4194303 FROM item_basic")
            db.execute("INSERT INTO item_mods SELECT itemid,1,3 FROM item_basic")
        for item, (name, category) in SCARCE.items():
            db.execute("INSERT INTO item_basic VALUES (?,?,1,0,?)", (item, name, category))
            db.execute("INSERT INTO item_equipment VALUES (?,34,6146)", (item,))
            db.execute("INSERT INTO item_mods VALUES (?,1,5)", (item,))
            db.execute("INSERT INTO auction_house(itemid,stack,price) VALUES (?,0,99000)", (item,))
        db.execute("INSERT INTO auction_house(itemid,stack,price,buyer_name) VALUES (13952,0,1,'claimed')")
        db.execute("INSERT INTO auction_house(itemid,stack,price,sale,sell_date) VALUES (13952,0,100,95,10)")
        cur = db.cursor()
        return mk.snapshot(cur, [], lambda ids: armory.item_names(cur, ids), mk.FEES, now=123, mods={1: "DEF"})


def requests(market):
    first = mk.fit(market)
    yield {"cards": [], "market": first}
    for part in mk.rest_parts(market, first):
        yield {"cards": [], "market_more": part}


class Catalog(unittest.TestCase):
    def sync(self, market):
        with tempfile.TemporaryDirectory() as folder:
            server = hub.Armory(folder)
            for body in requests(market):
                wire = json.dumps(body).encode()
                self.assertLessEqual(len(wire), mk.MAX_SEND)
                self.assertLess(len(wire), hub.MAX_BODY)
                server.sync("owner", json.loads(wire))
            server.sync("owner", {"cards": [], "market_more": {"at": 0, "on": [[60000, 1, 1, 1]]}})
            self.assertIsNone(server.me("other")["market"])
            return hub.Armory(folder).me("owner")["market"]

    def test_scarce_gear_and_both_stack_kinds_survive(self):
        market = self.sync(stocked())
        self.assertEqual(len(market["on"]), 4003)
        self.assertEqual(market["on"][:2], [[1, 0, 100, 2], [1, 1, 100, 2]])
        for item, (name, category) in SCARCE.items():
            self.assertIn([item, 0, 99000, 1], market["on"])
            self.assertEqual(market["names"][str(item)], name.replace("_", " ").title())
            self.assertEqual(market["info"][str(item)], [category, 34, 6146])
            self.assertEqual(market["stats"][str(item)], "DEF 5")
        self.assertEqual(market["hist"], [[13952, 0, 95, 10]])

    def test_metadata_alone_exceeds_one_body(self):
        m = stocked(8000)
        for i in range(20000, 28000):
            m["items"][str(i)] = [1, 1]
            m["names"][str(i)] = "long name " + "\u00e9" * 30
        m["sold"] = [[20000 + i, 0, 100, 42] for i in range(6000)]
        m["hist"] = [[1, i % 2, 5000 + i, 300 - i] for i in range(10)]
        m["mine"] = [["Player", 13952, 0, 99000, 1]]
        m["sales"] = [["Player", 20001, 0, 100, 1]]
        expected = json.dumps(m)
        result = self.sync(m)
        self.assertEqual(json.dumps(m), expected)
        for key in m:
            self.assertEqual(result[key], m[key], key)

    def test_scarce_gear_in_continuation_keeps_prices_categories_and_stats(self):
        m = stocked(distinct=True)
        self.assertEqual(len(m["on"]), 4003)
        first = mk.fit(m)
        self.assertLess(len(first["on"]), 4000)
        self.assertTrue(all(r[0] not in SCARCE for r in first["on"]))
        complete = self.sync(m)
        for key in ("on", "names", "info", "items", "stats", "sold", "hist"):
            self.assertEqual(complete[key], m[key], key)

    def test_entire_catalog_and_overflow(self):
        self.assertEqual(mk.LISTINGS, hub.MARKET_LINES)
        self.assertEqual(mk.CATALOG, hub.MARKET_ITEMS)
        self.assertEqual(mk.HISTORY, hub.MARKET_HISTORY)
        self.assertGreaterEqual(mk.LISTINGS, 14320)  # shipped non-gil items without NoAuction, singles and stacks
        m = stocked(mk.LISTINGS - 3)
        self.assertEqual(self.sync(m)["on"], m["on"])
        with self.assertRaisesRegex(ValueError, "listing"):
            stocked(mk.LISTINGS - 2)

    def test_limits_and_repeated_parts(self):
        rows = [[i, 0, 1, 1] for i in range(1, hub.MARKET_LINES + 2)]
        first = hub.clean_market({"on": rows})
        self.assertEqual(len(first["on"]), hub.MARKET_LINES)
        have = hub.clean_market({"on": rows[:10]})
        hub.merge_market(have, first)
        hub.merge_market(have, hub.clean_market({"on": rows[-1:]}))
        self.assertEqual(have["on"], rows[:-1])
        self.assertEqual(hub.MARKET_ORDERS, 24)
        self.assertEqual(hub.MAX_BODY, 512 * 1024)
        self.assertEqual(mk.MAX_SEND, 480 * 1024)

    def test_oversize_indivisible_fields_are_not_sent(self):
        with self.assertRaises(ValueError):
            mk.fit({"at": 1, "mine": [["x" * 1024, 1, 0, 1, 1]]}, limit=500)
        with self.assertRaises(ValueError):
            mk.rest_parts({"at": 1, "names": {"1": "x" * 1024}}, {"at": 1}, limit=500)


if __name__ == "__main__":
    unittest.main()
