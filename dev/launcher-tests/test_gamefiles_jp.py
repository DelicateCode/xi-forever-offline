"""Exercise the real update paths with a tiny local bundle. No game, network or GUI needed."""
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "dev")]
import gamefiles_from_draft as draft
import launcher_game as lg
import launcher_gamecheck as gc
import launcher_gamefiles as gf
import launcher_setup as setup
import launcher_thirdparty as tp
from test_play_old_game_files import methods


class ViewerRegion(unittest.TestCase):
    def setUp(self):
        self.kit = self.enterContext(tempfile.TemporaryDirectory())
        local, release, self.bundles = (Path(self.kit) / name for name in ("local", "release", "bundles"))
        for root, region in ((local, b"JP"), (release, b"US")):
            com = root / "PlayOnlineViewer/viewer/com"
            com.mkdir(parents=True)
            for name in ("polcore.dll", "app.dll"):
                (com / name).write_bytes(region + name.encode())  # different bytes, same size
            (root / "FFXI").mkdir()
        (release / "PlayOnlineViewer/us-only.dat").write_bytes(b"US")
        (release / "FFXI/FFXiMain.dll").write_bytes(b"new")
        self.main = local / "FFXI/FFXiMain.dll"
        self.main.write_bytes(b"old")
        self.viewer = local / "PlayOnlineViewer"
        self.cfg = dict(ffxi_client_dir=str(self.main.parent), pol_dir=str(self.viewer), pol_lang="JP")
        self.app = types.SimpleNamespace(cfg=self.cfg, say=mock.Mock(), play_btn=mock.Mock(),
                                         progress=mock.Mock(), after=lambda ms, fn: fn())
        manifest = gf.build(release / "FFXI", release / "PlayOnlineViewer", self.bundles, "fixture",
                            log=self.app.say, game_build=lg.MIN_GAME_BUILD)
        self.assertEqual(len(manifest["bundles"]), 1)  # FFXI and Viewer in the very same ZIP
        self.enterContext(mock.patch.object(gf, "fetch_manifest", return_value=manifest))
        self.enterContext(mock.patch.object(tp, "ssl_context", return_value=None))

        def download(url, dest, **kw):
            return shutil.copyfile(self.bundles / url.rsplit("/", 1)[-1], dest)

        self.download = self.enterContext(mock.patch.object(lg, "download_to", side_effect=download))

    def check_files(self):
        self.assertTrue(gc.start(self.app, self.kit, ask=lambda text: True, notify=self.fail, in_thread=False))
        self.app.say.assert_called_with(gc.DONE)

    def assert_region(self, region):
        self.assertEqual(self.main.read_bytes(), b"new")
        for name in ("polcore.dll", "app.dll"):
            self.assertEqual((self.viewer / "viewer/com" / name).read_bytes(), region + name.encode())
        self.assertEqual((self.viewer / "us-only.dat").exists(), region == b"US")

    def test_automatic_play_keeps_copied_jp_viewer(self):
        thread = types.SimpleNamespace(Thread=lambda target, daemon: types.SimpleNamespace(start=target))
        scope = dict(HERE=self.kit, os=os, tp=tp, threading=thread, save_config_value=mock.Mock())
        offer = methods(["offer_game_files"], scope)["offer_game_files"]
        self.assertTrue(offer(self.app, "Old game", ask=False))
        self.assert_region(b"JP")

    def test_manual_check_recognizes_installed_jp_game(self):
        del self.cfg["pol_lang"]
        values = {(r"SOFTWARE\PlayOnline\InstallFolder", "0001"): self.cfg["ffxi_client_dir"]}
        with mock.patch.object(lg, "registry", return_value=types.SimpleNamespace(get=lambda k, n: values.get((k, n)))):
            self.check_files()
        self.assert_region(b"JP")

    def test_setup_keeps_jp_viewer(self):
        with mock.patch.object(lg, "detect_lang", return_value="JP"), \
                mock.patch.object(lg, "find_viewer", return_value=str(self.viewer)):
            self.assertTrue(setup.update_game_files(self.kit, self.cfg["ffxi_client_dir"], log=self.app.say))
        self.assert_region(b"JP")

    def test_no_download_for_viewer_differences_alone(self):
        self.main.write_bytes(b"new")
        self.cfg["pol_lang"] = "jp"
        self.check_files()
        self.download.assert_not_called()
        self.assert_region(b"JP")

    def test_us_updates_viewer_as_before(self):
        self.cfg["pol_lang"] = "US"
        self.check_files()
        self.assert_region(b"US")

    def test_fresh_download_still_installs_us_viewer(self):
        paths = lg.install_from_release(self.kit, log=self.app.say)
        self.assertEqual((Path(paths["viewer"]) / "viewer/com/polcore.dll").read_bytes(), b"USpolcore.dll")

    def test_developer_draft_keeps_jp_viewer(self):
        def local_file(tag, name, folder):
            Path(folder).mkdir(parents=True, exist_ok=True)
            return shutil.copyfile(self.bundles / name, Path(folder) / name)

        (Path(self.kit) / "config.json").write_text(json.dumps(self.cfg), encoding="utf-8")
        with mock.patch.object(draft, "KIT", self.kit), mock.patch.object(draft, "gh", side_effect=local_file), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(draft.main(["fixture", "--all", "--go"]), 0)
        self.assertNotIn("viewer/viewer/com/", output.getvalue())
        self.assert_region(b"JP")


if __name__ == "__main__":
    unittest.main()
