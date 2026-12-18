"""Offline tests for launcher_game.refresh_copy. Uses only temporary game folders."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import launcher_game as lg  # noqa: E402


class RetailProgress(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.kit = Path(temp.name)
        self.game, self.viewer = self.kit / "retail", self.kit / "viewer"
        self.game.mkdir()
        self.viewer.mkdir()
        self.cfg = {"ffxi_client_dir": str(self.kit / "copy"), "pol_dir": str(self.kit / "pol")}
        self.seen = []

    def refresh(self):
        return lg.refresh_copy(self.kit, self.cfg, self.game, self.viewer,
                               log=lambda _: None, progress=self.seen.append)

    def test_checked_and_copied_counts_span_both_folders_and_keep_era_files(self):
        (self.viewer / "pol.exe").write_bytes(b"viewer")
        (self.viewer / "PATCHFILES").mkdir()
        (self.viewer / "PATCHFILES" / "skip").write_bytes(b"ignore")
        backup = self.kit / "dat-backup"
        backup.mkdir()
        (backup / "new-files.txt").write_text("added.dat\n", encoding="utf-8")
        (backup / "event.dat").write_bytes(b"old")
        (self.game / "event.dat").write_bytes(b"new event")
        (self.game / "added.dat").write_bytes(b"retail")
        copy = self.kit / "copy"
        copy.mkdir()
        (copy / "event.dat").write_bytes(b"era")
        self.assertEqual(self.refresh(), 2)
        self.assertEqual([round(f, 4) for f in self.seen], [0.0, 0.0333, 0.0667, 0.1, 0.55, 1.0])
        self.assertEqual((self.kit / "pol" / "pol.exe").read_bytes(), b"viewer")
        self.assertFalse((self.kit / "pol" / "PATCHFILES").exists())
        self.assertEqual((copy / "event.dat").read_bytes(), b"era")
        self.assertEqual((backup / "event.dat").read_bytes(), b"new event")
        self.assertFalse((copy / "added.dat").exists())
        self.seen.clear()
        self.assertEqual(self.refresh(), 0)
        self.assertEqual(self.seen[-2:], [0.1, 1.0])

    def test_empty_and_failed_copies(self):
        self.assertEqual(self.refresh(), 0)
        self.assertEqual(self.seen, [0.0, 1.0])
        self.seen.clear()
        (self.game / "one.dat").touch()
        (self.game / "two.dat").touch()
        with patch.object(lg.shutil, "copy2", side_effect=[None, OSError("full")]):
            with self.assertRaisesRegex(OSError, "full"):
                self.refresh()
        self.assertAlmostEqual(self.seen[-1], 0.55)
        self.assertNotIn(1.0, self.seen)

    def test_large_listing_is_throttled(self):
        files = [f"{n}.DAT" for n in range(1200)]
        with patch.object(lg.os, "walk", side_effect=[[], [(self.game, [], files)]]), \
             patch.object(lg.shutil, "copy2"), patch.object(lg.os, "makedirs"):
            self.assertEqual(self.refresh(), len(files))
        self.assertLessEqual(len(self.seen), 201)
        self.assertEqual(self.seen, sorted(set(self.seen)))
        self.assertTrue(any(0 < value < 0.1 for value in self.seen))
        self.assertTrue(any(0.1 < value < 1 for value in self.seen))
        self.assertEqual(self.seen[-1], 1.0)


if __name__ == "__main__":
    unittest.main()
