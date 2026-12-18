// (0.15.0) J's Windows Media Controls handoff (revision 3): the rules of app/media.js, and that the player is wired to
// them. Simulated: no keyboard, headset or Windows here (see handoff/REPORT-0.15.0.md for what that leaves untested).
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { MEDIA_MODES, MEDIA_COMMANDS, mediaSettings, episodeMarks, markEpisode, resumeAt, mediaPlan, planKey, MediaGate,
  RadioHistory, radioBack, volumeKey } from "../app/media.js";
import { settings, KEYS, LISTEN, Radio } from "../app/core.js";

const read = name => readFileSync(fileURLToPath(new URL("../" + name, import.meta.url)), "utf8");
const E1 = "a".repeat(32), E2 = "b".repeat(32), E3 = "c".repeat(32);
const track = { title: "Loaded Dice — Corsair", artist: "CANDESCENCE", album: "Gilded Empire", art: "" };
const state = (more = {}) => ({ enabled: true, emergency: false, listen: "playlist", paused: false, canNext: true,
  canPrevious: true, keys: true, session: true, track, ...more });

test("the four settings: keys, Now Playing and podcast place on, own volume off; kept as chosen", () => {
  assert.deepEqual(mediaSettings(), { keys: true, session: true, podcastMemory: true, ownVolume: false, unmute: null });
  assert.deepEqual(settings().media, mediaSettings());
  const chosen = { keys: false, session: false, podcastMemory: false, ownVolume: true, unmute: 0.35 };
  assert.deepEqual(settings(JSON.parse(JSON.stringify(settings({ media: chosen })))).media, chosen);
  assert.equal(mediaSettings({ unmute: 7 }).unmute, null);
  assert.equal(mediaSettings("x").keys, true);
  // an install from before 0.15.0 has no "media" at all: the defaults, nothing else changed
  assert.equal(settings({ listen: "radio", nowPlaying: true }).nowPlaying, true);
});

test("Playlist, Podcasts and Radio answer every command; every other mode ignores them", () => {
  assert.deepEqual(MEDIA_MODES, ["playlist", "radio", "podcast"]);
  for (const listen of MEDIA_MODES) {
    const plan = mediaPlan(state({ listen }));
    assert.equal(plan.commands, true);
    for (const name of MEDIA_COMMANDS) assert.equal(plan.actions[name], "run", listen + " " + name);
  }
  for (const listen of LISTEN.filter(mode => !MEDIA_MODES.includes(mode))) {
    const plan = mediaPlan(state({ listen }));
    assert.equal(plan.commands, false, listen);
    // a handler that does nothing for Play / Pause / Stop (else the browser pauses the page's audio itself) ...
    for (const name of ["play", "pause", "stop"]) assert.equal(plan.actions[name], "ignore", listen + " " + name);
    // ... and Next / Previous are not offered at all
    assert.equal(plan.actions.nexttrack, "off");
    assert.equal(plan.actions.previoustrack, "off");
    // Windows is shown nothing of Game Sync's music
    assert.equal(plan.metadata, null);
    assert.equal(plan.playbackState, "none");
  }
});

test("before the music is started, and with the game's own music back (F8), nothing answers", () => {
  for (const more of [{ enabled: false }, { emergency: true }]) {
    const plan = mediaPlan(state(more));
    assert.equal(plan.commands, false);
    assert.equal(plan.actions.pause, "ignore");
    assert.equal(plan.metadata, null);
  }
});

test("Next and Previous are only offered when there is somewhere to go", () => {
  assert.equal(mediaPlan(state({ canNext: false })).actions.nexttrack, "off");
  assert.equal(mediaPlan(state({ canNext: false })).actions.previoustrack, "run");
  assert.equal(mediaPlan(state({ canPrevious: false })).actions.previoustrack, "off");
  assert.equal(mediaPlan(state({ canPrevious: false })).actions.pause, "run");
});

test("Enable hardware media controls off: no command runs, the display stays", () => {
  const plan = mediaPlan(state({ keys: false }));
  assert.equal(plan.commands, false);
  assert.deepEqual(plan.actions, { play: "ignore", pause: "ignore", stop: "ignore", nexttrack: "off", previoustrack: "off" });
  assert.equal(plan.metadata.title, track.title);
});

test("Windows Now Playing off: nothing is published, the keys still work", () => {
  const plan = mediaPlan(state({ session: false }));
  assert.equal(plan.metadata, null);
  assert.equal(plan.playbackState, "none");
  assert.equal(plan.actions.nexttrack, "run");
  const both = mediaPlan(state({ session: false, keys: false }));
  assert.equal(both.metadata, null);
  assert.equal(both.commands, false);
});

test("what Windows is shown: title, artist, album, and whether it plays", () => {
  const plan = mediaPlan(state());
  assert.deepEqual(plan.metadata, { title: "Loaded Dice — Corsair", artist: "CANDESCENCE", album: "Gilded Empire", artwork: [] });
  assert.equal(plan.playbackState, "playing");
  assert.equal(mediaPlan(state({ paused: true })).playbackState, "paused");
  assert.equal(mediaPlan(state({ track: null })).metadata, null);
  // no artwork for the next song: none is published (an earlier picture is never left over)
  assert.deepEqual(mediaPlan(state({ track: { ...track, art: "/art/a.png" } })).metadata.artwork, [{ src: "/art/a.png" }]);
  assert.deepEqual(mediaPlan(state({ track })).metadata.artwork, []);
  // the browser is told again exactly when something it was told changed
  assert.equal(planKey(mediaPlan(state())), planKey(mediaPlan(state())));
  assert.notEqual(planKey(mediaPlan(state())), planKey(mediaPlan(state({ paused: true }))));
  assert.notEqual(planKey(mediaPlan(state())), planKey(mediaPlan(state({ track: { ...track, title: "Borrowed Monsters — Blue Mage" } }))));
  assert.notEqual(planKey(mediaPlan(state())), planKey(mediaPlan(state({ canNext: false }))));
});

test("a press is only good for the mode it was made in, also after that mode came back", () => {
  const gate = new MediaGate();
  const radio = mediaPlan(state({ listen: "radio" }));
  const inRadio = gate.enter(radio);
  assert.equal(gate.accept("nexttrack", inRadio, radio, 1000), true);
  // into Game Sync: the old handler is refused
  const game = mediaPlan(state({ listen: "game" }));
  const inGame = gate.enter(game);
  assert.notEqual(inGame, inRadio);
  assert.equal(gate.accept("nexttrack", inRadio, game, 2000), false);
  assert.equal(gate.accept("pause", inGame, game, 2000), false);
  // back in Radio: a press from the first Radio visit is still refused, a new one is taken
  const again = gate.enter(radio);
  assert.notEqual(again, inRadio);
  assert.equal(gate.accept("nexttrack", inRadio, radio, 3000), false);
  assert.equal(gate.accept("nexttrack", again, radio, 3000), true);
  // Radio to Playlist: also a new round
  const list = mediaPlan(state({ listen: "playlist" }));
  assert.notEqual(gate.enter(list), again);
  assert.equal(gate.accept("pause", again, list, 4000), false);
  // the same mode told again (a new song): the round stays
  const round = gate.enter(list);
  assert.equal(gate.enter(mediaPlan(state({ listen: "playlist", paused: true }))), round);
});

test("one press counts once; a direction with nowhere to go is refused; unknown commands are refused", () => {
  const gate = new MediaGate();
  const plan = mediaPlan(state({ listen: "podcast", canPrevious: false }));
  const round = gate.enter(plan);
  assert.equal(gate.accept("nexttrack", round, plan, 1000), true);
  assert.equal(gate.accept("nexttrack", round, plan, 1100), false);      // a held key, a double report
  assert.equal(gate.accept("nexttrack", round, plan, 1300), true);
  assert.equal(gate.accept("pause", round, plan, 1310), true);           // another command is its own press
  assert.equal(gate.accept("previoustrack", round, plan, 5000), false);
  assert.equal(gate.accept("seekto", round, plan, 6000), false);
  // keys switched off between the press and its turn
  const off = mediaPlan(state({ listen: "podcast", keys: false }));
  assert.equal(gate.accept("pause", round, off, 7000), false);
});

test("each episode keeps its own place; the start and the end of an episode keep none", () => {
  const marks = {};
  markEpisode(marks, E1, 321.4567, 1800);
  markEpisode(marks, E2, 95, 1800);
  assert.deepEqual(marks, { [E1]: 321.457, [E2]: 95 });
  assert.equal(resumeAt(marks, E1), 321.457);
  assert.equal(resumeAt(marks, E2), 95);
  assert.equal(resumeAt(marks, E3), 0);
  markEpisode(marks, E1, 3, 1800);              // back at the start: nothing to keep
  assert.equal(resumeAt(marks, E1), 0);
  markEpisode(marks, E2, 1795, 1800);           // the last seconds: it is over
  assert.equal(resumeAt(marks, E2), 0);
  markEpisode(marks, E3, 500, 0);               // length not known yet: kept
  assert.equal(resumeAt(marks, E3), 500);
  markEpisode(marks, "not an id", 50, 100);
  markEpisode(marks, E3, NaN, 100);
  assert.deepEqual(marks, {});
});

test("memory off restores nothing; bad or out-of-range places start at the beginning", () => {
  assert.equal(resumeAt({ [E1]: 300 }, E1, false), 0);
  assert.equal(resumeAt({ [E1]: "x" }, E1), 0);
  assert.equal(resumeAt({ [E1]: -4 }, E1), 0);
  assert.equal(resumeAt({ [E1]: 1e9 }, E1), 0);
  assert.equal(resumeAt(null, E1), 0);
  assert.deepEqual(episodeMarks({ [E1]: 12.34567, [E2]: "x", bad: 5, [E3]: 0, ["d".repeat(32)]: 90000 }), { [E1]: 12.346 });
  assert.deepEqual(episodeMarks("x"), {});
  // through the saved settings and back
  const kept = settings(JSON.parse(JSON.stringify(settings({ podcast: { set: "P001", cursor: 1, position: 40, marks: { [E1]: 300, [E2]: 40 } } }))));
  assert.deepEqual(kept.podcast.marks, { [E1]: 300, [E2]: 40 });
});

test("at most 200 places are kept, the oldest go first", () => {
  const marks = {};
  for (let i = 0; i < 205; i++) markEpisode(marks, i.toString(16).padStart(32, "0"), 100 + i, 3600);
  assert.equal(Object.keys(marks).length, 200);
  assert.equal(marks["0".repeat(32)], undefined);
  assert.equal(marks[(204).toString(16).padStart(32, "0")], 304);
});

test("Radio's Previous goes back through what was heard, and Next goes on from there", () => {
  const A = "1".repeat(32), B = "2".repeat(32), C = "3".repeat(32), D = "4".repeat(32);
  const pool = [A, B, C, D];
  const history = new RadioHistory();
  assert.equal(history.peek(pool), null);       // nothing heard yet: Previous is not offered
  history.hear(A);
  assert.equal(history.peek(pool), null);
  history.hear(A);                              // the same song reported again (once a second): no entry
  history.hear(B);
  history.hear(null);                           // a promo plays: nothing is added
  history.hear(C);
  assert.equal(history.peek(pool), B);
  const radio = new Radio();
  radio.round = [A, B, C, D];
  radio.index = 2;
  // Previous: B plays, and Next afterwards is C again (the song we came from)
  assert.equal(history.back(pool), B);
  radioBack(radio, B);
  assert.equal(radio.current(), B);
  assert.deepEqual(radio.round, [A, B, C, D]);
  history.hear(B);                              // B is heard again: going back adds no entry for C
  assert.equal(history.peek(pool), A);
  assert.equal(radio.next(pool), C);
  history.hear(C);
  assert.equal(history.peek(pool), B);
  // a song that left the pool (its album was unticked, it was hidden) is skipped
  assert.equal(history.peek([A, C, D]), A);
  // a new round that has the song later on: it is moved, never doubled
  radio.round = [D, C, A, B];
  radio.index = 0;
  radioBack(radio, B);
  assert.deepEqual(radio.round, [B, D, C, A]);
  assert.equal(radio.current(), B);
  // a song that is not in the round at all
  radio.round = [D, C];
  radio.index = 1;
  radioBack(radio, A);
  assert.deepEqual(radio.round, [D, A, C]);
  assert.equal(radio.current(), A);
});

test("the history holds 50 songs", () => {
  const history = new RadioHistory();
  for (let i = 0; i < 80; i++) history.hear(i.toString(16).padStart(32, "0"));
  assert.equal(history.heard.length, 50);
});

test("VanaSync's own volume shortcuts: 5 of 100 a press, mute brings the level back", () => {
  assert.deepEqual(volumeKey(0.8, null, "up"), { level: 0.85, unmute: null });
  assert.deepEqual(volumeKey(0.8, null, "down"), { level: 0.75, unmute: null });
  assert.deepEqual(volumeKey(0.98, null, "up"), { level: 1, unmute: null });
  assert.deepEqual(volumeKey(0.02, null, "down"), { level: 0, unmute: null });
  assert.deepEqual(volumeKey(0.8, null, "mute"), { level: 0, unmute: 0.8 });
  assert.deepEqual(volumeKey(0, 0.8, "mute"), { level: 0.8, unmute: null });
  assert.deepEqual(volumeKey(0, 0.8, "up"), { level: 0.85, unmute: null });     // up while muted: unmuted first
  assert.deepEqual(volumeKey(0, null, "mute"), { level: 0, unmute: 0.5 });      // muting silence: unmute gives a level
});

test("the three volume shortcuts exist and are unassigned until chosen", () => {
  assert.deepEqual([KEYS.volUp, KEYS.volDown, KEYS.volMute], ["", "", ""]);
  const prefs = settings();
  assert.deepEqual([prefs.keys.volUp, prefs.keys.volDown, prefs.keys.volMute], ["", "", ""]);
  assert.deepEqual([prefs.keys.collapse, prefs.keys.album, prefs.keys.emergency], ["F2", "F3", "F8"]);
  assert.equal(settings({ keys: { volUp: "U", volMute: "M" } }).keys.volUp, "U");
  assert.equal(settings({ keys: { volUp: "F2" } }).keys.volUp, "");            // taken by Collapse: stays unassigned
});

test("the player is wired to the rules", () => {
  const app = read("app/app.js");
  const html = read("app/index.html");
  const server = read("server.py");
  assert.match(app, /from "\/media\.js"/);
  assert.match(server, /"\/media\.js": \("media\.js"/);
  // every id the script reaches for is in the page
  for (const id of ["media-keys", "media-session", "media-memory", "media-volume", "podcast-restart", "key-volUp",
    "key-volDown", "key-volMute"]) {
    assert.ok(html.includes('id="' + id + '"'), id + " in index.html");
  }
  // the session is told from the status line (once a second and on every change), and only through the gate
  assert.match(app, /publishMedia\(\);\n}/);
  assert.match(app, /mediaGate\.accept\(name, round, current, performance\.now\(\)\)/);
  // commands press the player's own buttons: nothing new is done to the music
  for (const id of ["pause", "radio-pause", "podcast-pause", "next", "radio-next", "podcast-next", "previous", "podcast-previous"])
    assert.ok(app.includes('"' + id + '"'), id);
  // the mixer is never reached from a media command
  const command = app.slice(app.indexOf("function mediaCommand"), app.indexOf("function radioPrevious"));
  assert.ok(!/music\.|ambience\.|reconcile\(|setListen\(/.test(command));
  // declared before the first thing that could draw the settings (0.8.1's lesson: no use before its declaration)
  assert.ok(app.indexOf("const mediaBoxes") < app.indexOf("const music = new Mixer"));
  assert.ok(app.indexOf("const mediaGate") < app.indexOf("const music = new Mixer"));
  // opening the player never starts a podcast
  assert.match(app, /if \(prefs\.listen === "podcast"\) prefs\.podcast\.paused = true;/);
});
