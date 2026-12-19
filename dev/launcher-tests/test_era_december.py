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
            # (2026-12-18) only NPC numbers are renumbered: never an area's own entry (0x7FFFFFF0 and its neighbours)
            self.assertTrue(all(old < 0x40000000 and new < 0x40000000 for old, new in info["ids"]), rel)
            for wrong, right in info.get("repair", ()):
                self.assertTrue(wrong >= 0x7FFFFFF0 and right >= 0x7FFFFFF0 and wrong != right, rel)
            self.assertEqual("bad_ids" in info, "repair" in info, rel)
            self.assertNotEqual(info.get("bad_ids"), info["fixed_ids"], rel)

    def test_a_file_the_first_table_renumbered_too_far_is_put_right(self):
        # the table of 2026-12-16 moved the area's own entry as well: 0x7FFFFFF0 became 0x7FFFFFF1
        bad = [17232181, 17232183, 2147483633]
        with open(S.DECEMBER, encoding="utf-8") as handle:
            table = json.load(handle)
        info = table["files"][self.rel]
        info["bad_ids"], info["repair"] = S._ids_hash(bad), [[2147483633, 2147483632]]
        info["bad_december_sha"] = P.blob_sha(event_file(bad))
        with open(S.DECEMBER, "w", encoding="utf-8") as handle:
            json.dump(table, handle)
        with open(os.path.join(self.folder, *self.rel.split("/")), "wb") as handle:
            handle.write(event_file(bad))
        manifest = {"files": {self.rel: {"new": [0, P.blob_sha(event_file(self.old))], "old": [0, "x"]}}}
        self.assertEqual(P.wrong_files(self.kit, "new", manifest), [])      # not downloaded again first
        lines = []
        self.assertEqual(S.fix_folder(self.folder, log=lines.append, december=True), 1)
        self.assertEqual(self.ids(), self.new)                              # the area's own entry is back, the NPCs stay
        self.assertTrue(len(lines) == 1 and "put right" in lines[0], lines)
        self.assertEqual(P.wrong_files(self.kit, "new", manifest), [])
        lines = []
        self.assertEqual(S.fix_folder(self.folder, log=lines.append, december=True), 0)   # once, then quiet
        self.assertEqual(lines, [])
        # a game that is not on the December update is not touched, in either state
        with open(os.path.join(self.folder, *self.rel.split("/")), "wb") as handle:
            handle.write(event_file(bad))
        self.assertEqual(S.fix_folder(self.folder, log=lines.append, december=False), 0)
        self.assertEqual(self.ids(), bad)


def coded_file(entries):
    """An event file of whole entries (bytes, each starting with its number)."""
    return struct.pack("<I", len(entries)) + b"".join(struct.pack("<I", len(e)) for e in entries) + b"".join(entries)


def entry(head, refs=(), code=b""):
    """head, one event (offset 0, number 1), the reference table, then the code."""
    return (struct.pack("<II", head, 1) + struct.pack("<HH", 0, 1) + struct.pack("<I", len(refs))
            + b"".join(struct.pack("<I", r) for r in refs) + struct.pack("<I", len(code)) + code)


class CutsceneNumbers(unittest.TestCase):
    """(2026-12-19, Sky: the Bard quest scene at the Song Runes) the NPC numbers inside the cutscene code."""

    def setUp(self):
        self.kit = tempfile.mkdtemp()
        self.rel = "ROM/20/40.DAT"
        self.folder = os.path.join(self.kit, "Era-DATs")
        os.makedirs(os.path.join(self.folder, "ROM", "20"))
        # the area's own entry names the Song Runes (17199695) and the bard (17199696) in its code, and a dialog line
        code = b"\x1d" + struct.pack("<I", 17199695) + b"\x02" + struct.pack("<I", 17199696) + b"\x00\x00\x00"
        self.pack = coded_file([entry(17199695), entry(17199696), entry(2147483632, refs=(7000, 16100), code=code)])
        mapping = {17199695: 17199696, 17199696: 17199697}
        headed = bytearray(self.pack)
        for start, _size in S._entries(self.pack):
            number = struct.unpack_from("<I", headed, start)[0]
            if number in mapping:
                struct.pack_into("<I", headed, start, mapping[number])
        self.headed = bytes(headed)
        area = S._entries(self.pack)[2][0]
        refs_at = area + 4 + 4 + 4 + 4
        code_at = refs_at + 8 + 4
        self.places = [code_at + 1, code_at + 6]
        self.text = [[refs_at + 4, 16100, 16101]]
        full = bytearray(self.headed)
        struct.pack_into("<I", full, code_at + 1, 17199696)
        struct.pack_into("<I", full, code_at + 6, 17199697)
        struct.pack_into("<I", full, refs_at + 4, 16101)
        self.full = bytes(full)
        ids = lambda data: [struct.unpack_from("<I", data, s)[0] for s, _ in S._entries(data)]  # noqa: E731
        self.info = {"zone": "valkurm_dunes", "ids": [[17199695, 17199696], [17199696, 17199697]],
                     "era_ids": S._ids_hash(ids(self.pack)), "fixed_ids": S._ids_hash(ids(self.headed)),
                     "pack_sha": P.blob_sha(self.pack), "december_sha": P.blob_sha(self.headed),
                     "code": self.places, "text": self.text, "full_sha": P.blob_sha(self.full)}
        with open(os.path.join(self.kit, "era_npc_shift.json"), "w") as handle:
            json.dump({"files": {}}, handle)
        self.saved = S.DATA, S.DECEMBER
        S.DATA, S.DECEMBER = os.path.join(self.kit, "era_npc_shift.json"), os.path.join(self.kit, "era_npc_shift_december.json")
        self.write_table()

    def tearDown(self):
        S.DATA, S.DECEMBER = self.saved
        shutil.rmtree(self.kit, ignore_errors=True)

    def write_table(self):
        with open(S.DECEMBER, "w", encoding="utf-8") as handle:
            json.dump({"min_build": [2026, 12, 3], "files": {self.rel: self.info}}, handle)

    def put(self, data):
        with open(os.path.join(self.folder, *self.rel.split("/")), "wb") as handle:
            handle.write(data)

    def got(self):
        with open(os.path.join(self.folder, *self.rel.split("/")), "rb") as handle:
            return handle.read()

    def test_from_the_pack_and_from_v051(self):
        for start in (self.pack, self.headed):                       # a new install, and a file v0.5.1 renumbered
            self.put(start)
            lines = []
            self.assertEqual(S.fix_folder(self.folder, log=lines.append, december=True), 1)   # one file, counted once
            self.assertEqual(self.got(), self.full)
            self.assertTrue(any("cutscenes name the December NPCs" in line for line in lines), lines)
            lines = []
            self.assertEqual(S.fix_folder(self.folder, log=lines.append, december=True), 0)   # once, then quiet
            self.assertEqual(lines, [])
            self.assertEqual(self.got(), self.full)

    def test_not_for_a_november_game(self):
        self.put(self.pack)
        self.assertEqual(S.fix_folder(self.folder, log=lambda _l: None, december=False), 0)
        self.assertEqual(self.got(), self.pack)

    def test_an_unexpected_file_is_left_alone(self):
        # a place that does not hold a number the table moves: nothing written, said once
        self.info["code"] = self.places + [4]
        self.write_table()
        self.put(self.headed)
        lines = []
        self.assertEqual(S.fix_folder(self.folder, log=lines.append, december=True), 0)
        self.assertEqual(self.got(), self.headed)
        self.assertTrue(len(lines) == 1 and "left as they are" in lines[0], lines)
        # a result that is not the expected file: nothing written either
        self.info["code"], self.info["full_sha"] = self.places, "0" * 40
        self.write_table()
        self.assertEqual(S.fix_folder(self.folder, log=lambda _l: None, december=True), 0)
        self.assertEqual(self.got(), self.headed)
        # a dialog line that is not the era number: nothing written
        self.info["full_sha"], self.info["text"] = P.blob_sha(self.full), [[self.text[0][0], 16099, 16101]]
        self.write_table()
        self.assertEqual(S.fix_folder(self.folder, log=lambda _l: None, december=True), 0)
        self.assertEqual(self.got(), self.headed)
        # any other file (Phoenix's own December set one day) is not touched at all
        other = self.full[:-1] + b"\x01"
        self.put(other)
        lines = []
        self.assertEqual(S.fix_folder(self.folder, log=lines.append, december=True), 0)
        self.assertEqual(self.got(), other)

    def test_from_v050_in_one_play(self):
        # v0.5.0 also moved the area's own entry (0x7FFFFFF0 -> 0x7FFFFFF1): put right, then the cutscenes, one PLAY
        bad = bytearray(self.headed)
        struct.pack_into("<I", bad, S._entries(self.headed)[2][0], 2147483633)
        bad = bytes(bad)
        ids = [struct.unpack_from("<I", bad, s)[0] for s, _ in S._entries(bad)]
        self.info.update(bad_ids=S._ids_hash(ids), repair=[[2147483633, 2147483632]], bad_december_sha=P.blob_sha(bad))
        self.write_table()
        self.put(bad)
        lines = []
        self.assertEqual(S.fix_folder(self.folder, log=lines.append, december=True), 1)
        self.assertEqual(self.got(), self.full)
        self.assertEqual(len(lines), 2, lines)                              # put right, then the cutscenes
        self.assertEqual(S.fix_folder(self.folder, log=lambda _l: None, december=True), 0)

    def test_dialog_lines_only(self):
        # a file whose only change is dialog lines is still done
        full = bytearray(self.headed)
        struct.pack_into("<I", full, self.text[0][0], 16101)
        self.info.update(code=[], full_sha=P.blob_sha(bytes(full)))
        self.write_table()
        self.put(self.headed)
        self.assertEqual(S.fix_folder(self.folder, log=lambda _l: None, december=True), 1)
        self.assertEqual(self.got(), bytes(full))

    def test_era_pack_takes_the_fully_renumbered_file_as_the_set(self):
        manifest = {"files": {self.rel: {"new": [0, P.blob_sha(self.pack)], "old": [0, "x"]}}}
        self.put(self.pack)
        S.fix_folder(self.folder, log=lambda _l: None, december=True)
        self.assertEqual(self.got(), self.full)
        self.assertEqual(P.wrong_files(self.kit, "new", manifest), [])                  # not downloaded again
        self.assertEqual(P.wrong_files(self.kit, "new", manifest, build=(2026, 12, 3)), [])
        # (review) on a game before the December update the renumbered file is not its set: brought back
        self.assertEqual(P.wrong_files(self.kit, "new", manifest, build=(2026, 11, 2)), [self.rel])

    def test_marker_knows_the_game_build(self):
        manifest = {"repo": "x/y", "new": {"commit": "c" * 40, "from_build": [2026, 10, 26], "game": "November 2026"},
                    "old": {"commit": "d" * 40, "from_build": [2026, 1, 1], "game": "October 2026"},
                    "files": {self.rel: {"new": [len(self.pack), P.blob_sha(self.pack)], "old": [0, "x"]}}}
        os.makedirs(os.path.join(self.kit, "dat-backup"))
        game = os.path.join(self.kit, "game")
        os.makedirs(game)
        self.put(self.full)
        self.assertIsNone(P.apply(self.kit, game, log=lambda _l: None, build=(2026, 12, 3), manifest=manifest))
        with open(os.path.join(self.kit, P.MARKER), encoding="utf-8") as handle:
            self.assertEqual(json.load(handle)["build"], [2026, 12, 3])
        fetched = []

        def fetch(url):
            fetched.append(url)
            return self.pack
        # the same files with a November game: looked at again, and the November set's file is brought back
        P.apply(self.kit, game, log=lambda _l: None, build=(2026, 11, 2), manifest=manifest, fetch=fetch)
        self.assertEqual(len(fetched), 1)
        self.assertEqual(self.got(), self.pack)

    def test_shipped_table(self):
        with open(os.path.join(KIT, "era_npc_shift_december.json"), encoding="utf-8") as handle:
            table = json.load(handle)
        for rel, info in table["files"].items():
            code = info["code"]
            self.assertTrue(code and code == sorted(set(code)), rel)
            self.assertTrue(all(b - a >= 4 for a, b in zip(code, code[1:])), rel)          # places never overlap
            self.assertEqual(len(info["full_sha"]), 40, rel)
            for at, old, new in info.get("text", ()):
                self.assertTrue(1 <= new - old <= 4 and new < 0x10000, rel)
                self.assertFalse(any(c <= at < c + 4 or at <= c < at + 4 for c in code), rel)
        self.assertEqual([rel for rel, info in table["files"].items() if info.get("text")], ["ROM/21/52.DAT"])

    def test_generator(self):
        sys.path.insert(0, os.path.join(KIT, "dev", "client"))
        import make_era_code_numbers as make
        mapping = {17199695: 17199696, 17199696: 17199697}
        game = self.full                                              # the December game's own file, for this test
        places, text, notes = make.code_places(self.headed, game, mapping)
        self.assertEqual((places, text, notes), (self.places, self.text, []))
        # the era pack's own entry (not the game's) that still names an old number: stops
        own = coded_file([entry(17199696), entry(17199697),
                          entry(2147483632, refs=(7000, 16100), code=b"\x07" + struct.pack("<I", 17199695) + b"\x00" * 9)])
        with self.assertRaises(ValueError):
            make.code_places(own, game, mapping)
        # and one without such a number is left alone, said
        clean = coded_file([entry(17199696), entry(17199697), entry(2147483632, code=b"\x00" * 17)])
        places, text, notes = make.code_places(clean, game, mapping)
        self.assertEqual((places, text, len(notes)), ([], [], 1))
        # make: the table from the pack and the game; dialog lines only where the pack leaves the area's dialog file
        pack_dir, game_dir = os.path.join(self.kit, "pack"), os.path.join(self.kit, "gamefiles")
        for folder, data in ((pack_dir, self.pack), (game_dir, game)):
            os.makedirs(os.path.join(folder, "ROM", "20"))
            with open(os.path.join(folder, *self.rel.split("/")), "wb") as handle:
                handle.write(data)
        for key in ("code", "text", "full_sha"):
            self.info.pop(key)
        self.write_table()
        made = make.make(pack_dir, game_dir, S.DECEMBER, log=lambda _l: None, numbers={self.rel: [5923]})
        info = made["files"][self.rel]
        self.assertEqual((info["code"], info["text"], info["full_sha"]), (self.places, self.text, P.blob_sha(self.full)))
        self.assertEqual(S.load(S.DECEMBER)["files"][self.rel]["code"], self.places)     # written as made
        with self.assertRaises(ValueError):                                              # Valkurm's dialog file is in the pack
            make.make(pack_dir, game_dir, S.DECEMBER, log=lambda _l: None,
                      numbers={self.rel: [5923], "ROM/24/40.DAT": [6523]})

    @unittest.skipUnless(os.environ.get("XIFO_ERA_PACK") and os.environ.get("XIFO_DECEMBER_GAME"),
                         "XIFO_ERA_PACK (Phoenix's Era-DATs, November set) and XIFO_DECEMBER_GAME (a December game folder)")
    def test_real_files(self):
        """Every file of the table, from the pack: comes out as full_sha and names the December game's NPCs."""
        sys.path.insert(0, os.path.join(KIT, "dev", "client"))
        import make_era_code_numbers as make
        S.DATA, S.DECEMBER = self.saved
        table = S.load(S.DECEMBER)
        for rel in table["files"]:
            os.makedirs(os.path.dirname(os.path.join(self.folder, *rel.split("/"))), exist_ok=True)
            shutil.copyfile(os.path.join(os.environ["XIFO_ERA_PACK"], *rel.split("/")),
                            os.path.join(self.folder, *rel.split("/")))
        self.assertEqual(S.fix_folder(self.folder, log=lambda _l: None, december=True), len(table["files"]))
        for rel, info in table["files"].items():
            with open(os.path.join(self.folder, *rel.split("/")), "rb") as handle:
                self.assertEqual(P.blob_sha(handle.read()), info["full_sha"], rel)
        self.assertEqual(make.check(self.folder, os.environ["XIFO_DECEMBER_GAME"], log=lambda _l: None), 0)


if __name__ == "__main__":
    unittest.main()
