"""Synthetic credentials only. No database, loader, GUI or network access."""
import json
import os
from pathlib import Path
import shlex
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import launcher_core as core
import launcher_setup as setup


class LoaderLogin(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix="game folder ")
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.folder = self.root / "config" / "boot"
        self.folder.mkdir(parents=True)
        self.boot = self.folder / core.DEFAULT_BOOT
        self.original = (b"[ashita.boot]\r\nfile = .\\\\bootloader\\\\xiloader.exe\r\n"
                         b"command = --server 127.0.0.1 --user local123 --pass -A_b-123 --lang EU\r\n")
        self.boot.write_bytes(self.original)
        self.cfg = dict(game_user="local123", game_pass="-A_b-123")

    def test_new_password_avoids_first_dash_only(self):
        with patch.object(setup.secrets, "token_urlsafe", return_value="-abc-xyz123456789"):
            for n in (12, 16):
                value = setup.new_password(n)
                self.assertEqual(len(value), n)
                self.assertFalse(value.startswith("-"))
                self.assertEqual(value[1:5], "abc-")
                self.assertIsNone(setup.password_problem(value))
        self.assertTrue(setup.password_problem("-1234567"))
        self.assertIsNone(setup.password_problem("123-4567"))

    def test_saved_login_uses_exact_value_then_cleans_up_on_failure(self):
        cfg = self.cfg.copy()
        with self.assertRaisesRegex(RuntimeError, "cancel"):
            with core.local_loader_profile(self.root, self.boot.name, self.cfg) as selected:
                self.assertNotEqual(selected, self.boot.name)
                text = (self.folder / selected).read_text(encoding="utf8")
                self.assertNotIn(cfg["game_pass"], text)
                args = shlex.split(text.split("command = ")[1])
                self.assertEqual(args[:5], ["--server", "127.0.0.1", "--user", "local123", "--json"])
                self.assertEqual(args[6:], ["--lang", "EU"])
                path = Path(args[5] if core.IS_WINDOWS else args[5][2:])
                self.assertEqual(json.loads(path.read_text()), {"password": cfg["game_pass"]})
                self.assertEqual(self.boot.read_bytes(), self.original)
                raise RuntimeError("cancel")
        self.assertEqual(list(self.folder.iterdir()), [self.boot])
        self.assertFalse(path.exists())
        self.assertFalse(path.parent.exists())
        self.assertEqual(self.cfg, cfg)
        self.assertEqual(self.boot.read_bytes(), self.original)

    def test_normal_custom_and_mismatched_profiles_are_left_alone(self):
        for name, cfg in (("visit.ini", self.cfg), (self.boot.name, {}),
                          (self.boot.name, dict(self.cfg, game_pass="-different")),
                          (self.boot.name, dict(self.cfg, game_user="someoneelse"))):
            with core.local_loader_profile(self.root, name, cfg) as selected:
                self.assertEqual(selected, name)
        self.boot.write_bytes(self.original.replace(b"xiloader.exe", b"custom.exe"))
        with core.local_loader_profile(self.root, self.boot.name, self.cfg) as selected:
            self.assertEqual(selected, self.boot.name)
        self.assertEqual(list(self.folder.iterdir()), [self.boot])

    def test_launch_keeps_json_after_cli_exits_until_loader_stops(self):
        from test_offline_ashita_launch import OfflineAshita
        OfflineAshita.setUpClass()
        case = OfflineAshita()
        case.setUp()
        self.addCleanup(case.doCleanups)
        case.ini.write_bytes(self.original)
        case.app.cfg = self.cfg
        case.app.loader_started = lambda: True
        case.app.explain_quick_close = lambda *args, **kwargs: None
        files = []
        def check_child(name):
            profile = case.ini.parent / case.spawn.call_args.args[0][1]
            command = shlex.split(profile.read_text().split("command = ")[1])
            path = Path(command[5] if core.IS_WINDOWS else command[5][2:])
            self.assertEqual(json.loads(path.read_text()), {"password": self.cfg["game_pass"]})
            files.extend([profile, path])
            return False
        case.spawn.return_value.poll.return_value = 0
        with patch.object(core, "is_running", side_effect=check_child):
            case.ctx["launch_ashita"](case.app)
        self.assertEqual(len(files), 2)
        self.assertFalse(any(path.exists() for path in files))
        self.assertEqual(case.ini.read_bytes(), self.original)
        self.assertNotIn(self.cfg["game_pass"], str(case.said))

    def test_windows_early_removal_requires_our_loader_and_a_fresh_handoff(self):
        handoff = core.LoginHandoff()
        handoff.parent = 111
        logs = self.root / "xiloader" / "logs"
        logs.mkdir(parents=True)
        with patch.dict(os.environ, {"APPDATA": str(self.root), "LOCALAPPDATA": str(self.root)}), \
                patch.object(core, "IS_WINDOWS", True), \
                patch.object(core, "_windows_pids", return_value=[222]) as pids:
            with core.loader_password(self.folder, "-synthetic", handoff) as args:
                path = Path(args[1])
                for name, text, age in (("other-999", "Profile loaded.", 2),
                                        ("ours-222", "Profile loaded.", -2),
                                        ("ours-222", "Starting", 2),
                                        ("ours-222", "LandSandBoat Boot Loader", 2)):
                    log = logs / ("xiloader-" + name + ".log")
                    log.write_text(text)
                    stamp = handoff.started + age
                    os.utime(log, (stamp, stamp))
                    handoff.check()
                    self.assertEqual(path.exists(), text != "LandSandBoat Boot Loader")
                    log.unlink()
                pids.assert_called_once_with("xiloader", parent=111)
                self.assertFalse(path.exists())
            self.assertFalse(path.parent.exists())

    def test_ambiguous_and_timed_out_handoff_waits_for_exit(self):
        handoff = core.LoginHandoff()
        handoff.parent = 111
        with patch.object(core, "IS_WINDOWS", True), patch.object(core, "_windows_pids", return_value=[222, 333]), \
                patch.object(core, "loader_log_since") as logs:
            with core.loader_password(self.folder, "-synthetic", handoff) as args:
                path = Path(args[1])
                handoff.check()
                self.assertTrue(path.exists())
                handoff.deadline = 0
                handoff.pid = 222
                handoff.check()
                self.assertTrue(path.exists())
                logs.assert_not_called()
            self.assertFalse(path.exists())

    def test_live_child_handoff_removes_json_while_the_game_runs(self):
        from test_offline_ashita_launch import OfflineAshita
        OfflineAshita.setUpClass()
        case = OfflineAshita()
        case.setUp()
        self.addCleanup(case.doCleanups)
        case.ini.write_bytes(self.original)
        case.app.cfg = self.cfg
        case.spawn.return_value.pid = 111
        case.app.explain_quick_close = lambda *args, **kwargs: None
        files = []
        def child_started():
            profile = case.ini.parent / case.spawn.call_args.args[0][1]
            path = Path(shlex.split(profile.read_text().split("command = ")[1])[5])
            self.assertTrue(path.exists())
            files.append(path)
            log = self.root / "xiloader" / "logs" / "xiloader-test-222.log"
            log.parent.mkdir(parents=True)
            log.write_text("Profile loaded.")
            stamp = path.stat().st_mtime + 3
            os.utime(log, (stamp, stamp))
            return True
        case.app.loader_started = child_started
        case.ctx["time"].sleep = lambda _: self.assertFalse(files[0].exists())
        with patch.dict(os.environ, {"APPDATA": str(self.root), "LOCALAPPDATA": str(self.root)}), \
                patch.object(core, "IS_WINDOWS", True), patch.object(core, "_windows_pids", return_value=[222]), \
                patch.object(core, "is_running", side_effect=[True, False]):
            case.ctx["launch_ashita"](case.app)
        self.assertFalse(files[0].parent.exists())
        self.assertEqual(case.ini.read_bytes(), self.original)

    def test_plain_loader(self):
        with core.loader_password(self.folder, "other-123") as args:
            self.assertEqual(args, ["--pass", "other-123"])
        with core.loader_password(self.folder, "--lang") as args:
            self.assertEqual(args[0], "--json")
            self.assertEqual(json.loads(Path(args[1]).read_text()), {"password": "--lang"})
        self.assertFalse(Path(args[1]).exists())


if __name__ == "__main__":
    unittest.main()
