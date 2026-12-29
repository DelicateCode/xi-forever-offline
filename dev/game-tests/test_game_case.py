"""Exercise the install -> setup -> PLAY handoff on a case-sensitive volume."""
from pathlib import Path
import builtins
import os
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import launcher_game as game
import launcher_linux as linux
import launcher_setup as setup


class CaseHandoff(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.kit = scratch.name
        self.paths = game.game_paths(os.path.join(self.kit, "Game"))
        self.ffxi = self.paths["ffxi"]
        os.makedirs(self.ffxi)
        os.makedirs(self.paths["viewer"])
        image = bytearray(256)
        struct.pack_into("<I", image, 0x3c, 100)
        struct.pack_into("<4sII", image, 100, b"PE\0\0", 0, 1704067200)
        Path(self.ffxi, "ffximain.dll").write_bytes(image)

        # Simulate Linux filename lookup even on CI hosts with case-insensitive disks.
        wrong = os.path.join(self.ffxi, "FFXiMain.dll")
        isfile, original = os.path.isfile, builtins.open

        def strict(path, *args, **kwargs):
            if str(path) == wrong:
                raise FileNotFoundError(wrong)
            return original(path, *args, **kwargs)

        for p in (patch.object(os.path, "isfile", lambda path: str(path) != wrong and isfile(path)),
                  patch.object(builtins, "open", strict)):
            p.start()
            self.addCleanup(p.stop)

    def test_linux_folder_picker(self):
        self.assertEqual(linux.find_game_parts(os.path.dirname(self.ffxi)), (self.ffxi, self.paths["viewer"]))

    def test_setup(self):
        self.assertTrue(setup.valid_ffxi(self.ffxi))

    def test_age_check(self):
        self.assertEqual(game.game_build(self.ffxi), (2024, 1, 1))

    def test_completed_release_reusing_lowercase_file(self):
        self.assertEqual(game.install_from_release(self.kit, update=lambda *a, **k: None, log=lambda _: None), self.paths)

    def test_no_match_or_ambiguous(self):
        for names in ([], ["FFXiMain.dll.old"], ["ffximain.dll", "FFXIMAIN.dll"]):
            with patch.object(os, "listdir", return_value=names):
                self.assertFalse(setup.valid_ffxi(self.ffxi))
                self.assertIsNone(game.game_build(self.ffxi))


if __name__ == "__main__":
    unittest.main()
