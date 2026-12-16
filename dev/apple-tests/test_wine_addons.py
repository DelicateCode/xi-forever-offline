"""Only synthetic files and prompted observations. Never launch Wine, Lua or Ashita."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wine_addons as wine


class WineChecks(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.folder = Path(scratch.name).resolve()
        self.ashita = self.folder / "Ashita"
        self.log = self.folder / "test.log"
        self.out = self.folder / "evidence.json"
        self.audit = {
            "format": 1, "issues": [], "components": {
                "kit/example": dict(name="Example", activation="Optional", test="Open the window.", kind="Lua"),
                "stock/addons": dict(name="addons", kind="Plugin"),
                "catalog/xipivot": dict(name="xipivot", kind="POL plugin", check="polplugins/pivot.dll"),
            }}
        self.files = {wine.PREFIX + "Example/Example.lua": wine.sha(b"-- Lua\n"),
                      wine.PREFIX + "Example/art/small.png": wine.sha(b"png")}
        self.entry = self.ashita / "addons/Example/Example.lua"
        self.icon = self.ashita / "addons/Example/art/small.png"
        self.plugin = self.ashita / "plugins/addons.dll"
        self.icon.parent.mkdir(parents=True)
        self.plugin.parent.mkdir()
        self.entry.write_bytes(b"-- Lua\r\n")
        self.icon.write_bytes(b"png")
        self.plugin.write_bytes(b"fixture")
        self.write()
        self.console = io.StringIO()
        out = contextlib.redirect_stdout(self.console)
        out.__enter__()
        self.addCleanup(out.__exit__, None, None, None)

    def write(self, names=("Example",)):
        (self.folder / "Apple-Addons.json").write_text(json.dumps(self.audit), "utf-8")
        with zipfile.ZipFile(self.folder / "XI-Apple-Tests.zip", "w") as z:
            z.writestr("manifest.json", json.dumps(dict(addons=names, files=self.files)))

    def run_report(self, *answers, log=False):
        with patch("builtins.input", side_effect=answers):
            return wine.run(*wine.read_plan(self.folder), self.ashita, self.log if log else None, bool(answers))

    def test_no_install_no_pass(self):
        report = wine.run(*wine.read_plan(self.folder))
        self.assertEqual(report["verified_count"], 0)
        self.assertEqual(report["addons"]["Example"]["files"], "unchecked")
        self.assertIn("/addon load Example", self.console.getvalue())
        self.assertIn("polplugins/pivot.dll", self.console.getvalue())

    def test_match_ignores_crlf_and_user_files(self):
        private = self.ashita / "addons/Example/extra.lua"
        private.write_bytes(b"additional local file")
        report = self.run_report()
        self.assertEqual(report["addons"]["Example"]["files"], "matched")
        self.assertEqual(report["verified_count"], 0)
        self.assertEqual(private.read_bytes(), b"additional local file")
        self.assertEqual(self.entry.read_bytes(), b"-- Lua\r\n")

    def test_only_full_observation_with_host_counts(self):
        for answers in [("p", "l"), ("p", "a"), ("p", "r"), ("p", ""), ("f", "p"), ("p", "f")]:
            self.assertEqual(self.run_report(*answers)["verified_count"], 0)
        self.assertEqual(self.run_report("p", "p")["verified_count"], 1)

    def test_missing_or_different_resource_never_passes(self):
        self.icon.unlink()
        self.entry.write_bytes(b"locally changed")
        report = self.run_report("p")
        self.assertEqual(report["verified_count"], 0)
        self.assertEqual(report["addons"]["Example"]["file_issues"],
                         {"Example/Example.lua": "changed", "Example/art/small.png": "missing"})

    def test_missing_plugin_blocks_evidence(self):
        self.plugin.unlink()
        report = self.run_report("p")
        self.assertEqual(report["verified_count"], 0)
        self.assertFalse(report["plugins"]["addons"]["present"])

    def test_stock_helper_and_hardware_cannot_certify_kit(self):
        for name in ("autologin", "dlss5"):
            key = "helper/" if name == "autologin" else "kit/"
            self.audit["components"][key + name] = dict(name=name, kind="Lua", activation="Optional", test="Test")
            rel = f"{name}/{name}.lua"
            self.files[wine.PREFIX + rel] = wine.sha(b"kit")
            file = self.ashita / "addons" / rel
            file.parent.mkdir()
            file.write_bytes(b"stock" if name == "autologin" else b"kit")
        self.write(["Example", "autologin", "dlss5"])
        report = self.run_report("p", "p", "p")
        self.assertEqual(report["verified_count"], 1)
        self.assertEqual(report["addons"]["dlss5"]["observation"], "unsupported_hardware")
        self.assertEqual(report["addons"]["autologin"]["observation"], "passed")
        self.assertNotIn("/addon load autologin", self.console.getvalue())
        self.assertNotIn("/addon load dlss5", self.console.getvalue())

    def test_errors_are_only_hints_and_never_copy_log_contents(self):
        self.log.write_bytes(b"username REDACTME\nFailed to load addon: 'EXample' --pass REDACTME\n"
                             b"C:\\private\\addons\\Example\\child.lua:52: error REDACTME\n")
        report = self.run_report("p", "p", log=True)
        self.assertEqual(report["addons"]["Example"]["log_hints"], {"load error": 2, "Lua location": 3})
        self.assertEqual(report["verified_count"], 0)
        for secret in ("REDACTME", "private", str(self.folder), "child.lua"):
            self.assertNotIn(secret, json.dumps(report) + self.console.getvalue())

    def test_runtime_hints_and_no_inferred_success(self):
        self.log.write_text("Loaded addon Example\nFailed to load addon: Example2\n", encoding="utf-8")
        report = self.run_report(log=True)
        self.assertEqual(report["verified_count"], 0)
        self.assertEqual(report["addons"]["Example"]["log_hints"], {})
        self.log.write_text("unimplemented function msvcp140.dll", encoding="utf-16")
        report = self.run_report("p", "p", log=True)
        self.assertEqual(report["runtime_hints"], {"Visual C++ runtime": 1})
        self.assertEqual(report["verified_count"], 0)

    def test_reject_bad_paths_names_and_mismatched_artifacts(self):
        for path in ("Example/../outside.lua", "Example/Bad\\test.lua", "Example/boot.ini",
                     "Example/EXAMPLE.lua", "Example//item.bin", "Example/file:stream.lua"):
            self.files[wine.PREFIX + path] = "0" * 64
            self.write()
            with self.assertRaises(ValueError):
                wine.read_plan(self.folder)
            del self.files[wine.PREFIX + path]
        self.write(["Example", "More"])
        with self.assertRaises(ValueError):
            wine.read_plan(self.folder)
        self.audit["components"]["kit/example"]["name"] = "Example\n/unsafe"
        self.write()
        with self.assertRaises(ValueError):
            wine.read_plan(self.folder)

    def test_symlink_not_followed(self):
        self.entry.unlink()
        try:
            self.entry.symlink_to(self.icon)
        except (NotImplementedError, OSError):
            # On Windows without link permissions, exercise the same path guard.
            resolve = Path.resolve
            with patch.object(Path, "resolve", lambda p, *a, **kw: self.icon if p == self.entry else resolve(p, *a, **kw)):
                report = self.run_report()
        else:
            report = self.run_report()
        self.assertEqual(report["addons"]["Example"]["file_issues"], {"Example/Example.lua": "linked"})

    def test_exit_status_and_exclusive_output(self):
        args = ["--artifacts", str(self.folder), "--ashita", str(self.ashita), "--require-all", "--out", str(self.out)]
        self.assertEqual(wine.main(args), 1)
        prior = self.out.read_bytes()
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            wine.main(args)
        self.assertEqual(self.out.read_bytes(), prior)
        self.out.unlink()
        with patch("builtins.input", side_effect=["p", "p"]):
            self.assertEqual(wine.main(args + ["--record"]), 0)


if __name__ == "__main__":
    unittest.main()
