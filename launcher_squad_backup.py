"""Squad backup and restore (2026-11-24, Rennie's suggestion; the user: "yes to squad backups and restores").

One file (.xisquad, JSON) holds a character's roster, so it can be put back after a mistake, a reinstall or on
another character:
  * every mate: name, look, jobs and levels with their exp, gear for each job, and the items unlocked for the squad
    (the same squad tables a co-op passport carries, launcher_passport.SQUAD_TABLES);
  * the character variables that belong to a mate (SQUAD_<WHAT>_<mate id>[_<job>]: which Rule Set each job uses, the
    weapon skill choice, a picked look...). A mate gets a new number when it is restored, so these are renumbered;
  * medicine and juice still stored as counters on the owner;
  * each mate's personality sheet for squad chat (squad-chat/mates/<name>.json) and its own greetings.
V2 character links, inventories and Rule Set definitions are outside this file. For recovery, keep a full world
backup and its matching files with the game stopped.

Restoring REPLACES the character's squad (a backup of the squad as it was is made first, next to the file).
No GUI code.
"""
import json
import os
import re
import time

import launcher_passport as pp
import launcher_personality as pers
import launcher_squad as sq

FORMAT = "xifo-squad-backup"
VERSION = 2  # Older launchers would silently drop medicine and juice counters on restore.
SUFFIX = ".xisquad"
# SQUAD_RS_12_3, SQUAD_LOOK_12, SQUAD_WS_12_5 ... and (2026-12-02, Hasuko: a restored squad on a Randomized character
# rolled new level 1 jobs) the random squad's rolls, [HC]RSJobs<mate id>, RSFirst, RSLook, RSGrants, RSPrev, the same
# list a co-op passport carries (launcher_passport.MATE_VAR)
# (2026-12-03) the passport's own pattern, so both carry exactly the same settings (this one used SQUAD_[A-Z]+_, which
# missed names with an underscore inside)
MATE_VAR = pp.MATE_VAR
FATE_VAR = re.compile(r"^\[HC\]RS(?:Jobs|First|Look|Grants|Prev)(\d+)$")
MATE_VAR_LIKE = ("(varname LIKE 'SQUAD%' OR varname LIKE '[HC]RS%' "
                 "OR varname LIKE '[SqM]%' OR varname LIKE '[SqJ]%')")


def _mate_match(var):
    """A mate's own setting (SQUAD_<NAME>_<mate id>[_n]), never the character's food unlocks or saved blue magic builds
    (launcher_passport.NOT_MATE_VARS: their number is an item id or a build number)."""
    return pp._mate_match(str(var))


class SquadBackupError(Exception):
    pass


def _rows(cur, sql, params=()):
    cur.execute(sql, params)
    return cur.fetchall()


def _character(cur, charid):
    rows = _rows(cur, "SELECT charname FROM chars WHERE charid = ?", (charid,))
    if not rows:
        raise SquadBackupError("That character is not in this world.")
    return str(rows[0][0])


def backup(conn, kit, charid, greeting_user=None):
    """The character's squad as a dict (see the module text). Changes nothing."""
    cur = conn.cursor()
    try:
        name = _character(cur, charid)
        layout = pp.squad_layout(cur)
        if not layout:
            raise SquadBackupError("This world has no squad tables yet: press PLAY once, then try again.")
        squad = pp._read_squad(cur, layout, charid)
        ids = {int(r[squad["squad_mate"]["cols"].index("id")]) for r in squad["squad_mate"]["rows"]}
        names = [r[squad["squad_mate"]["cols"].index("name")] for r in squad["squad_mate"]["rows"]]
        variables = []
        for var, value in _rows(cur, "SELECT varname, value FROM char_vars WHERE charid = ? AND " + MATE_VAR_LIKE, (charid,)):
            m = _mate_match(var)
            if m and int(m.group(2)) in ids:
                variables.append([str(var), int(value)])
    finally:
        cur.close()
        try:
            conn.rollback()
        except Exception:
            pass
    sheets = {}
    for mate in names:
        sheet = pers.load_sheet(kit, mate)
        if sheet:
            sheets[mate] = sheet
    greetings = {}
    if greeting_user:
        user = sq.load_json(greeting_user)
        greetings = {mate: user[mate] for mate in names if isinstance(user.get(mate), dict)}
    return {"format": FORMAT, "version": VERSION, "made": int(time.time()), "character": name,
            "summary": pp.squad_summary(squad), "squad": squad, "vars": variables,
            "personalities": sheets, "greetings": greetings}


def save(path, data):
    if not path.lower().endswith(SUFFIX):
        path += SUFFIX
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(data, handle, indent=1, ensure_ascii=False)
    return path


def load(path):
    try:
        with open(path, encoding="utf-8-sig") as handle:
            data = json.load(handle)
    except (OSError, ValueError) as e:
        raise SquadBackupError(f"That file could not be read ({e}).")
    if not isinstance(data, dict) or data.get("format") != FORMAT or not isinstance(data.get("squad"), dict):
        raise SquadBackupError("That is not a squad backup.")
    if int(data.get("version") or 0) > VERSION:
        raise SquadBackupError("That backup was made by a newer launcher: update first.")
    return data


def describe(data):
    """One line per mate, for the confirm box."""
    lines = [f"{m['name']} ({m['job']} {m['level']})" for m in data.get("summary") or []]
    return ", ".join(lines) if lines else "no mates"


def _fate_by_id(cur, charid, ids):
    """{mate id: [(kind, value)]} of the random squad's rolls ([HC]RS<kind><id>) a character has for these mate ids."""
    out = {}
    if not ids:
        return out
    for var, value in _rows(cur, "SELECT varname, value FROM char_vars WHERE charid = ? AND varname LIKE '[HC]RS%'", (charid,)):
        m = FATE_VAR.match(str(var))
        if m and int(m.group(1)) in ids:
            kind = str(var)[len("[HC]RS"):-len(m.group(1))]
            out.setdefault(int(m.group(1)), []).append((kind, int(value)))
    return out


def restore(conn, kit, charid, data, greeting_user=None, report=None):
    """Replaces the character's squad with the backup's. Returns the names restored. The caller makes a backup of the
    squad as it is first (backup() + save()).

    (2026-12-03, Hasuko: a backup made before v0.4.9 has no random squad rolls in it, so every restored mate rolled new
    level 1 jobs and new looks) a mate the backup has no rolls for gets them from, in order: the character the backup
    was made of, if it is still in this world (its rolls for the mate's old number); else the mate of the same name the
    character has now. report (a dict, optional) gets "fate_from_backup", "fate_from_character", "fate_from_same_name"
    and "fate_missing": lists of mate names."""
    squad = data["squad"]
    cur = conn.cursor()
    try:
        owner = _character(cur, charid)
        if pp.in_game(cur, charid):
            raise SquadBackupError("That character is in the game right now. Log it out first.")
        layout = pp.squad_layout(cur)
        if not layout:
            raise SquadBackupError("This world has no squad tables yet: press PLAY once, then try again.")
        # the backup's columns must all exist here (an older backup may have fewer: those keep their defaults)
        for table, cols in layout.items():
            block = squad.get(table)
            if not isinstance(block, dict) or not isinstance(block.get("rows"), list):
                raise SquadBackupError("That backup is damaged.")
            missing = [c for c in block.get("cols", []) if c not in cols]
            if missing:
                raise SquadBackupError("That backup is from a newer version of the squad: update first.")
        try:
            conn.autocommit = False
        except Exception:
            pass
        old_ids = [int(r[0]) for r in _rows(cur, "SELECT id FROM squad_mate WHERE charid = ?", (charid,))]
        # (2026-12-03) the rolls to fall back on, read before anything is deleted
        cols = squad["squad_mate"]["cols"]
        backup_mates = [(int(r[cols.index("id")]), str(r[cols.index("name")])) for r in squad["squad_mate"]["rows"]]
        with_fate = set()
        for var, _value in data.get("vars") or []:
            m = FATE_VAR.match(str(var))
            if m:
                with_fate.add(int(m.group(1)))
        need = {mid for mid, _n in backup_mates if mid not in with_fate}
        source_fate = {}
        if need and data.get("character"):
            src = _rows(cur, "SELECT charid FROM chars WHERE charname = ?", (str(data["character"]),))
            if src:
                source_fate = _fate_by_id(cur, int(src[0][0]), need)
        here_names = {str(r[1]).lower(): int(r[0]) for r in _rows(cur, "SELECT id, name FROM squad_mate WHERE charid = ?", (charid,))}
        here_fate = _fate_by_id(cur, charid, set(here_names.values())) if need else {}
        # Version 1 never saved supply counters. Carry existing stock only when restoring the same owner
        # and the same mate id and name. A later snapshot with zero stock must restore zero.
        variables = list(data.get("vars") or [])
        legacy = int(data.get("version") or 1) < 2 and data.get("character") == owner
        same = {mid for mid, name in backup_mates if here_names.get(name.lower()) == mid} if legacy else set()
        for var, value in _rows(cur, "SELECT varname, value FROM char_vars WHERE charid = ? AND " + MATE_VAR_LIKE, (charid,)):
            m = _mate_match(var)
            if m and int(m.group(2)) in old_ids:
                if int(m.group(2)) in same and pp.SUPPLY_VAR.fullmatch(str(var)):
                    variables.append((var, value))
                cur.execute("DELETE FROM char_vars WHERE charid = ? AND varname = ?", (charid, var))
        # (2026-12-17) a backup with two mates of one name: both come back, the later one with a letter at its end
        squad, renamed = pp.single_squad_names(squad)
        mapping = pp._put_squad(cur, layout, charid, squad, keep_ids=False)
        for var, value in variables:
            m = _mate_match(var)
            if not m or int(m.group(2)) not in mapping:
                continue
            new = f"{m.group(1)}{mapping[int(m.group(2))]}{m.group(3)}"
            cur.execute("DELETE FROM char_vars WHERE charid = ? AND varname = ?", (charid, new))
            cur.execute("INSERT INTO char_vars (charid, varname, value) VALUES (?, ?, ?)", (charid, new, int(value)))
        found = {"fate_from_backup": [], "fate_from_character": [], "fate_from_same_name": [], "fate_missing": []}
        for old_id, name in backup_mates:
            if old_id not in mapping:
                continue
            if old_id in with_fate:
                found["fate_from_backup"].append(name)
                continue
            rolls, where = source_fate.get(old_id), "fate_from_character"
            if not rolls:
                rolls, where = here_fate.get(here_names.get(name.lower(), -1)), "fate_from_same_name"
            if not rolls:
                found["fate_missing"].append(name)
                continue
            for kind, value in rolls:
                new = "[HC]RS%s%d" % (kind, int(mapping[old_id]))
                cur.execute("DELETE FROM char_vars WHERE charid = ? AND varname = ?", (charid, new))
                cur.execute("INSERT INTO char_vars (charid, varname, value) VALUES (?, ?, ?)", (charid, new, int(value)))
            found[where].append(name)
        if report is not None:
            report.update(found)
            report["renamed"] = pp.renamed_note(renamed)
        conn.commit()
    except Exception:
        try:
            conn.rollback()
        except Exception:
            pass
        raise
    finally:
        cur.close()
    # (a renamed mate gets a copy of what the backup kept under the name it had: its personality, its greeting)
    sheets, greets = dict(data.get("personalities") or {}), dict(data.get("greetings") or {})
    for _slot, old, new in renamed:
        for kept in (sheets, greets):
            if old in kept:
                kept[new] = kept[old]
    for mate, sheet in sheets.items():
        if isinstance(sheet, dict):
            sheet = dict(sheet)
            sheet["name"] = mate
            try:
                pers.save_sheet(kit, sheet)
            except Exception:
                pass
    if greeting_user and greets:
        user = sq.load_json(greeting_user)
        for mate, row in greets.items():
            if isinstance(row, dict):
                user[mate] = row
        sq._write_json(greeting_user, user)
    if renamed:
        sloti, namei = cols.index("slot"), cols.index("name")
        return [str(r[namei]) for r in sorted(squad["squad_mate"]["rows"], key=lambda r: int(r[sloti]))]
    return [m["name"] for m in data.get("summary") or []]


def default_name(character):
    return f"{character}-squad-{time.strftime('%Y%m%d-%H%M%S')}{SUFFIX}"


AUTO_KEEP = 10


def auto_backup(conn, kit, greeting_user=None, keep=AUTO_KEEP, log=None):
    """(2026-11-28, AerynGunn lost his squads; the user: "yeah we should have a squad backup") After every game, while the
    database is still up: every character with squad mates gets a backup in backups/squads/auto/<name>/, only when the
    squad changed since its newest one. The newest `keep` stay per character. Returns how many files were written."""
    cur = conn.cursor()
    try:
        charids = [int(r[0]) for r in _rows(cur, "SELECT DISTINCT charid FROM squad_mate")]
    except Exception:
        return 0
    finally:
        cur.close()
        try:
            conn.rollback()
        except Exception:
            pass
    written = 0
    for charid in charids:
        try:
            data = backup(conn, kit, charid, greeting_user)
        except Exception:
            continue
        if not data.get("summary"):
            continue
        folder = os.path.join(kit, "backups", "squads", "auto", re.sub(r"[^A-Za-z0-9_-]", "_", data["character"]))
        os.makedirs(folder, exist_ok=True)
        old = sorted(f for f in os.listdir(folder) if f.lower().endswith(SUFFIX))
        same = False
        if old:
            try:
                last = load(os.path.join(folder, old[-1]))
                same = all(last.get(k) == json.loads(json.dumps(data.get(k), ensure_ascii=False))
                           for k in ("squad", "vars", "personalities", "greetings"))
            except Exception:
                same = False
        if same:
            continue
        save(os.path.join(folder, default_name(data["character"])), data)
        written += 1
        old = sorted(f for f in os.listdir(folder) if f.lower().endswith(SUFFIX))
        for name in old[:-keep] if keep > 0 else []:
            try:
                os.remove(os.path.join(folder, name))
            except OSError:
                pass
        if log:
            log(f"Squad backup for {data['character']}: {describe(data)}")
    return written
