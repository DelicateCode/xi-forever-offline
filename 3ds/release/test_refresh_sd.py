"""Exercise the full SD updater using only in-memory HTTP responses and a fake SD."""
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from package_3ds import NAMES, digest, package, with_launcher_icon
from refresh_sd import REPOS, download, install
from test_package import fixture, synthetic


def fake_get(product, manifest, archive, **fields):
    repo = REPOS[product]
    files = {f"{NAMES[product]}-3DS.json": json.dumps(manifest).encode(), manifest["file"]: archive}
    release = {"draft": False, "prerelease": False, "tag_name": "v2.2.9", "assets": [
        {"name": n, "size": len(b), "state": "uploaded", "digest": "sha256:" + digest(b)}
        for n, b in files.items()]}
    release.update(fields)
    responses = {f"https://github.com/{repo}/releases/download/v2.2.9/{n}": b for n, b in files.items()}
    responses[f"https://api.github.com/repos/{repo}/releases/latest"] = json.dumps(release).encode()
    return lambda url, limit: responses[url][:limit + 1]


class RefreshTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.sd = self.root / "card"
        (self.sd / "3ds/xinet").mkdir(parents=True)
        self.user_file = self.sd / "3ds/xinet/profiles.txt"
        self.user_file.write_bytes(b"do not replace")

    def release(self, product):
        root = self.root / product
        fixture(root, product)
        info = package(root, product, "v2.2.9", REPOS[product], "b"*40)
        return info, (root / "3ds-out" / info["file"]).read_bytes()

    def test_stable_updates(self):
        for product in REPOS:
            info, blob = self.release(product)
            dest = self.sd / info["sd_path"]
            tag, data = download(product, fake_get(product, info, blob))
            self.assertEqual(tag, "v2.2.9")
            self.assertEqual(install(self.sd, product, data, check=True), "ready to install")
            self.assertFalse(dest.parent.exists())
            self.assertEqual(install(self.sd, product, synthetic(b"old!")), "installed")
            self.assertEqual(install(self.sd, product, data, check=True), "update available")
            self.assertEqual(install(self.sd, product, data), "updated")
            self.assertEqual(install(self.sd, product, data), "current")
            self.assertEqual(dest.read_bytes(), with_launcher_icon(synthetic(), product))
            self.assertEqual(dest.with_suffix(".3dsx.previous").read_bytes(), synthetic(b"old!"))
            self.assertEqual(len(list(dest.parent.iterdir())), 2)
        self.assertEqual(self.user_file.read_bytes(), b"do not replace")

    def test_bad_inputs(self):
        info, blob = self.release("game")
        for fields in ({"draft": True}, {"prerelease": True}, {"assets": []}, {"tag_name": "../tag"}):
            with self.assertRaises(ValueError):
                download("game", fake_get("game", info, blob, **fields))
        for changes in ({"hub_only": False}, {"bytes": 1}, {"binary_bytes": 1},
                        {"tag": "v8.0.0"}, {"sha256": "f"*64}, {"binary_sha256": "0"*64},
                        {"sd_path": "3ds/XIFO/XIFO.3dsx"}, {"repository": REPOS["companion"]}):
            with self.assertRaises(ValueError):
                download("game", fake_get("game", {**info, **changes}, blob))
        archive = io.BytesIO()
        with ZipFile(archive, "w") as z:
            z.writestr("../../other.3dsx", synthetic())
        blob = archive.getvalue()
        info.update(bytes=len(blob), sha256=digest(blob))
        with self.assertRaises(ValueError):
            download("game", fake_get("game", info, blob))
        for path in (Path("."), self.root):
            with self.assertRaises((ValueError, OSError)):
                install(path, "game", synthetic())
        self.assertEqual(self.user_file.read_bytes(), b"do not replace")

    def test_atomicity_and_recovery(self):
        product = "game"
        dest = self.sd / "3ds/XIFO-Hub/XIFO-Hub.3dsx"
        old = synthetic(b"old!")
        install(self.sd, product, old)
        rename = os.replace

        def damaged(src, dst):
            rename(src, dst)
            if dst == dest and not str(src).endswith(".previous"):
                dest.write_bytes(b"SD error")

        with patch("refresh_sd.os.replace", side_effect=damaged), self.assertRaises(ValueError):
            install(self.sd, product, synthetic())
        self.assertEqual(dest.read_bytes(), old)
        with patch("refresh_sd.os.replace", side_effect=OSError("disk full")), self.assertRaises(OSError):
            install(self.sd, product, synthetic())
        self.assertEqual(dest.read_bytes(), old)
        self.assertEqual(list(dest.parent.iterdir()), [dest])
        self.assertEqual(self.user_file.read_bytes(), b"do not replace")

    def test_repair_does_not_replace_good_backup_with_a_partial_executable(self):
        for product in REPOS:
            with self.subTest(product=product):
                dest = self.sd / "3ds" / NAMES[product] / (NAMES[product] + ".3dsx")
                backup = dest.with_suffix(".3dsx.previous")
                original = synthetic(b"safe")
                install(self.sd, product, original)
                install(self.sd, product, synthetic(b"next"))
                dest.write_bytes(b"3DSX cut short")
                install(self.sd, product, synthetic(b"last"))
                self.assertEqual(backup.read_bytes(), original)
                self.assertEqual(dest.read_bytes(), synthetic(b"last"))

    def test_late_readback_error_after_repair_restores_the_last_good_app(self):
        dest = self.sd / "3ds/XIFO-Hub/XIFO-Hub.3dsx"
        older = synthetic(b"safe")
        install(self.sd, "game", older)
        install(self.sd, "game", synthetic(b"next"))
        dest.write_bytes(b"incomplete")
        rename = os.replace
        def damage(src, dst):
            rename(src, dst)
            if dst == dest and not str(src).endswith(".previous"):
                dest.write_bytes(b"readback error")
        with patch("refresh_sd.os.replace", side_effect=damage), self.assertRaises(ValueError):
            install(self.sd, "game", synthetic(b"last"))
        self.assertEqual(dest.read_bytes(), older)

    def test_damaged_backup_rename_stops_before_touching_the_app(self):
        dest = self.sd / "3ds/XIFO-Hub/XIFO-Hub.3dsx"
        original = synthetic(b"safe")
        install(self.sd, "game", original)
        rename = os.replace
        def damage(src, dst):
            rename(src, dst)
            if dst == dest.with_suffix(".3dsx.previous"):
                dst.write_bytes(b"bad backup")
        with patch("refresh_sd.os.replace", side_effect=damage), self.assertRaisesRegex(ValueError, "backup"):
            install(self.sd, "game", synthetic(b"next"))
        self.assertEqual(dest.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
