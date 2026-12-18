"""Ashita's Sandbox on Windows is only switched on for a game that is gone within its first seconds, and a switch set by
the old 75-second rule is taken back once (launcher_game, 2026-12-17: controllers stopped working under the Sandbox).
python dev/launcher-tests/test_sandbox_rule.py"""
import os
import sys
import unittest

KIT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, KIT)
import launcher_game as G  # noqa: E402


class SandboxRule(unittest.TestCase):
    def test_only_the_first_seconds_count(self):
        self.assertTrue(G.sandbox_gave_up(6, True))            # Volkaru: closed six seconds in
        self.assertTrue(G.sandbox_gave_up(G.SANDBOX_GAVE_UP_SECONDS, True))
        self.assertFalse(G.sandbox_gave_up(65, True))          # Hurami, 2026-12-12: closed by hand after a minute
        self.assertFalse(G.sandbox_gave_up(6, False))          # the loader itself complained: not the game's settings

    def test_old_switch_is_taken_back_once(self):
        self.assertTrue(G.stale_sandbox_switch(KIT, {"windows_sandbox": True}))
        self.assertFalse(G.stale_sandbox_switch(KIT, {"windows_sandbox": True, "windows_sandbox_rule": G.SANDBOX_RULE}))
        self.assertFalse(G.stale_sandbox_switch(KIT, {}))

    def test_our_own_download_keeps_it(self):
        cfg = {"windows_sandbox": True, "game_own_install": True}
        self.assertFalse(G.stale_sandbox_switch(KIT, cfg))
        self.assertTrue(G.windows_sandbox_wanted(KIT, cfg))

    def test_wanted_follows_the_switch(self):
        self.assertTrue(G.windows_sandbox_wanted(KIT, {"windows_sandbox": True, "windows_sandbox_rule": G.SANDBOX_RULE}))
        self.assertFalse(G.windows_sandbox_wanted(KIT, {"windows_sandbox_rule": G.SANDBOX_RULE}))


if __name__ == "__main__":
    unittest.main()
