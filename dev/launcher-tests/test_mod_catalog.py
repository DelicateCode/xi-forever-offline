"""Offline tests. All player files, releases and registry entries live in temporary folders."""
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import zipfile

KIT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KIT))
import launcher_mods as mods


class Catalog(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.kit = str(self.root)
        self.cfg = {"server_dir": str(self.root / "server")}
        self.catalog = self.root / mods.CATALOG_NAME
        self.online = {"id": "forest", "name": "Forest", "author": "Demo", "version": "1.0",
                       "links": [{"name": "Releases", "url": "https://github.com/demo/forest/releases"}],
                       "update": {"github": "demo/forest", "asset": "forest-*.zip"}}
        self.manual = {"id": "maps", "name": "Maps", "author": "River", "category": "Graphics",
                       "links": [{"name": "Guide", "url": "https://example.org/maps"}]}
        self.write_catalog(self.online, self.manual)
        self.manifest = {**self.online, "version": "2.0", "supports": ["v0.5.*"], "install": "install.py"}
        (self.root / "VERSION.txt").write_text("v0.5.2\n")
        self.requests = []
        self.api = "https://api.github.com/repos/"
        stub = SimpleNamespace(API=self.api, _get=Mock(side_effect=AssertionError("unexpected request")))
        modules = patch.dict(sys.modules, launcher_thirdparty=stub)
        modules.start()
        self.addCleanup(modules.stop)

    def write_catalog(self, *items):
        self.catalog.write_text(json.dumps({"schema": 1, "mods": list(items)}), encoding="utf8")

    def release(self, inside=None, digest=None):
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, "w") as z:
            z.writestr("payload/mod.json", json.dumps(inside or self.manifest))
            z.writestr("payload/install.py", "def install(ctx):\n    pass\n")
        payload = archive.getvalue()
        sha = digest or hashlib.sha256(payload).hexdigest()
        assets = {"mod.json": json.dumps(self.manifest).encode(), "Forest-v2.zip": payload,
                  "SHA256SUMS.txt": (sha + "  Forest-v2.zip\n").encode()}
        release = {"tag_name": "v2", "assets": [{"name": n, "browser_download_url": n} for n in assets]}
        latest = {"tag_name": "v3", "assets": [dict(a) for a in release["assets"]]}
        latest["assets"][0]["browser_download_url"] = "newest.json"
        assets["newest.json"] = json.dumps(dict(self.manifest, supports=["v9.*"])).encode()
        assets[self.api + "demo/forest/releases?per_page=30"] = json.dumps([release, latest]).encode()

        def get(url):
            self.requests.append(url)
            return assets[url]
        return get

    def download(self, **options):
        return mods.download_catalog_mod(self.kit, self.cfg, self.online, self.release(**options), log=lambda _: None)

    def test_incompatible_reports_requested_and_advertised_versions(self):
        folder = self.root / "mods" / "forest"
        folder.mkdir(parents=True)
        (folder / "mod.json").write_text(json.dumps(dict(self.manifest, version="1.0")))
        notes = []
        self.assertEqual(mods.check_updates(self.kit, "", self.release(), version="v0.6.1", log=notes.append), {})
        self.assertTrue(any("v0.6.1" in s and "v9.*" in s and "2.0" in s for s in notes))
        notes.clear()
        found = mods.check_updates(self.kit, "", self.release(), version="v0.5.7", log=notes.append)
        self.assertEqual(found["forest"][0]["tag_name"], "v2")
        self.assertFalse(any("No compatible" in s for s in notes))
        self.assertFalse((self.root / "downloads").exists())

    def test_missing_assets_do_not_claim_incompatible_version(self):
        notes = []
        with self.assertRaises(RuntimeError):
            mods.download_catalog_mod(self.kit, self.cfg, self.online, lambda url: b"[]", log=notes.append)
        self.assertTrue(any("SHA256SUMS.txt" in s for s in notes))
        self.assertFalse(any("No compatible" in s for s in notes))

    def test_browsing_does_not_register_download_or_activate(self):
        self.write_catalog(dict(self.online, enabled=True, install="install.py", modules=["forest"],
                                presets={"Bad": {}}, show_rates=["main.TEST"]))
        self.assertEqual(mods.catalog_entries(self.kit), [self.online])
        self.assertEqual(mods.find_mods(self.kit), {})
        self.assertEqual(mods.active_mods(self.kit, ""), [])
        self.assertEqual(mods.extra_presets(self.kit), {})
        self.assertEqual(mods.extra_shown_rates(self.kit), set())
        self.assertEqual(mods.before_update(self.kit, "", "v0.6.1"), [])
        self.assertEqual(mods.check_updates(self.kit, "", self.fail), {})
        mods.adopt(self.kit, self.cfg, run=self.fail)
        mods.at_play_updates(self.kit, self.cfg, self.fail)
        self.assertFalse((self.root / "mods").exists())
        self.assertFalse((self.root / "downloads").exists())

    def test_shipping_catalog_is_separate_from_player_data(self):
        self.catalog.write_bytes((KIT / mods.CATALOG_NAME).read_bytes())
        original = json.loads(self.catalog.read_bytes())["mods"]
        with patch.object(sys, "platform", "win32"):
            rows = mods.catalog_entries(self.kit)
        self.assertEqual([r["id"] for r in rows], [r["id"] for r in original])
        self.assertEqual(rows[0]["id"], "altonis")
        self.assertEqual(rows[0]["update"]["github"], "35MillInteractive/ffxi-altonis-mod")
        by_id = {r["id"]: r for r in rows}
        self.assertRegex("SquadChatter-v4.2.6.zip", mods._asset_re(by_id["squadchatter"]["update"]["asset"]))
        for entry, source in zip(rows, original):
            self.assertTrue(entry["links"])
            self.assertEqual(entry["links"], source["links"])
            self.assertNotIn("@me", json.dumps(entry))
            self.assertFalse({"home", "install", "enabled", "commands", "tool", "modules"} & entry.keys())
            self.assertEqual("update" in entry, source["install_type"] == "launcher")
        self.assertEqual(mods.active_mods(self.kit, ""), [])
        self.assertEqual(mods.check_updates(self.kit, "", self.fail), {})
        self.assertFalse((self.root / "mods").exists())
        self.assertFalse((self.root / "downloads").exists())

    def test_invalid_catalog_and_non_web_links_are_skipped(self):
        self.catalog.write_text("{")
        self.assertEqual(mods.catalog_entries(self.kit), [])
        self.write_catalog(None, 3, {"id": ".."}, dict(self.manual, links=[{}, None, {"url": "file:///x"}]),
                           dict(self.manual, links=[], update={"github": "../oops"}), self.online, self.online)
        self.assertEqual(mods.catalog_entries(self.kit), [self.online])

    def test_local_registrations_and_aliases_win(self):
        self.write_catalog(self.online, dict(self.manual, aliases=["OLD_MAPS"]))
        path = self.root / "external" / "mod.json"
        path.parent.mkdir()
        path.write_text(json.dumps({"id": "old_maps", "name": "Local", "supports": ["v0.5.*"]}))
        mods.add_mod(self.kit, str(path), log=lambda _: None)
        mods.set_enabled(self.kit, "old_maps", True)
        before = mods.load_registry(self.kit)
        self.assertEqual(mods.catalog_entries(self.kit), [self.online])
        self.assertEqual(before, mods.load_registry(self.kit))
        self.assertEqual(mods.status(self.kit, "", "old_maps"), "ok")

    def test_manual_listing_does_not_invoke_installer(self):
        with self.assertRaises(RuntimeError):
            mods.download_catalog_mod(self.kit, self.cfg, self.manual, self.fail)
        self.assertFalse((self.root / "mods").exists())

    def test_platform_restriction_keeps_the_release_link(self):
        self.write_catalog(dict(self.online, platforms=["windows"]), dict(self.manual, install_type="tool",
                           update={"github": "demo/maps"}))
        with patch.object(sys, "platform", "linux"):
            listing, tool = mods.catalog_entries(self.kit)
            self.assertEqual(listing["links"], self.online["links"])
            self.assertNotIn("update", listing)
            self.assertNotIn("update", tool)
            with self.assertRaises(RuntimeError):
                self.download()
        with patch.object(sys, "platform", "win32"):
            self.assertEqual(mods.catalog_entries(self.kit)[0]["update"], self.online["update"])

    def test_download_stays_off_until_explicit_install(self):
        with patch.object(mods, "run_script", side_effect=AssertionError("ran on download")):
            self.assertEqual(self.download(), "forest")
            self.assertEqual(mods.catalog_entries(self.kit), [self.manual])
            self.assertEqual(mods.find_mods(self.kit)["forest"]["manifest"], self.manifest)
            mods.adopt(self.kit, self.cfg)
            mods.at_play_updates(self.kit, self.cfg, self.fail)
            self.assertEqual(mods.status(self.kit, "", "forest"), "off")
            self.assertNotIn("installed_version", mods.load_registry(self.kit)["mods"]["forest"])
            self.assertFalse((self.root / "mods" / ".backups").exists())
        actions = []

        def fake_runner(job_path):
            actions.append(json.loads(Path(job_path).read_text())["action"])
            Path(job_path + ".result.json").write_text('{"ok": true}')

        mods.turn_on(self.kit, self.cfg, "forest", run=fake_runner, log=lambda _: None)
        self.assertEqual(actions, ["install"])
        self.assertEqual(mods.status(self.kit, "", "forest"), "ok")
        self.assertEqual(mods.load_registry(self.kit)["mods"]["forest"]["installed_version"], "2.0")
        before = mods.load_registry(self.kit)
        with self.assertRaises(RuntimeError):
            self.download()
        self.assertEqual(before, mods.load_registry(self.kit))
        self.assertEqual(self.requests.count("Forest-v2.zip"), 1)
        self.assertLess(self.requests.index("newest.json"), self.requests.index("mod.json"))

    def test_incompatible_or_wrong_id_is_never_downloaded(self):
        for key, value in (("supports", ["v0.4.*"]), ("id", "other"), ("update", {"github": "other/repo"})):
            with self.subTest(key=key), patch.dict(self.manifest, {key: value}), self.assertRaises(RuntimeError):
                self.download()
        self.assertNotIn("Forest-v2.zip", self.requests)
        self.assertFalse((self.root / "mods").exists())

    def test_bad_checksum_or_zip_manifest_never_registers(self):
        with self.assertRaisesRegex(RuntimeError, "checksum"):
            self.download(digest="0" * 64)
        with self.assertRaisesRegex(RuntimeError, "mod.json"):
            self.download(inside=dict(self.manifest, install="other.py"))
        self.assertEqual({}, mods.find_mods(self.kit))
        self.assertFalse((self.root / "mods" / mods.REGISTRY_NAME).exists())

    def test_failed_registry_write_rolls_back(self):
        with patch.object(mods, "save_registry", side_effect=OSError("disk full")), self.assertRaises(OSError):
            self.download()
        self.assertEqual({}, mods.find_mods(self.kit))

    def test_set_aside_never_runs_detect_and_preserves_files(self):
        self.download()
        folder = Path(mods.shelve_download(self.kit, "forest"))
        self.assertTrue((folder / "install.py").is_file())
        self.assertEqual(mods.find_mods(self.kit), {})
        self.assertEqual(mods.catalog_entries(self.kit), [self.online, self.manual])
        mods.adopt(self.kit, self.cfg, run=self.fail)
        self.assertFalse(mods.load_registry(self.kit)["mods"])

    def test_search_cancel_and_author_links(self):
        import tkinter as tk
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        root.withdraw()
        self.addCleanup(root.destroy)
        palette = dict(bg="black", panel="blue", fg="white", dim="gray", accent="green")
        tab = mods.build_tab(root, self.kit, SimpleNamespace(cfg=self.cfg), palette, ("Arial", "Courier"))

        def buttons(parent):
            for child in parent.winfo_children():
                if child.winfo_manager():
                    if isinstance(child, tk.Button):
                        yield child.cget("text"), child
                    yield from buttons(child)

        self.assertEqual(tab.mod_count, 2)
        initial = dict(buttons(tab))
        self.assertFalse({"Turn on", "Turn off", "Remove from list"} & initial.keys())
        with patch("tkinter.messagebox.askyesno", return_value=False), patch.object(mods, "download_catalog_mod") as download:
            initial["Download"].invoke()
            download.assert_not_called()
        tab.mod_search.set("gRAPHics river")
        filtered = dict(buttons(tab))
        self.assertNotIn("Download", filtered)
        with patch("webbrowser.open") as visit:
            filtered["Guide"].invoke()
            visit.assert_called_once_with("https://example.org/maps")
        tab.mod_search.set("nonsense")
        self.assertTrue(tab.empty_mods.winfo_manager())
        filtered["Clear"].invoke()
        self.assertIn("Download", dict(buttons(tab)))
        self.assertFalse((self.root / "mods").exists())
        self.assertFalse((self.root / "downloads").exists())

        self.manifest.update(tool="addon.exe", commands={"restore": ["undo"], "reapply": ["apply"]})
        self.download()
        tab.refresh()
        pending = dict(buttons(tab))
        self.assertIn("Turn on", pending)
        self.assertIn("Set download aside", pending)
        self.assertFalse({"Remove from list", "Restore", "Reapply", "Open addon"} & pending.keys())


if __name__ == "__main__":
    unittest.main()
