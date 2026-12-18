"""VanaCore as an optional game client (launcher_vanacore.py, 2026-12-17; redhairss's set-up, Hurami: off by default).
python dev/launcher-tests/test_vanacore.py      (nothing outside a temporary folder is touched)"""
import os
import shutil
import sys
import tempfile
import unittest

KIT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, KIT)
import launcher_thirdparty as tp   # noqa: E402
import launcher_vanacore as vc     # noqa: E402

BOOT = """[ashita.launcher]
autoclose = 1

[ashita.boot]
; the loader
file        = .\\\\bootloader\\\\xiloader.exe
command     = --server 127.0.0.1 --user player1 --pass secret1
script      = xiforever.txt

[ffxi.registry]
0001 = 1920
0002 = 1080
0037 = 1280
0038 = 720
padmode000 = 1,0,0,0,1,1
padsin000 = -1
"""
SCRIPT = """# made by the launcher
/load addons
/load minimap
/load truefps
/addon load fps
/addon load squad
/addon load autologin Hurami
/addon load dlss5
/addon load gone
/bind SYSRQ /screenshot hide
/bind !l /sl
/wait 3
"""


def write(path, text=""):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


class Base(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root, True)
        self.kit, self.ashita = os.path.join(self.root, "kit"), os.path.join(self.root, "ashita")
        self.vc = os.path.join(self.kit, "VanaCore")
        write(os.path.join(self.vc, "VanaCore.exe"), "x")
        write(os.path.join(self.vc, "addons", "vanacore", "vana", "vana.lua"))
        write(os.path.join(self.ashita, "bootloader", "xiloader.exe"), "loader")
        write(os.path.join(self.ashita, "plugins", "minimap.dll"), "m")
        for name in ("squad", "fps", "autologin", "dlss5", "libs"):
            write(os.path.join(self.ashita, "addons", name, name + ".lua"), "-- " + name)
        write(os.path.join(self.ashita, "config", "addons", "squad", "settings.lua"), "one")
        write(os.path.join(self.ashita, "scripts", "xiforever.txt"), SCRIPT)
        write(os.path.join(self.ashita, "config", "boot", "xiforever.ini"), BOOT)

    def boot_lines(self):
        with open(os.path.join(self.vc, "scripts", "boot.txt"), encoding="utf-8") as handle:
            return [line.strip() for line in handle if line.strip() and not line.startswith("#")]


class Switch(Base):
    def test_off_unless_switched_on_and_installed(self):
        self.assertFalse(vc.use(self.kit, {}, True, windows=True))                       # the default: Ashita
        self.assertFalse(vc.use(self.kit, {"game_client": "ashita"}, True, windows=True))
        self.assertTrue(vc.use(self.kit, {"game_client": "vanacore"}, True, windows=True))
        self.assertFalse(vc.use(self.kit, {"game_client": "vanacore"}, False, windows=True))   # GM game, a visit
        self.assertFalse(vc.use(self.kit, {"game_client": "vanacore"}, True, windows=False))   # Linux, Mac
        os.remove(os.path.join(self.vc, "VanaCore.exe"))
        self.assertFalse(vc.use(self.kit, {"game_client": "vanacore"}, True, windows=True))    # not installed

    def test_start_runs_vanacore_in_its_own_folder(self):
        calls = []
        vc.start(self.kit, popen=lambda args, **kw: calls.append((args, kw)))
        self.assertEqual(calls[0][0], [os.path.join(self.vc, "VanaCore.exe")])
        self.assertEqual(calls[0][1]["cwd"], self.vc)


class Prepare(Base):
    def test_boot_txt_follows_the_ashita_script(self):
        said = vc.prepare(self.kit, self.ashita, "xiforever.ini", {})
        lines = self.boot_lines()
        self.assertEqual(lines, ["/plugin load minimap", "/addon load squad", "/bind !l /sl", "/wait 3"])
        self.assertTrue(any("gone" in line for line in said))                  # an add-on with no folder is named
        self.assertTrue(os.path.exists(os.path.join(self.vc, "plugins", "ashita", "minimap.dll")))

    def test_skip_and_extra_from_config(self):
        vc.prepare(self.kit, self.ashita, "xiforever.ini", {"vanacore_skip": ["Squad"], "vanacore_extra": ["/addon load yunaui vanacore"]})
        lines = self.boot_lines()
        self.assertNotIn("/addon load squad", lines)
        self.assertEqual(lines[-1], "/addon load yunaui vanacore")

    def test_addons_and_settings_are_shared_not_copied(self):
        vc.prepare(self.kit, self.ashita, "xiforever.ini", {})
        there = os.path.join(self.vc, "addons", "ashita", "squad")
        self.assertTrue(vc.is_link(there))
        self.assertTrue(vc.same_place(there, os.path.join(self.ashita, "addons", "squad")))
        self.assertFalse(os.path.lexists(os.path.join(self.vc, "addons", "ashita", "libs")))    # VanaCore has its own
        write(os.path.join(self.vc, "config", "addons", "squad", "settings.lua"), "two")         # saved under VanaCore...
        with open(os.path.join(self.ashita, "config", "addons", "squad", "settings.lua")) as handle:
            self.assertEqual(handle.read(), "two")                                               # ...is Ashita's file too

    def test_an_addon_taken_out_of_ashita_leaves_no_link_and_none_of_its_files_are_touched(self):
        vc.prepare(self.kit, self.ashita, "xiforever.ini", {})
        os.rename(os.path.join(self.ashita, "addons", "squad"), os.path.join(self.root, "squad-moved"))
        own = os.path.join(self.vc, "addons", "ashita", "theirs")
        write(os.path.join(own, "theirs.lua"), "keep")                                           # a real folder put there by hand
        vc.prepare(self.kit, self.ashita, "xiforever.ini", {})
        self.assertFalse(os.path.lexists(os.path.join(self.vc, "addons", "ashita", "squad")))
        self.assertTrue(os.path.exists(os.path.join(self.root, "squad-moved", "squad.lua")))
        self.assertTrue(os.path.exists(os.path.join(own, "theirs.lua")))
        self.assertNotIn("/addon load squad", self.boot_lines())

    def test_a_link_to_another_ashita_is_made_again(self):
        vc.prepare(self.kit, self.ashita, "xiforever.ini", {})
        other = os.path.join(self.root, "ashita2")
        shutil.copytree(self.ashita, other)
        vc.prepare(self.kit, other, "xiforever.ini", {})
        self.assertTrue(vc.same_place(os.path.join(self.vc, "addons", "ashita", "squad"), os.path.join(other, "addons", "squad")))
        self.assertTrue(os.path.exists(os.path.join(self.ashita, "addons", "squad", "squad.lua")))   # the first one is whole

    def test_settings_file(self):
        settings = os.path.join(self.vc, "vanacore.ini")
        write(settings, "; mine\n[graphics]\nupscaler=dlss\n\n[ffxi]\ngamepad.buttons=1,2,3\n")
        vc.prepare(self.kit, self.ashita, "xiforever.ini", {})
        ini = vc.read_sections(settings)
        self.assertEqual(ini["client"], {"bootloader": "bootloader\\xiloader.exe", "autoclose": "1"})
        self.assertEqual(ini["server"], {"server": "127.0.0.1", "user": "player1", "password": '"secret1"'})
        self.assertEqual(ini["addons"]["boot.follow"], "0")
        self.assertEqual(ini["ffxi"]["resolution.game"], "1920x1080")
        self.assertEqual(ini["ffxi"]["resolution.ui"], "1280x720")
        self.assertEqual(ini["ffxi"]["gamepad.mode"], "1,0,0,0,1,1")
        self.assertNotIn("gamepad.buttons", ini["ffxi"])               # -1 in the boot file: VanaCore's own
        self.assertEqual(ini["graphics"]["upscaler"], "dlss")          # the player's own settings stay
        with open(settings, encoding="utf-8") as handle:
            self.assertTrue(handle.read().startswith("; mine"))

    def test_discord_status_is_switched_off_once_only(self):
        settings = os.path.join(self.vc, "vanacore.ini")
        vc.prepare(self.kit, self.ashita, "xiforever.ini", {})
        self.assertEqual(vc.read_sections(settings)["discord"]["enabled"], "0")
        vc.set_ini(settings, {"discord": {"enabled": "1"}})            # the player turns it on in /vana
        vc.prepare(self.kit, self.ashita, "xiforever.ini", {})
        self.assertEqual(vc.read_sections(settings)["discord"]["enabled"], "1")

    def test_what_cannot_work_raises_so_ashita_starts(self):
        os.remove(os.path.join(self.ashita, "bootloader", "xiloader.exe"))
        with self.assertRaises(RuntimeError):
            vc.prepare(self.kit, self.ashita, "xiforever.ini", {})
        write(os.path.join(self.ashita, "bootloader", "xiloader.exe"), "loader")
        write(os.path.join(self.ashita, "config", "boot", "nologin.ini"), "[ashita.boot]\nscript = xiforever.txt\n")
        with self.assertRaises(RuntimeError):
            vc.prepare(self.kit, self.ashita, "nologin.ini", {})


class Shipped(unittest.TestCase):
    def item(self, platform):
        return next((i for i in tp.load_manifest(KIT, platform=platform, test_builds=False) if i["id"] == "vanacore"), None)

    def test_download_is_optional_pinned_and_windows_only(self):
        item = self.item("windows")
        self.assertIsNotNone(item)
        self.assertFalse(item.get("required"))                         # never installed unless the player asks
        self.assertEqual(item["into"], "kit")
        self.assertRegex(item["source"]["tag"], r"^v\d")
        self.assertEqual(len(item["source"]["sha256"]), 64)
        self.assertTrue(item.get("confirm"))
        self.assertIsNone(self.item("linux"))
        self.assertIsNone(self.item("macos"))

    def test_files_land_where_the_module_looks(self):
        item = self.item("windows")
        moves = dict(tp.plan(item, ["VanaCore/", "VanaCore/VanaCore.exe", "VanaCore/addons/vanacore/vana/vana.lua", "README.txt"]))
        self.assertEqual(moves, {"VanaCore/VanaCore.exe": "VanaCore/VanaCore.exe",
                                 "VanaCore/addons/vanacore/vana/vana.lua": "VanaCore/addons/vanacore/vana/vana.lua"})
        self.assertEqual(os.path.join(KIT, *item["check"].split("/")), vc.exe(KIT))

    def test_the_launcher_ships_and_calls_the_module(self):
        for name in (".gitignore", "build_release.ps1", "build_release.sh"):
            with open(os.path.join(KIT, name), encoding="utf-8", errors="replace") as handle:
                self.assertIn("launcher_vanacore", handle.read(), name)
        with open(os.path.join(KIT, "launcher_gui.pyw"), encoding="utf-8") as handle:
            gui = handle.read()
        self.assertIn("vana = self.start_vanacore(boot)", gui)
        self.assertIn("def toggle_vanacore(self, on):", gui)


if __name__ == "__main__":
    unittest.main()
