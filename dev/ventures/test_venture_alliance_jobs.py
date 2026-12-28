"""Real hub, planner and launcher with a disposable SQLite roster. No network."""
import os
import sqlite3
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path[:0] = [ROOT, os.path.join(ROOT, "dev", "armory")]
import launcher_ventures as L
import launcher_passport as passport
import ventures_hub as H


class VentureJobs(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.kit = folder.name
        self.clock = 1000000
        self.hub = H.Ventures(self.kit, threading.RLock(), now=lambda: self.clock)
        self.db = os.path.join(self.kit, "fixture.db")
        self.conn = sqlite3.connect(self.db)
        self.addCleanup(self.conn.close)
        self.conn.executescript("""
            CREATE TABLE squad_mate(id INTEGER PRIMARY KEY, charid, slot, name, uid, race, face, mjob, sjob);
            CREATE TABLE squad_job(squad_id, job, level, exp);
            CREATE TABLE char_vars(charid, varname, value, PRIMARY KEY(charid, varname));
            CREATE TABLE char_jobs(charid, unlocked);
            INSERT INTO char_jobs VALUES(4, 9216);
        """)
        self.old, self.wanted = {}, {}
        for n in range(1, 13):
            self.old[n] = (3, 4) if n % 2 else (1, 13)
            self.wanted[n] = (10, 3) if n in (1, 7) else (4, 5)
            self.conn.execute("INSERT INTO squad_mate VALUES (?,4,?,?,?,1,0,?,?)",
                              (n + 60, n, "Mate" + chr(64 + n), f"{n:032x}", *self.old[n]))
            for job, level in [(self.old[n][0], 75), (self.wanted[n][0], 12)]:
                self.conn.execute("INSERT INTO squad_job VALUES (?,?,?,0)", (n + 60, job, level))
        self.conn.commit()
        self.enterContext(patch.object(L.A, "home_characters", return_value=[(4, "Leader")]))
        self.enterContext(patch.object(L.A, "_columns", return_value=["uid"]))
        self.enterContext(patch.object(L.A, "load", return_value={"paired": True}))
        self.relay = L.Relay({}, self.kit, caller=self.call, connector=lambda: sqlite3.connect(self.db),
                             engine=None, ui=None, clock=lambda: self.clock)
        self.offline = False
        self.bad_reply = False
        self.acks = []
        self.relay.refresh_rosters()
        self.clock += 1
        self.assertEqual(self.phone(), self.old)

    def call(self, path, body=None):
        if path.endswith("/launcher"):
            return self.hub.launcher("local")
        if path.endswith("/roster"):
            if self.offline:
                return {"error": "roster offline"}
            if self.bad_reply:
                return self.reply
            return self.hub.roster("local", body)
        if path.endswith("/applied"):
            result = self.hub.applied("local", body["ids"], body["jobs"])
            self.acks.append(self.phone())
            return result
        if "/game" in path:
            return self.hub.phone("local", relay=True)
        self.fail(path)

    def phone(self):
        return {m["slot"]: (m["job"], m["sjob"]) for m in self.hub.phone("local")["roster"][0]["mates"]}

    def queue(self):
        for m in self.hub.phone("local")["roster"][0]["mates"]:
            job, sub = self.wanted[m["slot"]]
            request = dict(char="Leader", slot=m["slot"], jobRef=m["jobRef"], job=job, sjob=sub)
            self.assertTrue(self.hub.setjob("local", request)["ok"])
        self.assertEqual(self.phone(), self.wanted)

    def test_open_world_ack_and_two_back_to_back_parties(self):
        self.queue()
        self.relay.hub_look()
        self.assertEqual(self.acks, [self.wanted])
        self.assertEqual(self.hub.launcher("local")["jobs"], [])
        for attempt in range(2):
            for party in range(2):
                slots = [1 + i + 6 * party for i in range(6)]
                result = self.hub.start("local", dict(id=f"twoteams{attempt}{party}", char="Leader",
                                                     slots=slots, camp="valkurm_lizards", hours=1))
                self.assertTrue(result.get("ok"), result)
                self.assertEqual([m["job"] for m in result["venture"]["mates"]],
                                 [self.wanted[n][0] for n in slots])
            self.clock += 3601
            self.assertEqual(self.phone(), self.wanted)
        self.assertEqual(len(self.hub.launcher("local")["done"]), 4)

    def test_offline_pair_and_marker_survive_reconnect(self):
        self.queue()
        with patch.object(L.A, "connect", side_effect=lambda cfg: sqlite3.connect(self.db)), \
                patch.object(L.A, "call", side_effect=lambda data, *args: self.call(*args)):
            self.assertEqual(L.send_roster({}, self.kit), 12)
        self.assertEqual(self.acks, [self.wanted])
        self.assertEqual(dict(self.conn.execute("SELECT varname, value FROM char_vars WHERE charid=4 AND varname LIKE 'SQUAD_VJOB_%'")),
                         {f"SQUAD_VJOB_{60+n}": j * 32 + s for n, (j, s) in self.wanted.items()})
        self.assertEqual({n: (j, s) for n, j, s in self.conn.execute("SELECT slot,mjob,sjob FROM squad_mate")},
                         self.wanted)

    def test_failed_roster_upload_preserves_choice_until_retry(self):
        self.queue()
        self.offline = True
        self.relay.hub_look()
        self.assertEqual(self.acks, [])
        self.assertEqual(self.phone(), self.wanted)
        self.offline = False
        self.relay.hub_look()
        self.assertEqual(self.acks, [self.wanted])

    def test_both_upload_paths_require_an_explicit_success(self):
        self.queue()
        self.bad_reply = True
        for reply in ({}, {"ok": False}, {"ok": 1}, None, [], {"ok": True, "error": "blocked"}):
            with self.subTest(reply=reply), \
                    patch.object(L.A, "connect", side_effect=lambda cfg: sqlite3.connect(self.db)), \
                    patch.object(L.A, "call", side_effect=lambda data, *args: self.call(*args)):
                self.reply = reply
                self.relay.hub_look()
                self.assertEqual(self.acks, [])
                with self.assertRaises(RuntimeError):
                    L.send_roster({}, self.kit)
                self.assertEqual(self.acks, [])
                self.assertEqual(len(self.hub.launcher("local")["jobs"]), 12)
        self.bad_reply = False
        self.relay.hub_look()
        self.assertEqual(self.acks, [self.wanted])

    def test_replay_after_manual_plan_change_preserves_new_card_and_next_distinct_edit(self):
        self.queue()
        first = self.hub.launcher("local")["jobs"][0]
        self.offline = True
        self.relay.hub_look()
        self.assertEqual(self.acks, [])
        self.assertEqual(self.conn.execute("SELECT mjob,sjob FROM squad_mate WHERE id=61").fetchone(), (10, 3))
        # An explicit plan sets B. A passport round trip also renumbers this card.
        self.conn.execute("UPDATE squad_mate SET mjob=5, sjob=4, id=101 WHERE id=61")
        self.conn.execute("UPDATE squad_job SET squad_id=101 WHERE squad_id=61")
        for (var,) in self.conn.execute("SELECT varname FROM char_vars").fetchall():
            renamed = passport._mate_var(var, {61: 101})
            if renamed:
                self.conn.execute("UPDATE char_vars SET varname=? WHERE varname=?", (renamed, var))
        self.conn.commit()
        self.offline = False
        with patch.object(L.A, "connect", side_effect=lambda cfg: sqlite3.connect(self.db)), \
                patch.object(L.A, "call", side_effect=lambda data, *args: self.call(*args)):
            L.send_roster({}, self.kit)
        expected = dict(self.wanted)
        expected[1] = (5, 4)
        self.assertEqual(self.acks, [expected])
        self.assertEqual(self.conn.execute("SELECT mjob,sjob FROM squad_mate WHERE id=101").fetchone(), (5, 4))
        self.queue()
        self.assertNotEqual(self.hub.launcher("local")["jobs"][0]["key"], first["key"])
        self.relay.hub_look()
        self.assertEqual(self.acks[-1], self.wanted)
        receipts = self.conn.execute("SELECT varname FROM char_vars WHERE varname LIKE 'SQUAD_VR_%'").fetchall()
        self.assertEqual(len(receipts), 12)
        self.assertTrue(all(len(name) <= 64 for name, in receipts))

    def test_legacy_slot_keys_can_be_reused(self):
        request = dict(char="Leader", slot=1, key="leader|1", job=10, sjob=3)
        for job, sub in [(10, 3), (4, 5)]:
            keys = L.apply_jobs(self.conn, [dict(request, job=job, sjob=sub)], self.fail_or_log)
            self.assertEqual(keys, ["leader|1"])
            self.assertEqual(self.conn.execute("SELECT mjob,sjob FROM squad_mate WHERE id=61").fetchone(), (job, sub))

    def fail_or_log(self, message):
        self.assertIn("is now", message)

    def test_failed_card_update_rolls_back_marker(self):
        self.conn.executescript("""
            CREATE TRIGGER fail_write BEFORE UPDATE ON squad_mate
            BEGIN SELECT RAISE(ABORT, 'database unavailable'); END;
        """)
        self.queue()
        self.relay.hub_look()
        self.assertEqual(self.conn.execute("SELECT * FROM char_vars").fetchall(), [])
        self.assertEqual(len(self.hub.launcher("local")["jobs"]), 12)
        self.assertEqual(self.acks, [])

    def test_invalid_and_reused_slots_get_no_marker(self):
        self.queue()
        self.conn.execute("UPDATE char_jobs SET unlocked=0")
        self.conn.execute("UPDATE squad_mate SET uid='other' WHERE slot=2")
        self.conn.commit()
        self.relay.hub_look()
        expected = dict(self.wanted)
        for slot in (1, 2, 7):
            expected[slot] = self.old[slot]
        self.assertEqual(self.phone(), expected)
        self.assertEqual({n for n, in self.conn.execute("SELECT varname FROM char_vars WHERE varname LIKE 'SQUAD_VJOB_%'")},
                         {f"SQUAD_VJOB_{60+n}" for n in self.wanted if n not in (1, 2, 7)})


if __name__ == "__main__":
    unittest.main()
