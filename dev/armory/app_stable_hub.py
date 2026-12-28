"""Private Chocobo Raising relay. Only the game can publish a bird or resolve a request.

The paired app sends an instruction against the last bird and queue tail it saw.
The launcher acknowledges file delivery. Keep offering the same IDs until the
game's sheet confirms processing, even if the launcher or Hub restarts.
"""
import json
import os
import re
import time

MAX_ID = 2**53 - 1
MAX_TIME = 2**40
MAX_CHARS = 40


def number(n, low, high):
    return type(n) is int and low <= n <= high


def text(s, limit):
    return "".join(c for c in s if c.isprintable())[:limit] if isinstance(s, str) else ""


def character(raw):
    if not isinstance(raw, dict):
        return None
    name = text(raw.get("name"), 20)
    if not re.fullmatch("[A-Za-z]{3,15}", name) or not number(raw.get("id"), 1, 0xffffffff):
        return None
    c = dict(name=name, id=raw["id"], enabled=raw.get("enabled") is True,
             firstName=text(raw.get("firstName"), 24), lastName=text(raw.get("lastName"), 24), foods=[])
    limits = dict(at=MAX_TIME, last=MAX_ID, created=MAX_TIME, stage=7, day=65535, dayLength=MAX_TIME,
                  location=3, color=4, sex=1, strength=255, endurance=255, discernment=255, receptivity=255,
                  affection=255, energy=100, hunger=255, conditions=0xffffffff, ability1=6, ability2=6,
                  carePlan=0xffffffff, lockedPlan=12, personality=4)
    for key, limit in limits.items():
        if not number(raw.get(key), 0, limit):
            return None
        c[key] = raw[key]
    if c["stage"] and not (c["dayLength"] and c["created"] and c["day"]):
        return None
    foods = raw.get("foods")
    if isinstance(foods, list):
        for f in foods[:64]:
            if isinstance(f, dict) and number(f.get("id"), 1, 65535) and number(f.get("count"), 1, 9999):
                c["foods"].append(dict(id=f["id"], count=f["count"], name=text(f.get("name"), 48)))
    extras = raw.get("extras", [])
    if not isinstance(extras, list) or len(extras) > 192:
        return None
    c["extras"] = []
    for x in extras:
        if (not isinstance(x, dict) or not isinstance(x.get("key"), str) or
                not re.fullmatch("[a-z]{1,16}", x["key"]) or
                not all(number(x.get(k), 0, 2147483647) for k in "abc")):
            return None
        c["extras"].append(dict(key=x["key"], a=x["a"], b=x["b"], c=x["c"], label=text(x.get("label"), 48)))
    return c


ROUTINE = ("watch", "walk", "plan", "feed")
CROSSING = ("egg", "retire", "giveup", "collect")


def rows(c, key):
    return [x for x in c.get("extras", []) if x["key"] == key]


def first(c, key):
    return next(iter(rows(c, key)), dict(a=0, b=0, c=0, label=""))


def offered(c, action, arg, slot, days):
    # A date uses three item selections. Other trainer requests carry the
    # snapshot's guard in the last field. The world verifies them again.
    guard, care, q = (first(c, key) for key in ("guard", "care", "quest"))
    if not guard["a"] or not days:
        return False
    def has(key, value):
        return any(x["a"] == value for x in rows(c, key))
    romance = first(c, "romance")
    if action == "date":
        return not romance["b"] and has("sire", slot) and has("dam", days) and has("ticket", arg)
    if days != guard["a"]:
        return False
    age = c["stage"]
    awake = not c["conditions"] & 32
    if action == "buy":
        unit, count = divmod(slot, 100)
        account = first(c, "account")
        return (unit > 0 and account["b"] > 0 and unit * count <= account["a"] and
                any(x["a"] == arg and x["b"] == unit and 1 <= count <= x["c"] <= 99
                    for key in ("shop", "auction") for x in rows(c, key)))
    if action == "ticket":
        return (1 <= arg <= 4 and slot == romance["a"] == 3500 and not rows(c, "ticket")
                and not romance["b"] and romance["c"] >= slot)
    if action == "egg":
        return not age and not guard["b"] and 1 <= slot <= 3 and any(x["b"] == arg for x in rows(c, "egg"))
    if action == "name":
        return 2 <= age <= 7 and not guard["c"] and arg <= 830 and slot <= 830
    if action == "owner":
        return not first(c, "chick")["c"] and any(x["a"] == arg and x["b"] == slot for x in rows(c, "owner"))
    if action in ("meal", "forcemeal"):
        ids = [arg % 65536, arg // 65536, slot % 65536, slot // 65536]
        while ids and not ids[-1]:
            ids.pop()
        held = {f["id"]: f["count"] for f in c["foods"]}
        held.update({x["a"]: x["b"] for x in rows(c, "risk")})
        portions = {x["a"]: x for x in rows(c, "portion")}
        if (not awake or not 2 <= age <= 6 or len(ids) < 2 or 2197 in ids or
                any(i not in portions or ids.count(i) > held.get(i, 0) for i in ids)):
            return False
        ids.sort(key=lambda i: portions[i]["c"])
        forced = c["hunger"] + sum(portions[i]["b"] for i in ids[:-1]) >= 224
        return forced == (action == "forcemeal")
    if action == "refill":
        return (slot == 0 or slot == 1 and q["c"] & 8) and any(x["a"] == arg and x["c"] > 0 for x in rows(c, "whistle"))
    if slot:
        return False
    if action == "claim":
        return arg == romance["b"] and 0 < arg <= c["at"]
    if action in ("card", "register"):
        return ((action == "card" or q["a"] == 4) and
                (has("vcs", arg) if arg else age >= 4 and (action == "register" or guard["c"])))
    if action == "story":
        return 3 <= age <= 6 and awake and arg in (0, 4, 5, 6, 7, 8, 9) and care["a"] & (1 << arg)
    if action == "quest":
        return arg in (1, 3) and arg == q["a"]
    if action == "force":
        return (2 <= age <= 6 and c["hunger"] >= 224 and (awake or arg == 2197)
                and (has("risk", arg) or any(f["id"] == arg for f in c["foods"])))
    if action == "special":
        return (2 <= age <= 6 and awake and c["hunger"] < 224 and
                arg in (2204, 2568, 2569) and has("risk", arg))
    return not arg and {
        "scold": 2 <= age <= 6, "compete": 3 <= age <= 6 and awake and care["b"],
        "retire": age >= 4 and not guard["b"], "giveup": 1 <= age <= 3,
        "collect": guard["b"], "receive": q["c"] & 1, "replace": q["c"] & 2,
        "white": q["c"] & 32, "finish": first(c, "chick")["c"],
    }.get(action, False)


def check(c, waiting, body):
    if not c or not c["enabled"]:
        return "Visit the stable in the game first."
    tail = waiting[-1]["id"] if waiting else c["last"]
    if (body.get("charId"), body.get("created"), body.get("day"), body.get("after")) != (c["id"], c["created"], c["day"], tail):
        return "Your stable changed. Check the latest report and queue before sending again."
    action, arg, slot, days = (body.get(k) for k in ("action", "arg", "slot", "days"))
    if not isinstance(action, str) or not all(number(n, 0, 2147483647) for n in (arg, slot, days)):
        return "Invalid stable request."
    if waiting and (action not in ROUTINE or waiting[0]["action"] not in ROUTINE):
        return "Wait for the game to finish the pending care first."
    if action not in ROUTINE and action != "report":
        if offered(c, action, arg, slot, days):
            return None
        return "This trainer option changed or is unavailable. Check the latest stable report."
    if not c["created"] or not 1 <= c["stage"] <= 6:
        return "Visit the stable in the game first."
    if not (number(arg, 0, 65535) and number(slot, 0, 3) and number(days, 0, 7)):
        return "Invalid care request."
    if action != "plan" and (slot or days):
        return "Only a care plan takes a slot and duration."
    if len(waiting) >= 8:
        return "Eight actions are waiting. Log in to let the game process them first."
    if action == "report" and arg == 0:
        return None
    if c["conditions"] & (1 << 9):
        return "Your chocobo has run away. Check its next report."
    sleeping = c["conditions"] & (1 << 5)
    if action == "watch" and arg == 0:
        return None
    if action == "walk" and 1 <= arg <= min(3, c["stage"] - 1) and not sleeping:
        return None
    if action == "plan" and days and arg <= (0, 0, 3, 9, 12, 12, 12)[c["stage"]]:
        if any(w["action"] == "plan" and w["slot"] == slot for w in waiting):
            return "That slot already has a change waiting."
        return None
    if action == "feed" and c["stage"] >= 2 and c["hunger"] < 224 and (not sleeping or arg == 2197):
        count = next((f["count"] for f in c["foods"] if f["id"] == arg), 0)
        if count <= sum(1 for w in waiting if w["action"] == "feed" and w["arg"] == arg):
            return "No more of that food in your last inventory."
        return None
    return "That care isn't available in the last stable report."


class AppStable:
    def __init__(self, folder, lock, now=time.time):
        self.folder = os.path.join(folder, "stable")
        os.makedirs(self.folder, exist_ok=True)
        self.lock, self.now = lock, now
        self.visited = {}

    # Owner is the service's hashed launcher key. Persist just that owner's
    # small queue and sheet before replying to a write, including a phone tap.
    def _path(self, owner):
        return os.path.join(self.folder, owner + ".json")

    def _read(self, owner):
        try:
            with open(self._path(owner), encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            return dict(hash="", chars={}, results=[], wishes=[], notes=[], seq=0)

    def _save(self, owner, st):
        path = self._path(owner)
        with open(path + ".part", "w", encoding="utf-8") as f:
            f.write(json.dumps(st, separators=(",", ":")))
        os.replace(path + ".part", path)

    def _note(self, st, w, message):
        st["notes"] = (st["notes"] + [dict(char=w["char"], text=message, at=int(self.now()))])[-20:]

    def sheet(self, owner, body):
        with self.lock:
            st = self._read(owner)
            if "same" in body:
                if not st["hash"] or st["hash"] != body["same"]:
                    return dict(again=True, ok=False)
            else:
                rows = body.get("chars")
                digest = text(body.get("hash"), 64)
                if (not body.get("complete") or not digest or not isinstance(rows, list)
                        or len(rows) > MAX_CHARS or not isinstance(body.get("results"), list)):
                    return {"error": "Incomplete stable sheet."}
                chars = {}
                for raw in rows:
                    c = character(raw)
                    if c is None or c["name"].lower() in chars:
                        return {"error": "Invalid stable sheet."}
                    chars[c["name"].lower()] = c
                    st["seq"] = max(st["seq"], c["last"])
                # Keep the original care type on a matching successful receipt so
                # a phone returning later can replay the art without resending care.
                requests = {(w["char"].lower(), w["id"]): w
                            for w in st["results"] + st["wishes"] if "action" in w}
                results = []
                for r in body["results"][-80:]:
                    if isinstance(r, dict) and number(r.get("id"), 1, MAX_ID) and number(r.get("at"), 0, MAX_TIME):
                        entry = dict(id=r["id"], at=r["at"], char=text(r.get("char"), 20),
                                     ok=r.get("ok") is True, text=text(r.get("text"), 480))
                        name = entry["char"].lower()
                        c, w = chars.get(name), requests.get((name, entry["id"]))
                        if (entry["ok"] and c and w and c["last"] >= w["id"] and
                                c["id"] == w["charId"] and (c["created"] == w["created"] or
                                w["action"] in CROSSING and "ok" not in w and c["last"] == w["id"])):
                            entry.update({k: w[k] for k in ("charId", "action", "arg", "color", "partner", "priorStage", "outcome", "appearance") if k in w})
                            entry["created"] = c["created"]
                            entry["stage"] = c["stage"] if w["action"] in CROSSING else w.get("stage", c["stage"])
                            if w["action"] == "walk" and w.get("search") and first(c, "quest")["a"] == 3:
                                entry["outcome"] = 3
                        results.append(entry)
                keep = []
                for w in st["wishes"]:
                    c = chars.get(w["char"].lower())
                    if c and c["id"] == w["charId"] and c["last"] >= w["id"]:
                        continue
                    if not c or not c["enabled"] or (c["id"], c["created"]) != (w["charId"], w["created"]):
                        self._note(st, w, "Care dropped because the bird or character changed.")
                    else:
                        keep.append(w)
                st.update(hash=digest, chars=chars, results=results, wishes=keep)
                self._save(owner, st)
            return dict(ok=True, hash=st["hash"], wishes=st["wishes"],
                        active=self.now() - self.visited.get(owner, -60) < 60)

    def taken(self, owner, body):
        with self.lock:
            st = self._read(owner)
            rows = body.get("taken")
            if not isinstance(rows, list):
                return {"error": "Missing launcher receipt."}
            receipts = {r["id"]: r for r in rows if isinstance(r, dict) and number(r.get("id"), 1, MAX_ID)}
            for w in list(st["wishes"]):
                r = receipts.get(w["id"])
                if r and r.get("ok") is True:
                    w["handed"] = True
                elif r and r.get("ok") is False and not w["handed"]:
                    st["wishes"].remove(w)
                    self._note(st, w, text(r.get("why"), 200) or "The launcher couldn't deliver a care request.")
            self._save(owner, st)
            return {"ok": True}

    def phone(self, owner, char, wish=None):
        with self.lock:
            st = self._read(owner)
            now = int(self.now())
            self.visited[owner] = now
            c = st["chars"].get(char.lower())
            def mine(rows):
                return [r for r in rows if r["char"].lower() == char.lower()]
            waiting = mine(st["wishes"])
            out = dict(char=c, waiting=waiting, results=mine(st["results"])[-8:], notes=mine(st["notes"])[-3:], now=now)
            if wish is not None:
                error = check(c, waiting, wish)
                if error or len(st["wishes"]) >= 40:
                    out["error"] = error or "Too many actions waiting for your launcher."
                    return out
                st["seq"] = max(st["seq"] + 1, int(self.now() * 1000))
                w = dict(id=st["seq"], at=now, char=char, charId=c["id"], created=c["created"], handed=False,
                         action=wish["action"], arg=wish["arg"], slot=wish["slot"], days=wish["days"])
                if w["action"] in ROUTINE or w["action"] == "report":
                    w["day"] = c["day"]
                w.update(stage=c["stage"], priorStage=c["stage"], color=c["color"])
                if w["action"] == "retire":
                    # The successful reply may contain an empty stable.
                    w["appearance"] = first(c, "progress")["a"] & 7
                if w["action"] == "date":
                    w["color"] = next(x["b"] for x in rows(c, "sire") if x["a"] == w["slot"])
                    w["partner"] = next(x["b"] for x in rows(c, "dam") if x["a"] == w["days"])
                if w["action"] == "finish":
                    w["outcome"] = first(c, "chick")["c"]
                if w["action"] == "walk" and first(c, "quest")["a"] == 2:
                    w["search"] = True
                st["wishes"].append(w)
                waiting.append(w)
                self._save(owner, st)
                out["ok"] = True
            return out
