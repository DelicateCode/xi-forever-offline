"""Character card routing without opening Tk, starting the game or using a database."""
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import launcher_charcards_gui as cards
import launcher_hardcore_gui as modes


class CardSessions(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.server = Path(temp.name)
        self.app = SimpleNamespace(cfg={"server_dir": str(self.server)}, say=Mock(), start=Mock(), running=False)
        self.screen = object.__new__(cards.CardScreen)
        self.screen.app = self.app
        self.screen.second_pick = None
        self.screen.sub = Mock()
        self.screen.show_list = Mock()
        self.screen.close = Mock()
        self.era = dict(slot=2, hc=6, plus=True, name="Elise")
        self.old_session = modes.hc._SESSION[0]
        self.addCleanup(modes.hc._SESSION.__setitem__, 0, self.old_session)
        for obj, name, value in [
            (modes, "_world", Mock(return_value=(False, ""))),
            (modes, "HERE", temp.name),
            (cards.messagebox, "showinfo", Mock()),
            (cards, "_launch_second", Mock()),
        ]:
            p = patch.object(obj, name, value)
            p.start()
            self.addCleanup(p.stop)

    def play(self, char):
        self.screen.picked(char)
        rates = modes.before_play(self.app, {})
        self.app.running = True
        return rates

    def test_era_plus_uses_session_six_and_can_pair_with_era(self):
        rates = self.play(self.era)
        self.assertEqual(self.app.autologin_slot, 2)
        self.assertEqual(self.app.hardcore_mode, 0)
        world = self.server / "modules/custom/lua/hardcore_world.lua"
        self.assertIn("session = 6,", world.read_text(encoding="utf-8"))
        self.assertEqual(rates["map.EXP_RATE"], 2)
        self.screen.picked_second(dict(slot=1, hc=6, name="Ada"))
        cards._launch_second.assert_called_once_with(self.app, 1, "Ada")

    def test_opening_cutscene_rule_explains_era_override(self):
        from launcher_settings import SETTINGS

        key = "main.NEW_CHARACTER_CUTSCENE"
        saved = {key: 0}
        for plus in (False, True):
            self.app.hardcore_mode = modes.hc.ERA
            self.app.hardcore_perma = plus
            self.app.say.reset_mock()
            self.assertEqual(modes.before_play(self.app, saved)[key], 1)
            self.assertTrue(any("opening cutscenes" in c.args[0] for c in self.app.say.call_args_list))
            self.assertEqual(modes.before_play(self.app, saved)[key], 0)
        entry = next(item for item in SETTINGS if item["key"] == key)
        self.assertIn("Era and Era+", entry["note"])
        self.assertEqual(saved, {key: 0})

    def test_regular_card_refused_in_running_era_session(self):
        self.play(self.era)
        self.screen.picked_second(dict(slot=1, hc=0, name="Ana"))
        cards._launch_second.assert_not_called()
        cards.messagebox.showinfo.assert_called_once()

    def test_fresh_regular_start_replaces_active_mode(self):
        self.play(self.era)
        self.app.running = False
        self.play(dict(slot=1, hc=0, name="Ana"))
        self.screen.picked_second(self.era)
        cards._launch_second.assert_not_called()

    def test_creation_retains_mode_while_waiting_for_main(self):
        self.screen.start_second_screen(6)
        with patch.object(cards, "_second_after_main") as second:
            self.screen.picked(self.era)
            second.assert_called_once()

    def test_creation_prevents_mismatch_before_saving(self):
        self.play(self.era)
        self.screen.choice = dict(window="second", mode=1)
        self.screen.name_var = Mock()
        self.screen.name_var.get.return_value = "Ada"
        with patch.object(modes.hc, "add_pending") as save:
            self.screen.begin()
            save.assert_not_called()
        cards._launch_second.assert_not_called()

    def test_creation_during_play_leaves_closed_widgets_alone(self):
        self.play(self.era)
        self.screen.choice = dict(window="second", mode=6, plus=True)
        self.screen.name_var = Mock()
        self.screen.name_var.get.return_value = "Ada"
        with patch.object(modes.hc, "add_pending"):
            self.screen.begin()
        cards._launch_second.assert_called_once_with(self.app, None)
        self.screen.sub.configure.assert_not_called()

    def test_missing_start_script_never_announces_success(self):
        self.app.autologin_slot = 2
        self.app.autologin_name = "Elise"
        self.app.scripts = SimpleNamespace(path=str(self.server / "missing.txt"))
        with patch.object(cards.cc, "ensure_addon", return_value=True):
            cards.before_start(self.app)
        self.assertIn("character screen", self.app.say.call_args.args[0])


if __name__ == "__main__":
    unittest.main()
