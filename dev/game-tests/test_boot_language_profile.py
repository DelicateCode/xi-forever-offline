"""Local profile fixtures without starting the game or touching the registry."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import launcher_game as game


class BootLanguage(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.boot = Path(tmp.name) / "boot.ini"
        self.backup = Path(str(self.boot) + game.BOOT_LANG_BACKUP)

    def check(self, source, expected, lang):
        original = source.replace("\n", "\r\n").encode()
        self.boot.write_bytes(original)
        self.assertEqual(game.apply_boot_lang(str(self.boot), lang), source != expected)
        self.assertEqual(self.boot.read_bytes(), expected.replace("\n", "\r\n").encode())
        self.assertEqual(self.backup.exists(), source != expected)
        if self.backup.exists():
            self.assertEqual(self.backup.read_bytes(), original)
        self.assertFalse(game.apply_boot_lang(str(self.boot), lang))

    def test_us_corrects_stale_viewer_even_without_a_loader_flag(self):
        self.check("command = --hide\nplayonline = 3\n", "command = --hide\nplayonline = 2\n", "US")

    def test_us_removes_stale_equal_and_quoted_language(self):
        self.check('command = --lang="JP" --hide\nplayonline = 1\n', "command = --hide\nplayonline = 2\n", "US")

    def test_indented_case_variants_and_old_duplicate_language(self):
        self.check("  Command = --hide --LANG US --lang=EU\n  PlayOnline = 2\n",
                   "  Command = --hide --lang JP\n  PlayOnline = 1\n", "JP")

    def test_quoted_unrelated_arguments_are_preserved(self):
        self.check('command = --extra "keep --lang EU" --hide\nplayonline = 2\n',
                   'command = --extra "keep --lang EU" --hide --lang JP\nplayonline = 1\n', "JP")

    def test_linux_preserves_quoted_values_and_removes_duplicate_regions(self):
        import launcher_linux
        original = b' Command = --extra "keep --lang EU" --LANG=JP --lang EU\r\n PlayOnline = 3\r\n'
        self.boot.write_bytes(original)
        self.assertEqual(launcher_linux.apply_boot_lang(self.boot, "US"), "US")
        self.assertEqual(self.boot.read_bytes(), b' Command = --extra "keep --lang EU"\r\n PlayOnline = 2\r\n')
        self.assertEqual(self.backup.read_bytes(), original)
        self.assertEqual(launcher_linux.apply_boot_lang(self.boot, "EU"), "EU")
        self.assertEqual(self.boot.read_bytes(), b' Command = --extra "keep --lang EU" --lang EU\r\n PlayOnline = 3\r\n')
        self.assertEqual(self.backup.read_bytes(), original)

    def test_linux_never_overwrites_the_next_switch_after_an_empty_language(self):
        import launcher_linux
        original = b'command = --hide --lang --server test\r\nplayonline = 2\r\n'
        self.boot.write_bytes(original)
        self.assertEqual(launcher_linux.apply_boot_lang(self.boot, "JP"), "JP")
        self.assertEqual(self.boot.read_bytes(), b'command = --hide  --server test --lang JP\r\nplayonline = 1\r\n')

    def test_only_live_sections_change_and_repeated_regions_agree(self):
        foreign = "[plugin]\ncommand=help --lang US\nplayonline=2\n"
        self.check(foreign + "[Ashita.Boot]\ncommand=--hide --lang US\ncommand=--hide --lang=EU\n"
                   "[ashita.language]\nplayonline=2\nPlayOnline=3 ; old\n",
                   foreign + "[Ashita.Boot]\ncommand=--hide --lang JP\ncommand=--hide --lang JP\n"
                   "[ashita.language]\nplayonline=1\nPlayOnline=1 ; old\n", "JP")

    def test_language_flag_precedes_notes_and_respects_quoted_hash(self):
        self.check('[ashita.boot]\ncommand=--extra "a # b" --hide ; use --lang US\n[ASHITA.LANGUAGE]\nplayonline=1\n',
                   '[ashita.boot]\ncommand=--extra "a # b" --hide --lang EU ; use --lang US\n[ASHITA.LANGUAGE]\nplayonline=3\n',
                   "EU")

    def test_missing_viewer_section_added_after_import(self):
        self.check("[ashita.boot]\ncommand=--hide\n[plugin]\nplayonline=2",
                   "[ashita.boot]\ncommand=--hide --lang EU\n[plugin]\nplayonline=2\n"
                   "[ashita.language]\nplayonline = 3\n", "EU")

    def test_missing_viewer_key_added_in_existing_section(self):
        self.check("[Ashita.Language]\nother=1\n[ashita.boot]\ncommand=--hide\n",
                   "[Ashita.Language]\nplayonline = 1\nother=1\n[ashita.boot]\ncommand=--hide --lang JP\n", "JP")

    def test_repeated_sections_do_not_create_duplicate_keys(self):
        self.check("[ashita.boot]\ncommand=--lang EU\n[ashita.language]\nother=1\n[ashita.language]\nplayonline=3\n",
                   "[ashita.boot]\ncommand=--lang EU\n[ashita.language]\nother=1\n[ashita.language]\nplayonline=3\n",
                   "EU")

    def test_proton_extra_window_gets_same_region_before_start(self):
        import ast
        import os
        from types import SimpleNamespace
        from unittest.mock import Mock
        import launcher_core as core
        import launcher_linux as linux
        root = self.boot.parent
        path = root / "config" / "boot" / "extra.ini"
        path.parent.mkdir(parents=True)
        path.write_text("[ashita.boot]\nfile=xiloader.exe\ncommand=--lang EU\n")
        src = Path(__file__).resolve().parents[2] / "launcher_gui.pyw"
        app = next(n for n in ast.parse(src.read_text(encoding="utf-8-sig")).body
                   if isinstance(n, ast.ClassDef) and n.name == "App")
        fn = next(n for n in app.body if getattr(n, "name", "") == "launch_extra")
        start = Mock(side_effect=lambda *_: self.assertIn("--lang JP", path.read_text()))
        client = SimpleNamespace(apply_boot_lang=linux.apply_boot_lang, game_lang=linux.game_lang, start_game=start)
        ctx = dict(os=os, core=core, HERE=root, LOGS=root, linux=client)
        exec(compile(ast.Module([fn], []), str(src), "exec"), ctx)
        obj = SimpleNamespace(cfg={"pol_lang": "JP"}, ashita=root, fix_shot_dir=Mock(), logfiles=[])
        self.addCleanup(lambda: [f.close() for f in obj.logfiles])
        ctx["launch_extra"](obj, path.name, "extra.log")
        start.assert_called_once()
        self.assertIn("playonline = 1", path.read_text())

    def test_unknown_language_and_correct_default_are_untouched(self):
        text = "command = --hide\nplayonline = 2\n"
        self.check(text, text, None)
        self.check(text, text, "US")


if __name__ == "__main__":
    unittest.main()
