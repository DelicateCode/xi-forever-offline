"""Exercise publisher -> native HTTP parser -> SD installer with synthetic bytes."""
import ast
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

from test_client import compiler_env

HERE = Path(__file__).resolve().parent
SRC = HERE.parent
sys.path.insert(0, str(SRC.parent / "release"))
import pack_catalog as catalog


def compile_client(root):
    for name in ("fox_http.c", "fox_http.h", "fox_data.c", "fox_data.h"):
        shutil.copyfile(SRC / name, root / name)
    for name in ("data_host.h", "data_client.c"):
        shutil.copyfile(HERE / name, root / name)
    (root / "net").mkdir()
    (root / "net/xinet.h").write_text("#include <stdint.h>\nuint64_t xi_ms(void);\n")
    (root / "net/xinet_sock.h").write_text(
        "#include <stdint.h>\n#include <stddef.h>\n"
        "void *xi_tls_dial(const char *, uint16_t, const char *, int, char *, size_t);\n"
        "int xi_tls_write(void *, const void *, size_t);\n"
        "long xi_tls_read(void *, void *, size_t, int);\nvoid xi_tls_hangup(void *);\n")
    (root / "fox_config.h").write_text(
        '#define FOX_HOST "hub.test"\n#define FOX_PIN "SHA256:' + 'a' * 43 +
        '"\n#define FOX_PORT 54100\n#define FOX_DATA_PORT 4443\n#define FOX_CLIENT "30261204_0"\n')
    cc = os.environ.get("CC") or ("cl" if os.name == "nt" else "cc")
    files = ["data_client.c", "fox_http.c", "fox_data.c"]
    if Path(cc).stem.lower() in ("cl", "clang-cl"):
        exe = root / "data.exe"
        cmd = [cc, "/nologo", "/std:c11", "/W4", "/WX", "/O2", "/D_CRT_SECURE_NO_WARNINGS",
               "/DFOX_DATA_HOST_TEST", "/Fe:data.exe", *files, "bcrypt.lib"]
    else:
        exe = root / "data"
        cmd = [cc, "-std=c11", "-Wall", "-Wextra", "-Werror", "-DFOX_DATA_HOST_TEST",
               *files, "-lcrypto", "-o", "data"]
    env = compiler_env()
    cmd[0] = shutil.which(cc, path=env.get("PATH")) or cc
    subprocess.run(cmd, cwd=root, env=env, check=True)
    return exe


class Download(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.exe = compile_client(Path(tmp.name))

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.card = self.root / "card"
        self.site = self.root / "site"
        self.stage = self.root / "approved"
        self.items = {
            "xinet/compress.dat": b"C" * 35000,
            "xinet/gear.pak": b"G" * 16000,
            "xinet/tables.bin": b"T" * 3500,
            "xinet/ui.pak": b"U" * 116,
            "xinet/zones/z235.xz3": b"Z" * 500,
            "xinet/zones/z51.xz3": b"X" * 1024,
            "xizone/zone.xz3": b"Z" * 500,
        }
        self.key = "xinet/compress.dat"
        self.file = self.card / self.key
        self.partial = self.file.with_name("compress.dat.xifo-part")
        self.backup = self.file.with_name("compress.dat.xifo-prev")
        for name, blob in self.items.items():
            path = self.stage / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(blob)
        catalog.publish(self.stage, self.site, "30261204_0", confirm_distribution_rights=True)
        for digest, path in (s.split() for s in (self.site / "files.map").read_text().splitlines()):
            (self.site / digest).write_bytes((self.stage / path[1:-1]).read_bytes())
        self.profile = self.card / "xinet/xifo-device.bin"
        self.profile.parent.mkdir(parents=True)
        self.profile.write_bytes(b"synthetic profile")

    def attempt(self, **values):
        env = {k: v for k, v in os.environ.items() if k not in ("DISCONNECT", "PAUSE_AT", "LOW_SPACE")}
        result = subprocess.check_output([self.exe], cwd=self.root, env=dict(env, **values), text=True)
        self.assertEqual(self.profile.read_bytes(), b"synthetic profile")
        fields = result.strip().split(maxsplit=5)
        self.status = result
        return tuple(map(int, fields[:5]))

    def test_setup_then_skip(self):
        self.assertEqual(self.attempt(), (1, 7, 0, 0, sum(map(len, self.items.values()))))
        for name, blob in self.items.items():
            self.assertEqual((self.card / name).read_bytes(), blob)
        self.assertEqual(self.attempt(), (1, 0, 0, 0, 0))

    def test_drop_resume(self):
        first = self.attempt(DISCONNECT="2100")
        self.assertEqual(first[:4], (0, 1, 0, 0))
        self.assertEqual(self.partial.stat().st_size, first[4])
        self.assertFalse(self.file.exists())
        second = self.attempt()
        self.assertEqual(second[:4], (1, 7, 1, 0))
        self.assertEqual(first[4] + second[4], sum(map(len, self.items.values())))

    def test_mid_set_block_and_resume(self):
        self.assertEqual(self.attempt(DISCONNECT="37500")[:4], (0, 2, 0, 1))
        self.assertEqual(self.file.read_bytes(), self.items[self.key])
        self.assertEqual(self.attempt()[:4], (1, 6, 1, 0))

    def test_pause_and_install(self):
        self.assertEqual(self.attempt(PAUSE_AT="Downloading")[:3], (0, 1, 0))
        self.assertIn("Paused", self.status)
        self.assertEqual(self.attempt(PAUSE_AT="Verifying")[:3], (0, 1, 1))
        self.assertEqual(self.attempt(PAUSE_AT="Installing")[:3], (0, 0, 0))
        self.assertTrue(self.partial.is_file())
        self.assertEqual(self.attempt()[:4], (1, 6, 0, 0))

    def test_corrupt_resumed_prefix_restarts_once(self):
        self.partial.write_bytes(b"wrong")
        self.assertEqual(self.attempt()[:4], (1, 8, 1, 0))
        self.assertEqual(self.file.read_bytes(), self.items[self.key])

    def test_corrupt_download_keeps_previous(self):
        self.file.write_bytes(b"old data")
        expected = self.items[self.key]
        (self.site / hashlib.sha256(expected).hexdigest()).write_bytes(b"?" * len(expected))
        self.assertEqual(self.attempt()[:4], (0, 1, 0, 0))
        self.assertEqual(self.file.read_bytes(), b"old data")
        self.assertFalse(self.partial.exists())

    def test_recover_interrupted_rename(self):
        self.backup.write_bytes(b"old data")
        (self.card / "xifo-data.pending").write_bytes(b"30261204_0\n")
        self.assertEqual(self.attempt(DISCONNECT="400")[:4], (0, 1, 0, 1))
        self.assertEqual(self.file.read_bytes(), b"old data")
        self.assertEqual(self.attempt()[:4], (1, 7, 1, 0))
        self.assertFalse(self.backup.exists())

    def test_changed_same_length(self):
        self.assertEqual(self.attempt()[0], 1)
        self.file.write_bytes(b"A" * len(self.items[self.key]))
        self.assertEqual(self.attempt(), (1, 1, 0, 0, len(self.items[self.key])))
        self.assertEqual(self.file.read_bytes(), self.items[self.key])

    def test_space_before_transfer(self):
        self.assertEqual(self.attempt(LOW_SPACE="1"), (0, 0, 0, 0, 0))
        self.assertIn("Free ", self.status)

    def test_low_space_does_not_trap_a_finished_transfer_behind_the_marker(self):
        self.assertEqual(self.attempt()[0], 1)
        marker = self.card / "xifo-data.pending"
        marker.write_bytes(b"30261204_0\n")
        self.assertEqual(self.attempt(LOW_SPACE="1"), (1, 0, 0, 0, 0))
        self.assertFalse(marker.exists())

    def test_low_space_allows_recovering_an_already_downloaded_backup(self):
        self.assertEqual(self.attempt()[0], 1)
        (self.card / "xifo-data.pending").write_bytes(b"30261204_0\n")
        self.file.rename(self.backup)
        self.assertEqual(self.attempt(LOW_SPACE="1"), (1, 0, 0, 0, 0))
        self.assertEqual(self.file.read_bytes(), self.items[self.key])
        self.assertFalse(self.backup.exists())

    def test_low_space_still_blocks_corrupt_same_size_repairs(self):
        self.assertEqual(self.attempt()[0], 1)
        marker = self.card / "xifo-data.pending"
        marker.write_bytes(b"30261204_0\n")
        damaged = b"x" * len(self.items[self.key])
        self.file.write_bytes(damaged)
        self.assertEqual(self.attempt(LOW_SPACE="1"), (0, 0, 0, 1, 0))
        self.assertIn("Free ", self.status)
        self.assertEqual(self.file.read_bytes(), damaged)
        self.assertTrue(marker.exists())

    def test_unknown_marker_is_preserved(self):
        marker = self.card / "xifo-data.pending"
        marker.write_bytes(b"not this build")
        self.assertEqual(self.attempt(), (0, 0, 0, 1, 0))
        self.assertEqual(marker.read_bytes(), b"not this build")

    def test_invalid_catalog_no_writes(self):
        index = self.site / "index.txt"
        raw = index.read_bytes()
        lines = raw.splitlines(keepends=True)
        for invalid in (raw.replace(b"30261204_0", b"30261205_0"), raw[:-1], raw + b"extra\n",
                        raw.replace(b"/gear.pak", b"/../secret"), raw.replace(b"/gear.pak", b"/account.bin"),
                        raw.replace(b"/gear.pak", b"/xifo-device.bin"), raw.replace(b"35000 ", b"2147483648 "),
                        raw.replace(b"z51.", b"z051."), raw.replace(b"z235.", b"z236."),
                        raw.replace(b"z51.", b"z235."), raw.replace(b"35000 ", b"34999 "),
                        b"".join(lines[:1] + lines[2:3] + lines[1:2] + lines[3:]),
                        b"".join(lines[:-1]) + b"f" * 64 + lines[-1][64:]):
            with self.subTest(index=invalid[:120]):
                self.assertNotEqual(raw, invalid)
                index.write_bytes(invalid)
                self.assertEqual(self.attempt(), (0, 0, 0, 0, 0))
                self.assertFalse(self.file.exists())

    def test_allowlists_stay_in_sync(self):
        src = (SRC / "fox_data.c").read_text()
        for key in ("exact", "patterns"):
            values = re.search(r"\b" + key + r"\[\] = \{([^}]+)\}", src)[1]
            self.assertEqual(ast.literal_eval("[" + values + "]"), getattr(catalog, key.upper()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
