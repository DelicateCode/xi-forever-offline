"""Era event files and the November 2026 NPC renumbering (XI: Forever Offline, 2026-11-28).

The November 2026 game update moved the NPC numbers of five areas down by one (Lower Jeuno, Northern San d'Oria, Qufim
Island, West Ronfaure, Windurst Walls), and Phoenix moved the server's numbers with it (server commit 9cbad2c446c). The
era DAT pack (Phoenix's Era-DATs, last changed 2026-11-02) replaces those areas' event files and still has the old
numbers. The game finds an NPC's window by its number, so from the shift point on, an NPC opened the window of its
neighbour, or none: the Survival Guide in Northern San d'Oria could not open, the Ancestry Moogle in Windurst Walls
locked the game.

This renumbers the era event files the same way the server was renumbered (era_npc_shift.json: old -> new number per
area). Each entry starts with its NPC number; only those 4 bytes change, so nothing in the file moves and the size
stays the same. A file is changed only when its list of NPC numbers is exactly the era pack's (the shift is then
known to be missing); one already shifted, or from another version, is left alone. Run on the game folder and on the
kit's own Era-DATs copy (so the PLAY check that puts era files back finds them equal).

No GUI code. python launcher_era_shift.py <game folder> [<another folder> ...]   (prints what it did)
"""
import hashlib
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
# (2026-11-29, Decimation's launcher log: "No such file or directory: ...\_MEI...\era_npc_shift.json") in the packaged
# launcher this module runs from the exe's temporary folder; the table sits in the kit, next to the exe
if getattr(sys, "frozen", False):
    HERE = os.path.dirname(sys.executable)
DATA = os.path.join(HERE, "era_npc_shift.json")
# (2026-12-16) the December 2026 game update: 16 more era event files, renumbered only for a game on that update
DECEMBER = os.path.join(HERE, "era_npc_shift_december.json")


def _entries(data):
    """[(start, size)] of an event file's entries, or None when it is not one."""
    if len(data) < 8:
        return None
    count = struct.unpack_from("<I", data, 0)[0]
    if count == 0 or count > 5000 or 4 + 4 * count > len(data):
        return None
    sizes = struct.unpack_from("<%dI" % count, data, 4)
    if 4 + 4 * count + sum(sizes) != len(data):
        return None
    out, off = [], 4 + 4 * count
    for size in sizes:
        out.append((off, size))
        off += size
    return out


def _ids_hash(ids):
    return hashlib.sha256(",".join(str(i) for i in ids).encode()).hexdigest()


def load(path=DATA):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def december_game(kit=HERE, table=None):
    """True when this install's game is on the December 2026 update (FFXiMain.dll built on or after the table's
    min_build). The game folder is the one config.json names."""
    try:
        table = table or load(DECEMBER)
        with open(os.path.join(kit, "config.json"), encoding="utf-8-sig") as handle:
            game = json.load(handle).get("ffxi_client_dir", "")
        import launcher_game
        build = launcher_game.game_build(game) if game else None
        return build is not None and tuple(build) >= tuple(table.get("min_build", (9999,)))
    except (OSError, ValueError, ImportError):
        return False


def fix_folder(folder, data=None, log=print, december=None):
    """Shifts the era event files under `folder` (a game folder or an Era-DATs copy). Returns how many it changed.
    With the default table, the December 2026 renumbering follows when the game is on that update (`december`:
    True / False to say so, None to look)."""
    changed = 0
    if data is None:
        table = load(DECEMBER) if os.path.isfile(DECEMBER) else {"files": {}}
        # (2026-12-18) a file may also be in the state the first December table left it in (bad_ids, see _fix)
        later = {rel: (info.get("fixed_ids"), info.get("bad_ids")) for rel, info in table.get("files", {}).items()}
        changed += _fix(folder, load(), log, "the November game update", later)
        if table.get("files"):
            if december if december is not None else december_game(table=table):
                changed += _fix(folder, table, log, "the December game update")
        return changed
    return _fix(folder, data, log, "the November game update")


def _fix(folder, data, log, update, later=None):
    """`later`: {file: ids hash} of a later renumbering (December) that file may already have; left alone, unsaid."""
    changed = 0
    for rel, info in data.get("files", {}).items():
        path = os.path.join(folder, *rel.split("/"))
        if not os.path.isfile(path):
            continue
        with open(path, "rb") as handle:
            raw = handle.read()
        entries = _entries(raw)
        if entries is None:
            continue
        ids = [struct.unpack_from("<I", raw, start)[0] if size >= 4 else None for start, size in entries]
        state = _ids_hash(ids)
        if state == info.get("fixed_ids") or (later and state in (later.get(rel) or ())):
            continue                                   # already renumbered (by this table or a later one)
        # (2026-12-18, Discord Dexee and Hexblood: the Mog House lift in Ru'Lude Gardens opened nothing) The December
        # table of 2026-12-16 also renumbered each area's own entry (0x7FFFFFF0 and its neighbours: not NPC numbers,
        # the area's own events hang on them), so those events did not play in 14 areas. A file in that state
        # (bad_ids) gets those entries back (repair: wrong -> right); nothing else in it changes.
        if info.get("bad_ids") and state == info["bad_ids"] and info.get("repair"):
            back = {int(wrong): int(right) for wrong, right in info["repair"]}
            out = bytearray(raw)
            for (start, size), npc in zip(entries, ids):
                if npc in back:
                    struct.pack_into("<I", out, start, back[npc])
            check = [struct.unpack_from("<I", out, start)[0] if size >= 4 else None for start, size in entries]
            if _ids_hash(check) != info.get("fixed_ids") or len(set(check)) != len(check):
                log(f"Era NPC numbers: {rel} could not be put right; left as it is.")
                continue
            tmp = path + ".shift-tmp"
            with open(tmp, "wb") as handle:
                handle.write(out)
            os.replace(tmp, path)
            changed += 1
            log(f"Era NPC numbers: {info.get('zone', rel)} put right: the area's own events play again ({rel}).")
            continue
        if state != info.get("era_ids"):
            log(f"Era NPC numbers: {rel} is not the era pack's version this fix knows; left as it is.")
            continue
        mapping = {int(old): int(new) for old, new in info["ids"]}
        out = bytearray(raw)
        for (start, size), npc in zip(entries, ids):
            if npc in mapping:
                struct.pack_into("<I", out, start, mapping[npc])
        check = [struct.unpack_from("<I", out, start)[0] if size >= 4 else None for start, size in entries]
        if _ids_hash(check) != info.get("fixed_ids") or len(set(check)) != len(check):
            log(f"Era NPC numbers: {rel} did not come out as expected; left as it is.")
            continue
        tmp = path + ".shift-tmp"
        with open(tmp, "wb") as handle:
            handle.write(out)
        os.replace(tmp, path)
        changed += 1
        log(f"Era NPC numbers: {info.get('zone', rel)} matched to {update} ({rel}).")
    return changed


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 1
    total = 0
    for folder in argv[1:]:
        total += fix_folder(folder)
    print(f"{total} file(s) changed.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
