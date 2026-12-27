"""(2026-12-27, Discord 4001) A log bundle carries VanaCore's own logs and says which client ran the game. Offline: a made-up
kit in a temporary folder.
  python dev/launcher-tests/test_vanacore_bundle.py"""
import os
from pathlib import Path
import random
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import launcher_logbundle as reports  # noqa: E402

VANACORE = "  Starting the game through VanaCore (experimental; OPTIONS > Downloads switches back to Ashita)...\n"
ASHITA = "  Starting the game through Ashita...\n"
ON = {"game_client": "vanacore"}


class VanaCoreBundle(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.kit = Path(temp.name)
        self.put("Ashita/logs/old.txt", b"ashita session", -90000)
        self.put("logs/launcher.log", b"2026-12-26 15:00:00" + ASHITA.encode())

    def put(self, rel, data, offset=0):
        path = self.kit / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        stamp = 1700000000 + offset
        os.utime(path, (stamp, stamp))

    def install(self):
        self.put("VanaCore/VanaCore.exe", b"MZ")
        self.put("VanaCore/config/vanacore.ini", b'password="secret"')

    def starts(self, *lines):
        self.put("logs/launcher.log", "".join(f"2026-12-26 16:0{i}:00{line}" for i, line in enumerate(lines)).encode())

    def bundle(self, cfg=None):
        path, _ = reports.make_bundle(str(self.kit), str(self.kit / "server"), ashita_dir=str(self.kit / "Ashita"),
                                      now=time.localtime(1700000000),
                                      vanacore_dir=reports.vanacore_folder(str(self.kit), cfg or {}))
        self.assertLess(os.path.getsize(path), reports.ZIP_LIMIT)
        with zipfile.ZipFile(path) as z:
            self.assertIsNone(z.testzip())
            files = {n: z.read(n) for n in z.namelist()}
        return files, files["about.txt"].decode()

    def test_session_logs_and_client(self):
        self.install()
        self.starts(ASHITA, VANACORE)
        self.put("VanaCore/logs/a.log", b"older", -50)
        self.put("VanaCore/logs/sub/b.log", b"newest", 5)
        self.put("VanaCore/logs/state.bin", b"not a log")
        self.put("thirdparty-state.json", b"{}")
        files, about = self.bundle(ON)
        self.assertEqual({n for n in files if n.startswith("vanacore/")}, {"vanacore/logs/a.log", "vanacore/logs/sub/b.log"})
        self.assertEqual(files["vanacore/logs/sub/b.log"], b"newest")
        self.assertIn("the last game start went through VanaCore", about)
        self.assertIn("client: 2026-12-26 16:01:00 VanaCore\nclient: 2026-12-26 16:00:00 Ashita\n", about)
        self.assertIn("vanacore: 2 of 2 log(s)", about)
        self.assertIn("ashita: NOT from the last game start", about)
        self.assertFalse([n for n, data in files.items() if b"secret" in data])

    def test_ashita_only_is_unchanged(self):
        for cfg in ({}, ON):                                # (switched on but not installed: Ashita starts)
            files, about = self.bundle(cfg)
            self.assertEqual(set(files), {"logs/launcher.log", "ashita/logs/old.txt", "about.txt"})
            self.assertNotIn("anaCore", about)
            self.assertNotIn("client:", about)
            self.assertNotIn("NOT from", about)
        self.install()                                      # installed, never used
        self.put("VanaCore/logs/a.log", b"x")
        self.assertNotIn("vanacore/logs/a.log", self.bundle()[0])

    def test_switched_back_after_a_crash(self):
        self.install()
        self.put("VanaCore/logs/a.log", b"the crash")
        self.starts(VANACORE, ASHITA)
        files, about = self.bundle({})
        self.assertIn("vanacore/logs/a.log", files)
        self.assertIn("the last game start went through Ashita", about)
        self.assertNotIn("NOT from", about)

    def test_vanacore_that_fell_back(self):
        self.install()
        self.starts(VANACORE, "  VanaCore could not be started (x) - starting the game through Ashita instead.\n")
        about = self.bundle(ON)[1]
        self.assertIn("the last game start went through Ashita", about)
        self.assertIn("vanacore: no logs in VanaCore\\logs yet", about)

    def test_vana_client(self):
        self.install()
        self.starts(VANACORE, "  Game is running in vana-client. Closing it will stop the servers.\n")
        about = self.bundle({"game_client": "vana"})[1]
        self.assertIn("the last game start went through vana-client", about)
        self.assertIn("ashita: NOT from the last game start", about)

    def test_no_start_and_no_launcher_log(self):
        self.install()
        (self.kit / "logs/launcher.log").unlink()
        self.assertIn("no game start in launcher.log", self.bundle(ON)[1])

    def test_big_and_many_logs_stay_under_the_limit(self):
        self.install()
        self.starts(VANACORE)
        noise = random.Random(4001)
        with patch.object(reports, "FILE_TAIL", 300_000), patch.object(reports, "VANACORE_TAIL", 1_000_000), \
                patch.object(reports, "ZIP_LIMIT", 900_000):
            for i in range(14):
                line = b"%02d " % i + noise.randbytes(40).hex().encode() + b"\n"
                self.put(f"VanaCore/logs/{i:02}.log", b"".join(line[:3] + noise.randbytes(40).hex().encode() + b"\n" for _ in range(5000)), i)
            files, about = self.bundle(ON)
        mine = sorted(n for n in files if n.startswith("vanacore/"))
        self.assertIn("vanacore/logs/13.log", mine)
        self.assertNotIn("vanacore/logs/03.log", mine)
        self.assertLessEqual(sum(len(files[n]) for n in mine), 1_000_000)
        self.assertTrue(files["vanacore/logs/13.log"].startswith(b"13 "), "cut on a whole line")
        self.assertIn("vanacore/logs/13.log: only its last", about)
        self.assertIn("logs/launcher.log", files)

    def test_login_is_blanked(self):
        out = reports.blank_login(b'run --user nick --pass "a b" --lang EU\npassword = hunter2\n{"password": "x y", "a": 1}\nbypass --passive 3')
        self.assertEqual(out, b'run --user *** --pass *** --lang EU\npassword = ***\n{"password": ***, "a": 1}\nbypass --passive 3')


if __name__ == "__main__":
    unittest.main()
