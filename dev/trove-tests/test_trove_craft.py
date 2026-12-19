"""XITrove craft storage (2026-12-18): what the launcher has to know about it.

The map server keeps an account's crafting materials in warehouse_craft, one row per item with its total, and writes
every change to warehouse_log with the kinds of a squad bag (bput, btake, bmove, badd) and "bag=craft" in params. The
launcher changes it in one place only: a hardcore character that becomes a regular one brings its own materials to the
account's. Otherwise it must check the table's engine, work in a world without the table, count it in the account
report, and call it by its name when a restored character's transfers are listed.

Scratch databases on the test database server, as test_trove_bags.py.
Run: python test_trove_craft.py"""
import os, re, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trovetest as tt
from trovetest import ct, trove
from test_trove_guard import Base, ACC, CHAR, setUpModule, tearDownModule  # noqa: F401  (the same worlds and clean-up)
import test_trove_bags as tb
import launcher_hardcore as hc


def make_craft_table(conn):
    """The CREATE TABLE statement of warehouse_craft, from the server's own SQL file."""
    with open(tb.SERVER_SQL, encoding="utf-8") as handle:
        found = re.search(r"CREATE TABLE IF NOT EXISTS `warehouse_craft` \(.*?\) ENGINE=InnoDB[^;]*;", handle.read(), re.S)
    assert found, "the server's xitrove.sql has no warehouse_craft table"
    ct.run(conn, found.group(0))
    conn.commit()


def stock(conn, owner, itemid, qty):
    ct.run(conn, "INSERT INTO warehouse_craft (accid, owner, itemid, quantity) VALUES (?, ?, ?, ?)", (ACC, owner, itemid, qty))
    conn.commit()


class Craft(Base):
    def test_a_world_without_the_table_is_complete_and_one_with_it_is_checked(self):
        tt.transfer(self.home, ACC, CHAR, "put", 4112, 5)
        out = trove.preflight(tt.q(self.home), self.kit_home)
        self.home.rollback()
        self.assertTrue(out["start"], out)
        make_craft_table(self.home)
        stock(self.home, "", 640, 500)
        out = trove.preflight(tt.q(self.home), self.kit_home)
        self.home.rollback()
        self.assertTrue(out["start"] and not out["reasons"], out)
        ct.run(self.home, "ALTER TABLE warehouse_craft ENGINE = MyISAM")
        self.home.commit()
        out = trove.preflight(tt.q(self.home), self.kit_home)
        self.home.rollback()
        self.assertTrue(any("InnoDB" in r and "warehouse_craft" in r for r in out["reasons"]), out)

    def test_the_account_report_counts_the_materials(self):
        tt.transfer(self.home, ACC, CHAR, "put", 4112, 5)
        make_craft_table(self.home)
        info = trove.inspect(tt.q(self.home), ACC, kit=self.kit_home)
        self.home.rollback()
        self.assertEqual(info["craft_items"], 0)
        self.assertNotIn("craft storage", trove.report(info))                              # nothing in it: the report reads as before
        stock(self.home, "", 640, 500)
        stock(self.home, "", 4096, 12)
        info = trove.inspect(tt.q(self.home), ACC, kit=self.kit_home)
        self.home.rollback()
        self.assertEqual((info["items"], info["craft_items"]), (1, 2))
        self.assertIn("materials in the craft storage 2", trove.report(info))

    def test_a_restored_characters_deposit_is_named_as_the_craft_storage(self):
        tb.make_bag_table(self.home)
        make_craft_table(self.home)
        first = tt.transfer(self.home, ACC, CHAR, "put", 4112, 5)                          # the token the restored copy carries
        _, log_bag, _ = tb.give(self.home, ACC, CHAR, 4112, 4)
        _, log_craft, _ = tb.give(self.home, ACC, CHAR, 4112, 3)
        ct.run(self.home, "UPDATE warehouse_log SET params = ? WHERE id = ?", ("bput|actor=%d|bag=craft|slot=1|item=4112|qty=3|fp=0" % CHAR, log_craft))
        ct.run(self.home, "UPDATE char_vars SET value = ? WHERE charid = ? AND varname = '[WH]gen'", (first, CHAR))
        self.home.commit()
        info = trove.inspect(tt.q(self.home), ACC, kit=self.kit_home)
        self.home.rollback()
        means = {u["log_id"]: u["means"] for u in info["undone"]}
        self.assertEqual(set(means), {log_bag, log_craft})
        self.assertIn("squad mate's bag", means[log_bag])
        self.assertIn("craft storage", means[log_craft])
        self.assertNotIn("squad mate", means[log_craft])

    def test_a_restored_characters_crafts_are_named_when_they_touched_the_inventory(self):
        make_craft_table(self.home)
        tb.make_bag_table(self.home)
        first = tt.transfer(self.home, ACC, CHAR, "put", 4112, 5)
        logs = [tb.give(self.home, ACC, CHAR, 4112, n)[1] for n in (4, 3)]
        for log, keeps in zip(logs, (True, False)):                                        # one with a token, one that stayed in storage
            ct.run(self.home, "UPDATE warehouse_log SET op = 'synth', params = ? WHERE id = ?", (f"synth|actor={CHAR}|recipe=20004|put=1", log))
            if not keeps:
                ct.run(self.home, "UPDATE warehouse_log SET gen = 0 WHERE id = ?", (log,))
        ct.run(self.home, "UPDATE char_vars SET value = ? WHERE charid = ? AND varname = '[WH]gen'", (first, CHAR))
        self.home.commit()
        info = trove.inspect(tt.q(self.home), ACC, kit=self.kit_home)
        self.home.rollback()
        self.assertEqual([(u["log_id"], u["op"]) for u in info["undone"]], [(logs[0], "synth")])
        self.assertIn("crafted", info["undone"][0]["means"])
        trove.report(info)
        # a character whose token is the craft's own: that craft is in its copy, and nothing after it is missing
        token = tt.rows(self.home, "SELECT gen FROM warehouse_log WHERE id = ?", (logs[0],))[0][0]
        ct.run(self.home, "UPDATE char_vars SET value = ? WHERE charid = ? AND varname = '[WH]gen'", (token, CHAR))
        self.home.commit()
        info = trove.inspect(tt.q(self.home), ACC, kit=self.kit_home)
        self.home.rollback()
        self.assertEqual(info["undone"], [])

    def test_a_hardcore_characters_own_materials_join_the_accounts(self):
        if "owner" not in hc._columns(self.home.cursor(), "warehouse_item"):                 # (a template from before hardcore characters had their own)
            ct.run(self.home, "ALTER TABLE warehouse_item ADD COLUMN owner VARCHAR(24) NOT NULL DEFAULT '' AFTER accid")
            self.home.commit()
        created = tt.rows(self.home, "SELECT UNIX_TIMESTAMP(timecreated) FROM chars WHERE charid = ?", (CHAR,))[0][0]
        own = f"{CHAR}:{int(created or 0)}"
        cur = self.home.cursor()
        hc._release_own_trove(cur, CHAR)                                                    # a world without the table: nothing to do
        self.home.commit()
        make_craft_table(self.home)
        for owner, item, qty in (("", 640, 500), ("", 816, 3), (own, 640, 20), (own, 4096, 7), ("99999:1", 640, 8)):
            stock(self.home, owner, item, qty)
        hc._release_own_trove(cur, CHAR)
        self.home.commit()
        got = [tuple(r) for r in tt.rows(self.home, "SELECT owner, itemid, quantity FROM warehouse_craft ORDER BY owner, itemid")]
        want = [("", 640, 520), ("", 816, 3), ("", 4096, 7), ("99999:1", 640, 8)]
        self.assertEqual(got, want)
        hc._release_own_trove(cur, CHAR)                                                    # again: nothing is added twice
        self.home.commit()
        self.assertEqual([tuple(r) for r in tt.rows(self.home, "SELECT owner, itemid, quantity FROM warehouse_craft ORDER BY owner, itemid")], want)
        cur.close()


if __name__ == "__main__":
    unittest.main()
