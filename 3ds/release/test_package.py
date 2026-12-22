"""Self-contained tests. Construct a structural fixture, never a runnable program."""
import json
import struct
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from package_3ds import SUMS, NAMES, check_binary, digest, package, smdh_texture, version, with_launcher_icon


def synthetic(marker=b"demo"):
    smdh = b"SMDH" + bytes(0x36C0 - 4)
    header = struct.pack("<4sHH9I", b"3DSX", 44, 8, 0, 0, 4, 0, 0, 0, 72, len(smdh), 72 + len(smdh))
    return header + bytes(24) + marker + smdh + b"placeholder"


def fixture(root, product):
    source = {"LICENSE": b"test", "private.key": b"excluded", "assets/game.DAT": b"excluded"}
    if product == "game":
        source.update({"xi3ds/build/3ds/xizone.3dsx": synthetic(),
                       "xi3ds/build/3ds/romfs-zone/zone.shbin": b"shader",
                       "xi3ds/build/3ds/romfs-zone/chars.shbin": b"shader",
                       "xi3ds/LICENSE": b"test"})
        for name in ("quirc", "qrcodegen", "mbedtls"):
            source[f"xi3ds/third_party/{name}/LICENSE"] = b"test"
    else:
        source.update({"app.json": b'{"expo":{"version":"2.2.9"}}',
                       "package.json": b'{"version":"2.2.9"}',
                       "3ds/companion/XIFO.3dsx": synthetic(),
                       "3ds/companion/build/romfs/ca.pem": b"-----BEGIN CERTIFICATE-----"})
        for name in ("curl", "mbedtls", "zlib"):
            source[f"3ds-notices/{name}.txt"] = b"test"
    for name, data in source.items():
        target = root / name
        target.parent.mkdir(exist_ok=True, parents=True)
        target.write_bytes(data)


class PackageTest(unittest.TestCase):
    def test_sd_archives(self):
        for product, name in NAMES.items():
            with self.subTest(product=product), tempfile.TemporaryDirectory() as d:
                root = Path(d)
                fixture(root, product)
                info = package(root, product, "v2.2.9", "Owner/repo", "a"*40)
                files = root / "3ds-out"
                self.assertEqual(json.loads((files / f"{name}-3DS.json").read_bytes()), info)
                versioned = files / f"{name}-3DS-v2.2.9.zip"
                self.assertEqual(info["file"], versioned.name)
                self.assertEqual(versioned.read_bytes(), (files / f"{name}-3DS.zip").read_bytes())
                self.assertEqual(info["sha256"], digest(versioned.read_bytes()))
                self.assertEqual(len(list(files.iterdir())), 4)
                sums = (files / SUMS).read_text().splitlines()
                self.assertEqual(len(sums), 3)
                for line in sums:
                    expected, path = line.split("  ")
                    self.assertEqual(expected, digest((files / path).read_bytes()))
                with ZipFile(versioned) as z:
                    data = z.read(f"3ds/{name}/{name}.3dsx")
                    self.assertEqual(data, with_launcher_icon(synthetic(), product))
                    self.assertEqual(info["binary_sha256"], digest(data))
                    self.assertEqual(info["binary_bytes"], len(data))
                    self.assertIs(info["hardware_test"], True)
                    readme = z.read(f"3ds/{name}/README.txt").decode("utf-8")
                    self.assertIn("hardware TEST preview", readme)
                    self.assertIn(info["sd_path"], readme)
                    self.assertIn("offline controls tour" if product == "game" else "practice only", readme)
                    self.assertTrue(all(n.endswith(".txt") or n == info["sd_path"] for n in z.namelist()))
                    self.assertNotIn(b"excluded", b"".join(z.read(n) for n in z.namelist()))
                with self.assertRaises(FileExistsError):
                    package(root, product, "v2.2.9", "Owner/repo", "a"*40)

    def test_launcher_icons(self):
        # Encode coordinates as red/green and read both sides of 8x8 tile boundaries.
        grid = [[(x * 8, y * 4, 255) for x in range(24)] for y in range(24)]
        words = struct.unpack("<576H", smdh_texture(grid, 24))
        for i, x, y in ((0, 0, 0), (1, 1, 0), (2, 0, 1), (4, 2, 0), (16, 4, 0),
                        (32, 0, 4), (63, 7, 7), (64, 8, 0), (192, 0, 8), (575, 23, 23)):
            self.assertEqual(words[i], x << 11 | y << 5 | 31)

        original = synthetic()
        smdh = 72
        game = with_launcher_icon(original, "game")
        app = with_launcher_icon(original, "companion")
        for product, data in (("game", game), ("companion", app)):
            self.assertEqual(len(data), len(original))
            self.assertEqual(data[:smdh + 0x2040], original[:smdh + 0x2040])
            self.assertEqual(data[smdh + 0x36C0:], original[smdh + 0x36C0:])
            self.assertEqual(with_launcher_icon(data, product), data)
        for size, start in ((24, smdh + 0x2040), (48, smdh + 0x24C0)):
            area = slice(start, start + 2 * size * size)
            self.assertNotEqual(game[area], app[area])
            for data in (game, app):
                colors = set(struct.iter_unpack("<H", data[area]))
                self.assertGreater(len(colors), 16)
        truncated = bytearray(original)
        struct.pack_into("<I", truncated, 36, 0x36BF)
        with self.assertRaises(ValueError):
            with_launcher_icon(bytes(truncated), "game")

    def test_guardrails(self):
        for invalid in (b"", b"MZ" + bytes(200), synthetic()[:75], synthetic().replace(b"SMDH", b"oops")):
            with self.assertRaises(ValueError):
                check_binary(invalid)
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            fixture(root, "game")
            fixture(root, "companion")
            self.assertEqual(version(root, "companion", ""), "v2.2.9")
            for tag in ("../v2.2.9", "v2.2.9\ninjected=true", "v2.3.0"):
                with self.assertRaises(ValueError):
                    version(root, "companion", tag)
            (root / "package.json").write_text('{"version":"2.3.0"}')
            with self.assertRaises(ValueError):
                version(root, "companion", "v2.2.9")
            for product, folder in (("game", "xi3ds/build/3ds/romfs-zone"),
                                    ("companion", "3ds/companion/build/romfs")):
                with self.assertRaises(ValueError):
                    version(root, product, "v1.0.0../x")
                (root / folder / "zone.xz3").write_bytes(b"forbidden")
                with self.assertRaises(ValueError):
                    package(root, product, "v2.2.9", "Owner/repo", "a"*40)
                self.assertFalse((root / "3ds-out").exists())


if __name__ == "__main__":
    unittest.main()
