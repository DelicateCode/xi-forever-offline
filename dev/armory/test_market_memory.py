"""(2026-12-23) The hub's armory used 3.8 GB and all of one core, and a small request waited 21 s for the lock: every
auction house snapshot stayed in memory, and each part of one was cleaned, merged and written again inside the lock.
The MARKETS_KEPT last used stay in memory, the rest comes back from its file, and the server writes a changed snapshot
later (flush_markets), never dropping one it has not written.   python dev/armory/test_market_memory.py"""
import json
import os
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import armory_service as A  # noqa: E402


def snap(at, item):
    return {"at": at, "on": [[item, 0, 200, 3]], "items": {str(item): [12, 1]}}


class Kept(unittest.TestCase):
    def setUp(self):
        self.arm = A.Armory(tempfile.mkdtemp())
        self.arm.MARKETS_KEPT = 3

    def path(self, owner):
        return self.arm._market_path(owner)

    def test_only_the_last_used_stay_in_memory_and_the_rest_comes_back_from_its_file(self):
        arm = self.arm
        for n in range(8):
            arm.sync(f"owner-{n}", {"cards": [], "market": snap(100 + n, 600 + n)})
        self.assertLessEqual(len(arm.markets), 3)
        self.assertIn("owner-7", arm.markets)
        self.assertNotIn("owner-0", arm.markets)
        for n in range(8):
            self.assertTrue(os.path.isfile(self.path(f"owner-{n}")), n)       # (written at once outside the server)
        with arm.lock:
            back = arm.market("owner-0")
        self.assertEqual(back["at"], 100)
        self.assertEqual(back["on"], [[600, 0, 200, 3]])
        self.assertLessEqual(len(arm.markets), 3)
        self.assertIn("owner-0", arm.markets)

    def test_pictures_are_still_allowed_for_a_snapshot_that_left_memory(self):
        arm = self.arm
        for n in range(8):
            arm.sync(f"owner-{n}", {"cards": [], "market": snap(100 + n, 600 + n)})
        self.assertNotIn("owner-0", arm.markets)
        self.assertIn(600, arm.known_items())
        self.assertTrue(arm.on_market(600))
        self.assertFalse(arm.on_market(999))

    def test_a_later_part_is_added_and_written(self):
        arm = self.arm
        arm.sync("o", {"cards": [], "market": snap(7, 640)})
        arm.sync("o", {"cards": [], "market_more": {"at": 7, "on": [[641, 0, 300, 1]], "items": {"641": [1, 0]}}})
        with open(self.path("o"), encoding="utf-8") as f:
            saved = json.load(f)
        self.assertEqual(sorted(r[0] for r in saved["on"]), [640, 641])
        self.assertIn(641, arm._market_ids)
        arm.sync("o", {"cards": [], "market_more": {"at": 8, "on": [[642, 0, 300, 1]]}})     # another snapshot's part
        with arm.lock:
            self.assertEqual(sorted(r[0] for r in arm.market("o")["on"]), [640, 641])

    def test_a_card_that_is_refused_is_still_reported(self):
        out = self.arm.sync("o", {"cards": [{"name": "x"}, "nonsense"]})
        self.assertEqual(len(out["results"]), 2)
        self.assertTrue(all(v.startswith("not taken") for v in out["results"].values()), out["results"])


class Server(unittest.TestCase):
    """As in the server (defer_saves): written later, by flush_markets."""

    def setUp(self):
        self.arm = A.Armory(tempfile.mkdtemp())
        self.arm.MARKETS_KEPT = 3
        self.arm._market_deferred = True

    def test_written_by_the_flush_and_never_dropped_before(self):
        arm = self.arm
        for n in range(8):
            arm.sync(f"owner-{n}", {"cards": [], "market": snap(100 + n, 600 + n)})
        self.assertEqual(len(arm.markets), 8)                     # none written yet: none may leave memory
        self.assertFalse(os.path.exists(arm._market_path("owner-0")))
        arm.flush_markets()
        self.assertEqual(arm._market_dirty, set())
        self.assertLessEqual(len(arm.markets), 3)
        for n in range(8):
            with open(arm._market_path(f"owner-{n}"), encoding="utf-8") as f:
                self.assertEqual(json.load(f)["at"], 100 + n)
        arm.sync("owner-0", {"cards": [], "market_more": {"at": 100, "on": [[700, 0, 5, 1]]}})   # read back, added to
        self.assertIn("owner-0", arm._market_dirty)
        arm.flush_markets()
        with open(arm._market_path("owner-0"), encoding="utf-8") as f:
            self.assertEqual(sorted(r[0] for r in json.load(f)["on"]), [600, 700])

    def test_the_lock_is_free_while_a_sync_cleans_what_it_was_sent(self):
        arm, real, seen = self.arm, A.clean_market, []
        held = threading.Event()

        def other():
            # another request: can it take the lock while the sync is inside clean_market?
            ok = arm.lock.acquire(timeout=2)
            if ok:
                arm.lock.release()
            seen.append(("other", ok))
            held.set()

        def cleaning(raw):
            if raw is not None:
                t = threading.Thread(target=other)
                t.start()
                held.wait(3)
                t.join()
            return real(raw)

        A.clean_market = cleaning
        try:
            arm.sync("o", {"cards": [], "market": snap(1, 640)})
        finally:
            A.clean_market = real
        self.assertIn(("other", True), seen)


if __name__ == "__main__":
    unittest.main()
