"""The December 2026 NPC renumbering of the era event files (launcher_era_shift + launcher_era_pack, 2026-12-16).
python dev/launcher-tests/test_era_december.py"""
import json
import os
import shutil
import struct
import sys
import tempfile
import unittest

KIT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, KIT)
import launcher_era_pack as P   # noqa: E402
import launcher_era_shift as S  # noqa: E402


def event_file(ids):
    entries = [struct.pack("<I", i) + b"\x00" * 12 for i in ids]
    return struct.pack("<I", len(entries)) + b"".join(struct.pack("<I", len(e)) for e in entries) + b"".join(entries)


class December(unittest.TestCase):
    def setUp(self):
        self.kit = tempfile.mkdtemp()
        self.rel = "ROM/20/48.DAT"
        self.old = [17232180, 17232182, 2147483632]
        self.new = [17232181, 17232183, 2147483632]
        self.folder = os.path.join(self.kit, "Era-DATs")
        os.makedirs(os.path.join(self.folder, "ROM", "20"))
        raw = event_file(self.old)
        with open(os.path.join(self.folder, *self.rel.split("/")), "wb") as handle:
            handle.write(raw)
        with open(os.path.join(self.kit, "era_npc_shift.json"), "w") as handle:
            json.dump({"files": {}}, handle)
        table = {"min_build": [2026, 12, 3], "files": {self.rel: {
            "zone": "beaucedine_glacier", "ids": [[17232180, 17232181], [17232182, 17232183]],
            "era_ids": S._ids_hash(self.old), "fixed_ids": S._ids_hash(self.new),
            "pack_sha": P.blob_sha(raw), "december_sha": P.blob_sha(event_file(self.new))}}}
        with open(os.path.join(self.kit, "era_npc_shift_december.json"), "w") as handle:
            json.dump(table, handle)
        self.saved = S.DATA, S.DECEMBER
        S.DATA, S.DECEMBER = os.path.join(self.kit, "era_npc_shift.json"), os.path.join(self.kit, "era_npc_shift_december.json")

    def tearDown(self):
        S.DATA, S.DECEMBER = self.saved
        shutil.rmtree(self.kit, ignore_errors=True)

    def ids(self):
        with open(os.path.join(self.folder, *self.rel.split("/")), "rb") as handle:
            raw = handle.read()
        return [struct.unpack_from("<I", raw, start)[0] for start, _ in S._entries(raw)]

    def test_only_for_a_december_game(self):
        self.assertEqual(S.fix_folder(self.folder, log=lambda _l: None, december=False), 0)
        self.assertEqual(self.ids(), self.old)
        self.assertEqual(S.fix_folder(self.folder, log=lambda _l: None, december=True), 1)
        self.assertEqual(self.ids(), self.new)
        lines = []
        self.assertEqual(S.fix_folder(self.folder, log=lines.append, december=True), 0)   # once only, and quietly
        self.assertEqual(lines, [])

    def test_era_pack_takes_the_renumbered_file_as_the_set(self):
        manifest = {"files": {self.rel: {"new": [0, P.blob_sha(event_file(self.old))], "old": [0, "x"]}}}
        self.assertEqual(P.wrong_files(self.kit, "new", manifest), [])
        S.fix_folder(self.folder, log=lambda _l: None, december=True)
        self.assertEqual(P.wrong_files(self.kit, "new", manifest), [])
        with open(os.path.join(self.folder, *self.rel.split("/")), "wb") as handle:
            handle.write(event_file([1, 2, 3]))                      # anything else is still wrong
        self.assertEqual(P.wrong_files(self.kit, "new", manifest), [self.rel])

    def test_shipped_table(self):
        with open(os.path.join(KIT, "era_npc_shift_december.json"), encoding="utf-8") as handle:
            table = json.load(handle)
        self.assertEqual(table["min_build"], [2026, 12, 3])
        self.assertEqual(len(table["files"]), 16)
        for rel, info in table["files"].items():
            deltas = {new - old for old, new in info["ids"]}
            self.assertEqual(deltas, {2} if rel == "ROM/21/52.DAT" else {1}, rel)


if __name__ == "__main__":
    unittest.main()
