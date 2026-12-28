"""Gambits in the XIFO app (2026-12-18): the hub's part.

The app shows the Gambits add-on's own window as a page (static/gambits). What the add-on would type into the game's
chat is passed on from here to the player's launcher, which hands it to the player's own game; the game's answers come
back the same way. The hub decides nothing about Rule Sets and keeps nothing: it holds lines for a moment, in memory.

  the page (paired phone):  GET  /armory/api/gambits        -> {"chars": [your characters], "in_game": [...], "launcher"}
                            POST /armory/api/gambits/talk   {"char", "sid", "after", "lines": ["gsq hello 1001", ...]}
                            -> {"answers": [[n, text], ...], "last": n, "launcher": seconds since the launcher was here
                                (None = never), "in_game": [names], "who_age": seconds since the game last said who is
                                in, "waiting": lines of this page not taken by the launcher yet}
  the launcher (its key):   POST /armory/api/gambits/relay  {"answers": [[ask id, char, text], ...], "taken": ask id}
                            -> {"ok", "asks": [[ask id, char, line], ...], "active": a page is open now}

An ask id is the time in milliseconds and only grows. Only Gambits editor lines and the paired squad form are accepted.
The game checks again. Answers reach only the page that asked (its "sid").
"""
import re
import threading
import time

MAX_LINE = 160
MAX_WAITING = 400           # asks waiting for one launcher
MAX_ANSWERS = 8000          # answer lines kept for one page
MAX_SESSIONS = 6            # pages of one player at a time
ASK_LIFE = 90               # seconds an ask waits for the launcher
SESSION_LIFE = 600          # seconds a page is remembered after it last asked
ACTIVE_FOR = 25             # seconds after a page's last talk the launcher keeps looking often
OK_LINE = re.compile(r"^(gsq \S.*|squad (ruleset|reapply)( .*)?)$")
MATE_TARGET = r"(?:[1-9]|1[0-8]) [1-9][0-9]{0,9}"
MATE_LINE = re.compile(r"squadmates (?:list|new [A-Za-z]{3,15} [A-Z]{3}|"
                       rf"job {MATE_TARGET} [A-Z]{{3}}|sub {MATE_TARGET} (?:[A-Z]{{3}}|none)|"
                       rf"rename {MATE_TARGET} [A-Za-z]{{3,15}})")
EDIT_LIFE = 15
SID = re.compile(r"^[A-Za-z0-9]{6,32}$")


def _text(v, limit):
    return "".join(ch for ch in str(v if v is not None else "") if ch.isprintable())[:limit]


class AppGambits:
    def __init__(self, folder=None, lock=None, now=time.time):
        self.now = now
        self.lock = lock or threading.RLock()
        self.state = {}          # owner -> {"asks": [...], "sessions": {sid: {...}}, "ids": {ask id: sid}, ...}

    def _of(self, owner):
        st = self.state.get(owner)
        if st is None:
            st = self.state[owner] = {"asks": [], "sessions": {}, "ids": {}, "last_id": 0, "launcher": None,
                                      "in_game": [], "who_at": None, "talk_at": 0}
        return st

    def _sweep(self, st):
        t = self.now()
        st["asks"] = [a for a in st["asks"] if t - a["at"] < a.get("life", ASK_LIFE)]
        for sid in [s for s, v in st["sessions"].items() if t - v["at"] > SESSION_LIFE]:
            del st["sessions"][sid]
        live = set(st["sessions"])
        if len(st["ids"]) > 4000:
            st["ids"] = {k: v for k, v in st["ids"].items() if v in live and t - k / 1000.0 < 900}

    # ---------------------------------------------------------------- the page
    def talk(self, owner, char, body):
        sid = str(body.get("sid") or "")
        if not SID.match(sid):
            return {"error": "bad page id"}
        lines = body.get("lines") if isinstance(body.get("lines"), list) else []
        try:
            after = max(0, int(body.get("after") or 0))
        except (TypeError, ValueError):
            after = 0
        with self.lock:
            st = self._of(owner)
            self._sweep(st)
            t = self.now()
            sess = st["sessions"].get(sid)
            if sess is None:
                if len(st["sessions"]) >= MAX_SESSIONS:
                    oldest = min(st["sessions"], key=lambda s: st["sessions"][s]["at"])
                    del st["sessions"][oldest]
                sess = st["sessions"][sid] = {"char": char, "at": t, "n": 0, "answers": []}
            if sess.get("squad") and sess["char"] != char:
                return {"error": "Refresh the selected character's squad."}
            sess["at"], sess["char"] = t, char
            st["talk_at"] = t
            refused = []
            for raw in lines[:200]:
                line = _text(raw, MAX_LINE + 1).lstrip("!")
                mate = bool(line == raw and MATE_LINE.fullmatch(line))
                if len(line) > MAX_LINE or not (OK_LINE.fullmatch(line) or mate):
                    refused.append(line[:40])
                    continue
                # One fresh page id per squad request. An edit cannot be
                # retransmitted from the same screen or queued while offline.
                if sess.get("squad") or (mate and (len(lines) != 1 or sess["n"])):
                    refused.append(line[:40])
                    continue
                if len(st["asks"]) >= MAX_WAITING:
                    refused.append(line[:40])
                    continue
                edit = mate and line != "squadmates list"
                if edit and (st["who_at"] is None or not 0 <= t - st["who_at"] < EDIT_LIFE
                             or char not in st["in_game"]):
                    return {"error": "Log in as this character, then refresh your live squad."}
                if edit and t - st.get("last_edit", -1) < 1:
                    return {"error": "Wait a second, then refresh the live squad."}
                if edit:
                    st["last_edit"] = t
                if mate:
                    sess["squad"] = True
                st["last_id"] = max(st["last_id"] + 1, int(t * 1000))
                st["asks"].append({"id": st["last_id"], "char": char, "line": line, "at": t, "sid": sid,
                                   "life": EDIT_LIFE if edit else ASK_LIFE})
                st["ids"][st["last_id"]] = sid
            answers = [[n, text] for n, text in sess["answers"] if n > after]
            return {
                "answers": answers[:1500],
                "last": answers[min(len(answers), 1500) - 1][0] if answers else after,
                "more": len(answers) > 1500,
                "launcher": None if st["launcher"] is None else round(t - st["launcher"], 1),
                "in_game": list(st["in_game"]),
                "who_age": None if st["who_at"] is None else round(t - st["who_at"], 1),
                "waiting": sum(1 for a in st["asks"] if a["sid"] == sid),
                "refused": refused,
            }

    def phone(self, owner, names):
        """What the page asks first: whose Rule Sets it can open, and who is in game now."""
        with self.lock:
            st = self._of(owner)
            t = self.now()
            fresh = st["who_at"] is not None and t - st["who_at"] < 30
            return {"chars": [str(n) for n in (names or [])], "in_game": list(st["in_game"]) if fresh else [],
                    "launcher": None if st["launcher"] is None else round(t - st["launcher"], 1)}

    # ---------------------------------------------------------------- the launcher
    def relay(self, owner, body):
        with self.lock:
            st = self._of(owner)
            self._sweep(st)
            t = self.now()
            st["launcher"] = t
            try:
                taken = int(body.get("taken") or 0)
            except (TypeError, ValueError):
                taken = 0
            if taken:
                st["asks"] = [a for a in st["asks"] if a["id"] > taken]
            for row in (body.get("answers") if isinstance(body.get("answers"), list) else [])[:6000]:
                if not (isinstance(row, list) and len(row) == 3):
                    continue
                try:
                    ask_id = int(row[0])
                except (TypeError, ValueError):
                    continue
                text = _text(row[2], 400)
                if ask_id == 0:
                    if text.startswith("!who "):
                        st["in_game"] = [_text(n, 20) for n in text.split()[2:][:40]]
                        st["who_at"] = t
                    continue
                sess = st["sessions"].get(st["ids"].get(ask_id))
                if sess is None or (sess.get("squad") and row[1] != sess["char"]):
                    continue
                sess["n"] += 1
                sess["answers"].append((sess["n"], f"{ask_id}\t{text}"))
                if len(sess["answers"]) > MAX_ANSWERS:
                    del sess["answers"][: len(sess["answers"]) - MAX_ANSWERS]
            return {
                "ok": True,
                "asks": [[a["id"], a["char"], a["line"]] for a in st["asks"]],
                "active": t - st["talk_at"] < ACTIVE_FOR,
            }

    def save(self):
        return None
