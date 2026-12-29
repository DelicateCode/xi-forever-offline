"""All simulated responses and temporary launcher profiles."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import launcher_coop as co


class AfterGame(unittest.TestCase):
    def run_home(self, responses, tries=3):
        self.sleep = Mock()
        with patch.object(co, "come_home", side_effect=responses) as self.home:
            return co.come_home_after_game({}, "fixture", 31, sleep=self.sleep, wait=1, tries=tries)

    def test_automatic_return_logs_a_full_bag_backup_warning(self):
        import launcher_passport as pp
        row = {"host": {}, "name": "Aster", "charid": 31}
        result = {"name": "Aster", "notes": ["1 linkshell item(s) had no free bag slot to go back to and were left out."]}
        with tempfile.TemporaryDirectory() as kit, patch.object(co, "_guest_call", return_value=({"generation": 4}, b"")), \
                patch.object(co, "_away_row", return_value=row), patch.object(pp, "come_home", return_value=result):
            logs = []
            co.come_home({}, kit, 31, connect=Mock(), log=logs.append)
            self.assertTrue(any("backups/coop" in line for line in logs))

    def test_host_busy_after_logout_recovers(self):
        for exc in (co.Busy("restarting"), co.Refused("wait", "busy")):
            with self.subTest(problem=type(exc)):
                done = {"name": "Aster"}
                self.assertIs(self.run_home([exc, done]), done)
                self.sleep.assert_called_once_with(1)
                self.assertEqual(self.home.call_count, 2)
                self.assertNotIn("force", self.home.call_args.kwargs)

    def test_busy_and_online_share_the_same_limit(self):
        with self.assertRaises(co.Refused) as caught:
            self.run_home([co.Refused("wait", "online"), co.Busy("wait"), co.Refused("wait", "busy")])
        self.assertEqual(caught.exception.code, "busy")
        self.assertEqual(self.home.call_count, 3)
        self.assertEqual(self.sleep.call_count, 2)

    def test_refusals_are_not_retried(self):
        for code in ("key", "bad", "active", "refused"):
            with self.subTest(code=code):
                with self.assertRaises(co.Refused):
                    self.run_home([co.Refused("stop", code)])
                self.sleep.assert_not_called()
        held = co.Refused("holdings", "holdings")
        self.assertIs(self.run_home([held]), held)
        self.sleep.assert_not_called()

    def test_temporary_online_session_respects_logout_and_never_forces(self):
        result = self.run_home([co.Refused("wait", "online")] * 3)
        self.assertEqual(result.code, "online")
        self.assertEqual(self.home.call_count, 3)
        self.assertTrue(all(not c.kwargs.get("force") for c in self.home.call_args_list))


class VisitBoot(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.boot = self.root / "config/boot"
        self.boot.mkdir(parents=True)
        self.home = self.boot / "home.ini"
        self.visit = self.boot / co.VISIT_BOOT
        self.visit.write_bytes(b"old visit")
        self.host = {"address": "192.0.2.42", "login": "ds" + "ab" * 7, "ticket": "X" * 16}

    def create(self, command):
        self.home.write_text("[ashita.boot]\n" + command + "\nscript = home.txt\n", encoding="utf8")
        original = self.home.read_bytes()
        try:
            co.write_visit_boot(self.root, self.home.name, self.host)
            return self.visit.read_text(encoding="utf8")
        finally:
            self.assertEqual(self.home.read_bytes(), original)

    def test_equal_flags_and_quoted_values_are_replaced(self):
        text = self.create('command = --server=127.0.0.1 --USER="old account" --pass "old value" '
                           '--fingerprint=old --lang EU --extra "two words"')
        self.assertNotIn("old", text)
        self.assertNotIn("127.0.0.1", text)
        self.assertIn('--lang EU --extra "two words"', text)
        self.assertEqual(text.count("--server"), 1)
        self.assertEqual(text.count("--user"), 1)
        self.assertEqual(text.count("--pass"), 1)

    def test_spaces_at_equals_do_not_leave_old_values_in_the_visit_file(self):
        for separator in (" =", "= ", " = ", "\t=\t"):
            with self.subTest(separator=repr(separator)):
                text = self.create('command = --server' + separator + '127.0.0.1 --user' + separator
                                   + '"old profile" --pass' + separator + 'old-value --hide')
                self.assertNotIn("old", text)
                self.assertNotIn("127.0.0.1", text)
                self.assertIn("--hide", text)

    def test_empty_equal_flag_never_consumes_the_next_option(self):
        for text in ("command = --pass= --hide", "command = --user = ", "command = --server = --pass value"):
            with self.subTest(command=text):
                with self.assertRaises(co.CoopError):
                    self.create(text)
                self.assertEqual(self.visit.read_bytes(), b"old visit")

    def test_indented_mixed_case_command_is_replaced(self):
        text = self.create('  Command = --server 127.0.0.1 --username fixture --password mock --hide')
        self.assertIn("--server 192.0.2.42", text)
        self.assertIn("--hide", text)
        self.assertNotIn("fixture", text)

    def test_ambiguous_or_incomplete_commands_leave_both_profiles_alone(self):
        for text in ('command = --hide\ncommand = --server other', 'command = --user "unterminated',
                     'command = --server --hide', 'command = --pass'):
            with self.subTest(command=text):
                with self.assertRaises(co.CoopError):
                    self.create(text)
                self.assertEqual(self.visit.read_bytes(), b"old visit")

    def test_private_ports_json_and_hairpin_never_follow_a_visit(self):
        original = ('command = --server 127.0.0.1 --user home --pass fixture --authport=1234 --viewport 2345 '
                    '--profileport = 3456 --dataport 4567 --json-file "home only.json" --otp-code local '
                    '--hairpin --trust --hide --lang EU')
        text = self.create(original)
        self.assertIn("--server 192.0.2.42", text)
        self.assertIn("--hide --lang EU", text)
        for key in ("--user home", "port", "hairpin", "trust", "fixture", "json", "otp", "local"):
            self.assertNotIn(key, text)
        self.assertIn(original, self.home.read_text())

    def test_inline_notes_are_not_loader_arguments(self):
        for note in ("; use default --authport", "# custom config via --json-file",
                     '; example --server "unclosed', "# --user guest --pass example"):
            original = "command = --hide " + note
            text = self.create(original)
            self.assertIn("--hide\n", text)
            self.assertNotIn(note, text)
            self.assertIn(original, self.home.read_text())

    def test_quoted_note_markers_preserve_values_before_real_comments(self):
        for quoted in ('"a # b"', '"a ; b"', '"a \\" ; still in quotes"'):
            text = self.create('command = --extra ' + quoted + ' --lang EU\t# private --authport')
            self.assertIn('--extra ' + quoted + ' --lang EU', text)
            self.assertNotIn("private", text)

    def test_comment_cannot_supply_a_missing_value(self):
        for command in ("command = --authport ; port", "command = --json-file # notes"):
            with self.assertRaises(co.CoopError):
                self.create(command)
            self.assertEqual(self.visit.read_bytes(), b"old visit")

    def test_only_active_boot_command_gets_the_visit_ticket(self):
        self.home.write_text("[plugin]\ncommand = ping --server info\n [ Ashita.Boot ]\n"
                             "command = --server home --user tester --pass fixture\n"
                             "[other]\ncommand = keep\n")
        original = self.home.read_bytes()
        co.write_visit_boot(self.root, self.home.name, self.host)
        result = self.visit.read_text()
        self.assertIn("[plugin]\ncommand = ping --server info", result)
        self.assertIn("[other]\ncommand = keep", result)
        self.assertEqual(result.count(self.host["ticket"]), 1)
        self.assertEqual(original, self.home.read_bytes())

    def test_language_selection_does_not_archive_a_one_time_visit(self):
        import launcher_game
        self.create("command=--lang JP")
        self.assertTrue(launcher_game.apply_boot_lang(str(self.visit), "EU"))
        self.assertIn("--lang EU", self.visit.read_text())
        self.assertFalse(Path(str(self.visit) + launcher_game.BOOT_LANG_BACKUP).exists())
        self.assertIn("--lang JP", self.home.read_text())

    def test_foreign_command_alone_is_not_a_login(self):
        self.home.write_text("[plugin]\ncommand = test\n[ashita.boot]\nfile=xiloader.exe\n")
        with self.assertRaises(co.CoopError):
            co.write_visit_boot(self.root, self.home.name, self.host)
        self.assertEqual(self.visit.read_bytes(), b"old visit")

    def test_active_profile_ambiguity_still_fails_before_write(self):
        with self.assertRaises(co.CoopError):
            self.create("command = --server home\n[plugin]\ncommand = keep\n[Ashita.Boot]\ncommand = --hide")
        self.assertEqual(self.visit.read_bytes(), b"old visit")

    def test_failed_replace_keeps_the_last_complete_profile(self):
        with patch.object(co.os, "replace", side_effect=PermissionError("busy")):
            with self.assertRaises(PermissionError):
                self.create("command = --hide")
        self.assertEqual(self.visit.read_bytes(), b"old visit")
        self.assertEqual(set(self.boot.iterdir()), {self.visit, self.home})


if __name__ == "__main__":
    unittest.main()
