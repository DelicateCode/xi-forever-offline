"""Gambits in the XIFO app: the hub's part and the launcher's part together, with a stand-in for the game's part
(the game's own test is dev/gambits-app/t_bridge.mjs: app_gambits.lua with the server's real Rule Set code).

  python dev/armory/test_app_gambits.py
"""
import os
import sys
import tempfile
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))
import app_gambits_hub as H          # noqa: E402
import launcher_app_gambits as L     # noqa: E402

passed = failed = 0


def check(cond, what):
    global passed, failed
    if cond:
        passed += 1
    else:
        failed += 1
        print("FAIL:", what)


class Game:
    """What app_gambits.lua does with the two files, without Lua: every ask answered with two lines and the end mark."""

    def __init__(self, server_dir):
        self.asks, self.answers = L.asks_path(server_dir), L.answers_path(server_dir)
        self.at = 0
        self.seen = []

    def tick(self, in_game=("Hurami",)):
        out = []
        if os.path.exists(self.asks):
            with open(self.asks, "rb") as f:
                f.seek(self.at)
                data = f.read()
            self.at += len(data)
            for line in data.decode().splitlines():
                ask_id, char, what = line.split("\t", 2)
                self.seen.append(what)
                if char not in in_game:
                    out.append(f"{ask_id}\t{char}\t!offline\n")
                    continue
                req = what.split()[2] if len(what.split()) > 2 else "-"
                if what.startswith("gsq "):
                    out.append(f"{ask_id}\t{char}\tGSQ|{req}|one|{what.split()[1]}\n")
                    out.append(f"{ask_id}\t{char}\tGSQ|{req}|end|1\n")
                out.append(f"{ask_id}\t{char}\t.\n")
        out.append("0\t*\t!who 1 " + " ".join(in_game) + "\n")
        with open(self.answers, "ab") as f:
            f.write("".join(out).encode())


with tempfile.TemporaryDirectory() as tmp:
    os.makedirs(L.folder(tmp))
    clock = [1000.0]
    hub = H.AppGambits(None, threading.RLock(), now=lambda: clock[0])
    relay = L.Relay(now=lambda: clock[0])
    game = Game(tmp)

    def call(path, body):
        assert path == "/armory/api/gambits/relay"
        return hub.relay("owner1", body)

    # a page asks; nothing has reached the game yet
    out = hub.talk("owner1", "Hurami", {"sid": "pageaaaa1", "after": 0, "lines": ["gsq hello 1001", "!gsq mates 1002", "gm hide", "squad equip 1 2",
                                                                        "squad ruleset 1 3"]})
    check(out["launcher"] is None and out["waiting"] == 3 and len(out["refused"]) == 2, f"three lines wait, two are refused: {out}")
    check(hub.talk("owner1", "Hurami", {"sid": "x"}).get("error"), "a page id that is no id is refused")
    # the launcher's talk: the asks go into the game's file, in order
    got = relay.once(tmp, call)
    check(got == (3, 0, True), f"three asks passed on, a page is open: {got}")
    lines = open(L.asks_path(tmp), encoding="utf-8").read().splitlines()
    check([x.split("\t")[2] for x in lines] == ["gsq hello 1001", "gsq mates 1002", "squad ruleset 1 3"] and all(x.split("\t")[1] == "Hurami" for x in lines),
          f"the asks file: {lines}")
    check(relay.once(tmp, call)[0] == 0 and len(open(L.asks_path(tmp)).read().splitlines()) == 3, "the same asks are not written twice")
    # the game answers; the launcher sends the answers; the page gets them, in order, once
    game.tick()
    clock[0] += 1
    got = relay.once(tmp, call)
    check(got[1] == 8, f"eight answer lines sent (two asks with two lines and an end mark each, one end mark, who): {got}")
    out = hub.talk("owner1", "Hurami", {"sid": "pageaaaa1", "after": 0})
    texts = [row[1].split("\t", 1)[1] for row in out["answers"]]
    check(texts == ["GSQ|1001|one|hello", "GSQ|1001|end|1", ".", "GSQ|1002|one|mates", "GSQ|1002|end|1", ".", "."], f"the page's answers: {texts}")
    check(out["in_game"] == ["Hurami"] and out["who_age"] == 0 and out["waiting"] == 0, f"who is in game: {out['in_game']} {out['who_age']}")
    check(hub.talk("owner1", "Hurami", {"sid": "pageaaaa1", "after": out["last"]})["answers"] == [], "nothing twice")
    # another page of the same player does not see the first page's answers; another player sees nothing at all
    check(hub.talk("owner1", "Hurami", {"sid": "pagebbbb2", "after": 0})["answers"] == [], "another page gets none of it")
    check(hub.talk("owner2", "Hurami", {"sid": "pageaaaa1", "after": 0})["answers"] == [], "another player gets none of it")
    # a character that is not in game
    hub.talk("owner1", "Kurami", {"sid": "pagecccc3", "after": 0, "lines": ["gsq hello 7"]})
    relay.once(tmp, call)
    game.tick()
    relay.once(tmp, call)
    out = hub.talk("owner1", "Kurami", {"sid": "pagecccc3", "after": 0})
    check([row[1].split("\t", 1)[1] for row in out["answers"]] == ["!offline"], f"not in game: {out['answers']}")
    # an ask the launcher never takes is dropped after a while; the fast talks stop when no page talks
    hub.talk("owner1", "Hurami", {"sid": "pageaaaa1", "after": 0, "lines": ["gsq list 9 WHM"]})
    clock[0] += H.ASK_LIFE + 1
    got = relay.once(tmp, call)
    check(got[0] == 0 and got[2] is False, f"an old ask is dropped and no page is open: {got}")
    # a launcher that starts later does not send what was answered before it started (only who is in game)
    relay2 = L.Relay(now=lambda: clock[0])
    rows = relay2.read_answers(tmp)
    check(len(rows) <= 1 and all(r[0] == 0 for r in rows), f"a new launcher sends no old answers: {rows}")
    # the game started its answers file again: read from its start
    open(L.answers_path(tmp), "wb").write(b"5\tHurami\tGSQ|1|x\n")
    check(relay.read_answers(tmp) == [[5, "Hurami", "GSQ|1|x"]], "the answers file started again is read from its start")
    # half a line waits for its end
    with open(L.answers_path(tmp), "ab") as f:
        f.write(b"6\tHurami\tGSQ|2")
    check(relay.read_answers(tmp) == [], "half a line waits")
    with open(L.answers_path(tmp), "ab") as f:
        f.write(b"|y\n")
    check(relay.read_answers(tmp) == [[6, "Hurami", "GSQ|2|y"]], "and is sent whole")
    # the fast talks: started by a page that is open, stopped by themselves
    hub.talk("owner1", "Hurami", {"sid": "pageaaaa1", "after": 0, "lines": ["gsq hello 55"]})
    naps = []

    def nap(seconds):
        naps.append(seconds)
        clock[0] += max(seconds, 1)
        game.tick()

    fast = L.Fast(relay, now=lambda: clock[0], sleep=nap)
    fast.until = clock[0] + L.FAST_FOR
    fast.run(tmp, call)
    out = hub.talk("owner1", "Hurami", {"sid": "pageaaaa1", "after": 0})
    check(any(row[1].endswith("GSQ|55|one|hello") for row in out["answers"]), "the fast talks carried the ask and its answer")
    check(naps and naps[0] == 0.4 and clock[0] >= fast.until, f"sooner after an ask, and they stop by themselves: {naps[:3]} ... {len(naps)} naps")

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
