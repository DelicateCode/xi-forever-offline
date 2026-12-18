// (0.15.0) A headless Chrome run of the real player page against the real host: J's Windows Media Controls handoff
// (media keys through the browser's Media Session, Windows Now Playing, podcast places, own volume shortcuts) and
// Gilded Empire 01-06 in order. A key press is simulated by calling the handler the page registered, which is what
// the browser does when Windows hands it a media key; no real keyboard, headset or Windows is involved.
// Needs Node with the "playwright" package and Google Chrome. Start a host with an EMPTY data folder first:
//   python server.py --port 8765 --no-open --game-port 0 --data <an empty folder>
// then:  node tests/browser-check-0150.mjs        (VANASYNC_URL and VANASYNC_CHROME change the defaults)
import { chromium } from "playwright";
const out = (...a) => console.log(...a);
const browser = await chromium.launch({ executablePath: process.env.VANASYNC_CHROME || "/usr/bin/google-chrome", headless: true,
  args: ["--autoplay-policy=no-user-gesture-required", "--no-sandbox"] });
const context = await browser.newContext({ viewport: { width: 520, height: 900 } });
const page = await context.newPage();
const errors = [];
page.on("pageerror", e => errors.push("pageerror: " + e.message));
page.on("console", m => { if (m.type() === "error") errors.push("console: " + m.text()); });
await context.addInitScript(() => {
  const Real = window.Audio; window.__audios = [];
  window.Audio = function (...a) { const el = new Real(...a); window.__audios.push(el); return el; };
  window.Audio.prototype = Real.prototype;
  window.__keys = {};
  const session = navigator.mediaSession;
  const real = session.setActionHandler.bind(session);
  session.setActionHandler = (name, fn) => { window.__keys[name] = fn; return real(name, fn); };
});
const url = process.env.VANASYNC_URL || "http://127.0.0.1:8765/";
const playing = () => page.evaluate(() => window.__audios.filter(a => a.src && !a.paused && a.volume > 0.02)
  .map(a => ({ id: a.src.split("/").pop().slice(0, 8), t: +a.currentTime.toFixed(2) })));
const set = (id, value) => page.evaluate(([id, value]) => { const el = document.getElementById(id);
  if (el.type === "checkbox") el.checked = value; else el.value = value;
  el.dispatchEvent(new Event(el.type === "range" ? "input" : "change", { bubbles: true })); }, [id, value]);
const text = id => page.evaluate(id => document.getElementById(id)?.textContent ?? null, id);
const wait = ms => page.waitForTimeout(ms);
const listen = async mode => { await page.click(`[data-listen="${mode}"]`); await wait(1800); };
// a media key: the handler the page gave the browser (null = the action is not offered)
const key = name => page.evaluate(name => { const fn = window.__keys[name]; if (typeof fn !== "function") return "off"; fn(); return "sent"; }, name);
const offered = () => page.evaluate(() => Object.fromEntries(["play", "pause", "stop", "nexttrack", "previoustrack"]
  .map(n => [n, typeof window.__keys[n] === "function"])));
const shown = () => page.evaluate(() => ({ state: navigator.mediaSession.playbackState,
  title: navigator.mediaSession.metadata?.title ?? null, artist: navigator.mediaSession.metadata?.artist ?? null,
  album: navigator.mediaSession.metadata?.album ?? null }));
const stored = () => page.evaluate(() => JSON.parse(localStorage.getItem("vanasync.settings.v1")));
const results = [];
const check = (name, ok, detail = "") => { results.push([ok ? "PASS" : "FAIL", name]); out(ok ? "PASS" : "FAIL", name, ok ? "" : detail); };
const J = v => JSON.stringify(v);

await page.goto(url);
await wait(1500);
await page.click("#enable");
await set("mode", "Resonance"); await set("grace", 1); await set("fade", 0.3);
await wait(800);

// ---------- Game Sync is never touched ----------
let o = await offered(), s = await shown();
check("Game Sync: Next and Previous are not offered, nothing is shown to Windows",
  !o.nexttrack && !o.previoustrack && s.state === "none" && s.title === null, J([o, s]));
check("Game Sync: Play / Pause / Stop have handlers (so the browser's own pause never reaches the music)", o.play && o.pause && o.stop, J(o));
await set("engaged", true); await wait(2500);
let a = await playing();
const battle = a[0];
for (const name of ["pause", "stop", "play", "nexttrack", "previoustrack"]) await key(name);
await wait(1200);
let b = await playing();
check("Game Sync, in a fight: every key leaves the battle theme playing on", b.length === 1 && battle && b[0].id === battle.id && b[0].t > battle.t, J([a, b]));
await set("engaged", false); await wait(2200);

// ---------- Playlist: Gilded Empire 01-06, in order ----------
await set("active-list", "set:A005");
await listen("playlist");
const titles = [];
const order = ["East of Everything", "Silk & Gold", "Gilded Empire", "Strings Attached — Puppetmaster", "Borrowed Monsters — Blue Mage", "Loaded Dice — Corsair"];
s = await shown(); o = await offered();
check("Playlist: Windows is shown title, artist and album", s.title === order[0] && s.artist === "CANDESCENCE" && s.album === "Gilded Empire" && s.state === "playing", J(s));
check("Playlist: all five commands are offered", Object.values(o).every(Boolean), J(o));
titles.push(s.title);
const ids = [(await playing())[0]?.id];
for (let i = 1; i < 6; i++) { await key("nexttrack"); await wait(1500); titles.push((await shown()).title); ids.push((await playing())[0]?.id); }
check("Gilded Empire plays 01 to 06 in order, Strings Attached into Borrowed Monsters into Loaded Dice", J(titles) === J(order) && new Set(ids).size === 6, J([titles, ids]));
check("the album reads 6 of 12 tracks available", (await page.evaluate(() => document.body.textContent)).includes("6 of 12 tracks available"), "");
const inRadio = await page.evaluate(async () => {
  const core = await import("/core.js");
  const library = await (await fetch("/api/library")).json();
  const prefs = core.settings(JSON.parse(localStorage.getItem("vanasync.settings.v1")));
  const album = Object.entries(library.tracks).filter(([, t]) => t.set === "A005").map(([id]) => id);
  const pool = core.radioPool(prefs, library);
  return { album: album.length, radio: album.map(id => pool.filter(other => other === id).length) };
});
check("one album, six playable songs, each once in Radio's rotation", inRadio.album === 6 && J(inRadio.radio) === J([1, 1, 1, 1, 1, 1]), J(inRadio));
await key("nexttrack"); await wait(1500);
check("Next after 06 goes to 01 (the list's own order: 07-12 are never played)", (await shown()).title === order[0], J(await shown()));
await key("previoustrack"); await wait(1500);
check("Previous goes one item back", (await shown()).title === order[5], J(await shown()));
// one press, one step
await page.evaluate(() => { window.__keys.previoustrack(); window.__keys.previoustrack(); });
await wait(1500);
check("two reports of one press move one item", (await shown()).title === order[4], J(await shown()));
// pause keeps the place
await wait(2500);
const before = (await playing())[0];
await key("pause"); await wait(900);
s = await shown();
check("Pause: silence, and Windows is told it is paused", (await playing()).length === 0 && s.state === "paused" && s.title === order[4], J([await playing(), s]));
await key("pause"); await wait(500);
check("Pause while paused does nothing", (await playing()).length === 0, "");
await key("play"); await wait(1500);
a = await playing();
check("Play: the same song goes on from its place", a.length === 1 && a[0].id === before.id && a[0].t >= before.t - 0.5, J([before, a]));
await key("stop"); await wait(900);
check("Stop pauses (the player has no Stop of its own)", (await playing()).length === 0 && (await shown()).state === "paused", "");
await key("play"); await wait(1200);

// ---------- a press made for another mode is thrown away ----------
const cursorOf = async () => (await stored()).cursor;
await page.evaluate(() => { window.__old = window.__keys.nexttrack; });
const at = await cursorOf();
await listen("game");
await page.evaluate(() => window.__old());
await wait(600);
check("a Playlist press arriving in Game Sync does nothing", (await cursorOf()) === at && (await stored()).listen === "game", J(await stored().then(p => [p.cursor, p.listen])));
await listen("playlist");
await page.evaluate(() => window.__old());
await wait(900);
check("... and is still refused after coming back to Playlist", (await cursorOf()) === at, J([at, await cursorOf()]));
await key("nexttrack"); await wait(1200);
check("a new press in Playlist works", (await cursorOf()) !== at, "");

// ---------- Radio: Next from the rotation, Previous from what was heard ----------
await listen("radio");
await wait(1200);
s = await shown(); o = await offered();
const r1 = (await playing())[0]?.id;
check("Radio: shown to Windows; Previous is not offered before anything was heard", s.state === "playing" && !!s.title && !!s.album && o.nexttrack && !o.previoustrack, J([s, o]));
await key("nexttrack"); await wait(2000);
const r2 = (await playing())[0]?.id;
o = await offered();
check("Radio Next: another song, and Previous is offered now", !!r2 && r2 !== r1 && o.previoustrack, J([r1, r2, o]));
await key("previoustrack"); await wait(2000);
const r3 = (await playing())[0]?.id;
check("Radio Previous: the song heard before", r3 === r1, J([r1, r2, r3]));
check("... and Previous is not offered again (nothing older was heard)", !(await offered()).previoustrack, J(await offered()));
await key("nexttrack"); await wait(2000);
check("Radio Next after Previous: the song we came from", (await playing())[0]?.id === r2, J([r2, await playing()]));

// ---------- Podcasts: place per episode, Start over, never starting by itself ----------
await listen("podcast");
await wait(1500);
s = await shown(); o = await offered();
const episode = (await playing())[0];
check("Podcasts: the episode is shown to Windows", s.state === "playing" && /OUT OF SYNC/i.test(s.title || ""), J(s));
check("Podcasts with one episode: Next and Previous are not offered", !o.nexttrack && !o.previoustrack && o.pause, J(o));
await wait(7000);
await key("pause"); await wait(900);
let p = await stored();
const mark = Object.values(p.podcast.marks)[0];
check("the episode's place is kept (over 5 seconds in)", (await playing()).length === 0 && mark > 5 && Math.abs(mark - p.podcast.position) < 0.01, J(p.podcast));
check("Start over is offered", await page.evaluate(() => !document.getElementById("podcast-restart").disabled), "");
// close and open the player
await page.reload(); await wait(1500);
await page.click("#enable"); await wait(2500);
p = await stored();
check("opening the player again: Podcasts stays silent until Play is pressed", (await playing()).length === 0 && p.listen === "podcast" && p.podcast.paused === true, J([await playing(), p.listen, p.podcast.paused]));
check("... and Windows is told it is paused, with the episode's name", (await shown()).state === "paused" && /OUT OF SYNC/i.test((await shown()).title || ""), J(await shown()));
await key("play"); await wait(2500);
a = await playing();
check("Play: the episode goes on from its kept place", a.length === 1 && a[0].t >= mark - 0.5 && a[0].t < mark + 6, J([mark, a]));
await page.click("#podcast-restart"); await wait(1500);
a = await playing(); p = await stored();
check("Start over: from the beginning, the kept place forgotten", a.length === 1 && a[0].t < 3 && Object.keys(p.podcast.marks).length === 0, J([a, p.podcast]));

// ---------- the four switches ----------
await page.evaluate(() => { document.getElementById("settings-section").open = true; document.getElementById("media-section").open = true; });
const boxes = await page.evaluate(() => ["media-keys", "media-session", "media-memory", "media-volume"].map(id => document.getElementById(id).checked));
check("defaults: keys on, Now Playing on, podcast position on, own volume off", J(boxes) === J([true, true, true, false]), J(boxes));
await listen("playlist");
await set("media-keys", false); await wait(700);
o = await offered(); s = await shown();
const c0 = await cursorOf();
await key("pause"); await key("nexttrack"); await wait(900);
check("hardware controls off: keys do nothing, Next / Previous not offered, Now Playing still shown",
  (await playing()).length === 1 && (await cursorOf()) === c0 && !o.nexttrack && !o.previoustrack && s.state === "playing" && !!s.title, J([o, s]));
await page.click("#pause"); await wait(900);
check("... the buttons on the screen still work", (await playing()).length === 0, "");
await page.click("#pause"); await wait(900);
await set("media-session", false); await wait(700);
s = await shown();
check("Now Playing off as well: nothing is published", s.state === "none" && s.title === null, J(s));
await set("media-keys", true); await wait(700);
await key("pause"); await wait(900);
check("keys on, Now Playing off: the keys work and nothing is published", (await playing()).length === 0 && (await shown()).title === null, J(await shown()));
await key("play"); await wait(900);
await page.reload(); await wait(1500);
const kept = await page.evaluate(() => ["media-keys", "media-session", "media-memory", "media-volume"].map(id => document.getElementById(id).checked));
check("the switches are kept after a restart", J(kept) === J([true, false, true, false]), J(kept));
await page.click("#enable"); await wait(1500);
await set("media-session", true); await wait(700);
check("Now Playing back on: published again at once", !!(await shown()).title, J(await shown()));

// podcast position off: no place kept, none restored
await listen("podcast"); await wait(4000);
await set("media-memory", false); await wait(500);
await wait(7000);
await key("pause"); await wait(700);
p = await stored();
check("Remember podcast position off: no place is kept", Object.keys(p.podcast.marks).length === 0, J(p.podcast));
await page.reload(); await wait(1500);
await page.click("#enable"); await wait(1200);
await page.click("#podcast-pause"); await wait(2500);
a = await playing();
check("... and after a restart the episode starts at the beginning", a.length === 1 && a[0].t < 4, J(a));
await set("media-memory", true);

// ---------- VanaSync's own volume shortcuts ----------
const level = async () => (await stored()).volume.album;
await listen("playlist");
const selects = await page.evaluate(() => ["key-volUp", "key-volDown", "key-volMute"].map(id => [document.getElementById(id).value, document.getElementById(id).disabled]));
check("volume shortcuts: unassigned and switched off until chosen", J(selects) === J([["", true], ["", true], ["", true]]), J(selects));
await set("media-volume", true); await wait(300);
await set("key-volUp", "U"); await set("key-volDown", "J"); await set("key-volMute", "M"); await wait(300);
const v0 = await level();
await page.evaluate(() => document.activeElement?.blur());
await page.keyboard.press("u"); await wait(400);
const v1 = await level();
await page.keyboard.press("j"); await page.keyboard.press("j"); await wait(400);
const v2 = await level();
check("Volume up / down move VanaSync's own level by 5", Math.abs(v1 - v0 - 0.05) < 0.001 && Math.abs(v2 - v0 + 0.05) < 0.001, J([v0, v1, v2]));
await page.keyboard.press("m"); await wait(400);
const muted = await level();
await page.keyboard.press("m"); await wait(400);
check("Mute and unmute: silence, then the level it had", muted === 0 && Math.abs((await level()) - v2) < 0.001, J([muted, await level()]));
await listen("game");
await page.evaluate(() => document.activeElement?.blur());
await page.keyboard.press("u"); await wait(400);
check("in Game Sync the volume shortcuts do nothing", Math.abs((await level()) - v2) < 0.001, J([v2, await level()]));
await listen("playlist");
await set("media-volume", false); await wait(300);
await page.evaluate(() => document.activeElement?.blur());
await page.keyboard.press("u"); await wait(400);
check("switched off again: the shortcuts do nothing", Math.abs((await level()) - v2) < 0.001, J([v2, await level()]));

check("no errors on the page", errors.length === 0, errors.join(" | "));
const failed = results.filter(r => r[0] === "FAIL").length;
out(`${results.length} checks, ${failed} failed`);
await browser.close();
process.exit(failed ? 1 : 0);
