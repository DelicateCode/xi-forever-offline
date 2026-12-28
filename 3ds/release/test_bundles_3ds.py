"""Offline tests using generated placeholders only."""
from contextlib import redirect_stderr, redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import bundles_3ds as bundles
import pack_catalog as catalog


BUILD = "30261204_0"
TAG = f"3ds-{BUILD}-r1"


def sha(data):
    return hashlib.sha256(data).hexdigest()


class Releases(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.stage = self.home / "prepared"
        self.assets = self.home / "assets"
        self.root = self.home / "host"
        self.files = {name: bytes([0 if name.endswith(".xz3") else i]) * n
                      for i, (name, n) in enumerate(catalog.MINIMUM.items())}
        self.files["xinet/zones/z100.xz3"] = bytes(68)
        self.files["xinet/maps/1_2.tex"] = b"M" * 512
        for name, data in self.files.items():
            path = self.stage / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        self.meta = self.assets / "release.json"
        self.index = self.assets / "index.txt"

    def pack(self, limit=4000):
        return bundles.pack(self.stage, self.assets, TAG, confirm_distribution_rights=True, limit=limit)

    def ingest(self, digest):
        return bundles.ingest(self.assets, self.root, TAG, digest)

    def assert_no_release(self):
        self.assertEqual(list((self.root / "releases").glob("*")), [])

    def test_split_deduplicate_round_trip(self):
        with patch.object(bundles, "CHUNK", 47):
            trusted = self.pack()
            self.assertEqual(sha(self.meta.read_bytes()), trusted)
            m = bundles.parse_manifest(self.meta.read_bytes(), TAG, trusted)
            self.assertGreater(len(m["bundles"]), 1)
            self.assertEqual({p.name for p in self.assets.iterdir()},
                             {"index.txt", "release.json", *(a["name"] for a in m["bundles"])})
            expected = {sha(data): data for data in self.files.values()}
            self.assertEqual(bundles.parse_index(self.index.read_bytes(), BUILD),
                             {digest: len(data) for digest, data in expected.items()})
            names = []
            for i, part in enumerate(m["bundles"], 1):
                self.assertEqual(part["name"], f"data-{i:02d}.zip")
                self.assertLessEqual(part["size"], 4000)
                with zipfile.ZipFile(self.assets / part["name"]) as archive:
                    names.extend(archive.namelist())
                    for name in archive.namelist():
                        self.assertEqual(archive.read(name), expected[name])
            self.assertEqual(names, sorted(expected))
            release = self.ingest(trusted)
        self.assertEqual(release, self.root / "releases" / TAG)
        self.assertEqual({p.name for p in release.iterdir()}, {"release.json", "index.txt", "blobs"})
        for name in ("index.txt", "release.json"):
            self.assertEqual((release / name).read_bytes(), (self.assets / name).read_bytes())
        self.assertEqual({p.name: p.read_bytes() for p in (release / "blobs").iterdir()}, expected)
        self.assertEqual(list(self.root.iterdir()), [self.root / "releases"])
        if os.name == "posix":
            for path in [self.root, *self.root.rglob("*")]:
                self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o755 if path.is_dir() else 0o644)

    def test_cli_requires_confirmation_and_returns_trusted_digest(self):
        cmd = ["pack", "--stage", str(self.stage), "--out", str(self.assets), "--tag", TAG]
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            bundles.main(cmd)
        self.assertFalse(self.assets.exists())
        with redirect_stdout(io.StringIO()) as result:
            bundles.main(cmd + ["--confirm-distribution-rights"])
        trusted = result.getvalue().strip()
        self.assertEqual(trusted, sha(self.meta.read_bytes()))
        self.assertEqual(json.loads(self.meta.read_bytes())["limit"], 1900 * 2**20)
        with redirect_stdout(io.StringIO()) as result:
            bundles.main(["ingest", "--source", str(self.assets), "--root", str(self.root),
                          "--tag", TAG, "--manifest-sha256", trusted])
        self.assertEqual(result.getvalue().strip(), str(self.root / "releases" / TAG))

    def test_requires_rights_and_new_separate_output(self):
        with self.assertRaises(ValueError):
            bundles.pack(self.stage, self.assets, TAG)
        with self.assertRaises(ValueError):
            bundles.pack(self.stage, self.stage / "inside", TAG, confirm_distribution_rights=True)
        self.assets.mkdir()
        with self.assertRaises(ValueError):
            self.pack()
        self.assertEqual(list(self.assets.iterdir()), [])

    def test_reject_outside_allowlist_or_incomplete_stage(self):
        for name in ("profile.ini", "xinet/save.dat", "xinet/audio.bgw", "xinet/extra.bin", "xinet/test.py"):
            with self.subTest(name=name):
                path = self.stage / name
                path.write_bytes(b"placeholder")
                with self.assertRaises(ValueError):
                    self.pack()
                path.unlink()
        (self.stage / catalog.START).write_bytes(b"x" * 68)
        with self.assertRaises(ValueError):
            self.pack()
        (self.stage / catalog.START).unlink()
        with self.assertRaises(ValueError):
            self.pack()
        self.assertFalse(self.assets.exists())

    def test_sizes_include_zip_overhead(self):
        with self.assertRaises(ValueError):
            self.pack(limit=3500 + 204 + 21)
        self.assertFalse(self.assets.exists())
        self.pack(limit=3500 + 204 + 22)
        self.assertEqual(max(p.stat().st_size for p in self.assets.glob("*.zip")), 3726)

    def test_index_requires_canonical_complete_safe_paths(self):
        self.pack()
        good = self.index.read_bytes()
        header, first, second, *rest = good.splitlines(keepends=True)
        for invalid in (good[:-1], good + b"\n", good.replace(b"\n", b"\r\n"),
                        good.replace(b"2048 ", b"02048 "), good.replace(b" 8 ", b" 7 "),
                        good.replace(b"xinet/compress.dat", b"xinet/../save.ini"),
                        good.replace(b"xinet/ui.pak", b"xinet/UI.pak"),
                        good.replace(b"xinet/ui.pak", b"xinet/dust.bin"),
                        good.replace(b"z100.xz3", b"z0100.xz3"),
                        b"".join((header, second, first, *rest)),
                        b"".join((header, first, first, *rest)),
                        b"".join((header, first, first[:64] + second[64:], *rest)),
                        b"".join((header, first, second, *rest[:-1], b"e" * 64 + rest[-1][64:]))):
            with self.subTest(invalid=invalid[:140]), self.assertRaises(ValueError):
                bundles.parse_index(invalid, BUILD)
        with self.assertRaises(ValueError):
            bundles.parse_index(good, "30261205_0")

    def test_untrusted_manifest_and_tag(self):
        trusted = self.pack()
        with self.assertRaises(ValueError):
            self.ingest("1" * 64)
        with self.assertRaises(ValueError):
            bundles.ingest(self.assets, self.root, TAG[:-1] + "2", trusted)
        for tag in (TAG + "/..", TAG + ".zip", TAG[:-1] + "0", TAG.upper(), "../" + TAG):
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                bundles.tag_build(tag)
        self.assertFalse(self.root.exists())

    def test_manifest_rejects_unsafe_or_oversize_assets(self):
        self.pack()
        raw = self.meta.read_bytes()
        for bad in (raw.replace(b"data-01", b"../data"), raw.replace(b"data-02", b"data-01"),
                    raw.replace(b'"limit":4000', b'"limit":3000000000'),
                    raw.replace(b'"format":1', b'"format":1,"format":1'),
                    raw.replace(b'"format":1', b'"format":true'),
                    raw.replace(b'"format":1', b'"format":1,"other":1')):
            with self.subTest(bad=bad[:60]), self.assertRaises(ValueError):
                bundles.parse_manifest(bad, TAG, sha(bad))

    def test_corrupt_assets_leave_no_release(self):
        trusted = self.pack()
        for path in (self.index, sorted(self.assets.glob("*.zip"))[-1]):
            data = path.read_bytes()
            path.write_bytes(bytes([data[0] ^ 1]) + data[1:])
            with self.assertRaises(ValueError):
                self.ingest(trusted)
            self.assert_no_release()
            path.write_bytes(data)

    def test_reject_bad_member_even_with_updated_outer_hashes(self):
        self.pack(limit=10000)
        path = self.assets / "data-01.zip"
        original = path.read_bytes()
        for fault in ("contents", "name", "duplicate", "symlink", "footer"):
            with self.subTest(fault=fault):
                with zipfile.ZipFile(io.BytesIO(original)) as archive:
                    members = [(info, archive.read(info)) for info in archive.infolist()]
                item, block = members[0]
                if fault == "contents":
                    members[0] = item, bytes([block[0] ^ 1]) + block[1:]
                elif fault == "name":
                    item.filename = "../" + "a" * 61
                elif fault == "symlink":
                    item.external_attr = (stat.S_IFLNK | 0o777) << 16
                with zipfile.ZipFile(path, "w") as archive:
                    for info, data in members:
                        archive.writestr(info, data)
                if fault == "duplicate":
                    path.write_bytes(path.read_bytes().replace(item.filename.encode(), members[1][0].filename.encode()))
                elif fault == "footer":
                    path.write_bytes(original[:-22] + bytes(22))
                self.assertEqual(path.stat().st_size, len(original))
                m = json.loads(self.meta.read_bytes())
                m["bundles"][0]["sha256"] = sha(path.read_bytes())
                updated = json.dumps(m).encode("ascii")
                self.meta.write_bytes(updated)
                with self.assertRaises(ValueError):
                    self.ingest(sha(updated))
                self.assert_no_release()

    def test_revalidate_before_promotion(self):
        trusted = self.pack()
        blobs = bundles.parse_index(self.index.read_bytes(), BUILD)
        with patch.object(bundles, "parse_index", side_effect=[blobs, ValueError("bad staged index")]):
            with self.assertRaisesRegex(ValueError, "bad staged index"):
                self.ingest(trusted)
        self.assert_no_release()

    def test_preserve_active_and_older_releases(self):
        trusted = self.pack()
        old = self.root / "releases" / "old"
        old.mkdir(parents=True)
        active = self.root / "active"
        active.write_bytes(b"old\n")
        newer = self.ingest(trusted)
        with self.assertRaises(ValueError):
            self.ingest(trusted)
        self.assertEqual(active.read_bytes(), b"old\n")
        self.assertEqual(set(old.parent.iterdir()), {newer, old})
        self.assertEqual(sha((newer / "release.json").read_bytes()), trusted)


if __name__ == "__main__":
    unittest.main()
