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

    def private_files(self):
        rows = ((self.game, "User/100/macros.dat", "ffxi_client_dir"),
                (self.game, "Screenshots/one.bmp", "ffxi_client_dir"),
                (self.viewer, "USR/all/login_w.bin", "pol_dir"))
        result = []
        for source, rel, key in rows:
            src = source / rel
            src.parent.mkdir(parents=True, exist_ok=True)
            src.write_bytes(b"retail account")
            result.append(Path(self.cfg[key], rel))
        return result

    def test_refresh_updates_game_and_leaves_profiles_alone(self):
        existing = self.private_files()
        for path in existing:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"mine")
        (self.viewer / "USR/all/new.bin").write_bytes(b"other account")
        (self.game / "FFXiMain.dll").write_bytes(b"updated")
        self.refresh()
        self.assertEqual((self.kit / "copy/FFXiMain.dll").read_bytes(), b"updated")
        for path in existing:
            self.assertEqual(path.read_bytes(), b"mine")
        self.assertFalse((self.kit / "pol/USR/all/new.bin").exists())

    def test_setup_again_keeps_local_changes_and_resumes_missing_files(self):
        root = self.kit / "Game"
        paths = lg.game_paths(root)
        self.cfg = {"ffxi_client_dir": paths["ffxi"], "pol_dir": paths["viewer"]}
        existing = self.private_files()

        def copy():
            lg.copy_install(self.game, self.viewer, root, log=lambda _: None, free=10 ** 12)

        copy()
        for path in existing:
            self.assertEqual(path.read_bytes(), b"retail account")
            path.write_bytes(b"mine")
        (self.game / "User/100/missing.dat").write_bytes(b"resume")
        copy()
        for path in existing:
            self.assertEqual(path.read_bytes(), b"mine")
        self.assertEqual(Path(paths["ffxi"], "User/100/missing.dat").read_bytes(), b"resume")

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

    def test_same_size_and_time_still_take_newer_game_build(self):
        import os
        import struct

        def build(path, stamp):
            data = bytearray(256)
            struct.pack_into("<I", data, 60, 80)
            struct.pack_into("<4sII", data, 80, b"PE\0\0", 0, stamp)
            path.write_bytes(data)
            os.utime(path, (1704067200, 1704067200))

        copy = self.kit / "copy"
        copy.mkdir()
        build(copy / "FFXiMain.dll", 1577836800)
        build(self.game / "FFXiMain.dll", 1704067200)
        self.assertEqual(self.refresh(), 1)
        self.assertEqual(lg.game_build(copy), (2024, 1, 1))
        self.assertEqual(self.refresh(), 0)

    def test_data_failure_keeps_old_build_for_next_play(self):
        copy = self.kit / "copy"
        copy.mkdir()
        (copy / "FFXiMain.dll").write_bytes(b"old")
        (self.game / "FFXiMain.dll").write_bytes(b"current")
        (self.game / "z.dat").write_bytes(b"new")
        real = lg.shutil.copy2

        def interrupted(src, dst):
            if Path(src).name == "z.dat":
                raise OSError("full")
            return real(src, dst)

        with patch.object(lg.os, "walk", side_effect=[[], [(self.game, [], ["FFXiMain.dll", "z.dat"])]]), \
                patch.object(lg.shutil, "copy2", side_effect=interrupted):
            with self.assertRaisesRegex(OSError, "full"):
                self.refresh()
        self.assertEqual((copy / "FFXiMain.dll").read_bytes(), b"old")
        self.assertEqual(self.refresh(), 2)

    def test_partial_dll_write_never_truncates_the_old_client(self):
        copy = self.kit / "copy"
        copy.mkdir()
        (copy / "FFXiMain.dll").write_bytes(b"old")
        (self.game / "FFXiMain.dll").write_bytes(b"current")

        def broken(src, dst):
            Path(dst).write_bytes(b"partial")
            raise OSError("interrupted")

        with patch.object(lg.shutil, "copy2", side_effect=broken):
            with self.assertRaisesRegex(OSError, "interrupted"):
                self.refresh()
        self.assertEqual((copy / "FFXiMain.dll").read_bytes(), b"old")
        self.assertEqual(list(copy.glob("*.tmp")), [])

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
