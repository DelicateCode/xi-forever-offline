"""(2026-12-18) launcher_core.prewarm: the server's files are read once on several threads at PLAY, so Windows Defender
scans them before the map server opens them one at a time. Run from the kit:  python dev/launcher-tests/test_prewarm.py"""
import os
import sys
import tempfile
import unittest

KIT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, KIT)
import launcher_core as core  # noqa: E402


def write(path, data=b"x"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(data)


class Prewarm(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        write(os.path.join(self.root, "xi_map.exe"))
        write(os.path.join(self.root, "libluajit_64.dll"))
        write(os.path.join(self.root, "notes.txt"))                       # not read: neither a program nor in a folder
        write(os.path.join(self.root, "scripts", "zones", "a.lua"))
        write(os.path.join(self.root, "modules", "custom", "lua", "b.lua"))
        write(os.path.join(self.root, "navmeshes", "c.nav"), b"y" * (3 * core.PREWARM_CHUNK + 5))
        write(os.path.join(self.root, "log", "map-server.log"))           # not read: logs are written, not read at start

    def tearDown(self):
        self.tmp.cleanup()

    def test_the_files_the_map_server_reads(self):
        names = sorted(os.path.relpath(p, self.root).replace("\\", "/") for p in core.prewarm_files(self.root))
        self.assertEqual(names, ["libluajit_64.dll", "modules/custom/lua/b.lua", "navmeshes/c.nav", "scripts/zones/a.lua",
                                 "xi_map.exe"])

    def test_reads_them_all_on_threads(self):
        done, seconds = core.prewarm(self.root, threads=4)
        self.assertEqual(done, 5)
        self.assertGreaterEqual(seconds, 0)

    def test_in_the_background_and_joined(self):
        box = core.prewarm_start(self.root)
        self.assertEqual(core.prewarm_join(box, timeout=30)[0], 5)

    def test_no_server_folder_never_stops_play(self):
        self.assertEqual(core.prewarm_files(os.path.join(self.root, "missing")), [])
        self.assertEqual(core.prewarm_join(core.prewarm_start(""), timeout=10)[0], 0)
        self.assertIsNone(core.prewarm_join(None))


if __name__ == "__main__":
    unittest.main()
