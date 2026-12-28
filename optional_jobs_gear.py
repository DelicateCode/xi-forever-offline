"""Optional jobs (Geomancer and Rune Fencer): their armour and weapons for the level 75 cap in the game's item files.

The server's side is modules/custom/sql/optional_jobs_gear.sql; both are made from one list (the server's
modules/custom/tools/gen_optional_jobs_gear.py, which also writes optional_jobs_gear.json here). Without this the 40
pieces have no name, icon or description in the game, and the 13 weapons still say level 99. It runs for every player,
whatever the two switches say: the entries are unused in a world that has the jobs switched off.

What it changes in the FINAL FANTASY XI folder (each record's original is kept once in backups\\optional-jobs-gear):
  * Armour: 40 empty armour slots (24348-24387 in ROM\\286\\73.DAT, and the Japanese ROM\\286\\72.DAT) get a name, a
    description, level and job, and the icon of the Seekers of Adoulin piece whose look they wear (Geomancy and Bagua for
    the Geomancer, Runeist and Futhark for the Rune Fencer). Those pieces stay exactly as they were.
  * Weapons: 13 in ROM\\118\\108.DAT (and the Japanese ROM\\0\\6.DAT): Beorc Sword (20776) and Dowser's Wand (21124) at
    level 40, the Filiae Bell at 70, and the two jobs' trial and relic weapons (Idris, Epeolatry) at 75. Each gets its
    level, job, damage and delay for this world, and (English) its new description.

    python optional_jobs_gear.py status | apply | restore [game folder]
"""
import hashlib
import json
import os
import re
import struct
import sys
from pathlib import Path

import forever_gear_records as gear
from weapons.client_items import atomic, writer_lock

KIT = os.path.dirname(os.path.abspath(__file__))
BACKUP = os.path.join(KIT, "backups", "optional-jobs-gear")
DATA = os.path.join(KIT, "optional_jobs_gear.json")
JOB_BIT = {"GEO": 1 << 21, "RUN": 1 << 22}            # the job's own number is its bit (WAR 1 ... RUN 22)
WEAPON_FILES = {"EN": "ROM/118/108.DAT", "JP": "ROM/0/6.DAT"}
WEAPON_FIRST, SIZE, ICON = 16384, 0x1400, 0x280
WIDTH = 34                                             # a description line in the item window


def load():
    with open(DATA, encoding="utf-8") as handle:
        return json.load(handle)


def game_words(words):
    """The list's words in the game's own short form: "DEF 13" -> "DEF:13", "MP +15" -> "MP+15"."""
    out = []
    for word in words:
        word = re.sub(r"^DEF (\d+)$", r"DEF:\1", word)
        out.append(re.sub(r"^(HP|MP|STR|DEX|VIT|AGI|INT|MND|CHR|Accuracy|Evasion|Enmity) \+", r"\1+", word))
    return out


def wrapped(words):
    """The values as the game writes them: several to a line, a new line when the next would not fit."""
    lines, line = [], ""
    for word in words:
        if line and len(line) + 1 + len(word) > WIDTH:
            lines.append(line)
            line = word
        else:
            line = (line + " " + word).strip()
    return "\n".join(lines + [line])


def text_block(base, entries):
    """The string table of an item record, to sit at `base` and end before the icon."""
    table, heads, start = bytearray(), [], 4 + 8 * len(entries)
    for kind, value in entries:
        heads.append((start + len(table), kind))
        if kind == 1:
            table += struct.pack("<I", value)
        else:
            raw = value.encode("latin-1") + b"\0"
            table += struct.pack("<I", 1) + bytes(24) + raw + bytes(-len(raw) % 4)
    blob = struct.pack("<I", len(entries)) + b"".join(struct.pack("<II", o, k) for o, k in heads) + bytes(table)
    if base + len(blob) > ICON:
        raise ValueError("texts too long for the item record")
    return blob.ljust(ICON - base, b"\0")


def read_texts(rec, base):
    """[(kind, value)] of a record's string table."""
    count, = struct.unpack_from("<I", rec, base)
    out = []
    for i in range(count):
        offset, kind = struct.unpack_from("<II", rec, base + 4 + 8 * i)
        start = base + offset
        if kind == 1:
            out.append((1, struct.unpack_from("<I", rec, start)[0]))
        else:
            out.append((0, rec[start + 28:rec.index(b"\0", start + 28)].decode("latin-1")))
    return out


# ------------------------------------------------------------------ armour
def armour_record(game, piece):
    """The decoded record of one piece: the donor's record with our id, level, job and texts."""
    rec = bytearray(gear.read_slot(Path(game) / gear.TABLES["EN"], piece["donor"]).translate(gear.DEC))
    if struct.unpack_from("<I", rec, 0)[0] != piece["donor"] or struct.unpack_from("<I", rec, ICON)[0] != 0x839:
        raise RuntimeError("the donor of %s is not where expected" % piece["name"])
    struct.pack_into("<I", rec, 0x00, piece["id"])
    struct.pack_into("<H", rec, 0x10, piece["level"])
    struct.pack_into("<I", rec, 0x18, JOB_BIT[piece["job"]])
    struct.pack_into("<H", rec, 0x2A, 0)                                   # no item level
    name = piece["name"]
    rec[gear.TEXT:ICON] = text_block(gear.TEXT, [(0, name), (1, 0), (0, name), (0, name), (0, wrapped(game_words(piece["text"])))])
    rec[ICON + 13:ICON + 21] = ("%05d   " % piece["id"]).encode("ascii")   # the icon carries its item's number
    return bytes(rec)


def apply_armour(game, data, restore=False):
    done = []
    for piece in data["armour"]:
        gear.JP_TEXT[piece["id"]] = (piece["name"], wrapped(game_words(piece["text"])))   # (the Japanese file gets the English words)
        if gear.ensure_records(game, piece["id"], piece["name"], BACKUP, None if restore else armour_record(game, piece), restore=restore):
            done.append(piece["name"])
    return done


# ------------------------------------------------------------------ weapons
def weapon_record(old, weapon, language):
    rec = bytearray(old)
    if struct.unpack_from("<I", rec, 0)[0] != weapon["id"]:
        raise RuntimeError("%s is not where expected" % weapon["name"])
    struct.pack_into("<H", rec, 0x10, weapon["level"])
    struct.pack_into("<I", rec, 0x18, JOB_BIT[weapon["job"]])
    struct.pack_into("<HHH", rec, 0x20, weapon["dmg"], weapon["delay"], weapon["dmg"] * 6000 // weapon["delay"])
    struct.pack_into("<H", rec, 0x36, 0)                                   # no item level
    if language == "EN":
        texts = read_texts(rec, 0x3C)
        if len(texts) != 5 or texts[0][1] != weapon["name"]:
            raise RuntimeError("the texts of %s are not as expected" % weapon["name"])
        texts[4] = (0, wrapped(weapon["text"]))
        rec[0x3C:ICON] = text_block(0x3C, texts)
    return bytes(rec)


def weapon_backup(game, language, item):
    key = hashlib.sha256(os.fsencode(os.path.normcase(str(Path(game).resolve())))).hexdigest()[:20]
    return Path(BACKUP) / "records" / key / ("%s-weapon-%d.bin" % (language, item))


def apply_weapons(game, data, restore=False):
    done = []
    with writer_lock(Path(game)):
        for language, rel in WEAPON_FILES.items():
            path = Path(game) / rel
            contents = path.read_bytes()
            changed = bytearray(contents)
            for weapon in data["weapons"]:
                pos = (weapon["id"] - WEAPON_FIRST) * SIZE
                old = contents[pos:pos + SIZE]
                saved = weapon_backup(game, language, weapon["id"])
                if restore:
                    if not saved.exists():
                        continue
                    new = saved.read_bytes()
                else:
                    new = weapon_record(old.translate(gear.DEC), weapon, language).translate(gear.ENC)
                    if new != old and not saved.exists():
                        atomic(saved, old, None)
                if len(new) != SIZE or int.from_bytes(new[:4].translate(gear.DEC), "little") != weapon["id"]:
                    raise ValueError("a damaged record for %s" % weapon["name"])
                if new != old:
                    changed[pos:pos + SIZE] = new
                    done.append("%s (%s)" % (weapon["name"], language))
            if bytes(changed) != contents:
                atomic(path, bytes(changed), hashlib.sha256(contents).hexdigest())
    return done


# ------------------------------------------------------------------ the game's spell list
# (2026-12-26) Four Geomancy spells are learned earlier and cost less here (Indi- and Geo-Frailty, Indi- and Geo-Malaise).
# The game lists a spell by its OWN copy of the level and shows its own MP: without this a level 75 Geomancer would not
# find Geo-Frailty or the Malaise spells in the magic list. The spell table is in ROM\118\114.DAT (launcher_client.py
# has how it is stored): the MP at byte 10, a job's level at 14 + 2 x its number, and once more four bytes on.
SPELL_DATA = os.path.join(KIT, "optional_jobs_spells.json")


def apply_spells(game, restore=False):
    """Writes the new level and MP (restore: the old ones). A spell that holds neither the old nor the new value is
    left as it is. Returns the names changed."""
    import launcher_client as lc
    with open(SPELL_DATA, encoding="utf-8") as handle:
        spells = json.load(handle)["spells"]
    path = Path(game).joinpath(*lc.SPELL_FILE)
    data = bytearray(path.read_bytes())
    table = lc._spell_table(data)
    if table is None:
        raise RuntimeError("the game's spell file is not the expected one")
    start, count = table
    changed = []
    for spell in spells:
        if spell["id"] >= count:
            continue
        at = start + spell["id"] * lc.SPELL_ENTRY
        entry = data[at:at + lc.SPELL_ENTRY]
        turn = lc._spell_turn(entry)
        if lc._turn_right(entry[0], turn) | (lc._turn_right(entry[1], turn) << 8) != spell["id"]:
            raise RuntimeError("the game's spell file is not the expected one")
        old_level, new_level = spell["level"][::-1] if restore else spell["level"]
        old_mp, new_mp = spell["mp"][::-1] if restore else spell["mp"]
        if old_mp >> 8 != new_mp >> 8:
            raise ValueError("%s: the MP's high byte would change (it is stored another way)" % spell["name"])
        fields = [(10, old_mp & 255, new_mp & 255)]
        fields += [(where, old_level, new_level) for where in (14 + 2 * spell["job"], 18 + 2 * spell["job"])]
        now = [lc._turn_right(entry[where], turn) for where, _old, _new in fields]
        if now == [new for _where, _old, new in fields]:
            continue                                                     # done already
        if now != [old for _where, old, _new in fields]:
            continue                                                     # not what we know: it stays as it is
        for where, _old, new in fields:
            data[at + where] = lc._turn_left(new, turn)
        changed.append(spell["name"])
    if changed:
        with writer_lock(Path(game)):
            atomic(path, bytes(data), hashlib.sha256(path.read_bytes()).hexdigest())
    return changed


def spell_status(game):
    import launcher_client as lc
    with open(SPELL_DATA, encoding="utf-8") as handle:
        spells = json.load(handle)["spells"]
    data = Path(game).joinpath(*lc.SPELL_FILE).read_bytes()
    start, _count = lc._spell_table(data)
    out = []
    for spell in spells:
        at = start + spell["id"] * lc.SPELL_ENTRY
        entry = data[at:at + lc.SPELL_ENTRY]
        turn = lc._spell_turn(entry)
        out.append("spell %d %s: level %d, MP %d" % (spell["id"], spell["name"], lc._turn_right(entry[14 + 2 * spell["job"]], turn),
                                                     lc._turn_right(entry[10], turn) | (entry[11] << 8)))
    return out


# ------------------------------------------------------------------ apply / status / restore
def apply(game, log=print, force=False):
    data = load()
    changed = apply_armour(game, data) + apply_weapons(game, data) + apply_spells(game)
    if changed:
        return "Optional jobs gear: updated %d item entries." % len(changed)


def restore(game):
    data = load()
    return ["restored " + name for name in apply_armour(game, data, restore=True) + apply_weapons(game, data, restore=True) + apply_spells(game, restore=True)]


def status(game):
    data, out = load(), []
    for piece in data["armour"]:
        gear.JP_TEXT[piece["id"]] = (piece["name"], wrapped(game_words(piece["text"])))
        out += gear.status(game, piece["id"], armour_record(game, piece))
    for language, rel in WEAPON_FILES.items():
        for weapon in data["weapons"]:
            with open(Path(game) / rel, "rb") as stream:
                stream.seek((weapon["id"] - WEAPON_FIRST) * SIZE)
                rec = stream.read(SIZE).translate(gear.DEC)
            out.append("%s weapon %d: level %d, DMG %d, delay %d" % ((language, weapon["id"]) + struct.unpack_from("<H", rec, 0x10) + struct.unpack_from("<HH", rec, 0x20)))
    return out + spell_status(game)


def main():
    import forever_beta_shirt as fbs
    action = sys.argv[1] if len(sys.argv) > 1 else "status"
    game = fbs.game_dir(sys.argv[2] if len(sys.argv) > 2 else None)
    if action == "apply":
        print(apply(game) or "Optional jobs gear: nothing to do.")
    elif action == "restore":
        print("\n".join(restore(game)) or "nothing to restore")
    else:
        print("\n".join(status(game)))


if __name__ == "__main__":
    main()