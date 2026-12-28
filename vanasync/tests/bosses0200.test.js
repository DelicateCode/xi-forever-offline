// (0.20.0) J-NULL and NØX's Boss Chronicles pilot v1.3: Boss Encounter Melodies. The rules, on a made-up timeline of
// add-on reports: no game and no listening here. The test ids of 03_Acceptance_Tests.csv are named where one is covered.
import test from "node:test";
import assert from "node:assert/strict";
import { BOSSES, BATTLE_SETS, CombatState, bossNow, bossSettings, bossTrack, playbackReason, select, settings } from "../app/core.js";

const id = c => c.repeat(32);
const [SOLO, A, B, SONG] = [id("1"), id("a"), id("b"), id("c")];
const library = { sets: [], tracks: Object.fromEntries([SOLO, A, B, SONG].map(k => [k, { title: k[0] }])) };
const defaults = { solo: SOLO, party: SOLO, alliance: SOLO };
const make = (bosses, more = {}) => settings({ mode: "Resonance", slots: defaults, grace: 5, bosses, ...more });
const custom = (all, parts = []) => ({ on: true, set: { shadow_lord: { mode: "custom", all, parts }, guivre: { mode: "custom", all } } });
const SL = (phase, state = "active", ep = 7) => ({ key: "shadow_lord", phase, state, ep });
const GV = (state = "active", ep = 9) => ({ key: "guivre", phase: 1, state, ep });
const base = { engaged: false, battle: false, threat: false, members: 1, alliance: false, zone: 165, cutscene: false };

// feeds reports the way the player does (only a change arrives) and says what the live game would hear
function player(prefs, ctx = {}) {
  const state = new CombatState();
  let last = "", t = 0;
  return (snapshot, dt = 1000) => {
    t += dt;
    const next = { ...base, ...snapshot }, key = JSON.stringify(next);
    if (key !== last) { last = key; state.update(next, t); }
    const plan = select(prefs, state, t, false, { defaults, library, queue: [SONG], ...ctx });
    const top = plan.stack.find(x => x.ownership === "custom");
    return top ? { id: top.id, key: top.key, plan, state } : { id: "game", key: "", plan, state };
  };
}

test("UI01, COMP02: off for every install, and off means exactly the older plan", () => {
  assert.deepEqual(settings({}).bosses, { v: 1, on: false, mode: "native",
    set: { shadow_lord: { mode: "", all: "", parts: ["", ""] }, guivre: { mode: "", all: "", parts: [""] } },
    fanfare: { source: "off", id: "", from: 0, length: 6, delay: 2.5 } });      // (0.21.0)
  const steps = [{}, { boss: SL(1) }, { boss: SL(1), engaged: true, battle: true }, { boss: SL(1, "gap"), cutscene: true },
    { boss: SL(2) }, { boss: SL(2), engaged: true, battle: true }, {}, {}, { zone: 100 }];
  const off = make({ ...custom(A), on: false });
  const withBoss = player(off), without = player(off);
  for (const step of steps) {
    const { boss, ...plain } = step;
    assert.deepEqual(withBoss(step).plan, without(plain).plan);
  }
});

test("COMP03: on, but in no registered fight: the same plan as off, for every battle set and way to listen", () => {
  for (const battleSet of BATTLE_SETS) for (const listen of ["game", "playlist", "radio", "fishing"]) {
    const on = player(make(custom(A), { battleSet, listen })), off = player(make({}, { battleSet, listen }));
    for (const step of [{}, { engaged: true, battle: true }, {}, { mount: true }, { cutscene: true }, { fishing: true }, { zone: 5 }])
      assert.deepEqual(on(step).plan, off(step).plan);
  }
});

test("SL01, SL03-SL07, SL13, SL14: the Shadow Lord from the door to the end", () => {
  const play = player(make(custom("", [A, B])));
  assert.equal(play({}).id, "game", "SL02: in the Throne Room, no fight");
  assert.equal(play({ boss: SL(1), cutscene: true }).id, "game", "a cutscene on entering keeps the game's music");
  const first = play({ boss: SL(1) });
  assert.equal(first.id, A, "before anyone draws");
  for (const step of [{ engaged: true, battle: true }, { engaged: false, battle: true }, {}, { engaged: true, battle: true }])
    assert.equal(play({ boss: SL(1), ...step }).key, first.key, "drawing, sheathing and targets change nothing");
  assert.equal(play({ boss: SL(1, "gap") }).id, A, "the first form fell; the cutscene has not begun");
  assert.equal(play({ boss: SL(1, "gap"), cutscene: true }).id, "game");
  assert.equal(play({ boss: SL(2), cutscene: true }).id, "game", "SL14: the second form waits for the cutscene");
  const second = play({ boss: SL(2) });
  assert.equal(second.id, B);
  assert.equal(play({ boss: SL(2), engaged: true, battle: true }).id, B);
  assert.equal(play({ boss: SL(2, "won"), engaged: true, battle: true }).id, B, "no ordinary theme for the last second");
  const after = play({});
  assert.equal(after.id, "game", "no ordinary battle theme after the victory");
  assert.equal(after.plan.phase, "exploration");
  assert.equal(play({ engaged: true, battle: true, zone: 100 }).id, SOLO, "COMP05: the next fight is an ordinary one");
  assert.equal(play({ zone: 100 }).id, SOLO, "with its usual seconds after it");
});

test("SL15, SL16: the cutscene ends before the second form is there: the game's music until it is", () => {
  const play = player(make(custom("", [A, B])));
  play({ boss: SL(1) }); play({ boss: SL(1, "gap"), cutscene: true });
  assert.equal(play({ boss: SL(1, "gap") }).id, "game");
  assert.equal(play({ boss: SL(2) }).id, B);
});

test("SL06, HP03: a late or repeated report never goes back to an earlier part; another fight starts fresh", () => {
  const play = player(make(custom("", [A, B])));
  play({ boss: SL(1) }); play({ boss: SL(2) });
  assert.equal(play({ boss: SL(1) }).id, B);
  assert.equal(play({ boss: SL(1, "gap"), cutscene: false }).id, B);
  play({ boss: SL(2, "won") });
  assert.equal(play({ boss: SL(2) }).state.game.boss.state, "won");
  assert.equal(play({ boss: SL(1, "active", 8) }).id, A);
});

test("SL08, SL09, R04: leaving, dying and the game going away end it at once; joining late plays Part II", () => {
  const play = player(make(custom("", [A, B])));
  assert.equal(play({ boss: SL(2) }).id, B, "the add-on was loaded in the second part");
  assert.equal(play({ zone: 230 }).id, "game");
  const again = play({ boss: SL(1, "gap", 11), cutscene: true });
  again.state.update({ ...again.state.game, boss: null, engaged: false, cutscene: false }, 1e6);   // pollGame's disconnect
  assert.equal(bossNow(make(custom(A)), again.state), null);
  assert.equal("boss" in again.state.game, false);
});

test("SL10: one track for both parts keeps its key, so it plays on; SL11: a part's own choice wins", () => {
  const same = player(make(custom(A)));
  assert.equal(same({ boss: SL(1) }).key, same({ boss: SL(2) }).key);
  const mixed = player(make(custom(A, ["", "native"])));
  assert.equal(mixed({ boss: SL(1) }).id, A);
  assert.equal(mixed({ boss: SL(2), engaged: true, battle: true }).id, "game", "never the ordinary battle theme");
});

test("GV02-GV05: Guivre: one cue, then the music of the moment", () => {
  const play = player(make(custom(A)));
  const cue = play({ zone: 174, boss: GV(), engaged: true, battle: true });
  assert.equal(cue.id, A);
  assert.equal(play({ zone: 174, boss: GV(), battle: true }).key, cue.key);
  assert.equal(play({ zone: 174, engaged: true, battle: true }).id, SOLO, "an ordinary monster is still on us");
  assert.equal(play({ zone: 174 }).id, SOLO);
  const native = player(make({ on: true }));
  assert.equal(native({ zone: 174, boss: GV(), engaged: true, battle: true }).id, "game");
});

test("SL17, UI06: J's recordings (0.21.0), or the game's own music when nothing is picked, gives the game's own music and says why", () => {
  for (const boss of BOSSES) boss.parts.forEach((_, i) => {
    assert.deepEqual(bossTrack(make({ on: true, mode: "vanasync" }), boss.key, i + 1), { id: boss.tracks[i], why: "" });
    assert.match(boss.tracks[i], /^[0-9a-f]{32}$/);
    assert.deepEqual(bossTrack(make(custom("")), boss.key, i + 1), { id: "", why: "unset" });
  });
  assert.equal(player(make({ on: true, mode: "vanasync" }))({ boss: SL(1), engaged: true, battle: true }).id, BOSSES[0].tracks[0]);
  assert.deepEqual(bossTrack(make(custom(A)), "someone_else", 1), { id: "", why: "" });
  assert.equal(player(make(custom(A)))({ boss: { ...SL(1), key: "someone_else" }, engaged: true, battle: true }).id, SOLO);
});

test("R02: a playlist plays on through a boss fight, unless it is set to switch to battle music", () => {
  const stays = player(make(custom(A), { listen: "playlist" }));
  assert.equal(stays({ boss: SL(1), engaged: true, battle: true }).id, SONG);
  const switches = player(make(custom(A), { listen: "playlist", interrupt: true }));
  assert.equal(switches({ boss: SL(1) }).id, SONG, "not before the fighting starts");
  assert.equal(switches({ boss: SL(1), engaged: true, battle: true }).id, A);
});

test("UI04, UI05: the choices survive a restart and broken settings; the other settings are not touched", () => {
  const before = make(custom(A, [B, "native"]), { battleSet: "v4", radio: ["A001"] });
  assert.deepEqual(settings(JSON.parse(JSON.stringify(before))), before);
  assert.deepEqual(settings({ ...before, bosses: undefined }).slots, before.slots);
  for (const odd of [null, 5, "x", [], { set: 3 }, { set: { shadow_lord: { mode: "loud", all: "x", parts: "y" } } }])
    assert.deepEqual(bossSettings(odd), bossSettings());
});

test("the line that says why this plays names the boss", () => {
  const args = { listen: "game", live: true, bossText: "Shadow Lord · Part II" };
  assert.equal(playbackReason({ ...args, key: "boss/shadow_lord/7", channel: "battle" }),
    "Boss Encounter Melodies • Shadow Lord · Part II • Automatically selected");
  assert.match(playbackReason(args), /^The game's own music • Shadow Lord · Part II/);
});
