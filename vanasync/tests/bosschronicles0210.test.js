// (0.21.0) J-NULL and NØX's Boss Chronicles Vol. 01: the four recordings, their album, no Radio, and the victory fanfare.
// Rules on made-up reports: no game and no listening here. DIST and VF numbers are the handoff's own acceptance cases.
import test from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { BOSSES, BATTLE_SETS, CombatState, FANFARE, albumOf, bossSettings, fanfareNow, offerNewAlbums, playbackReason, queueOf,
  radioEligible, radioPool, releaseNoticeText, select, settings } from "../app/core.js";

const here = path => new URL("../" + path, import.meta.url);
const read = path => JSON.parse(readFileSync(here(path), "utf8"));
const catalog = read("catalog.json"), pack = read("battle-pack.json");
const album = catalog.sets.find(s => s.id === "A009");
const ids = album.tracks.map(t => t.id);
// the library as the host tells it (server.py load_shared)
const library = { sets: catalog.sets.map(({ tracks, ...s }) => s), tracks: Object.fromEntries(catalog.sets.flatMap(s =>
  s.tracks.map(t => [t.id, { ...t, set: s.id, group: s.group, album: s.name, origin: "bundled",
    role: t.role || (s.group === "album" ? "listening" : ""), ...(s.radio === false ? { radio: false } : {}) }]))) };

test("DIST-01: J's four recordings, his titles and order, the delivered bytes, once each", () => {
  assert.deepEqual(album.tracks.map(t => t.title), ["The Tunnels Have Teeth | BOSS-001", "A Throne Built on Sorrow | BOSS-002A",
    "When the Crown Breaks | BOSS-002B", "VanaSync Boss Victory Fanfare | FAN-001"]);
  assert.deepEqual([album.name, album.artist, album.size, album.radio],
    ["Melodies of Forever — Boss Chronicles Vol. 01", "J-NULL × NØX", 4, false]);
  const files = pack.extras.filter(e => e.file.startsWith("BOSS CHRONICLES 01-"));
  assert.deepEqual(files.map(e => e.sha256.slice(0, 32)), ids);
  for (const e of files) assert.equal(createHash("sha256").update(readFileSync(here("battle-pack/" + e.file))).digest("hex"), e.sha256);
  assert.deepEqual([BOSSES[1].tracks[0], ...BOSSES[0].tracks, FANFARE], ids);
  assert.equal(albumOf(ids[0], library), album.name);
});

test("DIST-06, DIST-08: never on Radio, whatever the settings say; nothing else is chosen by it", () => {
  assert.equal(ids.some(id => radioEligible(library.tracks[id])), false);
  const prefs = settings({});
  offerNewAlbums(prefs, library);
  assert.equal(prefs.radio.includes("A008"), true);
  assert.equal(prefs.radio.includes("A009") || prefs.radioKnown.includes("A009"), false);
  const forced = settings({ radio: ["A009", "A008"], radioKnown: ["A009"] });       // a hand-made or future setting
  assert.equal(radioPool(forced, library).some(id => ids.includes(id)), false);
  assert.equal(radioPool(settings({ radio: ["A009"] }), library).length, 0);
  assert.equal(BATTLE_SETS.length, 7);
  assert.equal(Object.values(pack).flat().filter(e => e.slot && /BOSS CHRON/.test(e.file)).length, 0);
});

test("DIST-02, manual listening: the album plays in Playlist Mode in J's order; the notice does not promise Radio", () => {
  assert.deepEqual(queueOf(settings({ active: "set:A009" }), library), ids);
  assert.equal(releaseNoticeText(ids, library), "4 new songs available — " + album.name);
  assert.match(releaseNoticeText([ids[0]], library), /\(Available in Albums\)$/);
});

// ---------- the fanfare ----------
const base = { engaged: false, battle: false, threat: false, members: 1, alliance: false, zone: 165, cutscene: false };
const SL = (phase, state = "active", ep = 7) => ({ boss: { key: "shadow_lord", phase, state, ep } });
const GV = (state = "active", ep = 9) => ({ zone: 174, boss: { key: "guivre", phase: 1, state, ep } });
const MOG = "f".repeat(32);
function player(fanfare, more = {}, bosses = {}) {
  const prefs = settings({ mode: "Resonance", slots: { solo: "1".repeat(32) }, grace: 5,
    bosses: { on: true, mode: "vanasync", fanfare, ...bosses }, ...more });
  const state = new CombatState();
  let t = 0;
  const say = (snapshot, dt = 1000) => {
    t += dt;
    if (snapshot) state.update({ ...base, ...snapshot }, t);
    const plan = select(prefs, state, t, false, { library, queue: [MOG] });
    return plan.stack.find(x => x.ownership === "custom")?.id ?? "game";
  };
  return Object.assign(say, { state, prefs });
}
const beat = play => { play(SL(1)); play({ ...SL(1, "gap"), cutscene: true }); play(SL(2)); return play(SL(2, "won"), 100); };

test("VF02, VF11: off by default; chosen, it plays once, its delay after the last form fell, then the game's music", () => {
  assert.equal(settings({}).bosses.fanfare.source, "off");
  const quiet = player({});
  assert.equal(beat(quiet), ids[2], "off: the boss track stays for the last second, as before");
  assert.equal(quiet({}, 3000), "game");
  const play = player({ source: "vanasync" });
  assert.equal(beat(play), "game", "the boss's track makes way at once");
  assert.equal(play({}, 1000), "game");
  assert.equal(play(null, 1600), FANFARE);
  play.state.victory.started = true;
  assert.equal(play(null, 8000), FANFARE, "whole, also past the window: it had begun");
  play.state.endVictory();
  assert.equal(play(null, 10), "game");
  const linger = player({ source: "vanasync" });          // the battle music's last seconds outlast a short fanfare
  beat(linger);
  linger.state.endVictory();
  assert.equal(linger({ ...SL(2, "won"), engaged: true, battle: true }, 1000), "game", "VF05: no second one, and no boss track again");
  assert.equal(linger.state.victory, null);
});

test("VF01, VF04: no fanfare for the first form, a fight left, a despawn, or a report that starts with won", () => {
  const play = player({ source: "vanasync", delay: 0 });
  play(SL(1)); play({ ...SL(1, "gap"), cutscene: true });
  assert.equal(play.state.victory, null);
  play({}); assert.equal(play.state.victory, null, "left between the forms");
  const late = player({ source: "vanasync", delay: 0 });
  assert.notEqual(late(SL(2, "won")), FANFARE);
  assert.equal(late.state.victory, null);
  const gone = player({ source: "vanasync", delay: 0 });
  gone(GV()); gone({ zone: 174 });
  assert.equal(gone.state.victory, null);
});

test("VF03, VF08, VF09: Guivre, with a custom track from its place; the choice survives a restart", () => {
  const play = player({ source: "custom", id: MOG, from: 12, length: 4, delay: 0 }, {}, { mode: "native" });
  play({ ...GV(), engaged: true, battle: true });
  assert.equal(play({ ...GV("won"), engaged: true, battle: true }, 100), MOG, "also after the game's own fight music");
  const cue = fanfareNow(play.prefs, play.state, 1100);
  assert.deepEqual([cue.from, cue.length], [12, 4]);
  const again = settings(JSON.parse(JSON.stringify(play.prefs)));
  assert.deepEqual(again.bosses.fanfare, play.prefs.bosses.fanfare);
  assert.deepEqual(bossSettings({ fanfare: { source: "native", id: "x", from: -5, length: 99, delay: "a" } }).fanfare,
    { source: "off", id: "", from: 0, length: 15, delay: 2.5 });
  const unset = player({ source: "custom" });
  assert.equal(beat(unset), ids[2], "nothing picked: as if off");
});

test("VF10: a cutscene, a new fight, a zone and time all keep it from coming late", () => {
  const scene = player({ source: "vanasync" });
  beat(scene);
  assert.equal(scene({ cutscene: true }, 3000), "game");
  assert.equal(scene({}, 1000), FANFARE, "a short scene: still within ten seconds");
  const long = player({ source: "vanasync" });
  beat(long); long({ cutscene: true }, 3000);
  assert.equal(long({}, 9000), "game", "a long scene: never");
  const fight = player({ source: "vanasync" });
  beat(fight); fight({ engaged: true, battle: true }, 500);
  assert.equal(fight.state.victory, null);
  const zone = player({ source: "vanasync" });
  beat(zone); zone({ zone: 100 }, 500);
  assert.equal(zone(null, 3000), "game");
  const list = player({ source: "vanasync" }, { listen: "playlist" });
  beat(list);
  assert.equal(list({}, 3000), MOG, "a playlist plays on");
  const off = player({ source: "vanasync" }, {}, { on: false });
  beat(off);
  assert.equal(off({}, 3000), "game");
});

test("the line that says why it plays", () => {
  assert.equal(playbackReason({ listen: "game", live: true, key: "fanfare/guivre/9", channel: "battle" }),
    "Boss Encounter Melodies • Victory fanfare");
});
