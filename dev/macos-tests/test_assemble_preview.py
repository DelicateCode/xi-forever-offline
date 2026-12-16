"""Synthetic Mac preview packages. No real game, settings, database or downloads."""
import hashlib
import io
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

import assemble_preview as preview
import launcher_setup as setup
import launcher_update as update

TAG = "v0.4.28"
KIT, SERVER = preview.mac.names(TAG)
ROOT = "XI Forever Offline Mac Preview " + TAG
LONG = "addons/" + "long" * 30 + "/example.lua"


class PreviewTests(unittest.TestCase):
    def setUp(self):
        self.dist = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.out = self.dist / "preview"
        self.kit = {"XI-Forever-Offline": b"launcher", preview.START: b"start", LONG: b"script",
                    "VERSION.txt": f"XI: Forever Offline {TAG}\ncommit abc\n".encode()}
        self.server = {p: b"server" for p in preview.PROGRAMS}
        self.server.update({"sql/sample.sql": b"sample", "VERSION.txt": f"XI: Forever Offline server {TAG}\n".encode()})
        self.write()

    def write(self, no_exec="", link=""):
        for name, files, top in [(KIT, self.kit, "XI Forever Offline/"),
                                 (SERVER, self.server, f"xi-forever-offline-server-{TAG}/")]:
            with tarfile.open(self.dist / name, "w:gz") as archive:
                for rel, content in files.items():
                    entry = tarfile.TarInfo(top + rel)
                    entry.mode = 0o644 if rel == no_exec else 0o755
                    if rel == link:
                        entry.type = tarfile.SYMTYPE
                        entry.linkname = "/"
                    else:
                        entry.size = len(content)
                    archive.addfile(entry, io.BytesIO(content))
        sums = "".join(f"{preview.sha256(self.dist / n)}  {n}\n" for n in (KIT, SERVER))
        (self.dist / preview.mac.SUMS).write_text(sums)

    def build(self, extras=None):
        return preview.assemble(TAG, self.dist, self.out, extras)

    def test_unpacks_to_wizard_defaults(self):
        extras = self.dist / "extras"
        extras.mkdir()
        (extras / "Apple-Addons.md").write_bytes(b"test")
        (extras / "Apple-Addons.json").write_bytes(b"{}")
        (extras / "mac-manifest.json").write_bytes(b"{}")
        (extras / "personal.txt").write_bytes(b"excluded")
        result = self.build(extras)
        self.assertEqual(result.name, f"XI-Forever-Offline-{TAG}-macos-arm64-preview.tar.gz")
        sums = (self.out / "SHA256SUMS-preview.txt").read_text()
        self.assertEqual(sums, f"{hashlib.sha256(result.read_bytes()).hexdigest()}  {result.name}\n")
        with tarfile.open(result) as archive:
            self.assertTrue(all(m.name.startswith(ROOT + "/") and m.isfile() for m in archive))
            for name in ["XI-Forever-Offline", preview.START] + ["server/" + p for p in preview.PROGRAMS]:
                self.assertEqual(archive.getmember(ROOT + "/" + name).mode, 0o755)
            self.assertEqual(archive.extractfile(ROOT + "/" + LONG).read(), b"script")
            self.assertNotIn(ROOT + "/Apple tests/personal.txt", archive.getnames())
            command = archive.getmember(ROOT + "/Check Ashita Add-ons.command")
            self.assertEqual(command.mode, 0o755)
            self.assertIn(b'--record --out', archive.extractfile(command).read())
            self.assertEqual(archive.extractfile(ROOT + "/Apple tests/Apple-Addons.md").read(), b"test")
            archive.extractall(self.dist, filter="data")
        kit = self.dist / ROOT
        server = setup.default_layout(kit)["server_dir"]
        with patch.object(setup, "IS_WINDOWS", False):
            self.assertTrue(setup.valid_server(server))
        self.assertEqual(update.installed_version(kit), TAG)
        self.assertEqual(update.installed_version(server), TAG)

    def test_extras_are_optional_and_output_is_preserved(self):
        result = self.build()
        with tarfile.open(result) as archive:
            self.assertEqual(len(archive.getnames()), len(self.kit) + len(self.server))
        before = result.read_bytes()
        with self.assertRaises(FileExistsError):
            self.build()
        self.assertEqual(result.read_bytes(), before)

    def test_bad_checksum(self):
        (self.dist / SERVER).write_bytes(b"damaged")
        with self.assertRaisesRegex(ValueError, "damaged"):
            self.build()
        self.assertFalse(self.out.exists())

    def test_mismatched_version(self):
        self.server["VERSION.txt"] = b"XI: Forever Offline server v0.4.27\n"
        self.write()
        with self.assertRaisesRegex(ValueError, "version"):
            self.build()
        self.assertFalse(list(self.out.iterdir()))

    def test_missing_sql_or_permissions(self):
        self.write(no_exec="xi_map")
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            self.build()
        del self.server["sql/sample.sql"]
        self.write()
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            self.build()

    def test_reject_link(self):
        self.write(link="xi_map")
        with self.assertRaisesRegex(ValueError, "Unexpected archive entry"):
            self.build()

    def test_unsafe_duplicate_and_private_paths(self):
        for path in ("../file", "/file", "foo\\bar", "Server/xi_map", "Config.json", "version.txt", "prefix/drive_c"):
            with self.subTest(path=path):
                self.kit[path] = b"invalid"
                self.write()
                with self.assertRaises(ValueError):
                    self.build()
                del self.kit[path]


if __name__ == "__main__":
    unittest.main()
