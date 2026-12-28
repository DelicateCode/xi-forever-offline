"""Character cards (2026-11-25): PLAY shows a card per character on your account; picking one logs you straight in
(no character list), like the Hardcore menu's mode cards. No tkinter here; the window is launcher_charcards_gui.py.

How the log in is skipped: Ashita's stock autologin addon (atom0s; addons-src\\autologin is a copy, put into Ashita only
when Ashita has none) clicks through the game's menus to a character SLOT. For one launch the launcher puts a block at the
top of its start script:  /addon load autologin <slot>  and takes it out again at the next PLAY.

The slot is the character's place in the list the login server sends: your account's characters in charid order
(src/login/data_session.cpp, which says ORDER BY charid since 2026-11-25), the same joins and the same LIMIT as there.

The list is kept in charcards.json too, so the cards show before the world's database is running (a player install
starts its database at PLAY): it is read again whenever the database is up (the card screen, and the end of every game).

The picture uses the character creation portrait for that race and face. The path cards pair the mode shields
with the local Ventures landscapes. All art is rendered at the original card size.
"""
import json
import math
import os
import shutil
from functools import lru_cache

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = "charcards.json"
FACES = os.path.join(HERE, "assets", "faces")
FACE_FILES = {1: "Hm", 2: "Hf", 3: "Em", 4: "Ef", 5: "Tm", 6: "Tf", 7: "M", 8: "G"}   # as launcher_gui.FACE_FILES
FONT = os.path.join(HERE, "assets", "press", "fonts", "Galmuri11-Bold.ttf")
CARD = (232, 330)
BEGIN, END = "# xifo-autologin (written by PLAY's character cards: one launch only)", "# xifo-autologin end"

JOBS = ["WAR", "MNK", "WHM", "BLM", "RDM", "THF", "PLD", "DRK", "BST", "BRD", "RNG", "SAM", "NIN", "DRG", "SMN", "BLU",
        "COR", "PUP", "DNC", "SCH", "GEO", "RUN"]
NATIONS = {0: "sandoria", 1: "bastok", 2: "windurst"}
NATION_NAMES = {"sandoria": "San d'Oria", "bastok": "Bastok", "windurst": "Windurst"}
# card colours per nation: (top of the gradient, bottom, the name's colour, embers)
NATION_LOOK = {
    "sandoria": ((150, 40, 44), (26, 8, 10), (255, 226, 180), ("#ff8a6a", "#ffd890")),
    "bastok": ((52, 84, 150), (10, 16, 36), (214, 230, 255), ("#8cc0ff", "#e8f0ff")),
    "windurst": ((60, 124, 66), (10, 30, 14), (230, 255, 206), ("#a8f08c", "#fff6b0")),
}
HC_NAMES = {1: "IRON", 2: "STEEL", 3: "SILVER", 4: "RANDOM"}


# ------------------------------------------------------------------ the characters

def fetch(conn, login):
    """Your account's characters in slot order: [{slot, charid, name, race, face, nation, zone, mjob, mlvl, sjob, slvl,
    playtime, hc}]. login = config.json's game_user (the account PLAY logs in to)."""
    cur = conn.cursor()
    try:
        cur.execute("SELECT id, content_ids FROM accounts WHERE login = ?", (login,))
        row = cur.fetchone()
        if not row:
            return []
        accid, limit = int(row[0]), max(1, int(row[1] or 3))
        # the login server's own list (data_session.cpp): the same joins, order and limit, so the slots match
        cur.execute("SELECT c.charid, c.charname, c.nation, c.pos_zone, l.race, l.face, s.mjob, s.sjob, s.mlvl, s.slvl "
                    "FROM chars c INNER JOIN char_stats s USING(charid) INNER JOIN char_look l USING(charid) "
                    "INNER JOIN char_jobs j USING(charid) WHERE c.accid = ? ORDER BY c.charid LIMIT ?", (accid, limit))
        rows = cur.fetchall()
        out = []
        for slot, r in enumerate(rows):
            charid = int(r[0])
            out.append({"slot": slot, "charid": charid, "name": str(r[1]), "nation": int(r[2] or 0), "zone": int(r[3] or 0),
                        "race": int(r[4] or 1), "face": int(r[5] or 0), "mjob": int(r[6] or 1), "sjob": int(r[7] or 0),
                        "mlvl": int(r[8] or 1), "slvl": int(r[9] or 0)})
        for c in out:
            c["zone_name"] = _zone_name(cur, c["zone"])
            c["playtime"] = _one(cur, "SELECT playtime FROM chars WHERE charid = ?", (c["charid"],), 0)
            c["hc"] = _one(cur, "SELECT value FROM char_vars WHERE charid = ? AND varname = '[HC]Mode'", (c["charid"],), 0)
            # (2026-11-25) permadeath (Silver, or a Randomized character made with it) and whether it has fallen
            c["perma"] = c["hc"] == 3 or (c["hc"] == 4 and bool(_one(cur, "SELECT value FROM char_vars WHERE charid = ? "
                                                                          "AND varname = '[HC]Perma'", (c["charid"],), 0)))
            c["dead"] = _one(cur, "SELECT value FROM char_vars WHERE charid = ? AND varname = '[HC]Dead'", (c["charid"],), 0) \
                if c["perma"] else 0
            # (2026-12-18) Era+: an Era character at its own rates
            c["plus"] = c["hc"] == 6 and bool(_one(cur, "SELECT value FROM char_vars WHERE charid = ? "
                                                        "AND varname = '[HC]Plus'", (c["charid"],), 0))
        return out
    finally:
        cur.close()
        try:
            conn.rollback()
        except Exception:
            pass


def _one(cur, sql, args, default):
    try:
        cur.execute(sql, args)
        row = cur.fetchone()
        return int(row[0] or 0) if row else default
    except Exception:
        return default


def _zone_name(cur, zone):
    try:
        cur.execute("SELECT name FROM zone_settings WHERE zoneid = ?", (zone,))
        row = cur.fetchone()
        return str(row[0]).replace("_", " ").replace("-", " - ") if row and row[0] else ""
    except Exception:
        return ""


def load_cache(kit, login):
    try:
        with open(os.path.join(kit, CACHE), encoding="utf-8") as f:
            data = json.load(f)
        return [c for c in data.get(str(login).lower(), []) if isinstance(c, dict) and "slot" in c]
    except (OSError, ValueError, AttributeError):
        return []


def save_cache(kit, login, chars):
    path = os.path.join(kit, CACHE)
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            data = {}
    except (OSError, ValueError):
        data = {}
    data[str(login).lower()] = chars
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)
    os.replace(path + ".tmp", path)


def refresh(kit, cfg, connect):
    """Reads the characters from the database (connect() -> a connection) into the cache. Returns them, or None.
    (2026-11-25) The second window's account (game_user2, setup_dualbox.py) is read and cached too: load_second()."""
    login = cfg.get("game_user", "")
    if not login:
        return None
    conn = connect()
    try:
        chars = fetch(conn, login)
        second = cfg.get("game_user2", "")
        if second and second.lower() != login.lower():
            twos = fetch(conn, second)
            for c in twos:
                c["dualbox"] = True
            save_cache(kit, second, twos)
    finally:
        conn.close()
    try:                                                 # (2026-12-23) who was played: the Play page's own card
        who = just_played(load_cache(kit, login), chars)
        if who is not None:
            save_recent(kit, login, who)
    except Exception:
        pass
    save_cache(kit, login, chars)
    return chars


# (2026-12-23, Kenny Wong, Jaymz, Leith Valkyrian; the user: "a card with your most recent character") the character the
# Play page shows beside PLAY: the one a card logged in last, or whose play time grew since the last look at the database
# (one picked on the game's own screen). Without either (a new install of this): the one with the most hours.
RECENT = "charcards-recent.json"


def just_played(before, now):
    """The charid whose play time grew the most between two readings, or None."""
    old = {c.get("charid"): int(c.get("playtime") or 0) for c in before}
    grown = [(int(c.get("playtime") or 0) - old[c["charid"]], c["charid"]) for c in now if c.get("charid") in old]
    best = max(grown, default=(0, None))
    return best[1] if best[0] > 0 else None


def save_recent(kit, login, charid):
    path = os.path.join(kit, RECENT)
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            data = {}
    except (OSError, ValueError):
        data = {}
    data[str(login).lower()] = int(charid)
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(data, f)
    os.replace(path + ".tmp", path)


def recent(kit, login):
    """The most recent character from the saved list (never one that has fallen), or None when there is none."""
    chars = [c for c in load_cache(kit, login) if c.get("charid") and not (c.get("perma") and c.get("dead"))]
    if not chars:
        return None
    try:
        with open(os.path.join(kit, RECENT), encoding="utf-8") as f:
            charid = json.load(f).get(str(login).lower())
    except (OSError, ValueError, AttributeError):
        charid = None
    return next((c for c in chars if c["charid"] == charid), None) or max(chars, key=lambda c: int(c.get("playtime") or 0))


# (2026-12-04, the user: "when i drag a card i can change the order of characters") the order the cards are shown in.
# Only the screen's order: each card keeps its own slot (the game's charid order), so logging in is not touched.
ORDER = "charcards-order.json"


def load_order(kit, login):
    """The charids in the order the player put the cards in, or [] (charid order)."""
    try:
        with open(os.path.join(kit, ORDER), encoding="utf-8") as f:
            ids = json.load(f).get(str(login).lower(), [])
        return [int(i) for i in ids]
    except (OSError, ValueError, AttributeError, TypeError):
        return []


def save_order(kit, login, ids):
    path = os.path.join(kit, ORDER)
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            data = {}
    except (OSError, ValueError):
        data = {}
    data[str(login).lower()] = [int(i) for i in ids]
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)
    os.replace(path + ".tmp", path)


def in_order(chars, ids):
    """The characters in the player's order; ones not in it yet (new characters) after them, in charid order."""
    place = {charid: i for i, charid in enumerate(ids)}
    return sorted(chars, key=lambda c: (place.get(c.get("charid"), len(place)), c.get("slot", 0)))


def moved(ids, charid, before):
    """ids with charid taken out and put in front of before (None: at the end)."""
    out = [i for i in ids if i != charid]
    out.insert(out.index(before) if before in out else len(out), charid)
    return out


def load_second(kit, cfg):
    """The second window's characters (dualbox cards), from the cache; [] when there is no second window."""
    second = cfg.get("game_user2", "")
    if not second or second.lower() == str(cfg.get("game_user", "")).lower():
        return []
    out = load_cache(kit, second)
    for c in out:
        c["dualbox"] = True
    return out


def save_config_value(kit, key, value):
    """One value in config.json (as launcher_gui.save_config_value)."""
    path = os.path.join(kit, "config.json")
    with open(path, encoding="utf-8-sig") as f:
        cfg = json.load(f)
    cfg[key] = value
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)


def job_line(c):
    main = JOBS[c["mjob"] - 1] if 1 <= c.get("mjob", 0) <= len(JOBS) else "?"
    line = f"{main} {c.get('mlvl', 1)}"
    if c.get("sjob") and 1 <= c["sjob"] <= len(JOBS) and c.get("slvl"):
        line += f" / {JOBS[c['sjob'] - 1]} {c['slvl']}"
    return line


def played(seconds):
    h = int(seconds or 0) // 3600
    return f"{h} h played" if h else "new"


# ------------------------------------------------------------------ the autologin block in the start script

def set_autologin(script_path, slot):
    """Puts (slot = 0..15) or takes out (slot = None) the one-launch autologin block at the top of the start script.
    It goes right after "/load addons" (the /addon command needs it), before any /wait, so it is set up before the log in."""
    try:
        with open(script_path, encoding="utf-8-sig") as f:
            lines = f.read().splitlines()
    except OSError:
        return False
    kept, inside = [], False
    for line in lines:
        if line.strip() == BEGIN:
            inside = True
            continue
        if inside:
            if line.strip() == END:
                inside = False
            continue
        kept.append(line)
    if slot is not None:
        # (2026-11-25, the user: "it doesn't skip the login") /addon only exists once Ashita's add-on loader is up, so the
        # block goes right after "/load addons" (still before any /wait); a script without that line gets it in the block
        block = [BEGIN, f"/addon load autologin {int(slot)}", END]
        at = next((i for i, l in enumerate(kept) if l.strip().lower() == "/load addons"), None)
        if at is None:
            kept = [BEGIN, "/load addons", f"/addon load autologin {int(slot)}", END] + kept
        else:
            kept = kept[:at + 1] + block + kept[at + 1:]
    with open(script_path, "w", encoding="utf-8", newline="\r\n") as f:
        f.write("\n".join(kept).rstrip("\n") + "\n")
    return True


def ensure_addon(kit, ashita_dir):
    """Ashita's autologin addon, copied from the kit only when this Ashita has none (a newer stock one is kept)."""
    if not ashita_dir:
        return False
    dest = os.path.join(ashita_dir, "addons", "autologin")
    if os.path.isfile(os.path.join(dest, "autologin.lua")):
        return True
    src = os.path.join(kit, "addons-src", "autologin")
    if not os.path.isfile(os.path.join(src, "autologin.lua")):
        return False
    shutil.copytree(src, dest, dirs_exist_ok=True)
    return True


# ------------------------------------------------------------------ the pictures

def face_path(c):
    """assets\\faces\\<race><1-8><a|b>.jpg for this character (game face 0..15 = 1A, 1B, ... 8B)."""
    face = max(0, min(15, int(c.get("face", 0))))
    return os.path.join(FACES, f"{FACE_FILES.get(int(c.get('race', 1)), 'Hm')}{face // 2 + 1}{'ab'[face % 2]}.jpg")


# ------------------------------------------------------------------ the looks: every launcher theme, every kind of character
# kind: "regular", "iron", "steel", "silver", "random" (the Hardcore modes, [HC]Mode 1-4) or "dualbox" (the second window)
# (2026-12-14, Era mode step P1) "era" = [HC]Mode 6. Its shield is
# hc_icon_era.png (art-src\scripts\mode_marks_art.py --atlas) and its border the shield's bronze (set under METALS).
KINDS = ("regular", "iron", "steel", "silver", "random", "era", "dualbox")
HC_KEYS = {1: "iron", 2: "steel", 3: "silver", 4: "random", 6: "era"}
KIND_LABEL = {"regular": "", "iron": "IRON", "steel": "STEEL", "silver": "SILVER", "random": "RANDOMIZED", "dualbox": "2ND WINDOW",
              "era": "ERA"}
# each look's border colours per kind: (light, dark, accent for the name and the sparks)
METALS = {
    "playoffline": {
        "regular": ((213, 244, 255), (53, 92, 123), (133, 204, 233)),
        "iron": ((224, 225, 227), (68, 79, 88), (162, 180, 192)),
        "steel": ((201, 227, 245), (46, 70, 102), (139, 184, 216)),
        "silver": ((246, 249, 255), (91, 106, 133), (203, 215, 235)),
        "random": ((232, 208, 255), (79, 62, 113), (199, 165, 225)),
        "dualbox": ((185, 248, 236), (44, 91, 94), (129, 219, 207)),
    },
    "classic": {"regular": ((250, 226, 150), (176, 128, 46), (255, 226, 160)), "iron": ((206, 210, 220), (92, 96, 108), (214, 218, 228)),
                "steel": ((176, 210, 250), (52, 90, 150), (180, 214, 255)), "silver": ((250, 250, 255), (170, 172, 186), (255, 120, 100)),
                "random": ((226, 196, 255), (120, 70, 190), (230, 200, 255)), "dualbox": ((150, 240, 226), (30, 140, 136), (160, 250, 236))},
    "chronicle": {"regular": ((236, 196, 110), (128, 82, 30), (120, 30, 22)), "iron": ((176, 172, 166), (70, 66, 62), (60, 58, 56)),
                  "steel": ((150, 178, 206), (52, 74, 110), (40, 66, 110)), "silver": ((236, 232, 226), (150, 140, 130), (150, 20, 20)),
                  "random": ((206, 170, 230), (100, 56, 130), (96, 40, 130)), "dualbox": ((140, 206, 190), (40, 110, 100), (30, 100, 90))},
    "aero": {"regular": ((230, 246, 255), (60, 150, 220), (10, 90, 170)), "iron": ((236, 238, 242), (110, 116, 128), (60, 66, 80)),
             "steel": ((214, 236, 255), (40, 110, 200), (20, 70, 150)), "silver": ((255, 255, 255), (196, 70, 80), (180, 30, 50)),
             "random": ((244, 226, 255), (150, 90, 220), (110, 50, 180)), "dualbox": ((220, 255, 250), (20, 170, 160), (0, 120, 110))},
    "vaporwave": {"regular": ((255, 140, 220), (255, 92, 203), (255, 120, 220)), "iron": ((200, 220, 240), (120, 150, 190), (200, 230, 255)),
                  "steel": ((120, 220, 255), (40, 140, 255), (110, 220, 255)), "silver": ((255, 250, 255), (255, 70, 110), (255, 90, 120)),
                  "random": ((210, 150, 255), (150, 70, 255), (220, 160, 255)), "dualbox": ((120, 255, 230), (0, 220, 200), (120, 255, 230))},
    "windurst": {"regular": ((246, 214, 120), (52, 118, 62), (40, 96, 50)), "iron": ((206, 204, 190), (96, 100, 84), (70, 76, 60)),
                 "steel": ((170, 210, 236), (48, 96, 140), (36, 80, 120)), "silver": ((250, 246, 230), (150, 46, 40), (150, 46, 40)),
                 "random": ((220, 196, 246), (110, 76, 160), (100, 60, 150)), "dualbox": ((180, 236, 170), (40, 130, 70), (30, 110, 60))},
    "8bit": {"regular": ((252, 252, 252), (188, 188, 188), (252, 208, 64)), "iron": ((188, 188, 188), (116, 116, 116), (252, 252, 252)),
             "steel": ((60, 188, 252), (0, 88, 248), (164, 228, 252)), "silver": ((252, 252, 252), (228, 0, 88), (252, 160, 68)),
             "random": ((216, 120, 248), (104, 68, 252), (248, 184, 248)), "dualbox": ((88, 248, 152), (0, 168, 68), (184, 248, 184))},
    "vows": {"regular": ((246, 222, 150), (122, 26, 44), (214, 170, 84)), "iron": ((226, 222, 214), (96, 86, 86), (150, 140, 136)),
             "steel": ((196, 214, 236), (60, 84, 126), (120, 150, 196)), "silver": ((252, 248, 242), (58, 22, 40), (214, 92, 110)),
             "random": ((232, 206, 240), (110, 70, 120), (196, 150, 210)), "dualbox": ((246, 216, 214), (214, 92, 110), (252, 226, 150))},
    "plume": {"regular": ((255, 214, 90), (156, 96, 50), (255, 200, 60)), "iron": ((226, 222, 210), (96, 90, 80), (150, 140, 120)),
              "steel": ((176, 210, 240), (52, 96, 150), (120, 170, 220)), "silver": ((252, 248, 236), (78, 48, 30), (236, 176, 52)),
              "random": ((220, 236, 200), (70, 120, 60), (170, 210, 140)), "dualbox": ((168, 216, 240), (58, 132, 204), (255, 204, 60))},
}
METALS["starlight"] = dict(METALS["classic"], regular=((255, 241, 192), (175, 116, 46), (255, 211, 115)))
METALS["valkurm"] = dict(METALS["classic"], regular=((255, 243, 199), (144, 100, 47), (255, 218, 146)),
                         dualbox=((178, 245, 226), (34, 123, 135), (121, 231, 220)))
METALS["vsr_remix"] = dict(METALS["vaporwave"], regular=((255, 153, 222), (177, 76, 255), (45, 222, 240)))
# (2026-12-15) Era: the bronze of its shield in every look (the 8-bit look's from its own palette)
for _name, _look in METALS.items():
    _look.setdefault("era", ((248, 184, 0), (172, 124, 0), (252, 224, 168)) if _name == "8bit"
                     else ((236, 196, 112), (126, 74, 30), (250, 210, 120)))
# each look's colours round the picture: card top, card bottom, the panel under the name, the small text
LOOK_PANELS = {
    "valkurm": ((22, 69, 83), (8, 31, 41), (16, 51, 62, 250), (207, 234, 229)),
    "playoffline": ((75, 113, 145), (31, 56, 78), (28, 51, 72, 242), (212, 232, 246)),
    "classic": ((36, 51, 88), (8, 11, 26), (10, 16, 37, 250), (235, 232, 214)),
    "starlight": ((32, 54, 96), (7, 14, 38), (11, 20, 46, 250), (228, 239, 255)),
    "vsr_remix": ((56, 14, 89), (13, 7, 22), (23, 13, 38, 250), (243, 236, 255)),
    "chronicle": ((60, 38, 22), (30, 18, 10), (236, 222, 186, 240), (80, 56, 34)),
    "aero": ((210, 236, 250), (150, 200, 236), (240, 250, 255, 225), (30, 70, 110)),
    "vaporwave": ((40, 14, 70), (14, 6, 30), (20, 8, 44, 215), (240, 200, 255)),
    "windurst": ((70, 120, 70), (24, 50, 30), (250, 242, 214, 238), (40, 70, 40)),
    "8bit": ((20, 28, 140), (6, 8, 28), (20, 28, 140, 255), (252, 252, 252)),
    "vows": ((122, 26, 44), (58, 14, 26), (250, 242, 228, 240), (96, 20, 36)),
    "plume": ((58, 132, 204), (16, 40, 64), (246, 222, 180, 240), (78, 48, 22)),
}


def look_key():
    """The launcher's look now: "classic" (its own), "chronicle", "aero", "vaporwave", "8bit" or "windurst" (launcher_theme.worn)."""
    try:
        import launcher_theme
        key = launcher_theme.worn() or ""
    except Exception:
        key = ""
    key = key.split("__")[0].lower()
    return key if key in METALS else "classic"


def kind_of(c):
    if c.get("dualbox"):
        return "dualbox"
    return HC_KEYS.get(int(c.get("hc") or 0), "regular")


@lru_cache(maxsize=64)
def _font(size, look="8bit"):
    from PIL import ImageFont
    windows = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
    if look in ("starlight", "plume", "windurst", "vows", "valkurm"):
        look = "classic"
    elif look == "vsr_remix":
        look = "vaporwave"
    wanted = {"body": ["seguisb.ttf", "DejaVuSans.ttf"],
              "playoffline": ["tahomabd.ttf", "DejaVuSans-Bold.ttf"],
              "classic": ["georgiab.ttf", "Caladea-Bold.ttf", "DejaVuSerif-Bold.ttf"],
              "chronicle": ["georgiab.ttf", "Caladea-Bold.ttf", "DejaVuSerif-Bold.ttf"],
              "aero": ["segoeuib.ttf", "DejaVuSans-Bold.ttf"],
              "vaporwave": ["ariblk.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"]}.get(look, [])
    for name in wanted:
        for folder in (windows, "/usr/share/fonts/truetype/crosextra", "/usr/share/fonts/truetype/dejavu"):
            try:
                return ImageFont.truetype(os.path.join(folder, name), size)
            except OSError:
                continue
    try:
        return ImageFont.truetype(FONT, 11 * max(1, round(size / 11)))   # Galmuri: crisp at 11, 22, 33
    except OSError:
        return ImageFont.load_default()


def _mix(a, b, t):
    return tuple(int(a[k] * (1 - t) + b[k] * t) for k in range(3))


def _icon(kind, look, size, perma=False):
    """The Hardcore mode's shield (assets\\ui\\hc_icon_<mode>.png), or the second window's "2" badge. perma: a Randomized
    character with permadeath has its own shield (hc_icon_random_perma.png, art-src\\scripts\\mode_marks_art.py)."""
    from PIL import Image, ImageDraw
    if kind in ("iron", "steel", "silver", "random", "era"):
        file = "hc_icon_random_perma.png" if (perma and kind == "random") else f"hc_icon_{kind}.png"
        if perma and kind == "era":                              # (2026-12-18) Era+: its own shield
            file = "hc_icon_era_plus.png"
        try:
            im = Image.open(os.path.join(HERE, "assets", "ui", file)).convert("RGBA")
            im = im.resize((size, size), Image.LANCZOS if look != "8bit" else Image.NEAREST)
            if look == "8bit":                                   # chunky: down to a few pixels and back
                im = im.resize((size // 3, size // 3), Image.BOX).resize((size, size), Image.NEAREST)
            return im
        except OSError:
            return None
    if kind == "dualbox":
        light, dark, accent = METALS[look]["dualbox"]
        im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        if look == "8bit":
            d.rectangle([2, 2, size - 3, size - 3], fill=(0, 0, 0), outline=light, width=3)
        else:
            d.ellipse([1, 1, size - 2, size - 2], fill=dark, outline=(16, 12, 8), width=2)
            d.ellipse([5, 5, size - 6, size - 6], outline=light, width=2)
        _text(d, (size // 2, size // 2 + 1), "2", _font(int(size * 0.55), look), (255, 255, 255), shadow=(0, 0, 0))
        return im
    return None


def _photo_for(look, photo):
    """The portrait as each look wants it: as it is, warmer (Chronicle), neon duotone (Vaporwave), chunky pixels (8-Bit)."""
    from PIL import Image, ImageEnhance, ImageOps
    if look == "8bit":
        small = photo.convert("RGB").resize((photo.width // 4, photo.height // 4), Image.BOX)
        small = small.quantize(colors=24, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).convert("RGBA")
        out = small.resize(photo.size, Image.NEAREST)
        out.putalpha(photo.split()[3])
        return out
    if look in ("vaporwave", "vsr_remix"):
        grey = ImageOps.grayscale(photo.convert("RGB"))
        tone = ImageOps.colorize(grey, (40, 10, 90), (255, 150, 230), mid=(150, 60, 200)).convert("RGBA")
        out = Image.blend(photo.convert("RGBA"), tone, 0.55)
        out.putalpha(photo.split()[3])
        return out
    if look == "chronicle":
        out = ImageEnhance.Color(photo).enhance(0.8)
        warm = Image.new("RGBA", photo.size, (120, 80, 30, 0))
        warm.putalpha(photo.split()[3].point(lambda v: int(v * 0.18)))
        out.alpha_composite(warm)
        return out
    return photo


def _border(card, look, kind, lit):
    """Each look's border, in the colours of the kind of character. Dualbox: two lines (twin borders)."""
    from PIL import Image, ImageDraw, ImageFilter
    w, h = card.size
    light, dark, accent = METALS[look][kind]
    if lit:
        light, dark = _mix(light, (255, 255, 255), 0.35), _mix(dark, light, 0.35)
    d = ImageDraw.Draw(card)
    twin = kind == "dualbox"
    if look == "8bit":                                           # chunky pixels, notched corners, no smoothing
        for i, col in enumerate((0, light, light, dark, 0)):
            c = (0, 0, 0) if col == 0 else col
            d.rectangle([i * 2, i * 2, w - 1 - i * 2, h - 1 - i * 2], outline=c, width=2)
        for x0, y0 in ((0, 0), (w - 8, 0), (0, h - 8), (w - 8, h - 8)):
            d.rectangle([x0, y0, x0 + 7, y0 + 7], fill=(0, 0, 0, 0))
        for x0, y0 in ((4, 4), (w - 8, 4), (4, h - 8), (w - 8, h - 8)):   # a pixel step inside each notch
            d.rectangle([x0, y0, x0 + 3, y0 + 3], fill=light)
        if twin:
            d.rectangle([14, 14, w - 15, h - 15], outline=light, width=2)
        return card
    if look in ("vaporwave", "vsr_remix"):                         # neon tubes: a blurred glow and a bright core
        glow = Image.new("RGBA", card.size, (0, 0, 0, 0))
        g = ImageDraw.Draw(glow)
        lines = [3] + ([12] if twin else [])
        for inset in lines:
            g.rounded_rectangle([inset, inset, w - 1 - inset, h - 1 - inset], radius=10, outline=dark + (255,), width=4)
        card.alpha_composite(glow.filter(ImageFilter.GaussianBlur(5 if lit else 3)))
        for inset in lines:
            d.rounded_rectangle([inset, inset, w - 1 - inset, h - 1 - inset], radius=10, outline=light, width=2)
        return card
    if look in ("aero", "playoffline"):                          # glass: rounded, glossy top, soft blue rim
        for i in range(4):
            t = i / 3
            d.rounded_rectangle([i, i, w - 1 - i, h - 1 - i], radius=14 - i, outline=_mix(light, dark, t), width=1)
        gloss = Image.new("RGBA", card.size, (0, 0, 0, 0))               # a shine along the top of the rim only
        ImageDraw.Draw(gloss).rounded_rectangle([5, 5, w - 6, h - 6], radius=11, outline=(255, 255, 255, 150), width=2)
        ImageDraw.Draw(gloss).rectangle([0, h // 3, w, h], fill=(0, 0, 0, 0))
        card.alpha_composite(gloss)
        if twin:
            d.rounded_rectangle([10, 10, w - 11, h - 11], radius=9, outline=dark, width=2)
        return card
    if look == "chronicle":                                      # a bookplate: wood, a metal band, notched corners
        d.rectangle([0, 0, w - 1, h - 1], outline=(40, 22, 10), width=4)
        for i in range(3):
            d.rectangle([4 + i, 4 + i, w - 5 - i, h - 5 - i], outline=_mix(light, dark, i / 2))
        d.rectangle([7, 7, w - 8, h - 8], outline=(40, 22, 10))
        for cx, cy in ((0, 0), (w, 0), (0, h), (w, h)):
            d.ellipse([cx - 14, cy - 14, cx + 14, cy + 14], fill=(0, 0, 0, 0))
            d.arc([cx - 16, cy - 16, cx + 16, cy + 16], 0, 360, fill=light, width=3)
        if twin:
            d.rectangle([12, 12, w - 13, h - 13], outline=dark, width=2)
        return card
    # classic: the Hardcore cards' frame (ink, a metal band, ink) and a small diamond top and bottom
    d.rectangle([0, 0, w - 1, h - 1], outline=(16, 12, 8))
    for i in range(3):
        d.rectangle([1 + i, 1 + i, w - 2 - i, h - 2 - i], outline=_mix(light, dark, i / 2))
    d.rectangle([4, 4, w - 5, h - 5], outline=(16, 12, 8))
    if twin:
        d.rectangle([9, 9, w - 10, h - 10], outline=(16, 12, 8))
        d.rectangle([10, 10, w - 11, h - 11], outline=light, width=2)
        d.rectangle([12, 12, w - 13, h - 13], outline=(16, 12, 8))
    for y in (2, h - 3):
        d.polygon([(w // 2, y - 4), (w // 2 + 5, y), (w // 2, y + 4), (w // 2 - 5, y)], fill=light, outline=(16, 12, 8))
    return card


def _text(d, xy, s, f, fill, anchor="mm", shadow=(0, 0, 0)):
    x, y = xy
    if shadow:
        for dx, dy in ((1, 1), (2, 2)):
            d.text((x + dx, y + dy), s, font=f, fill=shadow, anchor=anchor)
    d.text((x, y), s, font=f, fill=fill, anchor=anchor)


# A compass over a view of Vana'diel. The landscape and the seal are separate
# so Tk can float the seal without repainting a card on every frame.
CROWN = (CARD[0] // 2, 106)
SCENES = {
    "create": ("ronfaure", 0.44),
    "regular": ("latheine", 0.64),
    "hardcore": ("krt", 0.49),
    "iron": ("ifrits", 0.42),
    "steel": ("garlaige", 0.46),
    "silver": ("caedarva", 0.58),
    "random": ("crawlers", 0.57),
    "era": ("konschtat", 0.30),
    "dualbox": ("qufim", 0.62),
    "one": ("sarutabaruta", 0.55),
    "skull": ("zhayolm", 0.46),
    "dice": ("aydeewa", 0.5),
}
AURAS = {
    "regular": (74, 207, 255),
    "iron": (255, 149, 61),
    "steel": (80, 171, 255),
    "silver": (255, 57, 73),
    "random": (198, 104, 255),
    "era": (255, 184, 72),
    "dualbox": (65, 234, 195),
}


@lru_cache(maxsize=16)
def _landscape(scene):
    """Use the Ventures backgrounds. A minimal install still gets a coloured sky and the compass."""
    from PIL import Image, ImageOps

    name, x = SCENES[scene]
    try:
        with Image.open(os.path.join(HERE, "addons-src", "venture", "assets", "bg", name + ".png")) as im:
            return ImageOps.fit(im.convert("RGB"), (CARD[0], 214), Image.LANCZOS, centering=(x, 0.5))
    except OSError:
        return None


def _line(card, y, text, size, colour, look, *, body=False, room=192):
    """Size to the actual font (including the pixel font and translated zone names)."""
    from PIL import ImageDraw

    d = ImageDraw.Draw(card)
    face = "body" if body and look != "8bit" else look
    font = _font(size, face)
    while size > 11 and d.textlength(text, font=font) > room:
        size -= 1
        font = _font(size, face)
    if d.textlength(text, font=font) > room:
        while text and d.textlength(text + "...", font=font) > room:
            text = text[:-1]
        text = text.rstrip() + "..."
    shadow = None if sum(colour) < 390 else (6, 9, 21)
    _text(d, (CARD[0] // 2, y), text, font, colour, shadow=shadow)


def _gem(d, x, y, r, light, dark):
    d.polygon([(x, y - r), (x + r, y), (x, y + r), (x - r, y)], fill=dark, outline=light)
    if 4 <= r <= 16:
        d.line((x - r + 2, y, x, y - r + 2, x + 1, y), fill=light)


def _frame(card, look, kind, lit):
    """Metal corner inlays and a small jewel at the foot of each card."""
    from PIL import ImageDraw

    card = _border(card, look, kind, lit)
    if look == "8bit":
        return card
    d = ImageDraw.Draw(card)
    w, h = CARD
    light, dark, _ = METALS[look][kind]
    if lit:
        light = _mix(light, (255, 255, 255), 0.6)
    edge = 15 if kind == "dualbox" else 10 if look == "chronicle" else 8
    for x, sx in ((edge, 1), (w - 1 - edge, -1)):
        for y, sy in ((edge, 1), (h - 1 - edge, -1)):
            for i, colour in ((0, dark), (1, light)):
                points = [(x + sx * (a + i), y + sy * (b + i)) for a, b in ((0, 35), (0, 10), (10, 0), (35, 0))]
                d.line(points, fill=colour)
            _gem(d, x + sx * 6, y + sy * 6, 4, light, dark)
    if kind == "dualbox":
        return card  # the second rim occupies the space at the foot
    for side in (-1, 1):
        d.line((116 + side * 8, 316, 116 + side * 38, 316), fill=_mix(light, dark, 0.5))
        _gem(d, 116 + side * 41, 316, 2, light, dark)
    _gem(d, 116, 316, 5, light, dark)
    return card


def _plate(card, look, kind, lit, y, label=""):
    """The divider sits between the illustration and the text on a tinted menu panel."""
    from PIL import ImageDraw

    w, h = CARD
    light, dark, accent = METALS[look][kind]
    _, _, panel, small = LOOK_PANELS[look]
    paper = sum(panel[:3]) > 510
    tone = panel[:3] if paper else _mix(panel, dark, 0.15)
    d = ImageDraw.Draw(card)
    for i in range(y, h):
        d.line((0, i, w, i), fill=_mix(tone, panel, (i - y) / (h - y)))
    d.line((7, y, w - 8, y), fill=dark, width=3)
    d.line((7, y + 1, w - 8, y + 1), fill=light)
    d.line((10, y + 5, w - 11, y + 5), fill=_mix(tone, dark, 0.5))
    if label:
        half = 16 + int(d.textlength(label, font=_font(12, "8bit" if look == "8bit" else "body")) / 2)
        fill = (101, 16, 29) if "PERMA" in label or kind == "silver" else _mix((9, 14, 31), dark, 0.47)
        points = [
            (116 + sign * a, y + 1 + b * sign) for sign in (1, -1) for a, b in ((half - 10, -11), (half, 0), (half - 10, 11))
        ]
        d.polygon(points, fill=fill, outline=light)
        _line(card, y + 1, label, 12, (255, 249, 225), look, body=True)
    else:
        for dx in (-13, 0, 13):
            _gem(d, 116 + dx, y + 1, 7 if not dx else 3, light, dark)
    ink = _mix(dark, small, 0.65) if paper else _mix(accent, light, 0.19)
    if lit:
        ink = _mix(ink, (0, 0, 0) if paper else (255, 255, 255), 0.4)
    return ink, small


def _glow(card, centre, radius, colour, strength):
    from PIL import Image

    light = Image.new("RGBA", (2 * radius, 2 * radius), colour)
    mask = Image.radial_gradient("L").resize(light.size)
    light.putalpha(mask.point(lambda p: round(strength * (1 - p / 255) ** 2)))
    card.alpha_composite(light, (centre[0] - radius, centre[1] - radius))


def render_card(c, lit=False, look=None):
    """A portrait, the mode's shield and a job/location plate. Keep the fallen state unambiguous."""
    from PIL import Image, ImageEnhance, ImageOps

    look = look or look_key()
    kind = kind_of(c)
    w, h = CARD
    top, bottom, panel, _ = LOOK_PANELS[look]
    fallen = c.get("perma") and c.get("dead")
    card = Image.new("RGBA", CARD, bottom)
    try:
        with Image.open(face_path(c)) as im:
            photo = ImageOps.fit(im.convert("RGBA"), (w, 242), Image.LANCZOS, centering=(0.5, 0))
    except OSError:
        photo = Image.new("RGBA", (w, 242), top)
        _glow(photo, CROWN, 120, AURAS[kind], 180)
        _line(photo, 107, c.get("name", "?")[:1].upper(), 68, (255, 236, 183), look)
    photo = _photo_for(look, photo)
    if fallen:
        photo = ImageEnhance.Color(photo).enhance(0.10)
    photo = ImageEnhance.Brightness(photo).enhance(0.63 if fallen else 1.10 if lit else 1)
    shade = Image.radial_gradient("L").resize((w, 242)).point(lambda i: 255 - int(155 * (i / 255) ** 3))
    photo.putalpha(shade)
    card.alpha_composite(photo)
    fade = Image.new("RGBA", (w, 64), bottom)
    fade.putalpha(Image.linear_gradient("L").resize(fade.size))
    card.alpha_composite(fade, (0, 162))
    label = KIND_LABEL[kind] or "NORMAL"
    if kind == "random" and c.get("perma"):
        label = "PERMA RANDOMIZED"
    if kind == "era" and c.get("plus"):
        label = "ERA+"
    ink, small = _plate(card, look, kind, lit, 221, label)
    _line(card, 252, c.get("name", "?"), 26, ink, look)
    _line(card, 278, job_line(c), 15, small, look, body=True)
    where = c.get("zone_name") or NATION_NAMES[NATIONS.get(c.get("nation", 0), "sandoria")]
    _line(card, 298, where, 13, _mix(small, panel, 0.16), look, body=True, room=174 if kind == "dualbox" else 192)
    if fallen:
        card.alpha_composite(Image.new("RGBA", (w, 46), (41, 4, 16, 213)), (0, 93))
        _line(card, 116, "FALLEN", 28, (255, 161, 142), look)
    icon = _icon(kind, look, 48, perma=bool(c.get("perma") or c.get("plus")))
    if icon is not None:
        _glow(card, (44, 45), 46, (3, 5, 16), 245)
        card.alpha_composite(icon, (20, 19))
    return _frame(card, look, kind, lit)


RECENT_CARD = (230, 96)          # beside PLAY, as high as it


def render_recent(c, lit=False, look=None):
    """The most recent character as a small card lying beside PLAY: the face, the name, its jobs and where it is, in the
    colours of the launcher's look and with its mode's shield."""
    from PIL import Image, ImageDraw, ImageEnhance, ImageOps

    look = look or look_key()
    kind = kind_of(c)
    w, h = RECENT_CARD
    top, bottom, panel, small = LOOK_PANELS[look]
    light, dark, accent = METALS[look][kind]
    paper = sum(panel[:3]) > 510
    card = Image.new("RGBA", RECENT_CARD, panel[:3] + (255,))
    d = ImageDraw.Draw(card)
    for y in range(h):
        d.line((0, y, w, y), fill=_mix(panel, bottom if not paper else dark, 0.30 * y / h))
    side = 80
    try:
        with Image.open(face_path(c)) as im:
            photo = ImageOps.fit(im.convert("RGBA"), (side, h), Image.LANCZOS, centering=(0.5, 0.12))
        photo = _photo_for(look, photo)
    except OSError:
        photo = Image.new("RGBA", (side, h), top + (255,))
        _text(ImageDraw.Draw(photo), (side // 2, h // 2), c.get("name", "?")[:1].upper(), _font(33, look), (255, 236, 183))
    if lit:
        photo = ImageEnhance.Brightness(photo).enhance(1.12)
    card.alpha_composite(photo, (0, 0))
    d.line((side, 0, side, h), fill=dark, width=3)
    d.line((side + 1, 0, side + 1, h), fill=light)

    ink = _mix(dark, small, 0.65) if paper else _mix(accent, light, 0.19)
    if lit:
        ink = _mix(ink, (0, 0, 0) if paper else (255, 255, 255), 0.4)
    left, room = side + 12, w - side - 22
    icon = _icon(kind, look, 24, perma=bool(c.get("perma") or c.get("plus")))

    def line(y, text, size, colour, body=False, space=room):
        face = "body" if body and look != "8bit" else look
        font = _font(size, face)
        while size > 11 and d.textlength(text, font=font) > space:
            size -= 1
            font = _font(size, face)
        if d.textlength(text, font=font) > space:
            while text and d.textlength(text + "...", font=font) > space:
                text = text[:-1]
            text = text.rstrip() + "..."
        _text(d, (left, y), text, font, colour, anchor="lm", shadow=None if sum(colour) < 390 else (6, 9, 21))

    line(19, "CONTINUE", 11, _mix(small, panel, 0.25), body=True, space=room - (28 if icon else 0))
    line(40, c.get("name", "?"), 22, ink)
    line(61, job_line(c), 13, small, body=True)
    line(78, c.get("zone_name") or NATION_NAMES[NATIONS.get(c.get("nation", 0), "sandoria")], 12, _mix(small, panel, 0.16), body=True)
    if icon is not None:
        card.alpha_composite(icon, (w - 34, 8))
    card = _border(card, look, "regular" if kind == "dualbox" else kind, lit)
    if look in ("vaporwave", "vsr_remix", "aero", "playoffline"):        # rounded looks: nothing shows outside the corners
        mask = Image.new("L", RECENT_CARD, 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], radius=13, fill=255)
        card.putalpha(mask)
    return card


@lru_cache(maxsize=8)
def _compass(kind):
    """A fine eight-point compass around the floating shield, shared between hover states."""
    from PIL import Image, ImageDraw

    cx, cy = CROWN
    aura = AURAS[kind]
    ring = Image.new("RGBA", (3 * CARD[0], 3 * 210))
    d = ImageDraw.Draw(ring)
    pale = _mix(aura, (255, 249, 205), 0.76)
    for radius, width, opacity in [(76, 3, 168), (71, 2, 134), (59, 2, 100)]:
        d.ellipse(
            ((cx - radius) * 3, (cy - radius) * 3, (cx + radius) * 3, (cy + radius) * 3), outline=pale + (opacity,), width=width
        )
    for n in range(64):
        angle = math.tau * n / 64

        def point(r, offset=0):
            return (round((cx + r * math.cos(angle + offset)) * 3), round((cy + r * math.sin(angle + offset)) * 3))

        if n % 8 == 0:
            p = point(91 if n % 16 == 0 else 82)
            d.polygon([p, point(71, 0.058), point(54), point(71, -0.058)], fill=pale + (190,))
            d.polygon([p, point(71, 0.058), point(54)], fill=aura + (188,))
        else:
            d.line([point(72), point(76 if n % 4 else 80)], fill=pale + (180,), width=3)
    return ring.resize((CARD[0], 210), Image.LANCZOS)


def _crystal(d, x, y, size, tilt=0):
    """Facets of a home point crystal, drawn at the seal's resolution."""

    def p(a, b):
        return (round(x + size * (a - tilt * b)), round(y + size * b))

    tip, left, right, foot = p(0, -1), p(-0.50, -0.34), p(0.50, -0.34), p(0, 1)
    a, b, c, e = p(-0.36, 0.48), p(0.36, 0.48), p(-0.14, -0.20), p(0.06, 0.51)
    for face, ink in [
        ([tip, left, c], "#eaffff"),
        ([tip, c, right], "#8cf7ff"),
        ([left, a, e, c], "#66dfff"),
        ([c, e, b, right], "#188ada"),
        ([a, foot, e], "#b0faff"),
        ([e, foot, b], "#3976e9"),
        ([c, right, p(0.15, 0.12)], "#4fcaff"),
        ([c, e, p(0.15, 0.12)], "#85f5ff"),
        ([left, c, p(-0.27, 0.28)], "#cfffff"),
    ]:
        d.polygon(face, fill=ink)
    d.line([tip, left, a, foot, b, right, tip], fill="#e4ffff", width=3)
    d.line([tip, c, e, foot], fill="#c0ffff", width=2)


@lru_cache(maxsize=32)
def _seal(kind, mark, look):
    from PIL import Image, ImageDraw, ImageFilter

    seal = Image.new("RGBA", (180, 146))
    if mark == "hardcore":
        # Steel has its own card on the next page. Show all three shields here.
        for key, size, x, y in [("iron", 76, 5, 31), ("silver", 76, 99, 31), ("steel", 100, 40, 32)]:
            icon = _icon(key, look, size)
            if icon is not None:
                seal.alpha_composite(icon, (x, y))
    elif mark in ("one", "window"):
        d = ImageDraw.Draw(seal)
        for x, y in ([(78, 61), (102, 85)] if mark == "window" else [(90, 73)]):
            d.rounded_rectangle((x - 44, y - 33, x + 44, y + 33), 6, fill="#122b58", outline="#ffe7ab", width=3)
            d.line((x - 40, y - 23, x + 40, y - 23), fill="#abc7f8")
            _crystal(d, x, y + 4, 21)
    elif kind != "regular":
        # ("plus", 2026-12-18: the Era+ shield on the "Era or Era+?" step)
        icon = _icon("random" if mark == "skull" else kind, look, 112, perma=mark in ("skull", "plus"))
        if icon is not None:
            seal.alpha_composite(icon, (34, 17))
    if not seal.getbbox():
        large = Image.new("RGBA", (540, 438))
        d = ImageDraw.Draw(large)
        if mark == "create":
            _crystal(d, 180, 250, 115, -0.37)
            _crystal(d, 360, 250, 115, 0.37)
        _crystal(d, 270, 210, 174)
        seal = large.resize(seal.size, Image.LANCZOS)
    if look == "8bit" and (kind == "regular" or mark == "window"):
        seal = seal.resize((90, 73), Image.BOX).resize(seal.size, Image.NEAREST)
    shade = Image.new("RGBA", seal.size, (2, 5, 18))
    shade.putalpha(seal.getchannel("A").filter(ImageFilter.GaussianBlur(5)))
    return Image.alpha_composite(shade, seal)


def render_screen_card(lit=False, look=None, *, layers=False):
    """The last card in the roster opens the character creation path."""
    return render_choice_card(
        "Create a character", ["Choose a path", "for a new adventurer"], "regular", lit, look, "create", layers=layers
    )


def render_choice_card(title, lines, kind="regular", lit=False, look=None, mark=None, *, layers=False):
    """With layers=True, return the background and seal separately for the Tk animation."""
    from PIL import Image, ImageEnhance

    look = look or look_key()
    w = CARD[0]
    top, bottom, _, _ = LOOK_PANELS[look]
    scene = mark if mark in SCENES else kind
    card = Image.new("RGBA", CARD, top)
    landscape = _landscape(scene)
    if landscape is not None:
        sky = _photo_for(look, landscape.convert("RGBA"))
        sky = ImageEnhance.Brightness(sky).enhance(1.10 if lit else 0.90)
        sky.putalpha(Image.radial_gradient("L").resize(sky.size).point(lambda v: 250 - int(135 * (v / 255) ** 2)))
        card.alpha_composite(sky)
    tint = _mix(bottom, AURAS[kind], 0.12)
    mist = Image.new("RGBA", (w, 201), tint)
    mist.putalpha(Image.linear_gradient("L").resize(mist.size).point(lambda p: int(15 + 240 * (p / 255) ** 3)))
    card.alpha_composite(mist)
    _glow(card, CROWN, 130, AURAS[kind], 230 if lit else 150)
    card.alpha_composite(_compass(kind))
    ink, small = _plate(card, look, kind, lit, 197)
    if mark == "create":
        _line(card, 223, "CREATE A", 19, ink, look)
        _line(card, 247, "CHARACTER", 23, ink, look)
        start = 274
    else:
        _line(card, 224, title.upper(), 23, ink, look)
        start = 262 if len(lines) == 2 else 253 if len(lines) <= 3 else 245
    for i, line in enumerate(lines[:4]):
        _line(card, start + i * 18, line, 14, small, look, body=True)
    _frame(card, look, kind, lit)
    seal = _seal(kind, mark, look)
    if layers:
        return card, seal
    card.alpha_composite(seal, (CROWN[0] - seal.width // 2, CROWN[1] - seal.height // 2))
    return card


def twinkle(kind, radius):
    """One small four-point star. All cards of a kind share the same four sizes."""
    from PIL import Image, ImageDraw

    c = radius * 2
    light = Image.new("RGBA", (2 * c + 1, 2 * c + 1))
    _glow(light, (c, c), c, AURAS[kind], 200)
    d = ImageDraw.Draw(light)
    r = radius
    d.polygon(
        [(c, c - r), (c + 1, c - 1), (c + r, c), (c + 1, c + 1), (c, c + r), (c - 1, c + 1), (c - r, c), (c - 1, c - 1)],
        fill=(255, 248, 215, 211),
    )
    return light


def gleam(seal, progress):
    """A single sweep of reflected light clipped to the opaque facets of the seal."""
    from PIL import Image, ImageDraw

    w, h = seal.size
    x = round((w + 112) * progress) - 30
    band = Image.new("L", seal.size)
    d = ImageDraw.Draw(band)
    for i in range(-20, 21):
        d.line((x + i, 0, x + i - 52, h), fill=round(106 * (1 - abs(i) / 20) ** 2), width=2)
    out = Image.composite(Image.new("RGBA", seal.size, "white"), seal, band)
    out.putalpha(seal.getchannel("A"))
    return out


# ------------------------------------------------------------------ character menu footer

def footer_icon(action, opened=False):
    """Small illustrated controls. Draw at triple size for the diagonals and metallic inlay."""
    from PIL import Image, ImageDraw

    art = Image.new("RGBA", (180, 180))
    d = ImageDraw.Draw(art)
    gold, brass, ink = "#ffe3a0", "#b48042", "#0a1022"
    colour = {"Delete": "#fa9388", "Reorder": "#87ddff", "Rename": gold}[action]
    field = {"Delete": "#471e33", "Reorder": "#123260", "Rename": "#353050"}[action]
    _gem(d, 90, 90, 82, brass, ink)
    _gem(d, 90, 90, 74, colour, "#9e2638" if opened else field)
    for x in (11, 169):
        _gem(d, x, 90, 8, gold, brass)
    if action == "Delete":
        d.polygon([(58, 72), (122, 72), (114, 133), (66, 133)], fill="#411c2a", outline=gold, width=5)
        for x in (75, 90, 105):
            d.line((x, 82, x+(90-x)//4, 121), fill=colour, width=5)
        d.line((65, 129, 114, 129), fill=brass, width=4)
        if opened:
            d.line([(74, 44), (71, 33), (96, 25), (100, 36)], fill=gold, width=5)
            d.polygon([(47, 52), (123, 29), (126, 39), (50, 62)], fill=gold)
            d.line((64, 67, 117, 67), fill="#ff624c", width=5)
        else:
            d.rectangle((77, 43, 103, 59), outline=gold, width=5)
            d.rectangle((51, 56, 129, 66), fill=gold)
        _gem(d, 90, 101, 14, gold, "#e53446")
    elif action == "Reorder":
        for x, y in ((51, 66), (85, 44)):
            d.rounded_rectangle((x, y, x+46, y+68), radius=5, fill="#1c457b", outline=gold, width=4)
            _gem(d, x+23, y+34, 13, "#c4f5ff", "#2bbfff")
        for x, y, sign in ((42, 51, -1), (138, 128, 1)):
            d.line((x, y, x-sign*31, y), fill=colour, width=5)
            d.polygon([(x+sign*8, y), (x-sign*8, y-11), (x-sign*8, y+11)], fill=colour)
    else:
        # A gilt quill with a split, blue-shadowed vane.
        d.polygon([(62, 117), (69, 87), (78, 78), (77, 88), (86, 70), (108, 52),
                   (141, 36), (128, 74), (113, 83), (125, 81), (111, 99), (87, 108)],
                  fill=gold, outline="#fff4d4", width=3)
        d.polygon([(66, 115), (128, 54), (111, 82), (120, 81), (107, 95)], fill=brass)
        d.line((47, 135, 124, 56), fill="#fff8d5", width=5)
        d.line((67, 133, 118, 133), fill=gold, width=4)
    return art.resize((60, 60), Image.LANCZOS)


def footer_button(back, lit):
    """Cut-corner blue enamel and gilt trim. Tk draws the caption at native resolution."""
    from PIL import Image, ImageDraw

    w, h = 456, 144
    art = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(art)
    gold = "#fff3c5" if lit else "#efcd86"
    top, base = ((57, 111, 177), (15, 43, 96)) if lit else ((35, 61, 107), (10, 20, 48))
    for y in range(6, h-6):
        inset = 6 + max(0, abs(y-h//2)-43)
        d.line((inset, y, w-inset, y), fill=_mix(top, base, y/h))
    for i, colour, thickness in ((5, "#996735", 6), (8, gold, 3), (15, "#82a9de" if lit else "#526a96", 2)):
        q = 31 + i//2
        d.line([(q, i), (w-q, i), (w-i, q), (w-i, h-q), (w-q, h-i), (q, h-i),
                (i, h-q), (i, q), (q, i)], fill=colour, width=thickness)
    d.line((45, 18, w-45, 18), fill="#baecff" if lit else "#7188b5", width=2)
    _gem(d, 75, 72, 41, gold, "#245991" if lit else "#101934")
    if back:
        d.line([(81, 55), (63, 72), (81, 89)], fill=gold, width=6)
        d.line((64, 72, 94, 72), fill=gold, width=6)
    else:
        for y in (58, 86):
            d.line((61, y, 89, h-y), fill=gold, width=6)
    _gem(d, w-50, 72, 13, gold, "#83eaff" if lit else "#9e703d")
    return art.resize((w//3, h//3), Image.LANCZOS)


# ------------------------------------------------------------------ deleting and renaming (2026-12-01)
# (the user: "need a trash can here to make it easy to delete characters, make it so you can drag them into the trash
# can", and "should delete trusts allow renames as well") The card screen's bin and its right-click Rename. Only a
# character on your own accounts (game_user, game_user2), never a bot player's (accounts from 21000000 up). A deleted
# character goes as a co-op visitor's does (launcher_passport._delete_character): its party row, session, squad mates
# (squad_mate with their squad_job and squad_equip rows) and squad unlocks, then the character; the database's own
# char_delete trigger clears the rest (inventory, jobs, char_vars with the squad settings). The account stays.

BOT_ACCOUNT_BASE = 21000000
NAME_OK = __import__("re").compile(r"^[A-Za-z]{3,15}$")      # as launcher_hardcore.NAME_RE


class CardEditError(Exception):
    pass


def _has_table(cur, name):
    cur.execute("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = DATABASE() AND table_name = ?", (name,))
    return int(cur.fetchone()[0]) > 0


def _owned(cur, charid, logins):
    """(account id, name) of the character when it is on one of these logins, else None."""
    logins = {str(l).lower() for l in logins if l}
    cur.execute("SELECT c.accid, a.login, c.charname FROM chars c JOIN accounts a ON a.id = c.accid WHERE c.charid = ?",
                (int(charid),))
    row = cur.fetchone()
    if not row or int(row[0]) >= BOT_ACCOUNT_BASE or str(row[1]).lower() not in logins:
        return None
    return int(row[0]), str(row[2])


def delete_character(conn, charid, logins):
    """Deletes the character and its squad. Returns its name. Raises CardEditError when it isn't yours."""
    cur = conn.cursor()
    try:
        owned = _owned(cur, charid, logins)
        if owned is None:
            raise CardEditError("That character isn't on your account.")
        accid, name = owned
        charid = int(charid)
        cur.execute("SELECT partyid, partyflag FROM accounts_parties WHERE charid = ?", (charid,))
        row = cur.fetchone()
        if row is not None:
            cur.execute("DELETE FROM accounts_parties WHERE charid = ?", (charid,))
            if int(row[1]) & 0x0004:            # it led a party: the first member left becomes the leader
                cur.execute("SELECT charid FROM accounts_parties WHERE partyid = ? ORDER BY charid LIMIT 1", (int(row[0]),))
                other = cur.fetchone()
                if other:
                    cur.execute("UPDATE accounts_parties SET partyflag = partyflag | 4 WHERE charid = ?", (int(other[0]),))
        cur.execute("DELETE FROM accounts_sessions WHERE charid = ?", (charid,))
        if _has_table(cur, "squad_mate"):
            for table in ("squad_equip", "squad_job"):
                if _has_table(cur, table):
                    cur.execute(f"DELETE FROM `{table}` WHERE squad_id IN (SELECT id FROM squad_mate WHERE charid = ?)",
                                (charid,))
            cur.execute("DELETE FROM squad_mate WHERE charid = ?", (charid,))
        if _has_table(cur, "squad_unlock"):
            cur.execute("DELETE FROM squad_unlock WHERE charid = ?", (charid,))
        # (2026-12-04, Hurami: a new regular character came out Randomized, its squad's looks "rolled by Fate") the row
        # used to be deleted, so the next character the game made got the same number (MAX(charid) + 1) and inherited
        # everything still filed under it: char_vars ([HC]Mode 4, quest timers...) and the rest. Now it is deleted the
        # way the game deletes one: the row stays with accid 0 (its number is never given again; the login server
        # frees its name when someone takes it, login_helpers.cpp), and its variables go.
        cur.execute("DELETE FROM char_vars WHERE charid = ?", (charid,))
        # (2026-12-04, the user: a deleted character's name was still "taken" when renaming another to it) its name goes
        # too, as the login server does (_<charid>, never a valid name)
        cur.execute("UPDATE chars SET accid = 0, charname = CONCAT('_', charid) WHERE charid = ? AND accid = ?",
                    (charid, accid))
        conn.commit()
        return name
    except BaseException:
        conn.rollback()
        raise
    finally:
        cur.close()


def rename_character(conn, charid, new_name, logins):
    """Gives the character a new name. Returns (old, new). Raises CardEditError for a bad or taken name."""
    new_name = str(new_name or "").strip()
    if not NAME_OK.match(new_name):
        raise CardEditError("A character name is 3 to 15 letters (A-Z), no spaces.")
    new_name = new_name[0].upper() + new_name[1:].lower()
    cur = conn.cursor()
    try:
        owned = _owned(cur, charid, logins)
        if owned is None:
            raise CardEditError("That character isn't on your account.")
        _accid, old = owned
        # (2026-12-04) a deleted character (accid 0) holds no name: freed the way the login server frees it
        cur.execute("UPDATE chars SET charname = CONCAT('_', charid) WHERE LOWER(charname) = LOWER(?) AND accid = 0 "
                    "AND charid <> ?", (new_name, int(charid)))
        cur.execute("SELECT charname FROM chars WHERE LOWER(charname) = LOWER(?) AND charid <> ?", (new_name, int(charid)))
        if cur.fetchone():
            raise CardEditError(f"{new_name} is taken in this world (a character or a bot player has it).")
        cur.execute("UPDATE chars SET charname = ? WHERE charid = ?", (new_name, int(charid)))
        conn.commit()
        return old, new_name
    except BaseException:
        conn.rollback()
        raise
    finally:
        cur.close()


def move_addon_settings(ashita_dir, charid, old, new):
    """Ashita keeps add-on settings per character in config\\addons\\<addon>\\<Name>_<id>: after a rename they are
    moved to the new name, so window layouts and the like stay. Returns how many folders moved."""
    root = os.path.join(ashita_dir or "", "config", "addons")
    moved = 0
    if not ashita_dir or not os.path.isdir(root):
        return 0
    for addon in os.listdir(root):
        src = os.path.join(root, addon, f"{old}_{int(charid)}")
        dst = os.path.join(root, addon, f"{new}_{int(charid)}")
        if os.path.isdir(src) and not os.path.exists(dst):
            try:
                os.rename(src, dst)
                moved += 1
            except OSError:
                pass
    return moved


def dump_tool(cfg):
    """mariadb-dump: the kit's own MariaDB when config.json names it, else the installed one (as launcher_coop finds it)."""
    import glob
    import launcher_setup
    if cfg.get("mariadb_dir"):
        return launcher_setup.mariadb_cmd(cfg["mariadb_dir"], "mariadb-dump")
    found = shutil.which("mariadb-dump") or shutil.which("mysqldump")
    if not found and os.name == "nt":
        for root in (os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramFiles(x86)", "")):
            hits = sorted(glob.glob(os.path.join(root, "MariaDB*", "bin", "mariadb-dump.exe"))) if root else []
            if hits:
                found = hits[-1]
                break
    if not found:
        raise CardEditError("Could not find mariadb-dump, so nothing was deleted (no copy of the database could be made).")
    return [found]


def backup_database(cfg, kit, what):
    """The whole database in backups\\db-before-<what>-<time>.sql, before a delete. Returns the file."""
    import re
    import subprocess
    import time
    import launcher_core
    folder = os.path.join(kit, "backups")
    os.makedirs(folder, exist_ok=True)
    tag = re.sub(r"[^A-Za-z0-9_-]", "_", str(what))
    dump = os.path.join(folder, f"db-before-{tag}-{time.strftime('%Y%m%d-%H%M%S')}.sql")
    env = None
    if cfg.get("mariadb_dir") and os.name != "nt":
        import launcher_setup
        env = launcher_setup.mariadb_env(cfg["mariadb_dir"])
    result = subprocess.run(dump_tool(cfg) + [f"-h{cfg.get('db_host', '127.0.0.1')}", f"-P{cfg.get('db_port', 3306)}",
                                              f"-u{cfg['db_user']}", f"-p{cfg['db_pass']}", "--single-transaction",
                                              cfg["db_name"], f"--result-file={dump}"],
                            capture_output=True, text=True, errors="replace", creationflags=launcher_core.NO_WINDOW,
                            **({"env": env} if env else {}))
    if result.returncode != 0 or not os.path.isfile(dump) or os.path.getsize(dump) < 1000:
        raise CardEditError("Could not save a copy of the database, so nothing was deleted. " + (result.stderr or "")[-200:])
    return dump
