"""(2026-12-27, Hurami) An Era+ character uses the XIFO app as a regular one does: Craftzilla with the auction house and
Era+'s own rates, and the Market tab. An Era character's stay closed. Run: python dev/armory/test_era_plus_app.py
(Ventures: dev/ventures/test_venture_game.py)"""
import tempfile
import unittest

import test_app20_market as T

L, A, Z = T.L, T.A, T.Z


def world(plus):
    conn = T.world(6)
    if plus:
        conn.execute("INSERT INTO char_vars VALUES (1, '[HC]Plus', 1)")
        conn.commit()
    return conn


class EraPlusApp(unittest.TestCase):
    def setUp(self):
        saved = L._has
        L._has = lambda cur, table: bool(cur.execute("SELECT 1 FROM sqlite_master WHERE name = ?", (table,)).fetchall())
        self.addCleanup(setattr, L, "_has", saved)

    def test_card(self):
        craft = dict(Z.CRAFT_WORLD, rate={0: 5.0, 6: 1.0, 7: 2.0}, hq={0: 3.0, 6: 1.0})
        rates = {0: 5.0, 6: 1.0, 7: 2.0}
        plus = L.build_card(world(True), 1, rates=rates, craft=craft)
        era = L.build_card(world(False), 1, rates=rates, craft=craft)
        self.assertEqual((plus["craft"]["ah"], plus["craft"]["rate"], plus["craft"]["hq"], plus["fishing"]["rate"]), (True, 2.0, 1.0, 2.0))
        self.assertEqual((era["craft"]["ah"], era["craft"]["rate"], era["craft"]["hq"], era["fishing"]["rate"]), (False, 1.0, 1.0, 1.0))
        self.assertTrue(plus["hardcore"]["plus"])
        self.assertNotIn("plus", era["hardcore"])

    def test_rates_have_the_era_plus_row(self):
        self.assertEqual(L.fishing_rates()[L.ERA_PLUS_ROW], 2.0)
        self.assertEqual(L.fishing_rates(key="map.CRAFT_CHANCE_MULTIPLIER")[L.ERA_PLUS_ROW], 2.0)

    def test_market_orders(self):
        rep = {"id": "m-1", "char": "Hurami", "catches": [], "skill": 0, "gil": 0, "gilFound": 0, "bait": [],
               "market": {"buys": [{"item": 640, "stack": 0, "price": 200}], "sells": []}}
        for plus, gil in ((True, 4800), (False, 5000)):
            conn = world(plus)
            self.assertEqual(L.apply_reports(conn, [rep], lambda s: None), ["m-1"])
            self.assertEqual(T.gil(conn), gil)

    def test_the_hub_takes_its_orders(self):
        arm = A.Armory(tempfile.mkdtemp())
        for name, hc in (("Plusone", {"mode": 6, "plus": True}), ("Eraline", {"mode": 6}), ("Ironman", {"mode": 1, "plus": True})):
            arm.sync("o" * 32, {"cards": [dict(Z.card(), name=name, hardcore=hc)]})
        body = {"market": {"buys": [{"item": 640, "price": 200}]}, "catches": []}
        ask = lambda name: arm.fish("o" * 32, dict(body, id="report-" + name, char=name))
        self.assertTrue(ask("Plusone").get("ok"))
        self.assertIn("auction house", ask("Eraline")["error"])
        self.assertIn("auction house", ask("Ironman")["error"])


if __name__ == "__main__":
    unittest.main()
