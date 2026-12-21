"""Synthetic game roster and offline hub only. No account, credentials or network."""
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
import ventures_hub as H


def mate(slot, level, uid=None, row=None, name="Naji", job=1):
    m = dict(slot=slot, name=name, job=job, level=level, exp=0, levels={str(job): level})
    if uid:
        m["mateUid"] = uid * 32
    if row:
        m["squadId"] = row
    return m


class Identity(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = folder.name
        self.now = 100000
        self.hub = H.Ventures(self.dir, threading.RLock(), now=lambda: self.now)

    def roster(self, *mates):
        self.hub.roster("local", {"chars": [{"name": "Demo", "mates": list(mates)}]})

    def launch(self, ident, slots=(1,), high=True):
        result = self.hub.start("local", dict(id=ident, char="Demo", slots=list(slots), hours=1,
                                              camp="boyahda_top" if high else "valkurm_lizards"))
        self.assertTrue(result.get("ok"), result)
        self.now += 3601
        return result["venture"]

    def roster_now(self):
        return self.hub.phone("local")["roster"][0]["mates"]

    def test_two_replacements_same_names_and_jobs_keep_level_and_earn_xp(self):
        self.roster(mate(1, 75, "a", 7), mate(2, 75, "b", 8, "Ayame", 3))
        self.launch("venture001", (1, 2))
        self.roster(mate(1, 12, "c", 7), mate(2, 12, "d", 9, "Ayame", 3))
        self.assertEqual([(m["level"], m["levels"]) for m in self.roster_now()], [(12, {"1": 12}), (12, {"3": 12})])
        self.launch("venture002", (1, 2), False)
        results = self.hub.launcher("local")["done"]
        self.assertEqual(len(results), 2)  # no receipts dropped
        self.assertTrue(all(m["exp"] > 0 for m in results[1]["mates"]))

    def test_uid_survives_rename_and_passport_and_restart(self):
        self.roster(mate(1, 12, "a", 7))
        launched = self.launch("venture001", high=False)
        self.assertNotIn("mateUid", launched["mates"][0])
        self.roster(mate(1, 12, "a", 99, "Newname"))
        self.hub = H.Ventures(self.dir, threading.RLock(), now=lambda: self.now)
        m = self.roster_now()[0]
        self.assertGreater((m["level"], m["exp"]), (12, 0))
        self.assertNotIn("mateUid", m)
        self.assertNotIn("squadId", m)

    def test_row_id_on_world_without_uids(self):
        self.roster(mate(1, 12, row=1))
        self.launch("venture001", high=False)
        self.roster(mate(1, 12, row=2))
        self.assertEqual(self.roster_now()[0]["exp"], 0)
        self.assertEqual(self.roster_now()[0]["level"], 12)

    def test_preupgrade_plan_cannot_jump_from_12_to_75(self):
        self.roster(mate(1, 75))
        self.launch("venture001")
        self.roster(mate(1, 12, "c", 3))
        self.assertEqual(self.roster_now()[0]["level"], 12)

    def test_legacy_belongs_to_same_name_and_job_including_pending_progress(self):
        self.roster(mate(1, 12))
        self.launch("venture001", high=False)
        self.roster(mate(1, 12, "c", 3))
        first = self.roster_now()[0]
        self.assertGreater((first["level"], first["exp"]), (12, 0))
        self.launch("venture002", high=False)
        second = self.roster_now()[0]
        self.assertGreater((second["level"], second["exp"]), (first["level"], first["exp"]))
        self.roster(mate(1, 12, "d", 4, "Other"))
        self.assertEqual((self.roster_now()[0]["level"], self.roster_now()[0]["exp"]), (12, 0))

    def test_relay_keeps_fresh_local_view_when_hub_has_previous_mate(self):
        self.roster(mate(1, 12, "c", 1))
        relay = L.Relay.__new__(L.Relay)
        relay.local, relay.paired = self.hub, lambda: True
        for old, expected in [(mate(1, 75, "a", 1), 12), (mate(1, 75), 12), (mate(1, 15, "c", 3), 15)]:
            relay.hub_state = {"roster": [{"name": "Demo", "mates": [old]}]}
            m = relay._roster_view()[0]["mates"][0]
            self.assertEqual(m["level"], expected)
            self.assertNotIn("mateUid", m)

    def test_roster_inputs(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.executescript("CREATE TABLE squad_mate(id, slot, name, race, face, mjob, sjob, charid, uid);"
                         "CREATE TABLE squad_job(squad_id, job, level, exp);"
                         "INSERT INTO squad_job VALUES(8,1,12,38);")
        db.execute("INSERT INTO squad_mate VALUES(8,1,'Naji',1,0,1,0,1,?)", ("A" * 32,))
        db.commit()
        with patch.object(L.A, "home_characters", return_value=[(1, "Demo")]), \
                patch.object(L.A, "_columns", return_value=["uid"]), patch.object(L, "_weapon_skill", return_value=1):
            row = L.build_roster(db)["chars"][0]["mates"][0]
        self.assertEqual((row["mateUid"], row["squadId"], row["level"], row["exp"]), ("a" * 32, 8, 12, 38))


if __name__ == "__main__":
    unittest.main()
