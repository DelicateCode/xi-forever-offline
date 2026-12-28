"""Paired phone -> local Hub -> real launcher relay, with fixture game files only.
Run with python dev/armory/test_app_stable.py from the kit root.
"""
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1])]
import armory_service as hub
import launcher_app_stable as stable


class AppStableTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.folder = Path(cls.temp.name)
        cls.arm = hub.Armory(str(cls.folder / "hub"))
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), hub.make_handler(cls.arm, str(cls.folder)))
        cls.url = f"http://127.0.0.1:{cls.server.server_port}/armory/api/"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.temp.cleanup()

    def call(self, path, body=None, launcher=False, key=None, expected=200):
        header = "X-Armory-Key" if launcher else "X-Armory-Phone"
        req = Request(self.url + path, data=None if body is None else json.dumps(body).encode(),
                      headers={"Content-Type": "application/json", header: key or (self.key if launcher else self.phone)})
        try:
            with urlopen(req, timeout=5) as response:
                self.assertEqual(expected, response.status)
                return json.load(response)
        except HTTPError as e:
            with e:
                self.assertEqual(expected, e.code)
                return json.load(e)

    def setUp(self):
        self.char = "Bird" + chr(ord("a") + self.id_index())
        self.key = f"{self.id_index() + 1:048x}"
        self.phone = f"{self.id_index() + 1:032x}"
        self.game = self.folder / self.char
        Path(stable.folder(self.game)).mkdir(parents=True)
        self.relay = stable.Relay()
        code = self.call("pair", {}, launcher=True)["code"]
        self.assertTrue(self.call("claim", {"code": code})["ok"])
        self.card()
        self.snapshot()

    def id_index(self):
        return unittest.defaultTestLoader.getTestCaseNames(type(self)).index(self._testMethodName)

    def card(self, hardcore=None):
        self.call("sync", {"cards": [{"name": self.char, "mlvl": 12, "hardcore": hardcore}]}, launcher=True)

    def exchange(self):
        return self.relay.once(self.game, lambda p, b: self.call(p.split("/api/")[1], b, launcher=True))

    def snapshot(self, stage=2, born=1800000000, last=0, conditions=0, hunger=104, extras=()):
        lines = ["V|1", f"C|17|{self.char}|1800345624|{last}|1|{born}|{stage}|5|86400|1|Chocobo|Chocobo|0|0|"
                 f"4|4|4|4|255|44|{hunger}|{conditions}|0|0|808611856|0|0",
                 "F|17|4545|1|Gysahl Greens"]
        lines.extend("X|17|" + x for x in extras)
        if last:
            lines.append(f"D|{last}|17|1|Biscuit served Gysahl Greens.|1800345624")
        Path(stable.sheet_path(self.game)).write_text("\n".join(lines + [f"E|{len(lines)}"]) + "\n", encoding="utf-8")
        self.assertEqual(self.exchange(), (0, 1))

    def view(self):
        return self.call("stable?char=" + self.char.lower())

    def wish(self, **fields):
        data = dict(char=self.char, charId=17, created=1800000000, day=5, after=0, action="watch", arg=0, slot=0, days=0)
        data.update(fields)
        return self.call("stable/wish", data)

    def test_separate_launcher_and_phone_permissions(self):
        self.call("stable/sheet", {}, expected=403)
        self.call("stable/taken", {}, expected=403)
        self.call("stable?char=" + self.char, key="b"*32, expected=403)
        self.call("stable/wish", {"char": self.char}, launcher=True, expected=403)
        self.assertIn("error", self.call("stable?char=Missing"))
        self.assertIn("error", self.wish(char="Missing"))
        self.assertNotIn("foods", json.dumps(self.call("me")))
        self.assertNotIn("stable", json.dumps(self.call("c/" + self.char)))

    def test_delivery_is_not_game_confirmation(self):
        original = self.view()
        self.assertEqual(original["char"]["foods"][0]["count"], 1)
        request = self.wish(action="feed", arg=4545, hunger=255, strength=255, ok=True)
        wid = request["waiting"][0]["id"]
        self.assertEqual(original["char"], request["char"])
        self.assertIn("error", self.wish(action="feed", arg=4545))
        self.assertIn("error", self.wish(action="feed", arg=4545, after=wid))
        self.assertEqual(self.exchange(), (1, 1))
        self.assertTrue(self.view()["waiting"][0]["handed"])
        self.relay = stable.Relay()
        self.arm.stable = hub.app_stable_hub.AppStable(self.arm.folder, self.arm.lock)
        self.assertEqual(self.exchange(), (0, 1))
        self.assertEqual(Path(stable.wishes_path(self.game)).read_text(), f"{wid}|17|1800000000|feed|4545|0|0|5\n")
        self.snapshot(last=wid, hunger=208)
        after = self.view()
        self.assertEqual(after["waiting"], [])
        self.assertEqual(after["char"]["hunger"], 208)
        self.assertEqual(after["results"][0]["id"], wid)
        self.assertIn("error", self.wish(action="feed", arg=4545))

    def test_wrong_age_arguments_and_food_are_refused(self):
        for fields in [dict(action="walk", arg=2), dict(action="plan", arg=4, days=1),
                       dict(action="plan", days=8), dict(action="plan", slot=4, days=1),
                       dict(action="plan", days=True), dict(action="feed", arg=5),
                       dict(action="watch", slot=1), dict(action="giveGil"), dict(arg=-1),
                       dict(created=9), dict(day=1), dict(charId=2)]:
            self.assertIn("error", self.wish(**fields))
        self.snapshot(conditions=32)
        self.assertIn("error", self.wish(action="walk", arg=1))
        self.assertIn("error", self.wish(action="feed", arg=4545))
        self.snapshot(hunger=224)
        self.assertIn("error", self.wish(action="feed", arg=4545))
        self.assertEqual(self.view()["waiting"], [])

    def test_replay_only_matches_confirmed_care_for_this_bird(self):
        wid = self.wish(action="feed", arg=4545)["waiting"][0]["id"]
        self.snapshot(last=wid, hunger=208)
        first = self.view()["results"][0]
        self.assertEqual((first["action"], first["arg"]), ("feed", 4545))
        self.snapshot(last=wid, hunger=190)
        self.assertEqual(first, self.view()["results"][0])
        self.assertEqual(self.view()["waiting"], [])
        self.snapshot(last=wid, born=1800000001)
        self.assertNotIn("action", self.view()["results"][0])

    def test_one_change_per_slot_and_drop_replaced_bird(self):
        first = self.wish(action="plan", arg=3, days=7)
        wid = first["waiting"][0]["id"]
        self.assertIn("error", self.wish(action="plan", arg=1, days=3, after=wid))
        self.assertTrue(self.wish(action="plan", arg=1, days=3, slot=1, after=wid)["ok"])
        self.snapshot(stage=1, born=1801000000)
        self.assertEqual(self.view()["waiting"], [])
        self.assertTrue(self.view()["notes"])
        self.assertIn("error", self.wish())

    def test_report_blocks_overlapping_actions(self):
        self.snapshot(stage=1)
        self.assertIn("error", self.wish(action="feed", arg=4545))
        wid = self.wish(action="report")["waiting"][0]["id"]
        self.assertIn("error", self.wish(after=wid))
        self.call("stable/taken", {"taken": [{"id": wid, "ok": False, "why": "Character changed."}]}, launcher=True)
        self.assertEqual(self.view()["notes"][-1]["text"], "Character changed.")
        self.assertEqual(self.view()["waiting"], [])

    def test_era_and_fallen_characters(self):
        for hc in [{"mode": 6}, {"mode": 3, "dead": True}]:
            self.card(hc)
            self.assertIn("error", self.wish())
            self.assertIn("error", self.view())
        self.card({"mode": 6, "plus": True})
        self.assertTrue(self.wish()["ok"])


    def test_new_egg_and_retirement_preserve_the_successful_transition_only(self):
        self.snapshot(stage=0, born=0, extras=["guard|123|0|0|", "egg|4321|6|0|Warm"])
        self.assertIn("error", self.wish(action="egg", arg=6, slot=1, days=122, created=0))
        self.assertIn("error", self.wish(action="egg", arg=5, slot=1, days=123, created=0))
        wid = self.wish(action="egg", arg=6, slot=1, days=123, created=0)["waiting"][0]["id"]
        self.assertEqual(self.exchange(), (1, 1))
        self.assertIn("|0|egg|6|1|123", Path(stable.wishes_path(self.game)).read_text())
        self.snapshot(stage=1, last=wid, extras=["guard|125|0|0|"])
        self.assertEqual(self.view()["results"][0]["action"], "egg")
        self.assertEqual(self.view()["results"][0]["created"], 1800000000)
        self.snapshot(stage=7, last=wid, extras=["guard|126|0|1|", "progress|5|0|0|"])
        rid = self.wish(action="retire", days=126, after=wid)["waiting"][0]["id"]
        self.assertEqual(self.exchange(), (1, 1))
        self.snapshot(stage=0, born=0, last=rid)
        farewell = self.view()["results"][0]
        self.assertEqual((farewell["created"], farewell["priorStage"]), (0, 7))
        self.assertEqual(farewell["appearance"], 5)

    def test_stable_supplies_only_accept_an_exact_affordable_offer(self):
        self.snapshot(stage=0, born=0, extras=["guard|17|0|0|", "account|6000|1|0|",
            "shop|4545|67|99|Gysahl Greens", "auction|2197|257|12|Chocotonic"])
        for item,selection in [(4545,6601),(4545,6700),(4545,6799),(2197,25713),(111,6701)]:
            self.assertIn("error", self.wish(action="buy", created=0, arg=item, slot=selection, days=17))
        self.assertIn("error", self.wish(action="buy", created=0, arg=2197, slot=25701, days=16))
        w = self.wish(action="buy", created=0, arg=2197, slot=25703, days=17)["waiting"][0]
        self.assertEqual(self.exchange(), (1, 1))
        self.assertEqual(self.exchange(), (0, 1))
        self.assertEqual(Path(stable.wishes_path(self.game)).read_text(), f"{w['id']}|17|0|buy|2197|25703|17\n")
        self.snapshot(stage=0, born=0, last=w["id"])
        self.assertEqual(self.view()["results"][0]["action"],"buy")

    def test_meal_checks_counts_and_forced_portions(self):
        self.snapshot(hunger=200, extras=["guard|55|0|0|", "portion|4545|40|4|", "risk|2568|2|0|Lethe",
                                        "portion|2568|64|3|"])
        for arg in (4545 + 65536 * 4545, 2197 + 65536 * 2568, 2568, 222 + 65536 * 2568):
            self.assertIn("error", self.wish(action="forcemeal", arg=arg, days=55))
        arg = 2568 + 65536 * 4545
        self.assertIn("error", self.wish(action="meal", arg=arg, days=55))
        self.assertTrue(self.wish(action="forcemeal", arg=arg, days=55)["ok"])
        self.assertEqual(self.exchange(), (1, 1))
        self.assertIn(f"|forcemeal|{arg}|0|55", Path(stable.wishes_path(self.game)).read_text())

    def test_date_selects_exact_cards_and_waits_for_world(self):
        self.snapshot(extras=["guard|10|0|0|", "ticket|1100000000|1|1|Gourmet", "sire|202|2|2|Sky",
                              "dam|303|3|3|Rose", "romance|3500|0|10000|Finbarr"])
        self.assertIn("error", self.wish(action="date", arg=1100000000, slot=303, days=202))
        w = self.wish(action="date", arg=1100000000, slot=202, days=303)["waiting"][0]
        self.assertIn("error", self.wish(after=w["id"]))
        self.assertEqual(self.exchange(), (1, 1))
        self.assertIn("|date|1100000000|202|303", Path(stable.wishes_path(self.game)).read_text())
        self.snapshot(last=w["id"])
        result = self.view()["results"][0]
        self.assertEqual((result["color"], result["partner"]), (2, 3))

    def test_trainer_offers_only_owned_stories_and_checks_types(self):
        self.snapshot(stage=3, extras=["guard|2147483646|0|1|", "care|17|0|2|"])
        for fields in [dict(action="story", arg=5), dict(action="story", arg=True), dict(action="compete"),
                       dict(action="retire"), dict(action=["bad"]), dict(action="name")]:
            self.assertIn("error", self.wish(days=2147483646, **fields))
        self.assertTrue(self.wish(action="story", arg=4, days=2147483646)["ok"])
        self.assertEqual(self.exchange(), (1, 1))


if __name__ == "__main__":
    unittest.main()
