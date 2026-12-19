"""Tests for the marks' own letters and cells (launcher_client.py, section 8b): python test_mark_letters.py [kit folder]

A made-up game file laid out like the real ROM/119/51.DAT: a block before, the "ustatshd" icon sheet (256x256), the
name font's letter table with the game's 0x92 letters (one of them in two parts, like the game's 0xAC), a block after.
"""
import json
import os
import shutil
import struct
import sys
import tempfile

KIT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, KIT)
import launcher_client as lc  # noqa: E402

passed = 0


def check(cond, msg):
    global passed
    if not cond:
        raise SystemExit("FAIL: " + msg)
    passed += 1
    print("ok  " + msg)


def block(name, kind, body):
    body += bytes(-(16 + len(body)) % 16)
    return name + struct.pack("<I", ((16 + len(body)) // 16) << 7 | kind) + bytes(8) + body


def part(u, v, sheet=b"MENU    ustatsHD"):
    return lc._MARK_PART.pack(0, -2, 16, -2, 0, 14, 16, 14, 32, 32, u, v, 0, b"\x7f" * 16, 1, 1, 1, sheet)


def font(count=0x92):
    letters = b""
    for index in range(count):
        if index == 0xAC - 0x20:
            letters += b"\x02" + part(64, 64) + part(192, 64)
        else:
            letters += b"\x01" + part(index % 8 * 32, index // 8 % 5 * 32)
    return block(b"font", 0x31, b"font    fontshp " + b"\x02" + b"MENU    ustatsHD" + b"font    font    "
                 + struct.pack("<H", count) + letters)


def sheet():
    return block(b"ustt", 0x20, bytes([0xA1]) + b"menu    ustatshd" + struct.pack("<IiiHHIIiiII", 40, 256, 256, 1, 8, 0, 0, 0, 0, 0, 32)
                 + b"3TXD" + struct.pack("<II", 65536, 0x400) + bytes(65536))


other = block(b"none", 0x01, bytes(16))
end = b"end\0" + struct.pack("<I", 1 << 7) + bytes(8)
tmp = tempfile.mkdtemp()
try:
    game = os.path.join(tmp, "game")
    os.makedirs(os.path.join(tmp, "client-patches"))
    shutil.copy(os.path.join(KIT, "client-patches", "mode_marks.json"), os.path.join(tmp, "client-patches"))
    marks = json.load(open(os.path.join(KIT, "client-patches", "mode_marks.json")))
    own = marks["hd"]["own"]
    check([m["letter"] for m in own] == list(range(0xB2, 0xB2 + len(own))) and len(own) <= len(lc.MARK_LETTER_CELLS)
          and all((m["row"], m["col"]) == lc.MARK_LETTER_CELLS[i] for i, m in enumerate(own)),
          "the marks' own pictures sit in the added letters' cells, in letter order")
    import hashlib as _hashlib
    check([m["name"] for m in own][:6] == ["iron", "steel", "silver", "random", "random_perma", "era"]
          and all(_hashlib.sha1(bytes.fromhex(m["dxt3"])).hexdigest() in [c for c in marks["hd"]["lent"] if c["name"] == m["name"]][0]["was"]
                  for m in own[:6]),
          "the six shields are the first six, the same pictures they had in the borrowed cells")
    taken = {(m["row"], m["col"]) for m in marks["hd"]["cells"] + marks["hd"]["lent"]}
    check(not taken & set(lc.MARK_LETTER_CELLS) and len(set(lc.MARK_LETTER_CELLS)) == 22, "22 cells, none of them one the game uses")

    before = other + sheet() + font() + other + end
    for folder, name in (("119", "51.DAT"), ("91", "15.DAT"), ("176", "75.DAT")):
        os.makedirs(os.path.join(game, "ROM", folder))
        with open(os.path.join(game, "ROM", folder, name), "wb") as handle:
            handle.write(before if folder != "176" else other + sheet() + font(0x8C) + other + end)
    check(lc._font_table(before)[3] == 0x92, "the made-up letter table reads as 0x92 letters")
    first = lc.mode_marks(tmp, game)
    data = open(os.path.join(game, "ROM", "119", "51.DAT"), "rb").read()
    found = lc._font_table(data)
    check(first and found is not None and found[3] == 0x92 + 22, "22 letters are added after the game's own")
    at, size, where, count, spot = found
    old = lc._font_table(before)
    check(data[at + 16:old[4]] == before[at + 16:old[4]].replace(struct.pack("<H", 0x92), struct.pack("<H", 0x92 + 22), 1)
          and data[at + size:] == before[old[0] + old[1]:], "the game's own letters and everything after the table stay as they were")
    added = data[old[4]:spot]
    check(len(added) == 22 * 62 and all(added[i * 62:(i + 1) * 62] == b"\x01" + part(col * 32, row * 32)
                                         for i, (row, col) in enumerate(lc.MARK_LETTER_CELLS)),
          "each added letter draws its own cell, like the game's own marks")
    walk, blocks = 0, 0
    while walk < len(data):
        walk += ((int.from_bytes(data[walk + 4:walk + 8], "little") >> 7) & 0x7FFFF) * 16
        blocks += 1
    check(walk == len(data) and blocks == 5 and data[-16:] == end, "the file still reads block by block to its end")
    start = lc._marks_texture(data, b"ustatshd", (256, 256))
    iron = own[0]
    check(b"".join(data[o:o + 16] for o in lc._cell_offsets(start, iron["row"], iron["col"], 256, 32)) == bytes.fromhex(iron["dxt3"]),
          "the Iron shield is painted in its own cell")
    check(open(os.path.join(tmp, "backups", "mode-marks-dat", "ROM-119-51.DAT.original"), "rb").read() == before,
          "the backup is the file as it was")
    check(lc.mode_marks(tmp, game) is None, "nothing to do the second time")
    older = open(os.path.join(game, "ROM", "176", "75.DAT"), "rb").read()
    check(lc._font_table(older)[3] == 0x8C and len(older) == len(other + sheet() + font(0x8C) + other + end),
          "a file with an older letter table gets the pictures but no letters")
    check(isinstance(lc._grow_mark_letters(bytearray(other + end)), str)
          and isinstance(lc._grow_mark_letters(bytearray(other + font(0x93) + end)), str), "an unknown file or table is left alone")
    spoiled = bytearray(data)
    spoiled[spot - 5] ^= 1
    check(isinstance(lc._grow_mark_letters(spoiled), str) and lc._grow_mark_letters(bytearray(data)) is None,
          "added letters that are not ours are reported, ours are accepted")
    lc.restore_mode_marks(tmp, game)
    check(open(os.path.join(game, "ROM", "119", "51.DAT"), "rb").read() == before, "restoring puts the file back as it was")
finally:
    shutil.rmtree(tmp, ignore_errors=True)

# ----- the cells the shields used to borrow get the game's own pictures back (2026-12-18) -----
import hashlib  # noqa: E402


def picture(seed, cell):
    """A made-up picture of cell x cell pixels (cell * cell bytes in the game's format), not all zero."""
    return bytes((seed * 31 + i * 7) % 251 + 1 for i in range(cell * cell))


def sheet_with(pictures):
    """The icon sheet block with pictures [(row, col, cell, bytes)] painted in."""
    pixels = bytearray(65536)
    for row, col, cell, blocks in pictures:
        for i, o in enumerate(lc._cell_offsets(0, row, col, 256, cell)):
            pixels[o:o + 16] = blocks[i * 16:(i + 1) * 16]
    return block(b"ustt", 0x20, bytes([0xA1]) + b"menu    ustatshd" + struct.pack("<IiiHHIIiiII", 40, 256, 256, 1, 8, 0, 0, 0, 0, 0, 32)
                 + b"3TXD" + struct.pack("<II", 65536, 0x400) + bytes(pixels))


def cell_of(data, row, col, cell):
    start = lc._marks_texture(data, b"ustatshd", (256, 256))
    return b"".join(data[o:o + 16] for o in lc._cell_offsets(start, row, col, 256, cell))


shield32, shield16, game32, game16, other32, mark32 = (picture(n, c) for n, c in ((1, 32), (2, 16), (3, 32), (4, 16), (5, 32), (6, 32)))
made = {"texture": "ustats", "file": "ROM/0/1.DAT", "size": [128, 64], "cells": [],
        "lent": [{"name": "iron", "row": 3, "col": 1, "was": [hashlib.sha1(shield16).hexdigest()]}],
        "hd": {"texture": "ustatshd", "size": [256, 256],
               "cells": [{"name": "newplayer", "row": 0, "col": 7, "dxt3": mark32.hex()}],
               "lent": [{"name": "iron", "row": 2, "col": 5, "was": [hashlib.sha1(shield32).hexdigest()]},
                        {"name": "steel", "row": 1, "col": 7, "was": [hashlib.sha1(shield32).hexdigest()]}],
               "own": []}}
tmp = tempfile.mkdtemp()
try:
    game = os.path.join(tmp, "game")
    os.makedirs(os.path.join(tmp, "client-patches"))
    os.makedirs(os.path.join(tmp, "backups", "mode-marks-dat"))
    with open(os.path.join(tmp, "client-patches", "mode_marks.json"), "w", encoding="utf-8") as handle:
        json.dump(made, handle)
    # 176/75: our shields in a 32 px and a 16 px borrowed cell, a later picture in another; the backup has the game's own
    painted = other + sheet_with([(2, 5, 32, shield32), (3, 1, 16, shield16), (1, 7, 32, other32)]) + other + end
    theirs = other + sheet_with([(2, 5, 32, game32), (3, 1, 16, game16), (1, 7, 32, game32)]) + other + end
    # 178/14: a shield, but no backup; 119/51: a shield, and a backup that holds the shield too
    lettered = other + sheet_with([(2, 5, 32, shield32), (3, 1, 16, shield16), (1, 7, 32, other32)]) + font() + other + end
    for folder, name, keep in (("176", "75.DAT", theirs), ("178", "14.DAT", None), ("119", "51.DAT", lettered)):
        os.makedirs(os.path.join(game, "ROM", folder))
        with open(os.path.join(game, "ROM", folder, name), "wb") as handle:
            handle.write(lettered if folder == "119" else painted)
        if keep is not None:
            with open(os.path.join(tmp, "backups", "mode-marks-dat", "ROM-%s-%s.original" % (folder, name)), "wb") as handle:
                handle.write(keep)
    check(lc.mode_marks(tmp, game), "the made-up files are changed")
    data = open(os.path.join(game, "ROM", "176", "75.DAT"), "rb").read()
    check(cell_of(data, 2, 5, 32) == game32 and cell_of(data, 3, 1, 16) == game16,
          "a borrowed cell that holds our shield gets the game's own picture back, in both sizes")
    check(cell_of(data, 1, 7, 32) == other32, "a borrowed cell that holds something else is left alone")
    check(cell_of(data, 0, 7, 32) == mark32, "the new-player mark is still painted")
    check(open(os.path.join(tmp, "backups", "mode-marks-dat", "ROM-176-75.DAT.original"), "rb").read() == theirs,
          "the backup itself is not touched")
    bare = open(os.path.join(game, "ROM", "178", "14.DAT"), "rb").read()
    check(cell_of(bare, 2, 5, 32) == shield32, "without a backup the cell stays as it is")
    same = open(os.path.join(game, "ROM", "119", "51.DAT"), "rb").read()
    check(cell_of(same, 2, 5, 32) == shield32, "a backup that holds our shield too is not used")
    check(lc.mode_marks(tmp, game) is None, "nothing to do the second time")
finally:
    shutil.rmtree(tmp, ignore_errors=True)
print("%d checks passed" % passed)
