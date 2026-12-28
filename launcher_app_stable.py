"""Relay Chocobo Raising between app_stable.lua and the paired XIFO app.

The game writes app_stable_sheet.txt and is the only authority on care, inventory
and results. The launcher owns app_stable_wishes.txt. A Hub ID survives retries,
launcher restarts and lost acknowledgements all the way back to the game.
"""
import hashlib
import json
import os
import time

from launcher_app_gear import folder, pretty


PATH = "/armory/api/stable/"
FIELDS = ("id name at last enabled created stage day dayLength location firstName lastName color sex "
          "strength endurance discernment receptivity affection energy hunger conditions ability1 ability2 "
          "carePlan lockedPlan personality").split()
MAX_ID = 2 ** 53 - 1                 # a millisecond ID must be exact in Lua and JavaScript
RESEND_EVERY = 600
ACTIVE_EVERY = 3


def sheet_path(server_dir):
    return os.path.join(folder(server_dir), "app_stable_sheet.txt")


def wishes_path(server_dir):
    return os.path.join(folder(server_dir), "app_stable_wishes.txt")


def parse_sheet(text):
    """Return None if we caught the game halfway through a write. Never upload a partial stable."""
    lines = text.splitlines()
    if len(lines) < 2 or lines[0] != "V|1" or lines[-1] != f"E|{len(lines) - 1}":
        return None
    chars, results = {}, []
    try:
        for line in lines[1:-1]:
            p = line.split("|")
            if p[0] == "C" and len(p) == len(FIELDS) + 1:
                c = {k: v if k in ("name", "firstName", "lastName") else int(v) for k, v in zip(FIELDS, p[1:])}
                if not c["name"] or c["id"] <= 0 or c["id"] in chars or c["enabled"] not in (0, 1):
                    return None
                c["enabled"] = bool(c["enabled"])
                c["foods"] = []
                chars[c["id"]] = c
            elif p[0] == "F" and len(p) == 5:
                chars[int(p[1])]["foods"].append({"id": int(p[2]), "count": int(p[3]), "name": pretty(p[4])})
            elif p[0] == "X" and len(p) == 7:
                values = [int(x) for x in p[3:6]]
                if (not p[2].isascii() or not p[2].isalpha() or not p[2].islower() or
                        not all(0 <= n <= 2147483647 for n in values)):
                    return None
                extra = chars[int(p[1])].setdefault("extras", [])
                if len(extra) >= 192:
                    return None
                extra.append(dict(key=p[2], a=values[0], b=values[1], c=values[2], label=p[6]))
            elif p[0] == "D" and len(p) == 6 and p[3] in ("0", "1"):
                # The server can retain outcomes for a character no longer in this world.
                c = chars.get(int(p[2]))
                if c:
                    results.append({"id": int(p[1]), "char": c["name"], "ok": p[3] == "1", "text": p[4], "at": int(p[5])})
            else:
                return None
    except (KeyError, ValueError):
        return None
    return {"complete": True, "chars": list(chars.values()), "results": results}


def read_sheet(server_dir):
    if not server_dir:
        return None
    try:
        with open(sheet_path(server_dir), encoding="utf-8") as f:
            return parse_sheet(f.read())
    except (FileNotFoundError, UnicodeError):
        return None


def check_wish(c, w, delivered=False):
    """Only bounded numeric commands can become lines in the game's file. The game checks again."""
    if not c or c["name"].lower() != str(w.get("char")).lower() or type(w.get("charId")) is not int:
        return "This character is no longer in the stable list."
    if not c["enabled"]:
        return "Chocobo raising is unavailable for this character."
    if type(w.get("created")) is not int or w["created"] != c["created"]:
        return "The chocobo has changed. Refresh your stable."
    action, arg, slot, days = (w.get(k) for k in ("action", "arg", "slot", "days"))
    if "day" in w and (type(w["day"]) is not int or not 1 <= w["day"] <= 65535):
        return "Invalid raising day."
    if all(type(n) is int for n in (arg, slot, days)):
        if 0 < days <= 2147483647 and 0 <= arg <= 2147483647 and 0 <= slot <= 2147483647:
            if delivered or any(x["key"] == "guard" for x in c.get("extras", [])):
                if action == "buy" and 0 < arg <= 65535 and slot // 100 > 0 and slot % 100:
                    # The server re-quotes. A delivered request may be retried after prices changed.
                    if delivered or any(x["key"] in ("shop", "auction") and x["a"] == arg
                                        and x["b"] == slot // 100 and x["c"] >= slot % 100
                                        for x in c.get("extras", [])):
                        return None
                    return "The price or availability of these supplies changed."
                if action in ("meal", "forcemeal") and arg % 65536 and arg // 65536 and (slot == 0 or slot % 65536):
                    return None
                if action == "date" and arg and slot:
                    return None
                if action == "ticket" and 1 <= arg <= 4 and slot == 3500:
                    return None
                if action == "name" and arg <= 830 and slot <= 830:
                    return None
                if action in ("egg", "owner") and arg <= 255 and 1 <= slot <= 3:
                    return None
                if action == "refill" and 1 <= arg <= 255 and slot <= 1:
                    return None
                if slot == 0:
                    if action == "claim" and arg:
                        return None
                    if action in ("card", "register") and arg <= 255:
                        return None
                    if action == "story" and arg in (0, 4, 5, 6, 7, 8, 9):
                        return None
                    if action == "force" and 1 <= arg <= 65535:
                        return None
                    if action == "special" and arg in (2204, 2568, 2569):
                        return None
                    if action == "quest" and arg in (1, 3):
                        return None
                    if not arg and action in ("retire", "giveup", "collect", "scold", "compete",
                                              "receive", "replace", "white", "finish"):
                        return None
        if not c["created"]:
            return "There is no active bird."
        if action == "plan" and 0 <= arg <= 12 and 0 <= slot <= 3 and 1 <= days <= 7:
            return None
        if slot == days == 0:
            if (action in ("watch", "report") and arg == 0) or (action == "walk" and 1 <= arg <= 3):
                return None
            if action == "feed" and 1 <= arg <= 65535:
                # A lost receipt/file can outlive an inventory change. Let the game
                # resolve that ID instead of leaving an acknowledged request stuck.
                if delivered or any(f["id"] == arg and f["count"] > 0 for f in c["foods"]):
                    return None
                return "That food is no longer in your inventory."
    return "The care request was invalid."


def read_wishes(server_dir):
    """Fail closed on read errors so we never overwrite outstanding requests with a partial list."""
    try:
        with open(wishes_path(server_dir), encoding="ascii") as f:
            return f.read()
    except FileNotFoundError:
        return ""


def hand_off(server_dir, chars, wishes):
    """Return (new count, receipts) only once the game can see the complete queue."""
    old = read_wishes(server_dir)
    pending = {}
    for line in old.splitlines():
        fields = line.split("|")
        if len(fields) not in (7, 8):
            raise ValueError("Malformed stable request")
        wid, cid = fields[:2]
        if int(wid) > chars.get(int(cid), {}).get("last", 0):
            pending[int(wid)] = line
    written, taken, seen = 0, [], set()
    for w in wishes:
        wid = w.get("id") if isinstance(w, dict) else None
        if type(wid) is not int or not 0 < wid <= MAX_ID or wid in seen:
            continue
        seen.add(wid)
        cid = w.get("charId")
        c = chars.get(cid) if type(cid) is int else None
        if c and wid <= c["last"]:
            continue                         # the full sheet already carries the outcome
        if wid in pending and w.get("handed"):
            continue                         # handed over already; the game will decide even if conditions changed
        why = check_wish(c, w, delivered=wid in pending or w.get("handed") is True)
        if not why:
            line = f"{wid}|{cid}|{w['created']}|{w['action']}|{w['arg']}|{w['slot']}|{w['days']}"
            if "day" in w:
                line += f"|{w['day']}"
            if wid not in pending:
                pending[wid] = line
                written += 1
            elif pending[wid] != line:
                why = "A different request already uses this care ID."
        if why or not w.get("handed"):
            taken.append({"id": wid, "ok": not why, "why": why or ""})
    text = "".join(pending[i] + "\n" for i in sorted(pending))
    if text != old:
        path = wishes_path(server_dir)
        with open(path + ".part", "w", encoding="ascii", newline="\n") as f:
            f.write(text)
        os.replace(path + ".part", path)
    return written, taken


class Relay:
    def __init__(self, now=time.time):
        self.now = now
        self.sent_hash, self.sent_at = None, 0
        self.active, self.fast_until, self.looked_at = False, 0, 0

    def due(self):
        now = self.now()
        return (self.active or now < self.fast_until) and now - self.looked_at >= ACTIVE_EVERY

    def once(self, server_dir, call):
        self.looked_at = self.now()
        self.active = False
        body = read_sheet(server_dir)
        if body is None:
            return 0, 0
        digest = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
        same = digest == self.sent_hash and self.now() - self.sent_at < RESEND_EVERY
        if same:
            out = call(PATH + "sheet", {"same": digest})
            if isinstance(out, dict) and out.get("again"):
                same = False
        if not same:
            out = call(PATH + "sheet", dict(body, hash=digest))
        if not isinstance(out, dict) or not out.get("ok") or out.get("hash") != digest:
            return None
        if not same:
            self.sent_hash, self.sent_at = digest, self.now()
        self.active = bool(out.get("active"))
        chars = {c["id"]: c for c in body["chars"]}
        written, taken = hand_off(server_dir, chars, out.get("wishes") or [])
        if written:
            self.fast_until = self.now() + 15
        if taken:
            call(PATH + "taken", {"taken": taken})
        return written, len(chars)
