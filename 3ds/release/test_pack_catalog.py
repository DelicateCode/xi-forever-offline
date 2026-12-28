"""Offline tests using only synthetic bytes in a fresh publishing tree."""
import contextlib
import hashlib
import io
import stat
from types import SimpleNamespace
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pack_catalog as pc


class Catalog(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.stage, self.out = self.root / "stage", self.root / "release"
        self.args = ["--stage", str(self.stage), "--out", str(self.out),
                     "--build", "30261204_0", "--confirm-distribution-rights"]
        self.payloads = {}
        for i, (name, size) in enumerate(pc.MINIMUM.items()):
            self.put(name, bytes([0 if size == 68 else i]) * size)

    def put(self, name, data):
        self.payloads[name] = data
        target = self.stage / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return target

    def refused(self, args=None):
        with self.assertRaises(SystemExit) as problem, contextlib.redirect_stderr(io.StringIO()):
            pc.main(self.args if args is None else args)
        self.assertEqual(problem.exception.code, 2)
        self.assertFalse(self.out.exists())

    def test_cli_exact_output_and_deduplication(self):
        self.put("xinet/zones/z27.xz3", bytes(69))
        self.put("xinet/maps/0_456.tex", b"map")
        self.put("xinet/zones/z100.xz3", bytes(69))
        pc.main(self.args)
        self.assertEqual(sorted(p.name for p in self.out.iterdir()), ["files.map", "index.txt"])
        lines, routes = [], {}
        for path, data in sorted(self.payloads.items()):
            sha = hashlib.sha256(data).hexdigest()
            lines.append(f"{sha} {len(data)} {path}\n")
            routes.setdefault(sha, path)
            self.assertEqual((self.stage / path).read_bytes(), data)
        self.assertEqual((self.out / "index.txt").read_bytes(),
                         ("XIFO1 30261204_0 9 5957\n" + "".join(lines)).encode("ascii"))
        self.assertEqual((self.out / "files.map").read_bytes(),
                         "".join(f"{key} /{routes[key]};\n" for key in sorted(routes)).encode("ascii"))
        self.assertEqual(len(routes), 7)

    def test_names(self):
        for path in pc.EXACT + [p.replace("N", "999999") for p in pc.PATTERNS]:
            self.assertTrue(pc.allowed("xinet/" + path), path)
        for path in ("xizone/Zone.xz3", "xizone/other.xz3", "xinet/./gear.pak", "xinet/ui.PAK",
                     "xinet/account.bin", "xinet/xifo-device.bin", "xinet/xifo-visit.bin", "xinet/made.json",
                     "xinet/music/900.bgw", "xinet/se/1.spw", "xinet/spells/sounds.bin", "xinet/monster_sounds.bin",
                     "xinet/other.bin", "xinet/notes/1.bin", "xinet/cfg.txt", "xinet/program.3dsx",
                     "xinet/zones/z1000000.xz3", "xinet/logs/00d.bin", "xinet/maps/1_01.tex", "xinet/maps/1_1.tex\n",
                     "xinet/maps/1_\u0662.tex", "xinet/../ui.pak", "xinet\\ui.pak", "xinet/" + "z" * 127):
            self.assertFalse(pc.allowed(path), path)

    def test_confirm_before_access_and_no_option_abbreviation(self):
        with patch.object(pc, "folder", side_effect=AssertionError("stage touched")):
            self.refused(self.args[:-1])
            self.refused(self.args[:-1] + ["--confirm"])
            with self.assertRaises(ValueError):
                pc.publish(self.stage, self.out, "30261204_0")
            self.refused(self.args[:-2] + ["30261204_0\n", self.args[-1]])

    def test_reject_before_hashing(self):
        with patch.object(pc, "digest", side_effect=AssertionError("unexpected read")):
            for name, size in [("xinet/xifo-device.bin", 80), ("xinet/unapproved.bin", 1),
                               ("xinet/zones/z55.xz3", 67), ("xinet/spells/9.sfx", 0)]:
                self.put(name, bytes(size))
                self.refused()
                (self.stage / name).unlink()
            for name, minimum in pc.MINIMUM.items():
                self.put(name, bytes(minimum - 1))
                self.refused()
                (self.stage / name).unlink()
                self.refused()
                self.put(name, bytes(minimum))

    def test_reject_duplicate_different_bytes_or_length(self):
        for data in (b"X" * 68, bytes(69)):
            self.put(pc.START, data)
            self.refused()

    def test_catalog_limits(self):
        for limit, value in [("MAX_FILES", 5), ("MAX_SIZE", 3499), ("MAX_INDEX", 32), ("MAX_PATH", 10)]:
            with patch.object(pc, limit, value):
                self.refused()

    def test_no_reuse_or_writes_in_source(self):
        self.refused(["--stage", str(self.stage), "--out", str(self.stage / "meta"), self.args[-1]])
        self.assertFalse((self.stage / "meta").exists())
        self.refused(["--stage", str(self.stage), "--out", str(self.root), self.args[-1]])
        self.assertFalse((self.root / "index.txt").exists())

    def test_file_changed_between_passes(self):
        original = pc.inventory

        def changed(stage):
            files = original(stage)
            self.put("xinet/gear.pak", bytes(17))
            return files
        with patch.object(pc, "inventory", changed):
            self.refused()

    def test_reject_links_without_creating_them(self):
        for mode, attributes in [(stat.S_IFLNK, 0), (stat.S_IFDIR, 0x400)]:
            with patch.object(Path, "lstat", return_value=SimpleNamespace(
                    st_mode=mode, st_file_attributes=attributes)), self.assertRaises(ValueError):
                pc.metadata(self.stage)
        original = pc.metadata

        def hardlinked(path):
            info = original(path)
            if path.name == "ui.pak":
                return SimpleNamespace(st_mode=info.st_mode, st_nlink=2)
            return info

        with patch.object(pc, "metadata", hardlinked):
            self.refused()

    def test_build_override_and_independent_revisions(self):
        pc.main(self.args)
        first = (self.out / "index.txt").read_bytes()
        other = self.root / "revision2"
        pc.main(["--stage", str(self.stage), "--out", str(other), "--build", "30261204_1", self.args[-1]])
        self.assertEqual((other / "index.txt").read_bytes(), first.replace(b"30261204_0", b"30261204_1"))
        self.assertEqual((other / "files.map").read_bytes(), (self.out / "files.map").read_bytes())


if __name__ == "__main__":
    unittest.main()
