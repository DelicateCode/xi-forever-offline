"""launcher_update.remove_stale: files an older server release left behind (2026-11-30, Billy, Kroked: the old
scripts/enum/inventory_location.lua put the old names back into xi.inv). Run from the kit:
    python dev/launcher-tests/test_stale_server_files.py"""
import os
import sys
import tempfile
import unittest
import zipfile
import hashlib
from unittest.mock import patch

KIT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, KIT)
import launcher_update as up    # noqa: E402


def make(root, rel, text="x"):
    path = os.path.join(root, *rel.split("/"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


class StaleFiles(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.server = self.tmp.name
        for rel in ("scripts/enum/inv.codegen.lua", "scripts/enum/action.lua", "scripts/commands/additem.lua",
                    "modules/era/lua/globals/other.lua", "modules/custom/lua/squad.lua", "settings/main.lua"):
            make(self.server, rel)

    def tearDown(self):
        self.tmp.cleanup()

    def test_only_known_old_silver_guard_is_moved(self):
        folder = "modules/custom/late/"
        live = "local m = Module:new('hardcore_modes')\n    --   guard('BotJoinParty', 2)\n"
        old = live.replace("--   ", "")
        expected = hashlib.sha256(old.encode()).hexdigest()
        make(self.server, "modules/init.txt", "custom/late\n")
        make(self.server, folder + "hardcore.lua", live)
        make(self.server, folder + "hardcore_wardrobe.lua", "unrelated")
        make(self.server, folder + "hardcore custom.lua", old + "-- local edit")
        make(self.server, folder + "hardcore copy.lua.before", old)
        duplicate = folder + "hardcore (1).lua"
        make(self.server, duplicate, old)
        kept = make(self.server, "backups/removed-files/" + duplicate, "earlier backup")
        logs = []
        with patch.object(up, "OLD_SILVER_GUARDS", {expected}, create=True):
            self.assertEqual(up.remove_stale(self.server, log=logs.append), [duplicate])
            self.assertEqual(up.remove_stale(self.server, log=logs.append), [])
        self.assertTrue(any("hardcore custom.lua" in line for line in logs))
        for path, data in ((kept, "earlier backup"), (kept + ".1", old)):
            with open(path, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), data)

    def test_recursive_silver_guard_search_matches_lua_loader(self):
        folder = "modules/custom/late/"
        live = "local m = Module:new('hardcore_modes')\n    --   guard('BotJoinParty', 2)\n"
        old = live.replace("--   ", "")
        make(self.server, "modules/init.txt", "custom/late\n")
        make(self.server, folder + "hardcore.lua", live)
        nested = folder + "saved/hardcore.lua"
        renamed = folder + "old/copy.lua"
        for name in (nested, renamed, folder + "module_utils.lua", folder + "other.lua.bak"):
            make(self.server, name, old)
        make(self.server, folder + "edited.lua", old + "-- local")
        logs = []
        with patch.object(up, "OLD_SILVER_GUARDS", {hashlib.sha256(old.encode()).hexdigest()}):
            self.assertEqual(up.remove_stale(self.server, log=logs.append), [renamed, nested])
            self.assertEqual(up.remove_stale(self.server, log=logs.append), [])
        self.assertTrue(any("edited.lua" in line for line in logs))
        for name in (nested, renamed):
            self.assertTrue(os.path.isfile(os.path.join(self.server, "backups/removed-files", name)))

    def test_keep_old_file_without_current_module_or_when_shipped(self):
        folder = "modules/custom/late/"
        old = "local m = Module:new('hardcore_modes')\n    guard('BotJoinParty', 2)\n"
        duplicate = folder + "hardcore copy.lua"
        make(self.server, "modules/init.txt", "custom/late\n")
        make(self.server, duplicate, old)
        digest = hashlib.sha256(old.encode()).hexdigest()
        with patch.object(up, "OLD_SILVER_GUARDS", {digest}, create=True):
            self.assertEqual(up.remove_stale(self.server), [])
            make(self.server, folder + "hardcore.lua", old)
            self.assertEqual(up.remove_stale(self.server), [])
            make(self.server, folder + "hardcore.lua", old.replace("guard(", "--   guard("))
            release = {duplicate, "modules/era/lua/globals/other.lua", "scripts/commands/additem.lua",
                       "scripts/enum/action.lua", "scripts/enum/inv.codegen.lua"}
            self.assertEqual(up.remove_stale(self.server, release_names=release), [])
            make(self.server, "modules/init.txt", "# custom/late\n")
            self.assertEqual(up.remove_stale(self.server), [])

    def test_known_stale_files_are_moved_not_deleted(self):
        make(self.server, "scripts/enum/inventory_location.lua", "old enum")
        make(self.server, "sql/traits.sql")
        moved = up.remove_stale(self.server, log=lambda *_: None)
        self.assertEqual(sorted(moved), ["scripts/enum/inventory_location.lua", "sql/traits.sql"])
        self.assertFalse(os.path.exists(os.path.join(self.server, "scripts", "enum", "inventory_location.lua")))
        kept = os.path.join(self.server, "backups", "removed-files", "scripts", "enum", "inventory_location.lua")
        with open(kept, encoding="utf-8") as f:
            self.assertEqual(f.read(), "old enum")
        self.assertTrue(os.path.exists(os.path.join(self.server, "scripts", "enum", "inv.codegen.lua")))
        self.assertEqual(up.remove_stale(self.server, log=lambda *_: None), [])          # a second time: nothing

    def test_old_pet_data_goes_before_the_map_server_reads_it(self):
        """v0.5.8's file stops the newer map server at start ("mob_skill_lists.yaml is not valid")."""
        old = ["modules/era/data/wotg/mob_skill_lists.yaml", "modules/era/data/wotg/mob_skills.yaml"]
        for rel in old + ["modules/era/data/wotg/pets.yaml"]:
            make(self.server, rel)
        self.assertEqual(up.remove_stale(self.server, log=lambda *_: None), [])                # a v0.5.8 server still reads them
        make(self.server, up.NEW_PET_DATA)
        self.assertEqual(sorted(up.remove_stale(self.server, log=lambda *_: None)), old)       # at PLAY, no release named
        self.assertTrue(os.path.exists(os.path.join(self.server, "modules", "era", "data", "wotg", "pets.yaml")))

    def test_manifest_sweep_cannot_bypass_the_replacement_pet_file_check(self):
        old = set(up.OLD_PET_DATA)
        for rel in old:
            make(self.server, rel)
        unrelated = "modules/era/data/wotg/gone.yaml"
        make(self.server, unrelated)
        release = {"scripts/enum/inv.codegen.lua", "scripts/enum/action.lua", "scripts/commands/additem.lua",
                   "modules/era/lua/globals/other.lua", up.NEW_PET_DATA}
        self.assertEqual(up.remove_stale(self.server, log=lambda *_: None, release_names=release), [unrelated])
        for rel in old:
            self.assertTrue(os.path.isfile(os.path.join(self.server, rel)))
        make(self.server, up.NEW_PET_DATA)
        self.assertEqual(set(up.remove_stale(self.server, log=lambda *_: None, release_names=release)), old)

    def test_a_dedicated_world_clears_old_files_too(self):
        import launcher_world
        make(self.server, "modules/era/data/wotg/mob_skill_lists.yaml")
        make(self.server, up.NEW_PET_DATA)
        said = []
        world = type("World", (), {"cfg": {"server_dir": self.server}, "rates": {}, "kit": KIT, "say": lambda _s, t: said.append(t),
                                   "script": lambda *_a, **_k: ""})()
        launcher_world.World.chores(world)
        self.assertFalse(os.path.exists(os.path.join(self.server, "modules", "era", "data", "wotg", "mob_skill_lists.yaml")))
        self.assertTrue(any("mob_skill_lists.yaml" in line for line in said), said)

    def test_a_data_file_the_release_lacks_is_a_leftover(self):
        make(self.server, "modules/phoenix/data/gone.yaml")
        make(self.server, "modules/phoenix/data/zones/x/mobs.yaml")
        make(self.server, "modules/custom/data/mine.yaml")                              # not a load-whole folder: kept
        moved = up.remove_stale(self.server, log=lambda *_: None, release_names={
            "modules/phoenix/data/zones/x/mobs.yaml", "scripts/enum/inv.codegen.lua", "scripts/enum/action.lua",
            "scripts/commands/additem.lua", "modules/era/lua/globals/other.lua"})
        self.assertEqual(moved, ["modules/phoenix/data/gone.yaml"])

    def test_release_names_find_new_leftovers_only_in_loaded_folders(self):
        make(self.server, "scripts/commands/gone.lua")
        make(self.server, "modules/era/lua/globals/gone_too.lua")
        make(self.server, "modules/custom/lua/mine.lua")                                # not a load-whole folder: kept
        make(self.server, "scripts/enum/mount.lua.before-mounts")                       # not .lua: kept
        release = {"scripts/enum/inv.codegen.lua", "scripts/enum/action.lua", "scripts/commands/additem.lua",
                   "modules/era/lua/globals/other.lua", "modules/custom/lua/squad.lua"}
        moved = up.remove_stale(self.server, log=lambda *_: None, release_names=release)
        self.assertEqual(sorted(moved), ["modules/era/lua/globals/gone_too.lua", "scripts/commands/gone.lua"])
        self.assertTrue(os.path.exists(os.path.join(self.server, "modules", "custom", "lua", "mine.lua")))
        self.assertTrue(os.path.exists(os.path.join(self.server, "scripts", "enum", "mount.lua.before-mounts")))

    @unittest.skipUnless(os.name == "nt", "two spellings are one folder on Windows only")
    def test_a_folder_in_two_spellings_is_no_leftover(self):
        # (2026-12-11) the release has modules/phoenix/lua/Quests and modules/phoenix/lua/quests
        make(self.server, "modules/phoenix/lua/Quests/a.lua")
        make(self.server, "modules/phoenix/lua/quests/assault_limits.lua")
        make(self.server, "modules/phoenix/lua/Quests/gone.lua")
        release = {"scripts/enum/inv.codegen.lua", "scripts/enum/action.lua", "scripts/commands/additem.lua",
                   "modules/era/lua/globals/other.lua", "modules/phoenix/lua/Quests/a.lua",
                   "modules/phoenix/lua/quests/assault_limits.lua"}
        moved = up.remove_stale(self.server, log=lambda *_: None, release_names=release)
        self.assertEqual(moved, ["modules/phoenix/lua/Quests/gone.lua"])

    def test_wrongly_removed_files_come_back_once(self):
        rel = up.WRONGLY_REMOVED[0]
        live = os.path.join(self.server, *rel.split("/"))
        make(self.server, "backups/removed-files/" + rel, "limits")
        self.assertEqual(up.put_back_wrongly_removed(self.server, log=lambda *_: None), [rel])
        with open(live, encoding="utf-8") as f:
            self.assertEqual(f.read(), "limits")
        # a later release drops it: it stays away
        os.makedirs(os.path.join(self.server, "backups", "removed-files", *rel.split("/")[:-1]), exist_ok=True)
        os.replace(live, os.path.join(self.server, "backups", "removed-files", *rel.split("/")))
        self.assertEqual(up.put_back_wrongly_removed(self.server, log=lambda *_: None), [])
        self.assertFalse(os.path.exists(live))

    def test_nothing_to_put_back(self):
        self.assertEqual(up.put_back_wrongly_removed(self.server, log=lambda *_: None), [])

    def test_archive_names(self):
        path = os.path.join(self.server, "r.zip")
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("xi-server/scripts/enum/inv.codegen.lua", "x")
            z.writestr("xi-server/sql/a.sql", "x")
        self.assertEqual(up._archive_names(path), {"scripts/enum/inv.codegen.lua", "sql/a.sql"})

    def test_not_a_server_folder(self):
        self.assertEqual(up.remove_stale(os.path.join(self.server, "nope"), log=lambda *_: None), [])
        self.assertEqual(up.remove_stale("", log=lambda *_: None), [])


if __name__ == "__main__":
    unittest.main()
