"""(2026-12-21, Miraglyth) Backups keep the character pages key beside them; a restore or a load takes it back.

Run from the kit: python dev/armory/test_hub_key_backup.py
Uses a scratch kit and a scratch profile folder: the real armory.json and hub-key.txt are never read or written."""
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))
import launcher_armory as A  # noqa: E402

KEY_A = "a" * 48
KEY_B = "b" * 48


class HubKeyBesideBackup(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root, True)
        self.old_profile = os.environ.get("XIFO_PROFILE_DIR")
        os.environ["XIFO_PROFILE_DIR"] = os.path.join(self.root, "profile")
        self.addCleanup(self._restore_env)
        self.kit_a = os.path.join(self.root, "kit_a")
        self.kit_b = os.path.join(self.root, "kit_b")
        for kit, key in ((self.kit_a, KEY_A), (self.kit_b, KEY_B)):
            os.makedirs(kit)
            with open(os.path.join(kit, "armory.json"), "w", encoding="utf-8") as handle:
                json.dump({"key": key, "sync": False, "visibility": {}}, handle)
        self.dump = os.path.join(self.root, "db-manual-20261221-010000.sql")
        with open(self.dump, "w", encoding="utf-8") as handle:
            handle.write("-- dump\n")

    def _restore_env(self):
        if self.old_profile is None:
            os.environ.pop("XIFO_PROFILE_DIR", None)
        else:
            os.environ["XIFO_PROFILE_DIR"] = self.old_profile

    def key_of(self, kit):
        with open(os.path.join(kit, "armory.json"), encoding="utf-8") as handle:
            return json.load(handle)["key"]

    def test_backup_writes_the_key_beside_it(self):
        written = A.key_beside(self.dump, self.kit_a)
        self.assertEqual(written, self.dump + A.KEY_EXT)
        with open(written, encoding="utf-8") as handle:
            self.assertEqual(handle.read(), KEY_A)
        with open(self.dump, encoding="utf-8") as handle:
            self.assertNotIn(KEY_A, handle.read())          # never inside the backup itself

    def test_restore_on_a_new_install_takes_the_key(self):
        A.key_beside(self.dump, self.kit_a)
        self.assertEqual(A.adopt_key_beside(self.dump, self.kit_b), "adopted")
        self.assertEqual(self.key_of(self.kit_b), KEY_A)

    def test_same_key_changes_nothing(self):
        A.key_beside(self.dump, self.kit_a)
        self.assertEqual(A.adopt_key_beside(self.dump, self.kit_a), "same")
        self.assertEqual(self.key_of(self.kit_a), KEY_A)

    def test_no_key_file_changes_nothing(self):
        self.assertIsNone(A.adopt_key_beside(self.dump, self.kit_b))
        self.assertEqual(self.key_of(self.kit_b), KEY_B)

    def test_a_bad_key_file_is_ignored(self):
        with open(self.dump + A.KEY_EXT, "w", encoding="utf-8") as handle:
            handle.write("not a key")
        self.assertIsNone(A.adopt_key_beside(self.dump, self.kit_b))
        self.assertEqual(self.key_of(self.kit_b), KEY_B)

    def test_load_keeps_the_key_of_a_pc_that_shows_characters(self):
        with open(os.path.join(self.kit_b, "armory.json"), "w", encoding="utf-8") as handle:
            json.dump({"key": KEY_B, "sync": True, "visibility": {"Kurami": "public"}}, handle)
        A.key_beside(self.dump, self.kit_a)
        self.assertEqual(A.adopt_key_beside(self.dump, self.kit_b, unless_in_use=True), "kept")
        self.assertEqual(self.key_of(self.kit_b), KEY_B)

    def test_load_takes_the_key_when_this_pc_shows_nothing(self):
        A.key_beside(self.dump, self.kit_a)
        self.assertEqual(A.adopt_key_beside(self.dump, self.kit_b, unless_in_use=True), "adopted")
        self.assertEqual(self.key_of(self.kit_b), KEY_A)

    def test_scratch_kits_never_touch_the_profile_copy(self):
        A.key_beside(self.dump, self.kit_a)
        A.adopt_key_beside(self.dump, self.kit_b)
        self.assertFalse(os.path.exists(A.profile_key_path()))   # no config.json: not a real install


if __name__ == "__main__":
    unittest.main()
