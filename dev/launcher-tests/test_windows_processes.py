"""Offline checks for how the launcher looks for, and stops, a program on Windows (2026-12-27): asked inside the launcher
instead of starting tasklist.exe and taskkill.exe. A stand-in Windows with made-up programs: this computer's own programs
are never read or stopped.
Run: python test_windows_processes.py"""
import ctypes, os, sys, unittest
from unittest import mock
KIT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, KIT)
os.environ["XIFO_TEST_PLATFORM"] = "windows"
import launcher_core as core

PROGRAMS = [("System", 4), ("private-diary.exe", 10), ("XiLoader.exe", 20), ("not-xiloader.exe", 30), ("xiloader.exe", 40)]


class FakeWindows:
    def __init__(self, programs=PROGRAMS, end_error=18, snapshot=99, stubborn=(), gone=()):
        self.programs, self.end_error, self.snapshot = programs, end_error, snapshot
        self.stubborn, self.gone = stubborn, gone
        self.at, self.error, self.closed, self.ended = 0, 0, [], []

    def CreateToolhelp32Snapshot(self, flags, pid):
        self.at = 0
        return self.snapshot

    def _next(self, ref):
        if self.at >= len(self.programs):
            self.error = self.end_error
            return 0
        ref._obj.szExeFile, ref._obj.th32ProcessID = self.programs[self.at]
        self.at += 1
        return 1

    def Process32FirstW(self, snap, ref):
        return self._next(ref)

    def Process32NextW(self, snap, ref):
        return self._next(ref)

    def OpenProcess(self, access, inherit, pid):
        if pid in self.gone or pid in self.stubborn:
            self.error = 87 if pid in self.gone else 5
            return None
        return pid

    def TerminateProcess(self, handle, code):
        self.ended.append(handle)
        return 1

    def WaitForSingleObject(self, handle, ms):
        return 0

    def CloseHandle(self, handle):
        self.closed.append(handle)


class WindowsProcessTests(unittest.TestCase):
    def ask(self, win, call, *args):
        with mock.patch.object(ctypes, "get_last_error", lambda: win.error, create=True):
            return call(*args, kernel=win)

    def test_only_the_ids_of_the_program_asked_for(self):
        win = FakeWindows()
        self.assertEqual(self.ask(win, core._windows_pids, "xiloader"), [20, 40])      # any case, the whole name only
        self.assertEqual(win.closed, [99])
        self.assertEqual(self.ask(FakeWindows(), core._windows_pids, "xi_map"), [])

    def test_no_whole_list_is_no_answer(self):
        for win in (FakeWindows(snapshot=None), FakeWindows(snapshot=ctypes.c_void_p(-1).value), FakeWindows(programs=[]),
                    FakeWindows(end_error=5)):
            self.assertIsNone(self.ask(win, core._windows_pids, "xiloader"))

    def test_stop(self):
        win = FakeWindows(gone=(20,))
        self.assertTrue(self.ask(win, core._windows_stop, [20, 40]))        # one that has just closed is fine
        self.assertEqual((win.ended, win.closed), ([40], [40]))
        self.assertFalse(self.ask(FakeWindows(stubborn=(20,)), core._windows_stop, [20, 40]))

    def with_answers(self, pids, stopped=True, text=""):
        """(is_running, count_running, the commands started by both and by kill)"""
        started = []
        run = lambda cmd: started.append(cmd[0]) or mock.Mock(stdout=text)
        with mock.patch.object(core, "_run", run), mock.patch.object(core, "_windows_pids", lambda name: pids), \
                mock.patch.object(core, "_windows_stop", lambda ids: stopped):
            answers = core.is_running("xiloader"), core.count_running("xiloader")
            core.kill("xiloader")
        return answers, started

    def test_no_program_is_started(self):
        self.assertEqual(self.with_answers([20, 40]), ((True, 2), []))
        self.assertEqual(self.with_answers([]), ((False, 0), []))

    def test_the_old_way_when_windows_cannot_say(self):
        row = "xiloader.exe   40 Console   1   9,000 K\r\n"
        self.assertEqual(self.with_answers(None, text=row), ((True, 1), ["tasklist", "tasklist", "taskkill"]))
        self.assertEqual(self.with_answers([20], stopped=False), ((True, 1), ["taskkill"]))


if __name__ == "__main__":
    unittest.main()
