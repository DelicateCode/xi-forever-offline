"""Offline tests for the XI on Anything developer pack and probe runner.

All archives, client snippets, addresses and harness results are synthetic.
No checkout, Lua runtime, launcher, host executable or game installation is used.
"""
import base64
from contextlib import redirect_stderr, redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import xia


def inputs():
    files = {
        "addons-src/Sample/Sample.lua": b"-- sample",
        "addons-src/Sample/img/a.png": b"image",
        "addons-src/Sample/docs.txt": b"omit",
        "addons-src/Sample/settings.json": b"omit",
        "addons-src/Sample/test.dll": b"omit",
        "addons-src/Sample/script.lua.before-1": b"omit",
        "addons-src/Sample/unrelated.gb": b"omit",
        "addons-src/SampleExtra/wrong.lua": b"omit",
        "helper/helper.lua": b"-- helper",
        "cb-lua/cb.lua": b"-- preferred",
        "legacy/cb.lua": b"-- fallback",
        "patch/example.lua": b"-- patch",
        "extra/extra.lua": b"-- optional",
        "boot/config.ini": b"omit",
        "USER/save.bin": b"omit",
    }
    rows = {"kit/sample": {"name": "Sample", "source": "addons-src/Sample"},
            "kit/cb": {"name": "cb", "source": "cb-lua"},
            "helper/helper": {"name": "helper", "source": "helper"},
            "fallback/cb": {"name": "cb", "source": "legacy"},
            "patch/example": {"name": "example", "source": "patch"},
            "catalog/extra": {"name": "extra", "source": "extra"}}
    return files, {"issues": [], "components": rows}


def output(name):
    return (f"[chat] addon: loaded {name} (ashita)\n"
            f"[chat] addon: unloaded {name}\nXIFO_DONE_{name}\n")


class TestPayload(unittest.TestCase):
    def setUp(self):
        self.files, self.info = inputs()
        mock = patch.object(xia.audit, "inventory", return_value=self.info)
        mock.start()
        self.addCleanup(mock.stop)

    def test_only_active_kit_sources_and_helpers(self):
        entries, names = xia.payload(self.files)
        self.assertCountEqual(names, ["Sample", "helper", "cb"])
        self.assertEqual(entries, {
            "XIFO/ashita/addons/Sample/Sample.lua": b"-- sample",
            "XIFO/ashita/addons/Sample/img/a.png": b"image",
            "XIFO/ashita/addons/cb/cb.lua": b"-- preferred",
            "XIFO/ashita/addons/helper/helper.lua": b"-- helper",
        })

    def test_rejects_incomplete_inventory(self):
        self.info["issues"] = ["Missing a release input"]
        with self.assertRaises(ValueError):
            xia.payload(self.files)
        self.info["issues"] = []
        del self.files["addons-src/Sample/Sample.lua"]
        with self.assertRaises(ValueError):
            xia.payload(self.files)
        self.info["components"].clear()
        with self.assertRaises(ValueError):
            xia.payload(self.files)

    def test_entry_path_and_name_validation(self):
        for bad in ("../escape.lua", "/absolute.png", r"bad\name.lua", "stage/../../outside.bin",
                    "img/./extra.png", "img//double.png", "x:drive.lua", "img/A.png"):
            with self.subTest(path=bad), self.assertRaises(ValueError):
                xia.payload({**self.files, "addons-src/Sample/" + bad: b"wrong"})
        self.info["components"]["kit/sample"]["name"] = "Sample\necho fake"
        with self.assertRaises(ValueError):
            xia.payload(self.files)

    def test_manifest_hashes_and_per_addon_scripts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README-MACOS.md").write_bytes(b"test only")
            (root / "LICENSE").write_bytes(b"kit license")
            client = root / "client"
            client.mkdir()
            (client / "LICENSE").write_bytes(b"client license")
            out = root / "developer.zip"
            args = ["--root", str(root), "--client", str(client), "--out", str(out)]
            with patch.object(xia.audit, "tracked", return_value=self.files), \
                    patch.object(xia, "public_hub", return_value=("hub.example", bytes(32))), \
                    patch.object(xia, "ios_patch", return_value="sample patch"), redirect_stdout(io.StringIO()):
                self.assertEqual(xia.main(args), 0)
                original = out.read_bytes()
                with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
                    xia.main(args)
                self.assertEqual(out.read_bytes(), original)
            with zipfile.ZipFile(out) as archive:
                manifest = json.loads(archive.read("manifest.json"))
                self.assertFalse(manifest["runtime_tested"])
                self.assertEqual(manifest["upstream"], xia.UPSTREAM)
                self.assertCountEqual(manifest["addons"], ["Sample", "cb", "helper"])
                self.assertCountEqual(archive.namelist(), [*manifest["files"], "manifest.json"])
                self.assertEqual(archive.read("standalone-ios.patch"), b"sample patch")
                self.assertEqual(archive.read("README.md"), b"test only")
                self.assertEqual(archive.read("XI-on-Anything-LICENSE.txt"), b"client license")
                self.assertEqual(archive.read("XIFO-LICENSE.txt"), b"kit license")
                for name, expected in manifest["files"].items():
                    self.assertEqual(hashlib.sha256(archive.read(name)).hexdigest(), expected, name)
                for name in manifest["addons"]:
                    self.assertEqual(archive.read(f"harness/{name}.txt").decode(), xia.script(name))

    def test_mac_inventory_needs_no_ios_client_or_hub(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(xia.audit, "tracked", return_value=self.files):
            output = Path(tmp) / "mac-manifest.json"
            self.assertEqual(xia.main(["--mac-manifest", "--out", str(output)]), 0)
            manifest = json.loads(output.read_text("utf-8"))
            self.assertFalse(manifest["runtime_tested"])
            self.assertCountEqual(manifest["addons"], ["Sample", "cb", "helper"])
            self.assertTrue(all(key.startswith("XIFO/ashita/addons/") for key in manifest["files"]))


class TestAdapter(unittest.TestCase):
    def test_profile_selects_one_official_hub(self):
        digest = bytes(range(32))
        info = {"address": "hub.example", "pin": "SHA256:" + base64.b64encode(digest).decode().rstrip("=")}
        official = {"official": True, "name": "The Hub", "invite": info}
        worlds = [dict(official, official=False), dict(official, name="Other")]
        coop = SimpleNamespace(read_worlds=lambda _: worlds, valid_address=lambda a: a == "hub.example")
        with tempfile.TemporaryDirectory() as tmp, patch.dict(sys.modules, {"launcher_coop": coop}):
            root = Path(tmp)
            (root / "worlds.json").write_bytes(b"{}")
            with self.assertRaises(ValueError):
                xia.public_hub(root)
            worlds.append(official)
            self.assertEqual(xia.public_hub(root), ("hub.example", digest))
            worlds.append(official.copy())
            with self.assertRaises(ValueError):
                xia.public_hub(root)
            worlds.pop()
            info["pin"] = "SHA256:AA"
            with self.assertRaises(ValueError):
                xia.public_hub(root)

    def test_patch_is_reviewed_and_non_mutating(self):
        # Minimal anchors for source review, never compiled or copied from an installation.
        sources = {
            xia.IOS: ('/* Documents/run.args: synthetic reader */\nvoid reader() {\n}\n'
                      '\tif (!embedded) {\n\t\tsnprintf(path, sizeof path, "%s/run.args", docs);\n'
                      '\t}\n\tstatic char game[12];\n'),
            xia.TLS: ('\ttls_unlock();\n\tt->ready = 1;\n\treturn 1;\nfail:\n'
                      '\tint lobby_tls = version[0] >= 3;\n'),
        }
        checked = {path: hashlib.sha256(data.encode()).hexdigest() for path, data in sources.items()}
        with tempfile.TemporaryDirectory() as tmp, patch.object(xia, "CHECKED", checked):
            root = Path(tmp)
            for path, data in sources.items():
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                (root / path).write_bytes(data.encode())
            diff = xia.ios_patch(root, "hub.example", bytes(range(32)))
            additions = "\n".join(line for line in diff.splitlines() if line.startswith("+"))
            self.assertIn("hub.example", additions)
            self.assertIn("3.0.0", additions)
            self.assertIn("xifo_pin", additions)
            self.assertIn("PSA_ALG_SHA_256", additions)
            self.assertIn("goto fail", additions)
            self.assertNotIn("run.args", additions)
            for path, data in sources.items():
                self.assertIn("+++ b/" + path, diff)
                self.assertEqual((root / path).read_bytes(), data.encode())
            for address, pin in (("untrusted/path", bytes(32)), ("hub.example", bytes(31))):
                with self.subTest(address=address), self.assertRaises(ValueError):
                    xia.ios_patch(root, address, pin)
            (root / xia.TLS).write_bytes(b"different revision")
            with self.assertRaises(ValueError):
                xia.ios_patch(root, "hub.example", bytes(32))

    def test_patch_anchors_must_be_unique(self):
        self.assertEqual(xia.replace_once("old", "old", "new"), "new")
        for data in ("missing", "old old"):
            with self.assertRaises(ValueError):
                xia.replace_once(data, "old", "new")


class TestHarness(unittest.TestCase):
    def test_requires_successful_complete_probe(self):
        name = "Sample"
        script = xia.script(name).splitlines()
        self.assertEqual(script, ["load Sample ashita", "frames 8", "unload Sample", "frames 2", "echo XIFO_DONE_Sample"])
        log = output(name)
        self.assertTrue(xia.smoke_ok(name, 0, log))
        self.assertTrue(xia.smoke_ok(name, 0, log.replace("\n", "\r\n")))
        self.assertFalse(xia.smoke_ok(name, 1, log))
        self.assertFalse(xia.smoke_ok(name, 0, output("Another")))
        self.assertFalse(xia.smoke_ok(name, 0, log.replace("(ashita)", "(other)")))
        self.assertFalse(xia.smoke_ok(name, 0, log.replace("unloaded Sample", "unloaded SampleExtra")))
        self.assertFalse(xia.smoke_ok(name, 0, log.replace("XIFO_DONE_Sample", "XIFO_DONE_SampleExtra")))
        for line in log.splitlines():
            with self.subTest(missing=line):
                self.assertFalse(xia.smoke_ok(name, 0, log.replace(line, "")))

    def test_nonfatal_runtime_errors_do_not_count(self):
        for issue in ("[Sample] error: missing library", "addon: Sample failed to load",
                      "[Sample] kept failing", "addon: foo not found (looked in addons/)",
                      "[harness] lua error: exception", "[Sample] crashed in native code and was stopped",
                      "Sample: native fault",
                      "[harness] unknown: frames", "stack traceback:"):
            with self.subTest(issue=issue):
                self.assertFalse(xia.smoke_ok("Sample", 0, issue + "\n" + output("Sample")))

    def test_isolation_cleanup_and_timeout_reporting(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            host, game, ashita = root / "host64", root / "game files", root / "ashita"
            host.touch()
            game.mkdir()
            report = root / "smoke.json"
            entries = {"XIFO/ashita/addons/Test/Test.lua": b"-- example"}
            names = ["Test", "Error", "Slow"]
            for name in names[1:]:
                entries[f"XIFO/ashita/addons/{name}/{name}.lua"] = b"-- example"
            attempts = []

            def fake_run(cmd, **kwargs):
                name = names[len(attempts)]
                self.assertEqual(cmd[0], str(host.resolve()))
                data = Path(cmd[cmd.index("--data-dir") + 1])
                attempts.append(data)
                probe = Path(cmd[cmd.index("--addon-harness") + 1])
                self.assertEqual(probe.read_text(encoding="utf-8"), xia.script(name))
                self.assertEqual(Path(cmd[cmd.index("--user-dir") + 1]), data / "USER")
                self.assertEqual((data / "ashita/addons/libs/lib.lua").read_bytes(), b"lib")
                self.assertEqual((data / "ashita/resources/item.bin").read_bytes(), b"data")
                self.assertFalse((data / "ashita/config").exists())
                self.assertNotIn("FFXI_PASSWORD", kwargs["env"])
                self.assertEqual(kwargs["env"]["FFXI_DISCORD"], "0")
                self.assertEqual(kwargs["env"]["FFXI_ADDONS"], "1")
                if name == "Slow":
                    raise subprocess.TimeoutExpired(cmd, kwargs["timeout"])
                return SimpleNamespace(returncode=int(name == "Error"), stdout=output(name))

            with patch.object(xia.subprocess, "run", side_effect=fake_run), \
                    patch.dict(xia.os.environ, {"FFXI_PASSWORD": "unused-test-value"}), \
                    redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                with self.assertRaises(ValueError):
                    xia.run_tests(entries, names, host, game, ashita, report)
                self.assertFalse(attempts)
                for file, content in [("addons/libs/lib.lua", b"lib"), ("resources/item.bin", b"data"),
                                      ("config/local.ini", b"omit")]:
                    path = ashita / file
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(content)
                self.assertEqual(xia.run_tests(entries, names, host, game, ashita, report), 1)
                self.assertEqual(len(attempts), len(names))
                self.assertEqual(len(set(attempts)), len(names))
                self.assertFalse(any(path.exists() for path in attempts))
                result = json.loads(report.read_bytes())
                self.assertFalse(result["hardware_gameplay_verified"])
                self.assertEqual(result["checks"]["Test"], "load/frame/unload only")
                self.assertIn("exit 1", result["checks"]["Error"])
                self.assertEqual(result["checks"]["Slow"], "timeout")
                self.assertNotIn(b"unused-test-value", report.read_bytes())


if __name__ == "__main__":
    unittest.main()
