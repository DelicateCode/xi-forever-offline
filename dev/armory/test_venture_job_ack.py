"""A launcher may acknowledge the previous pair while the phone queues a new one."""
import tempfile
import threading
import unittest
import ventures_hub


class JobAck(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.clock = 1000000
        self.hub = ventures_hub.Ventures(folder.name, threading.RLock(), now=lambda: self.clock)
        self.hub.roster("test", {"chars": [{"name": "Leader", "mates": [
            {"slot": 1, "name": "Buddy", "job": 1, "sjob": 3, "level": 22,
             "levels": {"1": 22, "3": 20, "4": 21}, "squadId": 21}]}]})

    def queue(self, main, sub):
        result = self.hub.setjob("test", {"char": "Leader", "slot": 1, "job": main, "sjob": sub})
        self.assertTrue(result.get("ok"), result)

    def poll(self):
        return self.hub.launcher("test")["jobs"]

    def test_previous_ack_cannot_clear_a_new_choice_in_the_same_second(self):
        self.queue(3, 1)
        first = self.poll()[0]["key"]
        self.queue(4, 3)
        self.hub.applied("test", [], [first])
        self.assertEqual([(j["job"], j["sjob"]) for j in self.poll()], [(4, 3)])
        self.hub.applied("test", [], [self.poll()[0]["key"]])
        self.assertEqual(self.poll(), [])

    def test_switch_back_with_an_earlier_request_in_flight(self):
        self.queue(3, 1)
        first = self.poll()[0]["key"]
        self.queue(1, 3)
        self.hub.applied("test", [], [first])
        self.assertEqual([(j["job"], j["sjob"]) for j in self.poll()], [(1, 3)])

    def test_old_unversioned_request_can_finish(self):
        self.hub.state["jobs"]["test"] = {"leader|1": {"char": "Leader", "slot": 1, "job": 4, "sjob": 3}}
        self.assertEqual(self.poll()[0]["key"], "leader|1")
        self.hub.applied("test", [], ["leader|1"])
        self.assertEqual(self.poll(), [])

    def test_claim_keeps_departure_job_and_new_main_sub_pair(self):
        self.queue(3, 1)
        old = self.poll()[0]["key"]
        result = self.hub.start("test", {"id":"v0000001", "char":"Leader", "slots":[1], "camp":"qufim", "hours":2})
        self.assertTrue(result.get("ok"), result)
        self.clock += 7201
        self.queue(1, 3)
        self.hub.applied("test", [], [old])
        report = self.hub.launcher("test")
        self.assertEqual(len(report["done"]), 1)
        self.assertEqual(report["done"][0]["mates"][0]["job"], 3)
        self.hub.applied("test", ["v0000001"], [old])
        self.assertEqual(self.hub.launcher("test")["done"], [])
        self.assertEqual([(j["job"], j["sjob"]) for j in self.poll()], [(1, 3)])


    def test_replaced_slot_does_not_inherit_a_pending_job(self):
        self.queue(3, 1)
        self.assertEqual(self.poll()[0]["squadId"], 21)
        self.hub.roster("test", {"chars": [{"name": "Leader", "mates": [
            {"slot": 1, "name": "Buddy", "job": 1, "sjob": 3, "squadId": 99}]}]})
        mate = self.hub.phone("test")["roster"][0]["mates"][0]
        self.assertEqual(mate["job"], 1)
        self.assertNotIn("pending", mate)
        self.assertNotIn("squadId", mate)
        self.assertEqual(self.poll(), [])
        self.queue(4, 3)
        self.assertEqual(self.poll()[0]["squadId"], 99)

    def test_job_reference_survives_sync_but_rejects_a_stale_screen(self):
        def upload(uid, row):
            self.hub.roster("test", {"chars": [{"name": "Leader", "mates": [
                {"slot": 1, "name": "Buddy", "job": 1, "sjob": 3, "squadId": row, "mateUid": uid}]}]})
            m = self.hub.phone("test")["roster"][0]["mates"][0]
            self.assertNotIn("mateUid", m)
            self.assertNotIn("squadId", m)
            self.assertNotEqual(m["jobRef"], uid)
            return m["jobRef"]

        saved = upload("a" * 32, 21)
        self.assertEqual(upload("a" * 32, 22), saved)
        current = upload("b" * 32, 22)
        self.assertNotEqual(current, saved)
        body = {"char": "Leader", "slot": 1, "job": 3, "sjob": 1}
        for ref in (saved, None):
            self.assertIn("error", self.hub.setjob("test", dict(body, jobRef=ref)))
            self.assertEqual(self.poll(), [])
        self.assertTrue(self.hub.setjob("test", dict(body, jobRef=current))["ok"])
        self.assertEqual(self.poll()[0]["mateUid"], "b" * 32)

    def test_apply_checks_identity_and_accepts_legacy_jobs(self):
        import sys
        from pathlib import Path
        from unittest.mock import Mock, patch
        with patch.object(sys, "path", [str(Path(__file__).resolve().parents[2]), *sys.path]):
            import launcher_ventures as lv
            import launcher_squad as sq
        self.queue(3, 1)
        for identity, has_uid, accepted in [
            ({"squadId": 21}, False, False),
            ({"squadId": 99}, False, True),
            ({"squadId": 99, "mateUid": "b" * 32}, True, False),
            ({"squadId": 21, "mateUid": "a" * 32}, True, True),
            ({"squadId": 99, "mateUid": "a" * 32}, False, False),
            ({}, False, True),
        ]:
            j = dict(self.poll()[0])
            j.pop("squadId", None)
            j.update(identity)
            columns = ["id", "name"] + (["uid"] if has_uid else [])
            with (
                self.subTest(identity=identity, has_uid=has_uid),
                patch.object(lv.A, "home_characters", return_value=[(1, "Leader")]),
                patch.object(lv.A, "_columns", return_value=columns),
                patch.object(lv.A, "_all", return_value=[(99, "Buddy", "a" * 32)]),
                patch.object(sq, "random_jobs", return_value=[]),
                patch.object(sq, "set_jobs") as apply,
            ):
                conn = Mock()
                self.assertEqual(lv.apply_jobs(conn, [j], Mock()), [j["key"]])
                self.assertEqual(apply.called, accepted)
                self.assertEqual(conn.commit.called, accepted)


if __name__ == "__main__":
    unittest.main()
