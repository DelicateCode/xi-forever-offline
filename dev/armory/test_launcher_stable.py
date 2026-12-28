"""Exercise the paired launcher and game file protocol without a world, a database, or a live Hub."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import launcher_app_stable as stable
import launcher_ventures as ventures


CHAR = "C|123|Sandy|1797300000|0|1|1794800000|4|29|86400|1|Star|Bird|2|0|99|88|77|66|220|95|128|16|2|3|1886417008|0|4"
EMPTY = "C|124|Zuzu|1797300000|0|1|0|0|0|86400|2|||0|0|0|0|0|0|0|0|0|0|0|0|0|0|0"
FOOD = "F|123|4545|12|bunch_of_gysahl_greens"
FIRST = 1797300000001


def wish(i=0, **fields):
    w = {"id": FIRST + i, "char": "Sandy", "charId": 123, "created": 1794800000,
         "action": "watch", "arg": 0, "slot": 0, "days": 0, "at": 1797300000}
    w.update(fields)
    return w


class TestStable(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.server = folder.name
        os.makedirs(stable.folder(self.server))
        self.sheet = Path(stable.sheet_path(self.server))
        self.inbox = Path(stable.wishes_path(self.server))
        self.clock = 12345
        self.relay = stable.Relay(lambda: self.clock)
        self.calls, self.wishes = [], []
        self.active = self.forgot = False
        self.write(CHAR, FOOD, EMPTY)

    def write(self, *rows):
        text = "\n".join(["V|1", *rows, f"E|{len(rows) + 1}"]) + "\n"
        self.sheet.write_text(text, encoding="utf-8")

    def hub(self, path, body):
        self.calls.append((path, body))
        if path.endswith("/taken"):
            return {"ok": True}
        self.assertEqual(path, "/armory/api/stable/sheet")
        if self.forgot and "same" in body:
            return {"again": True}
        return {"ok": True, "wishes": self.wishes, "active": self.active, "hash": body.get("hash", body.get("same"))}

    def poll(self):
        return self.relay.once(self.server, self.hub)

    def test_protocol(self):
        self.write(CHAR, FOOD, EMPTY, f"D|{FIRST}|123|1|Watched over StarBird.|1797301000")
        self.assertEqual(self.poll(), (0, 2))
        sent = self.calls[0][1]
        self.assertTrue(sent["complete"])
        c, other = sent["chars"]
        self.assertIs(c["enabled"], True)
        self.assertEqual((c["id"], c["created"], c["stage"], c["day"], c["color"]), (123, 1794800000, 4, 29, 2))
        self.assertEqual((c["firstName"], c["lastName"], c["carePlan"], c["affection"]), ("Star", "Bird", 1886417008, 220))
        self.assertEqual(c["foods"], [{"id": 4545, "count": 12, "name": "Bunch of Gysahl Greens"}])
        self.assertEqual((other["id"], other["created"], other["foods"]), (124, 0, []))
        self.assertEqual(sent["results"], [{"id": FIRST, "char": "Sandy", "ok": True, "text": "Watched over StarBird.", "at": 1797301000}])

    def test_no_partial_uploads_or_queue_loss(self):
        self.inbox.write_text("untouched", encoding="ascii")
        self.sheet.unlink()
        self.assertEqual(self.poll(), (0, 0))
        for bad in ("V|1", "V|1\n" + CHAR, "V|1\nE|3", "V|2\nE|1", "V|1\nC|123\nE|2", "V|1\n" + FOOD + "\nE|2"):
            self.sheet.write_text(bad, encoding="utf-8")
            self.assertEqual(self.poll(), (0, 0))
        self.assertFalse(self.calls)
        self.assertEqual(self.inbox.read_text(), "untouched")

    def test_hash_and_hub_restart(self):
        self.poll()
        digest = self.calls[0][1]["hash"]
        self.poll()
        self.assertEqual(self.calls[-1][1], {"same": digest})
        self.forgot = True
        self.poll()
        self.assertEqual(self.calls[-2][1], {"same": digest})
        self.assertEqual(self.calls[-1][1], self.calls[0][1])
        self.write()
        self.assertEqual(self.poll(), (0, 0))
        self.assertEqual(self.calls[-1][1]["chars"], [])

    def test_order_retry_and_game_results(self):
        self.wishes = [wish(4, action="report"), wish(), wish(2, action="feed", arg=4545), wish(1, action="walk", arg=3),
                       wish(3, action="plan", arg=12, slot=3, days=7), wish()]
        self.assertEqual(self.poll(), (5, 2))
        self.assertEqual(self.calls[-1][0], "/armory/api/stable/taken")
        self.assertEqual(len(self.calls[-1][1]["taken"]), 5)
        lines = [f"{FIRST + i}|123|1794800000|{s}\n" for i, s in enumerate(
            ["watch|0|0|0", "walk|3|0|0", "feed|4545|0|0", "plan|12|3|7", "report|0|0|0"])]
        self.assertEqual(self.inbox.read_bytes(), "".join(lines).encode())
        self.relay = stable.Relay()
        with patch.object(os, "replace", side_effect=AssertionError("no duplicate writes")):
            self.assertEqual(self.poll(), (0, 2))   # lost /taken
            for w in self.wishes:
                w["handed"] = True
            self.assertEqual(self.poll(), (0, 2))
            self.assertTrue(self.calls[-1][0].endswith("/sheet"))
        self.write(CHAR.replace("|0|1|1794800000", f"|{FIRST + 2}|1|1794800000"), EMPTY)
        self.assertEqual(self.poll(), (0, 2))
        self.assertEqual(self.inbox.read_text(), "".join(lines[3:]))
        self.inbox.unlink()                          # restore only pending wishes
        self.assertEqual(self.poll(), (2, 2))
        self.assertEqual(self.inbox.read_text(), "".join(lines[3:]))

    def test_refusals_and_malformed_values(self):
        self.wishes = [wish(i, **arg) for i, arg in enumerate([
            {"char": "Another"}, {"charId": 999}, {"created": 1794800001}, {"char": "Zuzu", "charId": 124, "created": 0},
            {"action": "feed", "arg": 65535}, {"action": "walk", "arg": 4}, {"action": "plan", "slot": 4, "days": 1},
            {"action": "plan", "arg": 13, "days": 7}, {"action": "plan", "days": 8}, {"action": "plan"},
            {"arg": False}, {"slot": 1}, {"action": "watch|0|0|0\n123"}, {"action": "report", "days": 1},
        ])]
        self.wishes.extend([None, {}, wish(id=1.5), wish(id=stable.MAX_ID + 1)])
        self.assertEqual(self.poll(), (0, 2))
        denied = self.calls[-1][1]["taken"]
        self.assertEqual(len(denied), 14)
        self.assertTrue(all(not a["ok"] and a["why"] for a in denied))
        self.assertFalse(self.inbox.exists())
        self.write(CHAR.replace("|0|1|1794800000", "|0|0|1794800000"))
        self.wishes = [wish()]
        self.assertEqual(self.poll(), (0, 1))
        self.assertFalse(self.calls[-1][1]["taken"][0]["ok"])

    def test_io_failure_keeps_queue_and_does_not_ack(self):
        self.wishes = [wish()]
        self.poll()
        before = self.inbox.read_bytes()
        self.wishes.append(wish(1))
        with patch.object(os, "replace", side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                self.poll()
        self.assertEqual(self.inbox.read_bytes(), before)
        self.assertTrue(self.calls[-1][0].endswith("/sheet"))
        self.assertEqual(self.poll(), (1, 2))

    def test_delivered_feed_retries_defer_inventory_changes_to_game(self):
        self.wishes = [wish(action="feed", arg=4545)]
        self.assertEqual(self.poll(), (1, 2))
        line = self.inbox.read_bytes()
        self.write(CHAR)                              # last item spent in game after hand-off
        self.assertEqual(self.poll(), (0, 1))          # Hub lost the receipt
        self.assertTrue(self.calls[-1][1]["taken"][0]["ok"])
        self.assertEqual(self.inbox.read_bytes(), line)
        self.wishes[0]["handed"] = True
        self.inbox.unlink()                           # missing local file, receipt reached Hub
        self.assertEqual(self.poll(), (1, 1))
        self.assertEqual(self.inbox.read_bytes(), line)
        self.assertTrue(self.calls[-1][0].endswith("/sheet"))

    def test_only_an_active_phone_or_new_request_needs_quick_polling(self):
        self.poll()
        self.clock += 5
        self.assertFalse(self.relay.due())
        self.active = True
        self.poll()
        self.assertFalse(self.relay.due())
        self.clock += 3
        self.assertTrue(self.relay.due())
        self.active = False
        self.wishes = [wish()]
        self.poll()
        self.clock += 3
        self.assertTrue(self.relay.due())
        self.clock += 20
        self.assertFalse(self.relay.due())

    def test_ventures_hook_honors_pairing_and_hub_backoff(self):
        r = ventures.Relay({"server_dir": self.server}, self.server, caller=self.hub, engine=None, ui=None, clock=lambda: self.clock)
        r.paired = lambda: False
        self.assertIsNone(r.app_stable())
        self.assertFalse(self.calls)
        r.paired = lambda: True
        self.assertEqual(r.app_stable(), (0, 2))
        r.call = lambda *_: {"error": "the armory answered 404"}
        self.assertIsNone(r.app_stable())
        self.assertGreater(r.stable_down_until, self.clock)
        r.call = self.hub
        self.assertIsNone(r.app_stable())
        self.clock = r.stable_down_until + 1
        self.assertEqual(r.app_stable(), (0, 2))


    def test_supply_order_revalidated_at_launcher(self):
        self.write(CHAR, "X|123|guard|33|0|1|", "X|123|shop|4545|67|99|Gysahl Greens")
        c = stable.read_sheet(self.server)["chars"][0]
        for item, value in [(4545, 6601), (4545, 6700), (1, 6701)]:
            self.assertIsNotNone(stable.check_wish(c, wish(action="buy",arg=item,slot=value,days=33)))
        self.assertIsNone(stable.check_wish(c, wish(action="buy",arg=4545,slot=6703,days=33)))

    def test_routine_day_survives_delivery_retry(self):
        self.wishes = [wish(action="walk", arg=2, day=29)]
        self.assertEqual(self.poll(), (1, 2))
        self.assertEqual(self.poll(), (0, 2))
        self.assertTrue(self.inbox.read_text().endswith("|walk|2|0|0|29\n"))

    def test_trainer_rows_are_bounded_and_commands_stay_numeric(self):
        for line in ("X|123|quest|0|0|-1|", "X|123|care|1|1|2147483648|", "X|123|guard|1|0|1|extra|field"):
            self.write(CHAR, line)
            self.assertIsNone(stable.read_sheet(self.server))
        self.write(CHAR, "X|123|guard|111|0|1|")
        c = stable.read_sheet(self.server)["chars"][0]
        self.assertEqual(c["extras"], [dict(key="guard", a=111, b=0, c=1, label="")])
        for act, arg, slot in [("quest", 1, 0), ("ticket", 1, 3500), ("claim", 1000000000, 0),
                               ("date", 1400000000, 930000000), ("special", 2204, 0), ("card", 0, 0),
                               ("register", 35, 0), ("name", 0, 830), ("owner", 5, 3), ("refill", 4, 1)]:
            self.assertIsNone(stable.check_wish(c, wish(action=act, arg=arg, slot=slot, days=111)), act)
        for act, arg, slot in [("ticket", 1, 0), ("card", 0, 2), ("refill", 1, 2), ("special", 1, 0),
                               ("story", 3, 0), ("quest", 2, 0), ("name", 900, 1), ("retire\n", 0, 0)]:
            self.assertIsNotNone(stable.check_wish(c, wish(action=act, arg=arg, slot=slot, days=111)), act)


if __name__ == "__main__":
    unittest.main()
