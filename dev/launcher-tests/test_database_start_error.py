"""A database that does not start: the reason is in the error, the Squad page says it, the log bundle has the .err."""
import importlib.machinery
import importlib.util
import os
import socket
import sys
import tempfile
import types
import unittest
import zipfile
from unittest import mock

KIT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, KIT)
import launcher_logbundle as lb   # noqa: E402
import launcher_setup as setup    # noqa: E402


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Base(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.kit = temp.name
        self.mdb = os.path.join(self.kit, "mariadb")
        self.err = os.path.join(self.mdb, "data", "SOMEPC.err")
        os.makedirs(os.path.dirname(self.err))

    def write(self, text, mode="a"):
        with open(self.err, mode, encoding="utf-8", newline="\n") as f:
            f.write(text)


class StartError(Base):
    def fail(self, new_lines, code=1, wait=1):
        def popen(*_a, **_k):
            if new_lines:
                self.write(new_lines)
            return types.SimpleNamespace(pid=1, poll=lambda: code)
        with self.assertRaises(RuntimeError) as caught, mock.patch.object(setup, "mariadb_cmd", lambda *_a: ["x"]):
            setup.start_mariadb(self.mdb, free_port(), popen=popen, wait=wait)
        return str(caught.exception)

    def test_new_error_is_the_reason_and_an_old_one_is_not(self):
        self.write("2026-12-01  1:00:00 0 [ERROR] An old problem\n")
        said = self.fail("2026-12-21 18:05:00 0 [Note] Starting MariaDB\n"
                         "2026-12-21 18:05:00 0 [ERROR] InnoDB: The disk is full\n2026-12-21 18:05:00 0 [ERROR] Aborting\n")
        self.assertIn("did not start", said)               # launcher_mariadb_fallback looks for these words
        self.assertTrue(said.endswith("Reason: InnoDB: The disk is full"), said)

    def test_nothing_written(self):
        self.write("2026-12-01  1:00:00 0 [ERROR] An old problem\n")
        self.assertIn("stopped right away (code 5)", self.fail("", code=5))
        self.assertIn("did not answer within 1 seconds", self.fail("", code=None))


class Bundle(Base):
    def bundle(self, **more):
        path, notes = lb.make_bundle(self.kit, os.path.join(self.kit, "server"), **more)
        with zipfile.ZipFile(path) as z:
            return {n: z.read(n) for n in z.namelist()}, notes

    def test_end_of_the_log_under_a_neutral_name(self):
        self.write("an old line\n" * 40000 + "the last line\n")
        before = os.path.getsize(self.err)
        files, notes = self.bundle(mariadb_dir=self.mdb)
        self.assertLessEqual(len(files["database/mariadb.err"]), lb.DB_TAIL)
        self.assertTrue(files["database/mariadb.err"].endswith(b"the last line\n"))
        self.assertFalse(any("SOMEPC" in n for n in list(files) + notes))
        self.assertEqual(os.path.getsize(self.err), before)

    def test_without_a_log(self):
        files, notes = self.bundle(mariadb_dir=self.mdb)
        self.assertNotIn("database/mariadb.err", files)
        self.assertTrue(any(n.startswith("database log: no .err") for n in notes))
        self.assertTrue(any(n.startswith("database log: no database folder") for n in self.bundle()[1]))


class SquadPopup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        loader = importlib.machinery.SourceFileLoader("launcher_gui_dberr", os.path.join(KIT, "launcher_gui.pyw"))
        cls.gui = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
        loader.exec_module(cls.gui)

    def popup(self, why):
        tab = types.SimpleNamespace(conn=None, said=[], db_start_error=lambda: why)
        tab.say = tab.said.append

        def refused():
            raise OSError("Can't connect to server on '127.0.0.1' (10061)")
        tab.reconnect = refused
        with mock.patch.object(self.gui.messagebox, "showerror") as box:
            self.assertIsNone(self.gui.SquadTab.guard(tab, refused))
        box.assert_called_once()
        return box.call_args[0]

    def test_reason_instead_of_10061(self):
        title, text = self.popup("The database did not start. Reason: disk full")
        self.assertEqual(title, "Database")
        self.assertIn("disk full", text)
        self.assertNotIn("10061", text)

    def test_other_errors_as_before(self):
        self.assertEqual(self.popup(None)[0], "Squad")


if __name__ == "__main__":
    unittest.main()
