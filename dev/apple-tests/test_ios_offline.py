"""Synthetic, offline checks for the iOS release source index."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ios_offline as ios


PROTECTED = 'player_data = ["chars.sql", "accounts.sql", "char_inventory.sql"]\n'
MODULES = """# Module order matters
red/sql/
phoenix_ac/sql
blue/sql/squad.sql
"""
FILES = {
    "sql/accounts.sql": b"account schema",
    "sql/chars.sql": b"character schema",
    "sql/char_inventory.sql": b"inventory schema",
    "sql/zones.sql": b"zones",
    "sql/triggers.sql": b"triggers",
    "modules/red/sql/a.sql": b"a",
    "modules/red/sql/b.sql": b"b",
    "modules/blue/sql/squad.sql": b"squad",
    "modules/unused/test.sql": b"skip",
    "tools/migrations/0001.py": b"migration",
    "tools/dbtool.py": PROTECTED.encode(),
    "modules/init.txt": MODULES.encode(),
    "settings/default/test.lua": b"default",
    "scripts/test.lua": b"script",
}
PINS = {"navmeshes": "1" * 40, "ximeshes": "2" * 40, "modules/phoenix_ac": "3" * 40}


def tree_entry(path, oid="4" * 40, mode="100644", kind="blob"):
    return f"{mode} {kind} {oid}\t{path}\0".encode()


def fake_git(server, cmd, *args, data=None):
    if cmd == "rev-parse":
        return b"1" * 40 + b"\n"
    objects = {hashlib.sha256(v).hexdigest(): v for v in FILES.values()}
    if cmd == "ls-tree":
        return (b"".join(tree_entry(k, hashlib.sha256(v).hexdigest()) for k, v in FILES.items())
                + b"".join(tree_entry(k, v, "160000", "commit") for k, v in PINS.items()))
    if cmd == "cat-file":
        return b"".join(k + b" blob " + str(len(objects[k.decode()])).encode() + b"\n" + objects[k.decode()] + b"\n"
                        for k in data.splitlines())
    raise AssertionError(cmd)


class OfflineIndex(unittest.TestCase):
    def test_only_approved_sources(self):
        skipped = ["settings/network.lua", "sql/backups/user.sql", "sql/backup.before-fix.sql",
                   "scripts/main.bak.lua", "scripts/enum/a.codegen.lua", "login.key", "modules/logs/a.sql",
                   "data/cache.dat", "res/client.DAT", "tools/user.py", "scripts/.secret/a.lua", "scripts/user/a.lua"]
        files, _ = ios.sources(b"".join(tree_entry(k) for k in skipped + list(FILES)))
        self.assertEqual(set(files), set(FILES))

    def test_collisions_links_unsafe_names(self):
        for tree in (tree_entry("scripts/A.lua") + tree_entry("scripts/a.lua"),
                     tree_entry("scripts/a.lua", mode="120000"), tree_entry("scripts/../x.lua"),
                     tree_entry(r"scripts/\tmp\a.lua"), tree_entry("scripts/a.lua:bad")):
            with self.subTest(tree=tree), self.assertRaises(ValueError):
                ios.sources(tree)

    def test_import_order_and_save_protection(self):
        plan = ios.database_plan(FILES, MODULES, PROTECTED, PINS)
        self.assertEqual(plan["desktop_fresh_order"], [
            "sql/accounts.sql", "sql/char_inventory.sql", "sql/chars.sql", "sql/zones.sql", "sql/triggers.sql",
            "modules/red/sql/a.sql", "modules/red/sql/b.sql", "modules/blue/sql/squad.sql"])
        self.assertEqual(plan["skip_when_table_exists"], ["sql/accounts.sql", "sql/char_inventory.sql", "sql/chars.sql"])
        self.assertEqual(plan["external_module_inputs_excluded"], ["modules/phoenix_ac/sql"])
        self.assertEqual(plan["migration_sources_for_porting"], ["tools/migrations/0001.py"])

    def test_fail_closed_metadata(self):
        for text in ("", "player_data=[]", PROTECTED + PROTECTED, "player_data = unknown()",
                     PROTECTED.replace("chars.sql", "../chars.sql"), PROTECTED.replace("chars.sql", "accounts.sql")):
            with self.subTest(text=text), self.assertRaises(ValueError):
                ios.protected_names(text)
        for missing in ("sql/chars.sql", "sql/triggers.sql"):
            with self.assertRaises(ValueError):
                ios.database_plan(set(FILES) - {missing}, MODULES, PROTECTED, PINS)
        with self.assertRaises(ValueError):
            ios.database_plan(FILES, "../sql", PROTECTED, PINS)

    def test_manifest_and_verification(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(ios, "git", side_effect=fake_git) as call:
            path = Path(folder) / "out.json"
            args = ["--server", folder, "--tag", "v0.4.28"]
            ios.main(args + ["--out", str(path)])
            self.assertEqual(call.call_args_list[0].args[-1], "refs/tags/v0.4.28^{commit}")
            data = json.loads(path.read_bytes())
            self.assertFalse(data["playable"])
            self.assertNotIn("character schema", path.read_text())
            self.assertEqual(data["source_bytes"], sum(map(len, FILES.values())))
            self.assertEqual(data["files"]["scripts/test.lua"]["sha256"], hashlib.sha256(b"script").hexdigest())
            ios.main(args + ["--verify", str(path)])
            with self.assertRaises(FileExistsError):
                ios.main(args + ["--out", str(path)])
            with self.assertRaises(ValueError):
                ios.main(args + ["--verify", str(path), "--commit", "1" * 40])
            path.write_bytes(path.read_bytes().replace(b"chars.sql", b"other.sql"))
            with self.assertRaises(ValueError):
                ios.main(args + ["--verify", str(path)])

    def test_invalid_refs_and_truncated_data(self):
        for tag, commit in (("v1/../../", None), ("HEAD", None), ("v1.2", "HEAD"), ("v1.2", "1" * 7)):
            with self.subTest(tag=tag, commit=commit), self.assertRaises(ValueError):
                ios.snapshot(".", tag, commit)
        with patch.object(ios, "git", return_value=b"1" * 40 + b" blob 100\nshort\n"):
            with self.assertRaises(ValueError):
                list(ios.blobs(".", {"scripts/a.lua": "1" * 40}))


if __name__ == "__main__":
    unittest.main()
