"""Offline tests for resuming a Hub move from a previously saved character file.

Run with python dev/coop-tests/test_hub_cached_resume.py in a launcher checkout.
Uses a temporary kit, mock database calls and a local stand-in for the Hub.
"""
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import launcher_hubchar as hub


class CachedResumeTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.kit = temp.name
        self.blob = b"synthetic character file"
        self.file = Path(hub._keep_file(self.kit, "Fiore", self.blob))
        self.offer = dict(moveId="1" * 32, name="Fiore", charid=12, size=len(self.blob), parts=1,
                          sha256=hashlib.sha256(self.blob).hexdigest())
        self.journal = dict(self.offer, state="loading", was=-1, created="2026-12-20 12:00:00", file=str(self.file))
        self.state = dict(token="0" * 64, move=self.journal)
        hub.save_state(self.kit, self.state)
        self.requests = []
        self.status = {"pending": self.offer}
        self.stand_in(hub, "hub_site", {})
        self.here = self.stand_in(hub, "_here", None)
        self.stand_in(hub.pp, "read_carry", {"name": "Fiore"})
        self.stand_in(hub, "_created", self.journal["created"])
        self.load = self.stand_in(hub, "_load", {})

    def stand_in(self, module, name, result):
        patch = mock.patch.object(module, name, return_value=result)
        self.addCleanup(patch.stop)
        return patch.start()

    def post(self, site, path, raw, token, timeout, limit):
        route = path[len(hub.BASE):]
        self.requests.append(route)
        if route == "resident/move/status":
            if self.status is None:
                raise TimeoutError
            return 200, json.dumps(dict(self.status, ok=True)).encode()
        if route == "resident/move/done":
            if self.status == {"pending": None}:
                return 409, b'{"code":"move_cancelled"}'
            return 200, b'{"ok":true}'
        self.fail("Unexpected request " + route)

    def resume(self):
        return hub.resume({}, self.kit, connect=lambda: self.fail("No real DB"), post=self.post)

    def test_expired_offer_never_imports_the_cache(self):
        self.status = {"pending": None}
        result = self.resume()
        self.load.assert_not_called()
        self.assertEqual(result, {"name": "Fiore", "outcome": "inactive"})
        self.assertEqual(self.requests, ["resident/move/status"])
        self.assertIsNone(hub.load_state(self.kit)["move"])
        self.assertEqual(self.file.read_bytes(), self.blob)

    def test_replacement_offer_is_left_alone(self):
        self.status = {"pending": dict(self.offer, moveId="2" * 32)}
        self.assertEqual(self.resume()["outcome"], "inactive")
        self.assertEqual(self.requests, ["resident/move/status"])
        self.load.assert_not_called()
        self.assertIsNone(hub.load_state(self.kit)["move"])

    def test_timeout_keeps_journal_and_cache_for_retry(self):
        self.status = None
        with self.assertRaises(hub.HubError) as caught:
            self.resume()
        self.assertEqual(caught.exception.code, "timeout")
        self.load.assert_not_called()
        self.assertEqual(hub.load_state(self.kit), self.state)
        self.assertEqual(self.file.read_bytes(), self.blob)
        self.status = {"pending": self.offer}
        self.assertEqual(self.resume()["outcome"], "moved")
        self.assertEqual(self.requests, ["resident/move/status", "resident/move/status", "resident/move/done"])
        self.load.assert_called_once()

    def test_missing_status_and_inconsistent_manifest_keep_journal(self):
        for status in ({}, {"pending": dict(self.offer, size=999)}):
            with self.subTest(status=status):
                self.status = status
                with self.assertRaises(hub.HubError) as caught:
                    self.resume()
                self.assertEqual(caught.exception.code, "reply")
                self.assertEqual(hub.load_state(self.kit), self.state)
                self.load.assert_not_called()

    def test_matching_offer_uses_cache_once_without_downloading(self):
        self.assertEqual(self.resume()["outcome"], "moved")
        self.assertEqual(self.requests, ["resident/move/status", "resident/move/done"])
        self.load.assert_called_once()
        self.assertEqual(self.load.call_args.args[2], self.blob)
        self.assertIsNone(hub.load_state(self.kit)["move"])

    def test_import_that_already_committed_needs_only_confirmation(self):
        self.here.return_value = (42, 1000, self.journal["created"], 1234)
        self.status = {"pending": None}
        self.assertEqual(self.resume()["outcome"], "both")
        self.assertEqual(self.requests, ["resident/move/done"])
        self.load.assert_not_called()
        self.assertIsNone(hub.load_state(self.kit)["move"])

    def test_loaded_journal_skips_status_and_never_reloads(self):
        self.journal["state"] = "loaded"
        hub.save_state(self.kit, self.state)
        self.assertEqual(self.resume()["outcome"], "moved")
        self.assertEqual(self.requests, ["resident/move/done"])
        self.here.assert_not_called()
        self.load.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
