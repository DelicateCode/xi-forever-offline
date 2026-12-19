"""The NPC numbers inside the era cutscene code, for era_npc_shift_december.json (XI: Forever Offline, 2026-12-19).

Sky (Discord, Valkurm Dunes, the Bard quest at the Song Runes) on v0.5.1: the cutscene started, the old bard's model went
out of sync and the game closed. launcher_era_shift renumbers the number at the head of each entry of an era event file,
but a cutscene's code also names the NPCs it moves, by number, and those stayed the November numbers. In Valkurm the
Bard scene drove 17199696 (the Song Runes themselves on the December game) instead of the bard.

  make   For every file of the December table: the era pack's file (Phoenix's Era-DATs, the set the table knows by
         pack_sha) with its heads renumbered as launcher_era_shift does, compared entry by entry with the December game's
         own file. Each place where the era code has an NPC number of the table and the game has that NPC's December
         number goes into the table ("code": file offsets), with the hash of the whole file once they are renumbered
         ("full_sha"). Made only when every entry then equals the game's, except the era pack's own changes, and only
         when those hold no such place: otherwise it stops and says which entry.
  check  Every era event file in a folder (the kit's Era-DATs after PLAY, or a game folder) against the December game's
         own files: any entry whose difference is NPC numbers moved by a few, or only dialog lines moved by a few, is
         listed. Run it when a game or Phoenix
         update moves NPC numbers (CLIENT_VER changes), before a release: it must list nothing.

python dev/client/make_era_code_numbers.py make  <era pack folder> <December game folder> [table]
python dev/client/make_era_code_numbers.py check <era folder> <December game folder>
The game folder is the FINAL FANTASY XI folder (ROM, ROM2, ...); the files are compared by the same relative path.
Drop the "code" and "full_sha" entries (and the whole December table) once Phoenix's Era-DATs has a December set.
"""
import json
import os
import re
import shutil
import struct
import sys
import tempfile

KIT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, KIT)
import launcher_era_shift as S  # noqa: E402


def _blocks(data):
    """{number at the head of the entry: (start, size)} of an event file."""
    return {struct.unpack_from("<I", data, start)[0]: (start, size)
            for start, size in (S._entries(data) or ()) if size >= 4}


def _scan(era, game, start, size, mapping):
    """Offsets in one entry (after its head) where the era file has an NPC number of `mapping` and the game has its new
    number. Each place is 4 bytes; the next look starts after it."""
    out, at, end = [], start + 4, start + size - 4
    while at <= end:
        value = struct.unpack_from("<I", era, at)[0]
        if value in mapping and struct.unpack_from("<I", game, at)[0] == mapping[value]:
            out.append(at)
            at += 4
        else:
            at += 1
    return out


def _refs(entry):
    """(start, count) of an entry's reference table (after its head, event count, event offsets and event numbers)."""
    count = struct.unpack_from("<I", entry, 4)[0]
    at = 8 + 4 * count
    if at + 4 > len(entry):
        return at, 0
    refs = struct.unpack_from("<I", entry, at)[0]
    return (at + 4, refs) if at + 4 + 4 * refs <= len(entry) else (at + 4, 0)


def stale_numbers(entry, mapping):
    """How many 4-byte places after the head of an entry hold an NPC number `mapping` moves. In an entry that is the era
    pack's own (never renumbered) each of them is an old number."""
    return sum(1 for at in range(4, len(entry) - 3) if struct.unpack_from("<I", entry, at)[0] in mapping)


def code_places(era, game, mapping):
    """(places, text, notes): the offsets of NPC numbers to renumber in `era` (heads already renumbered); the dialog
    lines its reference tables name that the game's own dialog file moved ([offset, era number, game number]: the
    December update put a line into Ru'Lude Gardens' dialog file, which the era pack does not replace); and what was
    left alone and why. Raises ValueError when an entry that is not the game's even then holds an NPC number."""
    places, text, notes = [], [], []
    theirs = _blocks(game)
    for number, (start, size) in sorted(_blocks(era).items(), key=lambda item: item[1][0]):
        other = theirs.get(number)
        if other is None or other[1] != size:
            if stale_numbers(era[start:start + size], mapping):
                raise ValueError(f"entry {number} is the era pack's own (not in the game's file at this size) and names "
                                 f"{stale_numbers(era[start:start + size], mapping)} NPC numbers the table moves: "
                                 "look at it by hand")
            notes.append(f"entry {number}: not in the game's file at this size (the era pack's own)")
            continue
        mine, its = era[start:start + size], game[other[0]:other[0] + size]
        found = _scan(mine, its, 0, size, mapping)
        fixed = bytearray(mine)
        for at in found:
            struct.pack_into("<I", fixed, at, mapping[struct.unpack_from("<I", mine, at)[0]])
        lines = []
        if bytes(fixed) != its:
            # dialog lines: only reference table values, each a few lines further on in the game's file
            first, count = _refs(mine)
            for index in range(count):
                at = first + 4 * index
                x, y = struct.unpack_from("<I", fixed, at)[0], struct.unpack_from("<I", its, at)[0]
                if x != y and x < 0x10000 and 1 <= y - x <= 4:
                    lines.append([at, x, y])
                    struct.pack_into("<I", fixed, at, y)
        if bytes(fixed) == its:
            places.extend(start + at for at in found)
            text.extend([start + at, x, y] for at, x, y in lines)
        elif found or stale_numbers(mine, mapping):
            raise ValueError(f"entry {number} differs from the game's beyond NPC numbers and dialog lines and still "
                             f"names {max(len(found), stale_numbers(mine, mapping))} NPC numbers: look at it by hand")
        else:
            notes.append(f"entry {number}: the era pack's own change (no NPC number of the table in it)")
    return places, text, notes


def apply_places(data, places, mapping, text=()):
    out = bytearray(data)
    for at in places:
        struct.pack_into("<I", out, at, mapping[struct.unpack_from("<I", out, at)[0]])
    for at, old, new in text:
        assert struct.unpack_from("<I", out, at)[0] == old
        struct.pack_into("<I", out, at, new)
    return bytes(out)


def headed(pack_file_data, rel, table):
    """The pack's file with its heads renumbered for December, exactly as launcher_era_shift does at PLAY."""
    folder = tempfile.mkdtemp()
    try:
        path = os.path.join(folder, *rel.split("/"))
        os.makedirs(os.path.dirname(path))
        with open(path, "wb") as handle:
            handle.write(pack_file_data)
        header_only = {"files": {rel: {k: v for k, v in table["files"][rel].items() if k not in ("code", "full_sha")}}}
        S._fix(folder, header_only, lambda _line: None, "the December game update")
        with open(path, "rb") as handle:
            return handle.read()
    finally:
        shutil.rmtree(folder, ignore_errors=True)


EVENTS, DIALOG = 5820, 6420     # an area's event file and English dialog file: these numbers + the area's number


def _pack_numbers(kit=KIT):
    """{pack file: [the game's file numbers]} from client-patches/era_file_ids.json."""
    with open(os.path.join(kit, "client-patches", "era_file_ids.json"), encoding="utf-8") as handle:
        return json.load(handle)["files"]


def make(pack_dir, game_dir, table_path, log=print, numbers=None):
    with open(table_path, encoding="utf-8") as handle:
        table = json.load(handle)
    numbers = numbers if numbers is not None else _pack_numbers()
    in_pack = {n for ns in numbers.values() for n in ns}
    total = 0
    for rel, info in table["files"].items():
        with open(os.path.join(pack_dir, *rel.split("/")), "rb") as handle:
            pack = handle.read()
        if S._blob_sha(pack) != info["pack_sha"]:
            raise ValueError(f"{rel}: not the era pack's file the table knows (pack_sha)")
        with open(os.path.join(game_dir, *rel.split("/")), "rb") as handle:
            game = handle.read()
        era = headed(pack, rel, table)
        if S._blob_sha(era) != info["december_sha"]:
            raise ValueError(f"{rel}: the heads did not come out as the table's december_sha")
        mapping = {int(old): int(new) for old, new in info["ids"]}
        places, text, notes = code_places(era, game, mapping)
        if text:
            # a dialog line is moved only where the game reads its own dialog file: one the era pack replaces goes
            # with the era event file as it is
            own = [n - EVENTS for n in numbers.get(rel, ()) if EVENTS <= n < EVENTS + 300]
            if len(own) != 1 or DIALOG + own[0] in in_pack:
                raise ValueError(f"{rel}: dialog lines differ from the game's, but the era pack replaces this area's "
                                 "dialog file (or the area is not known): look at it by hand")
        info["code"] = places
        if text:
            info["text"] = text
        else:
            info.pop("text", None)
        info["full_sha"] = S._blob_sha(apply_places(era, places, mapping, text))
        total += len(places)
        log(f"{rel} ({info.get('zone')}): {len(places)} NPC numbers" + (f", {len(text)} dialog lines" if text else "")
            + (f"; left alone: {'; '.join(notes)}" if notes else ""))
    text = json.dumps(table, indent=1)
    # each file's offsets on one line (the table's other lists keep their layout)
    text = re.sub(r'"code": \[[0-9,\s]*\]', lambda m: '"code": [' + ",".join(re.findall(r"[0-9]+", m.group(0))) + "]", text)
    text = re.sub(r'"text": \[[0-9,\s\[\]]*?\]\s*\]', lambda m: '"text": ' + json.dumps(
        [[int(v) for v in re.findall(r"[0-9]+", row)] for row in re.findall(r"\[[0-9,\s]*\]", m.group(0)[8:])],
        separators=(",", ":")), text)
    with open(table_path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    log(f"{total} NPC numbers in {len(table['files'])} files written to {table_path}")
    return table


def _moved(a, b, at):
    x, y = struct.unpack_from("<I", a, at)[0], struct.unpack_from("<I", b, at)[0]
    return x != y and 0x01000000 <= x < 0x02000000 and (x >> 12) == (y >> 12) and abs(y - x) <= 8


def check(era_dir, game_dir, log=print, table=None):
    """Era event files whose entries still differ from the game's by moved NPC numbers. Returns the problem count.
    With the December table (the default), the era pack's own entries of its files are looked at too: any number the
    table moves in them is an old one."""
    if table is None:
        try:
            table = S.load(S.DECEMBER)
        except (OSError, ValueError):
            table = {"files": {}}
    moves = {rel: {int(old) for old, _new in info["ids"]} for rel, info in table.get("files", {}).items()}
    problems = 0
    for root, _dirs, names in os.walk(era_dir):
        for name in sorted(names):
            rel = os.path.relpath(os.path.join(root, name), era_dir).replace(os.sep, "/")
            theirs = os.path.join(game_dir, *rel.split("/"))
            if not os.path.isfile(theirs):
                continue
            with open(os.path.join(root, name), "rb") as handle:
                era = handle.read()
            with open(theirs, "rb") as handle:
                game = handle.read()
            if era == game or S._entries(era) is None or S._entries(game) is None:
                continue
            mine, its = _blocks(era), _blocks(game)
            stale = lines = own = 0
            for number, (start, size) in mine.items():
                other = its.get(number)
                if other is None or other[1] != size:
                    if rel in moves:
                        own += stale_numbers(era[start:start + size], moves[rel])
                    continue
                a, b = era[start:start + size], game[other[0]:other[0] + size]
                moved = [at for at in range(4, size - 3) if _moved(a, b, at)]
                stale += len(moved)
                # dialog lines: an entry that differs from the game's only by reference table values a few lines on
                fixed = bytearray(a)
                for at in moved:
                    fixed[at:at + 4] = b[at:at + 4]
                first, count = _refs(a)
                shifted = []
                for index in range(count):
                    at = first + 4 * index
                    x, y = struct.unpack_from("<I", fixed, at)[0], struct.unpack_from("<I", b, at)[0]
                    if x != y and x < 0x10000 and 1 <= y - x <= 4:
                        shifted.append(at)
                        fixed[at:at + 4] = b[at:at + 4]
                if shifted and bytes(fixed) == b:
                    lines += len(shifted)
                elif bytes(fixed) != b and rel in moves:
                    own += stale_numbers(a, moves[rel])
            # an entry head the game has one or two further on is a renumbering not made at all
            heads = sum(1 for number in mine if number not in its and 0x01000000 <= number < 0x02000000
                        and (number + 1 in its or number + 2 in its))
            if stale or heads or lines or own:
                problems += 1
                log(f"{rel}: {stale} NPC number(s) inside the code, {heads} entry head(s) and {lines} dialog line(s) "
                    f"differ from the game's by a renumbering; {own} old NPC number(s) in the era pack's own entries")
    log("Era NPC numbers: all era event files name the game's NPCs." if not problems else
        f"Era NPC numbers: {problems} file(s) do not match the game's numbers.")
    return problems


def main(argv):
    if len(argv) >= 4 and argv[1] == "make":
        make(argv[2], argv[3], argv[4] if len(argv) > 4 else os.path.join(KIT, "era_npc_shift_december.json"))
        return 0
    if len(argv) == 4 and argv[1] == "check":
        return 1 if check(argv[2], argv[3]) else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
