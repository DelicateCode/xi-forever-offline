"""Conquest off (conquest_sim.py tally): one tally after a closed server, never a second one (2026-12-17).
Run: python dev/launcher-tests/test_conquest_tally_only.py"""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
import conquest_sim as cs  # noqa: E402

fails = 0


def ok(name, cond):
    global fails
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails += 1


H = 3600
B = cs.ANCHOR + 2900 * cs.WEEK            # a tally moment (Monday 00:00 JST)
step = lambda t: cs.step_of(t)            # noqa: E731

# --- missed_tally ---
due, _ = cs.missed_tally({}, B + 5 * H, None)
ok("first look at a world: no tally", not due)

due, _ = cs.missed_tally({"last_seen": B - 30 * H}, B + 5 * H, None)
ok("closed over the tally: one tally", due)

due, _ = cs.missed_tally({"last_seen": B - 30 * H}, B + 3 * cs.WEEK + 5 * H, None)
ok("closed for weeks: still due (and tally_only runs it once)", due)

due, _ = cs.missed_tally({"last_seen": B + 2 * H}, B + 9 * H, None)
ok("server stopped after the tally (it tallied itself): none", not due)

due, _ = cs.missed_tally({"last_seen": B - 30 * H}, B + 9 * H, B + 2 * H)
ok("launcher crashed, server logs written after the tally: none", not due)

due, _ = cs.missed_tally({"last_seen": B - 30 * H}, B + 9 * H, B - 5 * 60)
ok("server last seen 5 minutes before the tally: in doubt, none", not due)

due, _ = cs.missed_tally({"last_step": step(B + 1 * H)}, B + 9 * H, None)
ok("a simulator stamp after the tally (step floors to the tally): none", not due)

due, _ = cs.missed_tally({"last_step": step(B - 20 * H)}, B + 9 * H, None)
ok("a simulator stamp before the tally: one tally", due)

due, _ = cs.missed_tally({"last_seen": B + 5 * H}, B + 1 * H, None)
ok("clock went backwards: none", not due)


# --- tally_only with a stand-in table ---
class FakeConn:
    pass


rows0 = cs.blank_rows()
rows0[0].update(ctrl=0, prev=0, inf=[100, 500, 50], kills=40, hp=0)       # Bastok leads Ronfaure
rows0[5].update(ctrl=2, prev=2, inf=[0, 0, 0], kills=0, hp=0)              # nobody fights here
rows0[9].update(ctrl=0, prev=0, inf=[10, 0, 0], kills=0, hp=2)             # Home Points, no kills: beastmen
written = []
cs.read_rows = lambda conn: [dict(r, inf=list(r["inf"])) for r in rows0]
cs.write_rows = lambda conn, rows: written.append(rows)
cs.backup = lambda rows: "(backup)"
cs.save_state = lambda state: None
cs.server_last_alive = lambda: None

state = {"last_seen": B - 30 * H}
rows, notes, due = cs.tally_only(FakeConn(), state, B + 3 * cs.WEEK, False)
ok("tally_only: tallied and written once", due and len(written) == 1)
ok("tally_only: Ronfaure to Bastok", rows[0]["ctrl"] == 1 and rows[0]["prev"] == 0)
ok("tally_only: an empty region turns Neutral", rows[5]["ctrl"] == cs.NEUTRAL)
ok("tally_only: Home Points with no kills go to the beastmen", rows[9]["ctrl"] == cs.BEASTMEN)
ok("tally_only: counters reset", rows[0]["inf"] == [0, 0, 0] and rows[0]["kills"] == 0)
ok("tally_only: the time is noted", state["last_seen"] == B + 3 * cs.WEEK)

rows, notes, due = cs.tally_only(FakeConn(), state, B + 3 * cs.WEEK + 2 * H, False)
ok("next PLAY the same week: no second tally", not due and len(written) == 1)

sys.exit(1 if fails else 0)
