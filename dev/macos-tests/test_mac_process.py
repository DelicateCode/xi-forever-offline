"""Process fixtures only. No process enumeration, Wine, running servers, or signals on the host."""
import os
import signal
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

KIT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, KIT)
import launcher_linux as ll


class ProcessError(Exception):
    pass


class MacProcesses(unittest.TestCase):
    def setUp(self):
        self.processes = {}
        self.kit = os.path.join(KIT, "XI Forever")
        core = SimpleNamespace(KIT_DIR=self.kit, SERVERS=["xi_map", "xi_world"], FROZEN=False)
        psutil = SimpleNamespace(pids=lambda: list(self.processes), Process=self.processes.__getitem__,
                                 STATUS_ZOMBIE="zombie", Error=ProcessError)
        self.enterContext(patch.dict(sys.modules, psutil=psutil, launcher_core=core))
        self.enterContext(patch.object(ll, "IS_MAC", True))
        self.enterContext(patch.object(os, "getpid", return_value=50))
        self.enterContext(patch.object(os, "getuid", return_value=501, create=True))
        self.enterContext(patch.object(os, "kill", side_effect=AssertionError("real signal")))
        self.enterContext(patch.object(signal, "SIGKILL", 9, create=True))

    def add(self, pid, exe, argv=None, parent=1, user=501, prefix=None):
        proc = Mock(pid=pid)
        proc.uids.return_value = SimpleNamespace(real=user, effective=user)
        proc.is_running.return_value = True
        proc.status.return_value = "running"
        proc.ppid.return_value = parent
        proc.exe.return_value = exe
        proc.cmdline.return_value = argv if argv is not None else [exe]
        proc.environ.return_value = {"WINEPREFIX": prefix} if prefix else {}
        self.processes[pid] = proc
        return proc

    def test_installed_servers_only(self):
        exe = os.path.join(self.kit, "server", "xi_map")
        self.add(10, exe)
        self.add(11, os.path.join(self.kit + "-copy", "server", "xi_map"))
        self.add(12, exe, user=502)
        self.add(13, exe).status.return_value = "zombie"
        self.add(14, exe).cmdline.side_effect = ProcessError()
        self.add(15, exe).is_running.return_value = False
        self.add(16, exe).uids.return_value = SimpleNamespace(real=501, effective=0)
        self.add(17, exe).exe.side_effect = OSError()
        for pid in (0, 1, 50):
            self.add(pid, exe)
        self.assertEqual(ll.pids_named("xi_map"), [10])
        self.assertFalse(ll.alive(13))
        self.assertTrue(ll.alive(10))

    def test_wine_exact_name_and_prefix(self):
        exe = "/Applications/Wine Stable.app/bin/wine64"
        win = r"Z:\Games\XI Forever\Ashita\bootloader\XILOADER.EXE"
        prefix = os.path.join(self.kit, "prefix")
        self.add(20, exe, [win, "--server", "localhost"], prefix=prefix)
        self.add(21, exe, [exe, win], prefix=prefix)
        self.add(22, exe, [win], prefix=prefix + "-other")
        self.add(23, exe, [win])
        self.add(24, exe, [win], prefix=prefix).environ.side_effect = ProcessError()
        self.add(25, exe, [win + ".bak"], prefix=prefix)
        self.add(26, "/bin/echo", ["echo", win], parent=50)
        self.assertEqual(ll.pids_named("xiloader"), [20, 21])
        self.assertTrue(ll.matches("Ashita-cli", "wine64-preloader", ['"C:\\Test XI\\Ashita-cli.exe"']))
        self.assertFalse(ll.matches("xi_map", "xi_map_tests", ["./xi_map_tests"]))
        self.assertFalse(ll.matches("averyveryverylongname", "averyveryverylo", []))

    def test_helpers_and_other_install(self):
        script = os.path.join(self.kit, "squad-chat", "squad_chat.py")
        self.add(31, sys.executable, [sys.executable, "-u", script])
        self.add(32, sys.executable, [sys.executable, script.replace("XI Forever", "copy")])
        self.add(33, "/usr/bin/vi", ["vi", script])
        self.assertEqual(ll.pids_where(lambda argv: script in argv), [31])
        sys.modules["launcher_core"].FROZEN = True
        self.add(34, sys.executable, [sys.executable, "--run", script])
        self.assertEqual(ll.pids_where(lambda argv: "--run" in argv), [34])

    def test_stale_lock_and_unrelated_processes(self):
        self.add(51, "/bin/other")
        self.add(52, "/bin/child", parent=51)
        self.add(53, "/bin/child", parent=50)
        for pid in (0, 1, 50, 51):
            ll.kill_tree(pid, grace=0)
        ll.stop_pids([0, 1, 50, 51], grace=0)
        for proc in self.processes.values():
            proc.send_signal.assert_not_called()

    def test_graceful_shutdown_and_escalation(self):
        soft = self.add(60, "/bin/helper", parent=50)
        hard = self.add(61, "/bin/child", parent=60)
        other = self.add(62, "/bin/unrelated")
        soft.send_signal.side_effect = lambda sig: setattr(soft.status, "return_value", "zombie")
        ll.kill_tree(60, grace=0)
        soft.send_signal.assert_called_once_with(signal.SIGTERM)
        self.assertEqual([c.args[0] for c in hard.send_signal.call_args_list], [signal.SIGTERM, signal.SIGKILL])
        other.send_signal.assert_not_called()

    def test_pid_reuse_or_access_loss_during_grace(self):
        old = self.add(71, "/bin/helper", parent=50)
        denied = self.add(72, "/bin/helper", parent=50)
        def restart(delay):
            self.assertEqual(delay, 0.2)
            old.is_running.return_value = False
            self.add(71, "/bin/another-program")
            denied.status.side_effect = ProcessError()
        ll.stop_pids(ll.pids_named("helper"), grace=0.2, sleep=restart)
        old.send_signal.assert_called_once_with(signal.SIGTERM)
        denied.send_signal.assert_called_once_with(signal.SIGTERM)
        self.processes[71].send_signal.assert_not_called()

    def test_pid_reuse_before_first_signal(self):
        old = self.add(81, "/bin/helper", parent=50)
        pids = ll.pids_named("helper")
        old.is_running.return_value = False
        new = self.add(81, "/bin/another-program", parent=50)
        ll.stop_pids(pids, grace=0)
        old.send_signal.assert_not_called()
        new.send_signal.assert_not_called()

    def test_linux_matching_unchanged(self):
        with patch.object(ll, "IS_MAC", False):
            self.assertTrue(ll.matches("averyveryverylongname", "averyveryverylo", []))
            self.assertTrue(ll.matches("xiloader", "something", [r"Z:\home\deck\x\XILOADER.EXE"]))


if __name__ == "__main__":
    unittest.main()
