"""Fake profile handoff and a real temporary log, no real game or user data."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import launcher_core as core
import launcher_game as game
import test_offline_ashita_launch as fixture


class QuickRetry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture.OfflineAshita.setUpClass()

    def run_close(self, written, build):
        case = fixture.OfflineAshita()
        case.setUp()
        self.addCleanup(case.doCleanups)
        case.app.cfg["ffxi_client_dir"] = str(case.root)
        case.app.age_checked = True
        case.ctx["save_config_value"] = Mock()
        log = case.root / "xiloader" / "logs" / "xiloader-session.log"
        log.parent.mkdir(parents=True)
        log.write_text("Profile loaded.")
        os.utime(log, (written, written))
        with patch.object(game, "game_build", return_value=build):
            case.ctx["explain_quick_close"](case.app, 994, appdata=case.root, launched_at=990)
        return case

    def test_previous_launch_cannot_switch_sandbox_or_replace_log(self):
        case = self.run_close(989, (2019, 1, 1))
        self.assertTrue(case.app.age_checked)
        self.assertNotIn("windows_sandbox", case.app.cfg)
        case.ctx["save_config_value"].assert_not_called()
        self.assertFalse((case.root / "xiloader-last.log").exists())

    def test_old_client_rechecks_version_and_preserves_existing_fallback(self):
        case = self.run_close(993, (2019, 1, 1))
        self.assertFalse(case.app.age_checked)
        self.assertIn("2019", " ".join(case.said))
        self.assertTrue(case.app.cfg["windows_sandbox"])

    def test_supported_and_unknown_versions_retain_existing_behavior(self):
        for version in (game.MIN_GAME_BUILD, None):
            case = self.run_close(993, version)
            self.assertTrue(case.app.age_checked)
            self.assertTrue(case.app.cfg["windows_sandbox"])


if __name__ == "__main__":
    unittest.main()
