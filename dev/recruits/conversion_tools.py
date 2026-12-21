"""Squadmates V2 upgrade checks for world administrators.

The game automatically enlists a squadmate on its first call if it needs a character.
Existing V2 links are reused. There is no conversion switch or bulk undo.

  python dev\\recruits\\conversion_tools.py check
      Estimate name conflicts and roster capacity without writing to the world.
      The report assumes suffixes. The server can also let a bot give up its name.
      A listed link does not verify that its character still exists.
  python dev\\recruits\\conversion_tools.py backup
      Save a database dump and any legacy ownership file, merits sheet and wishes
      beside it. The database contains V2 ownership in squad_body.
  Add --kit <folder> for a different kit. Both commands need the database running.

Before upgrading, stop the game servers and keep a matched backup of the world
database, server files and launcher data. The backup command alone omits other
files such as squad_rulesets_data.lua. Test a full restore on a separate world.
A squad export or a recruit release cannot roll back an upgrade.
"""
import argparse
import os
import re
import sys

NAME_OK = re.compile(r"^[A-Za-z]{3,15}$")
BOT_ACCOUNTS = 21000000            # bot players' accounts start here (modules/custom/cpp/bots.cpp)
MAX_RECRUITS = 18                  # squad_recruits.lua R.MAX_OWNED
LETTERS = ("a", "o", "e", "i", "u")  # squad_recruits.lua R.NAME_LETTERS


def with_letter(name, letter):
    return (name[:14] if len(name) >= 15 else name) + letter


def report(chars, mates, recruits=None, linked=None):
    """chars: [(charid, accid, name)], mates: [(id, charid, slot, name, race)], recruits: {owner charid: how many
    recruited bot players it has with no squad row} (optional), linked: {squad_mate ids that are a recruit's row
    already} (optional; Squadmates V2: a recruited bot player has a row too). -> (lines, counts)"""
    recruits = recruits or {}
    linked = linked or set()
    names = {}
    for charid, accid, name in chars:
        names[str(name).lower()] = "a bot player" if int(accid) >= BOT_ACCOUNTS else "a character"
    owner_names = {int(charid): str(name) for charid, accid, name in chars}
    lines, counts = [], {"mates": 0, "plain": 0, "renamed": 0, "story": 0, "cannot": 0, "over": 0, "owners": 0, "already": 0}
    taken = dict(names)
    by_owner = {}
    for mate in sorted(mates, key=lambda m: (int(m[1]), int(m[2]))):
        by_owner.setdefault(int(mate[1]), []).append(mate)
    for owner, list_ in sorted(by_owner.items(), key=lambda kv: owner_names.get(kv[0], "").lower()):
        counts["owners"] += 1
        lines.append("%s (character %d): %d squad mate%s" % (owner_names.get(owner, "?"), owner, len(list_), "" if len(list_) == 1 else "s"))
        room = MAX_RECRUITS - int(recruits.get(owner, 0)) - sum(1 for m in list_ if int(m[0]) in linked)
        for mate_id, _charid, slot, name, race in list_:
            counts["mates"] += 1
            name = str(name)
            notes = []
            if int(mate_id) in linked:
                counts["already"] += 1
                lines.append("  slot %s %s: is a recruit already" % (slot, name))
                continue
            if room <= 0:
                counts["over"] += 1
                lines.append("  slot %s %s: stays a squad mate (its owner would have more than %d recruits)" % (slot, name, MAX_RECRUITS))
                continue
            if not NAME_OK.match(name):
                counts["cannot"] += 1
                lines.append("  slot %s %s: CANNOT become a recruit: a character's name is 3 to 15 letters. It stays a squad mate; rename it first." % (slot, name))
                continue
            room -= 1
            final = name
            if name.lower() in taken:
                final = next((with_letter(name, l) for l in LETTERS if with_letter(name, l).lower() not in taken), None)
                if final is None:
                    counts["cannot"] += 1
                    room += 1
                    lines.append("  slot %s %s: CANNOT become a recruit: its name and every form with a letter added are taken. It stays a squad mate." % (slot, name))
                    continue
                counts["renamed"] += 1
                notes.append("as %s: %s has the name %s" % (final, taken[name.lower()], name))
            else:
                counts["plain"] += 1
            taken[final.lower()] = "a recruit"
            if int(race or 0) == 0:
                counts["story"] += 1
                notes.append("it has a story character's look: as a recruit it is a Hume")
            lines.append("  slot %s %s: becomes a recruit when it is called%s" % (slot, name, " (" + "; ".join(notes) + ")" if notes else ""))
    return lines, counts


def summary(counts):
    out = ["", "%d squad mate%s of %d character%s." % (counts["mates"], "" if counts["mates"] == 1 else "s", counts["owners"],
                                                    "" if counts["owners"] == 1 else "s")]
    if counts.get("already"):
        out.append("  %d are recruits already" % counts["already"])
    out.append("  %d become recruits under their own name" % counts["plain"])
    if counts["renamed"]:
        out.append("  %d become recruits with a letter added to the name" % counts["renamed"])
    if counts["story"]:
        out.append("  %d of them have a story character's look and become Humes" % counts["story"])
    if counts["over"]:
        out.append("  %d stay squad mates (more than %d recruits for one character)" % (counts["over"], MAX_RECRUITS))
    if counts["cannot"]:
        out.append("  %d CANNOT become recruits as they are (see above)" % counts["cannot"])
    out.append("Nothing was changed.")
    return out


def _recruited_bots(server_dir):
    """{owner: how many recruited bot players (no squad mate behind them)} from the server's own state file.
    (off = 1 with no mate: a character set aside, squad_recruits.lua unlink; it is in nobody's list.)"""
    path = os.path.join(server_dir or "", "modules", "custom", "lua", "squad_recruits_state.lua")
    out = {}
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                found = re.search(r"owner\s*=\s*(\d+).*?\bmate\s*=\s*(\d+)", line)
                if found and int(found.group(1)) != 0 and int(found.group(2)) == 0 and not re.search(r"\boff\s*=\s*1\b", line):
                    out[int(found.group(1))] = out.get(int(found.group(1)), 0) + 1
    except OSError:
        pass
    return out


def recruits_from_table(cur):
    """(2026-12-11, Squadmates V2) from the table squad_body: ({owner: recruited bot players with no squad row},
    {squad_mate ids that are a recruit's row}). None when the world has no such table (an older map server)."""
    try:
        cur.execute("SELECT owner_charid, mate_id, set_aside FROM squad_body")
        rows = cur.fetchall()
    except Exception:
        return None
    no_row, linked = {}, set()
    for owner, mate_id, set_aside in rows:
        owner, mate_id = int(owner or 0), int(mate_id or 0)
        if owner == 0 or int(set_aside or 0) == 1:
            continue
        if mate_id == 0:
            no_row[owner] = no_row.get(owner, 0) + 1
        else:
            linked.add(mate_id)
    return no_row, linked


RECRUIT_FILES = ("squad_recruits_state.lua", "squad_recruit_merits_sheet.txt", "squad_recruit_merits_wishes.txt")


def copy_recruit_files(server_dir, backup_path):
    """(2026-12-11) The recruits' own files (who owns which recruit, the merits sheet and wishes; not in the database)
    copied beside a database backup, into <backup name without .sql.gz>-recruits. -> (that folder, the names copied)"""
    import shutil
    base = str(backup_path)
    for ext in (".gz", ".sql"):
        if base.endswith(ext):
            base = base[:-len(ext)]
    folder = base + "-recruits"
    source = os.path.join(server_dir or "", "modules", "custom", "lua")
    copied = []
    for name in RECRUIT_FILES:
        path = os.path.join(source, name)
        if os.path.isfile(path):
            os.makedirs(folder, exist_ok=True)
            shutil.copy2(path, os.path.join(folder, name))
            copied.append(name)
    return folder, copied


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=("check", "backup"))
    ap.add_argument("--kit", default=os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")))
    args = ap.parse_args(argv)
    sys.path.insert(0, args.kit)
    import launcher_core as core
    cfg = core.load_config(os.path.join(args.kit, "config.json"))
    if args.what == "backup":
        import launcher_world_keep as keep
        try:
            path = keep.backup_now(cfg, args.kit, kind="by-hand")
        except Exception as problem:
            print("No copy was made: %s" % problem)
            return 1
        print("Saved: %s" % path)
        try:
            folder, copied = copy_recruit_files(cfg.get("server_dir", ""), path)
        except OSError as problem:
            print("The recruits' own files were NOT copied (%s). Copy modules\\custom\\lua\\squad_recruit* by hand." % problem)
            return 1
        if copied:
            print("Recruits' own files (not in the database): %s" % folder)
        else:
            print("No separate recruit files were found. V2 links are stored in the database.")
        print("Keep this dump together with a full copy of the server files and launcher data for rollback.")
        return 0
    import launcher_squad as sq
    try:
        conn = sq.connect(cfg)
    except Exception as problem:
        print("The database could not be reached (%s). Is it running?" % problem)
        return 1
    try:
        cur = conn.cursor()
        cur.execute("SELECT charid, accid, charname FROM chars")
        chars = cur.fetchall()
        cur.execute("SELECT id, charid, slot, name, race FROM squad_mate")
        mates = cur.fetchall()
        table = recruits_from_table(cur)
    finally:
        conn.close()
    if table is None:
        print("Warning: squad_body was unavailable. Legacy file estimates may miss existing V2 links.")
        lines, counts = report(chars, mates, _recruited_bots(cfg.get("server_dir", "")))
    else:
        lines, counts = report(chars, mates, table[0], table[1])
    print("Estimate only. The game can resolve name conflicts differently. Links do not verify that characters exist.")
    print("\n".join(lines + summary(counts)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
