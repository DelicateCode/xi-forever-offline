"""Container path preparation only. No mounted disks, Wine or Proton needed."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import launcher_linux as linux


class ProtonParent(unittest.TestCase):
    key = "PRESSURE_VESSEL_FILESYSTEMS_RW"
    kit = "/mnt/gaminghdd5tb1125/Games/ffxi/XI Forever Offline"

    def env(self, path, base, cfg=None):
        with patch.object(linux, "IS_MAC", False), patch.object(linux, "installed_proton", return_value="/proton"), \
                patch.object(linux.os.path, "realpath", return_value=path), \
                patch.object(linux.os.path, "ismount", return_value=False), \
                patch.object(linux, "discord_socket_paths", return_value=["/run/ipc"]):
            return linux.game_env("link-to-game", cfg or {}, base=base)

    def test_secondary_disk_parent_and_existing_shares(self):
        base = {self.key: "/keep"}
        env = self.env(self.kit, base)
        self.assertEqual(env[self.key], "/keep:" + self.kit + ":/run/ipc")
        self.assertEqual(base, {self.key: "/keep"})
        self.assertEqual(self.env(self.kit, env)[self.key], env[self.key])

    def test_removable_media_and_spaces(self):
        for parent in ("/media/me/Game Disk", "/run/media/deck/SD Card/Games", "/mnt/Games"):
            self.assertEqual(self.env(parent + "/FOXI", {})[self.key], parent + "/FOXI:/run/ipc")

    def test_no_broad_or_injected_mount(self):
        for path in ("/", "/mnt", "/mnt/FOXI", "/media/FOXI", "/run/media/deck/FOXI",
                     "/home/me/Game", "/opt/Game", "/mnt/Data:/etc/FOXI", "/mnt/Data\n/FOXI"):
            self.assertEqual(self.env(path, {})[self.key], "/run/ipc")

    def test_opt_in_parent_stays_below_mount_root(self):
        cfg = {"proton_share_game_parent": True}
        self.assertEqual(self.env(self.kit, {}, cfg)[self.key], "/mnt/gaminghdd5tb1125/Games/ffxi:/run/ipc")
        for kit in ("/mnt/Data/FOXI", "/media/me/Data/FOXI", "/run/media/deck/Data/FOXI"):
            self.assertEqual(self.env(kit, {}, cfg)[self.key], kit + ":/run/ipc")
        cfg["proton_share_game_parent"] = "false"
        self.assertEqual(self.env(self.kit, {}, cfg)[self.key], self.kit + ":/run/ipc")

    def test_preserve_steam_library_and_include_resolved_kit(self):
        key = "STEAM_COMPAT_LIBRARY_PATHS"
        base = {key: "/mnt/SSD/Steam Library:/mnt/Games/Steam"}
        with patch.object(linux.os.path, "abspath", return_value="/home/me/FOXI"):
            env = self.env(self.kit, base)
            self.assertEqual(env[key], base[key] + ":/home/me/FOXI:" + self.kit)
            self.assertEqual(self.env(self.kit, env)[key], env[key])
            self.assertEqual(self.env(self.kit, {}, {"proton_env": {key: "/manual"}})[key], "/manual")
            self.assertEqual(self.env("/mnt/SSD/game:/extra", base)[key], base[key] + ":/home/me/FOXI")
        self.assertEqual(base[key], "/mnt/SSD/Steam Library:/mnt/Games/Steam")

    def test_legacy_media_mount_and_nested_mount_roots(self):
        mounts = {"/media/SD Card", "/mnt/USB/mount/Games", "/media/me/SD Card"}
        with patch.object(linux.os.path, "realpath", side_effect=lambda p: p), \
                patch.object(linux.os.path, "ismount", side_effect=mounts.__contains__):
            self.assertEqual(linux.proton_game_share("/media/SD Card/XI", True), "/media/SD Card/XI")
            self.assertIsNone(linux.proton_game_share("/media/maybe-user/XI"))
            for mount in mounts:
                self.assertIsNone(linux.proton_game_share(mount))
                self.assertIsNone(linux.proton_game_share(mount, True))
            self.assertEqual(linux.proton_game_share("/mnt/USB/mount/Games/XI", True),
                             "/mnt/USB/mount/Games/XI")

    def test_explicit_override_still_wins(self):
        env = self.env(self.kit, {}, {"proton_env": {self.key: "/custom"}})
        self.assertEqual(env[self.key], "/custom")


if __name__ == "__main__":
    unittest.main()
