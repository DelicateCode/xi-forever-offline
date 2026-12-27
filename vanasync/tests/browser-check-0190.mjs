// (0.19.0) A headless Chrome run of the real player page against the real host: J and NØX's four handoffs of 25 and
// 26 December 2026 (The Dunes; Battle Themes Vol. VI — The Linkshell Calls; Vol. XX's bonus track and the two volume
// covers; Title and Artist Consistency). The fight is the page's own simulator (More settings > Simulator): no game,
// no add-on and no Windows are involved, and nobody listens. What is checked is which recording the page plays and
// what it shows and tells the browser's Media Session.
// Needs Node with the "playwright" package and Google Chrome. Start a host with an EMPTY data folder first:
//   python server.py --port 8765 --no-open --game-port 0 --data <an empty folder>
// then:  node tests/browser-check-0190.mjs        (VANASYNC_URL and VANASYNC_CHROME change the defaults;
//                                                   VANASYNC_SHOTS=<folder> also saves pictures of the page)
import { chromium } from "playwright";
const out = (...a) => console.log(...a);
const browser = await chromium.launch({ executablePath: process.env.VANASYNC_CHROME || "/usr/bin/google-chrome", headless: true,
  args: ["--autoplay-policy=no-user-gesture-required", "--no-sandbox"] });
const context = await browser.newContext({ viewport: { width: 560, height: 1000 } });
const page = await context.newPage();
const errors = [];
page.on("pageerror", e => errors.push("pageerror: " + e.message));
page.on("console", m => { if (m.type() === "error" && !/Failed to load resource/.test(m.text())) errors.push("console: " + m.text()); });
// a request the host refused: named by its address (the console only says "Failed to load resource")
page.on("response", r => { if (r.status() >= 400) errors.push(r.status() + " " + new URL(r.url()).pathname); });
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
const shots = process.env.VANASYNC_SHOTS || "";
const playing = () => page.evaluate(() => window.__audios.filter(a => a.src && !a.paused && a.volume > 0.02)
  .map(a => ({ id: a.src.split("/").pop().slice(0, 32), t: +a.currentTime.toFixed(2) })));
const set = (id, value) => page.evaluate(([id, value]) => { const el = document.getElementById(id);
  if (el.type === "checkbox") el.checked = value; else el.value = value;
  el.dispatchEvent(new Event(el.type === "range" || el.type === "search" ? "input" : "change", { bubbles: true })); }, [id, value]);
const wait = ms => page.waitForTimeout(ms);
const listen = async mode => { await page.click(`[data-listen="${mode}"]`); await wait(1800); };
const key = name => page.evaluate(name => { const fn = window.__keys[name]; if (typeof fn !== "function") return "off"; fn(); return "sent"; }, name);
// what the page shows under Now Playing, and what it told the browser (Windows Now Playing)
const now = () => page.evaluate(() => { const cover = document.getElementById("now-cover");
  const line = document.getElementById("now-album");
  return { title: document.getElementById("track").textContent, artist: document.getElementById("artist").textContent,
    line: line.hidden ? "" : line.textContent, art: cover.hidden ? "" : cover.getAttribute("src") || "",
    drawn: !cover.hidden && cover.complete && cover.naturalWidth > 0 }; });
const shown = () => page.evaluate(() => { const m = navigator.mediaSession.metadata;
  return { state: navigator.mediaSession.playbackState, title: m?.title ?? null, artist: m?.artist ?? null, album: m?.album ?? null,
    art: m?.artwork?.[0]?.src ? new URL(m.artwork[0].src).pathname : null }; });
const stored = () => page.evaluate(() => JSON.parse(localStorage.getItem("vanasync.settings.v1")));
const menuOf = id => page.evaluate(id => [...document.getElementById(id).children].map(e => e.tagName === "OPTGROUP"
  ? ["# " + e.label, [...e.children].map(o => [o.value, o.textContent])] : [e.value, e.textContent]), id);
const results = [];
const check = (name, ok, detail = "") => { results.push([ok ? "PASS" : "FAIL", name]); out(ok ? "PASS" : "FAIL", name, ok ? "" : detail); };
const J = v => JSON.stringify(v);
const snap = async name => { if (shots) await page.screenshot({ path: shots + "/" + name + ".png", fullPage: true }); };

const VOL = "Melodies of Forever: Battle Themes ";
// set value in the Battle music menu: [collection, Solo, Party, Alliance] (id, title)
const SETS = {
  "Resonance": ["Vol. I", ["78d5829eb5edc85aaea418f897e9e4bc", "Against the Odds (Solo Battle)"],
    ["371d6059e3fd4ac4601d02feede4d9c2", "Beyond the Veil (Party Battle)"], ["2b914a51e1d9fdf0cc804fe65ac950c7", "The March of Many (Alliance Battle)"]],
  "Resonance:alt": ["Vol. II", ["27adee817a1e00eba5b248e5a1c6242b", "One Blade Drawn (Solo Battle)"]],
  "Resonance:v3": ["Vol. III", ["a3697f7726a0919474469e73a9426d5e", "Unbroken Resolve (Solo Battle)"]],
  "Resonance:v4": ["Vol. IV", ["c94e4b1bd4dd711d8e9f0dba5a767e92", "Paradigm of Heroes (Solo Battle)"]],
  "Resonance:v5": ["Vol. V", ["8814366efabd74286d13a6acd454d5aa", "Right on Cue (Solo Battle)"]],
  "Resonance:v6": ["Vol. VI — The Linkshell Calls", ["2c61edc3579de86bc1c2fac46c852337", "One Blade Out"],
    ["0733747fb0dfcc5660e0e290df3248f2", "Close the Chain"], ["a3c76d99ec204d8805fde04fe87ad068", "When the Third Horn Sounds"]],
  "Resonance:vxx": ["Vol. XX", ["274a2e6c19d187180d1f90d1bcac8906", "The Second Experiment (Solo Battle)"],
    ["10646fb0b84a20ff58bb82a69c3f74b2", "The Third Experiment (Party Battle)"], ["725d73fa95b2a5cd9445c26376556032", "The Fourth Experiment (Alliance Battle)"]] };
const COVER = { "Resonance:v6": "/art/G001/profile-6.webp", "Resonance:vxx": "/art/G001/profile-5.webp" };
const BONUS = "1142a2df610662628fafe558647c4f4e";
const DUNES = [["6d316b90f3f40ebd07b41d7d24f18d02", "{Party} {Do you need it?}"], ["fbb28aeb7562ef03734a42838fd4c78b", "Back to {Camp}"],
  ["98e8e0492ec3c488ba42eab403249726", "{No more MP!} <call14>"], ["0c4cf770397420412be886c8865e339d", "{Magicked Skull} {Can I have it?}"],
  ["92f0771382432e3234864646a1ad7b98", "{Raise} {please}"], ["80dbb921fdea685c4632e40deebdfa07", "300 TNL {Just for a short time is fine.} (Camp Take)"]];
// the simulator: a fight alone, in a party, in an alliance
const SIZES = [["solo", 1, false], ["party", 3, false], ["alliance", 3, true]];
async function fight(size, on) {
  const [, members, alliance] = SIZES[size];
  await set("members", members); await set("alliance", alliance); await set("engaged", on);
  await wait(on ? 2600 : 1700);
}

await page.goto(url);
await wait(1500);
await page.click("#enable");
await set("mode", "Resonance"); await set("grace", 1); await set("fade", 0.3);
await wait(800);
// a window of this player had the music a moment ago (a run of this check just before): take the music over
if (await page.evaluate(() => !document.getElementById("standby").hidden)) { await page.click("#play-here"); await wait(900); }

// ---------- the Battle music menu ----------
const menu = await menuOf("mode");
check("Battle music: seven sets under one heading, Vol. VI between Vol. V and Vol. XX, the game's own first and None last",
  J(menu) === J([["Vanilla", "The game’s own"], ["# Melodies of Forever", [["Resonance", "Battle Themes Vol. I"], ["Resonance:alt", "Battle Themes Vol. II"],
    ["Resonance:v3", "Battle Themes Vol. III"], ["Resonance:v4", "Battle Themes Vol. IV"], ["Resonance:v5", "Battle Themes Vol. V"],
    ["Resonance:v6", "Battle Themes Vol. VI — The Linkshell Calls"], ["Resonance:vxx", "Battle Themes Vol. XX"]]],
    ["Off", "None"]]), J(menu));

// ---------- every set plays its own themes, with its own titles, credit, collection and cover ----------
for (const [value, [name, ...themes]] of Object.entries(SETS)) {
  await set("mode", value); await wait(500);
  for (let size = 0; size < themes.length; size++) {
    await fight(size, true);
    const a = await playing(), n = await now();
    const [id, title] = themes[size];
    check(name + ", " + SIZES[size][0] + ": plays " + title + ", by J-NULL × NØX, under its collection and cover",
      a.length === 1 && a[0].id === id && a[0].t > 0 && n.title === title && n.artist === "by J-NULL × NØX" && n.line === VOL + name
        && n.art === (COVER[value] || "/art/G001/cover.webp") && n.drawn, J([a, n]));
    if (value === "Resonance:v6" && size === 2) await snap("battle-vol-vi-alliance");
    await fight(size, false);
  }
  const saved = await stored();
  check(name + ": the choice is saved under the key it always had",
    saved.mode === "Resonance" && saved.battleSet === (value.split(":")[1] || "main"), J([saved.mode, saved.battleSet]));
}

// ---------- Track assignments: the battle menus, and the bonus track ----------
await set("mode", "Resonance"); await wait(400);
const solo = await menuOf("slot-solo");
const themes = solo.find(row => row[0] === "# Battle themes (Melodies of Forever)")?.[1] ?? [];
check("Track assignments > Solo: the Solo themes run Vol. I, II, III, IV, V, VI, XX",
  J(themes.slice(0, 7).map(([, label]) => label.split(" — ").slice(0, 2).join(" — "))) === J(["Solo — Vol. I", "Solo — Vol. II",
    "Solo — Vol. III", "Solo — Vol. IV", "Solo — Vol. V", "Solo — Vol. VI", "Solo — Vol. XX"]), J(themes.slice(0, 8)));
check("... and the bonus track is offered with the battle themes, marked as one",
  J(themes.find(([id]) => id === BONUS)) === J([BONUS, "Bonus Track — Vol. XX — J-NULL × NØX – The First Experiment (Origin Story)"])
    && themes.filter(([id]) => id === BONUS).length === 1, J(themes.slice(-3)));
const before = await stored();
check("nothing was assigned by the update: the three battle slots hold their defaults",
  J([before.slots.solo, before.slots.party, before.slots.alliance]) === J(["78d5829eb5edc85aaea418f897e9e4bc",
    "371d6059e3fd4ac4601d02feede4d9c2", "2b914a51e1d9fdf0cc804fe65ac950c7"]), J(before.slots));
// no set plays the bonus by itself: Vol. XX alone was checked above (Second, Third, Fourth Experiment)
await set("slot-solo", BONUS); await wait(500);
await fight(0, true);
let a = await playing(), n = await now();
check("the bonus track assigned to Solo by hand (Battle music on Vol. I): it plays, with Vol. XX's cover and collection",
  a.length === 1 && a[0].id === BONUS && n.title === "The First Experiment (Origin Story)" && n.artist === "by J-NULL × NØX"
    && n.line === VOL + "Vol. XX" && n.art === "/art/G001/profile-5.webp" && n.drawn, J([a, n]));
await snap("bonus-assigned-to-solo");
await fight(0, false);
await fight(1, true);
a = await playing();
check("... and Party still plays its own theme", a.length === 1 && a[0].id === SETS.Resonance[2][0], J(a));
await fight(1, false);
await set("mode", "Resonance:vxx"); await wait(400);
await fight(0, true);
a = await playing();
check("with Battle music on Vol. XX, Solo plays The Second Experiment: a volume plays its own three themes",
  a.length === 1 && a[0].id === SETS["Resonance:vxx"][1][0], J(a));
await fight(0, false);
check("... and the hand assignment is kept", (await stored()).slots.solo === BONUS, J((await stored()).slots.solo));
await set("mode", "Resonance"); await set("slot-solo", "78d5829eb5edc85aaea418f897e9e4bc"); await wait(500);
await fight(0, true);
a = await playing();
check("put back: Solo plays Against the Odds again", a.length === 1 && a[0].id === SETS.Resonance[1][0], J(a));
await fight(0, false);

// ---------- The Dunes in Playlist Mode ----------
await set("active-list", "set:A008");
await listen("playlist");
const heard = [];
for (let i = 0; i < 6; i++) {
  if (i) { await key("nexttrack"); await wait(1500); }
  const s = await shown(), p = await playing(), m = await now();
  heard.push([p[0]?.id, s.title, s.artist, s.album, s.art, s.state, m.title, m.artist, m.line, m.art, m.drawn]);
  if (i === 2) await snap("the-dunes-03");
}
check("The Dunes plays 01 to 06 in order; the page and Windows are shown title, artist, album and the album's cover",
  J(heard) === J(DUNES.map(([id, title], i) => [id, title, "J-NULL × NØX", "The Dunes", "/art/A008/cover.webp", "playing", title,
    "by J-NULL × NØX", "The Dunes  ·  0" + (i + 1) + " / 06", "/art/A008/cover.webp", true])), J(heard));
check("the album reads 6 of 6 tracks available", (await page.evaluate(() => document.body.textContent)).includes("6 of 6 tracks available"), "");
await key("nexttrack"); await wait(1500);
check("Next after 06 goes back to 01", (await shown()).title === DUNES[0][1], J(await shown()));

// ---------- a playlist of the listener's own may hold the bonus track and a Vol. VI theme ----------
await page.click("#pl-new"); await wait(600);
for (const id of [BONUS, SETS["Resonance:v6"][1][0]]) { await set("pl-pick", id); await page.click("#pl-add-button"); await wait(500); }
await wait(1500);
let s = await shown(); a = await playing();
check("own playlist: the bonus track plays, and Windows is shown its title, artist, collection and Vol. XX's cover",
  a.length === 1 && a[0].id === BONUS && s.title === "The First Experiment (Origin Story)" && s.artist === "J-NULL × NØX"
    && s.album === VOL + "Vol. XX" && s.art === "/art/G001/profile-5.webp", J([a, s]));
await key("nexttrack"); await wait(1500);
s = await shown(); a = await playing();
check("... then One Blade Out, with Vol. VI's collection and cover",
  a.length === 1 && a[0].id === SETS["Resonance:v6"][1][0] && s.title === "One Blade Out" && s.album === VOL + "Vol. VI — The Linkshell Calls"
    && s.art === "/art/G001/profile-6.webp", J([a, s]));

// ---------- Radio ----------
await listen("radio");
await wait(1200);
const radio = await page.evaluate(async ids => {
  const core = await import("/core.js");
  const library = await (await fetch("/api/library")).json();
  const prefs = core.settings(JSON.parse(localStorage.getItem("vanasync.settings.v1")));
  const pool = core.radioPool(prefs, library);
  const boxes = [...document.querySelectorAll("#radio-albums label")].map(l => [l.textContent.trim(), l.querySelector("input")?.checked]);
  return { boxes, dunes: ids.dunes.map(id => pool.filter(o => o === id).length), battle: ids.battle.filter(id => pool.includes(id)),
    gameplay: pool.filter(id => library.tracks[id].group === "gameplay").length, size: pool.length };
}, { dunes: DUNES.map(([id]) => id), battle: [BONUS, ...Object.values(SETS).flatMap(([, ...t]) => t.map(([id]) => id))] });
check("Radio offers The Dunes, ticked, and has each of its six songs once", radio.boxes.some(([label, on]) => label.includes("· The Dunes — J-NULL × NØX") && on)
  && J(radio.dunes) === J([1, 1, 1, 1, 1, 1]), J(radio));
check("Radio never holds a battle theme or the bonus track", radio.battle.length === 0 && radio.gameplay === 0, J([radio.battle, radio.gameplay]));
check("Radio names its albums as J's list writes them", ["RESONANCE OF VANA'DIEL", "CHAINS OF CREATION", "GILDED EMPIRE", "VANA AFTER HOURS"]
  .every(name => radio.boxes.some(([label]) => label.includes("· " + name + " — "))), J(radio.boxes));
s = await shown();
check("Radio plays an album song and tells Windows its album", s.state === "playing" && !!s.title && !!s.album && !!s.art, J(s));

// ---------- the Library: what a song was called before still finds it ----------
await listen("game");
await page.evaluate(() => { for (const d of document.querySelectorAll("details")) d.open = true; });
const find = async text => { await set("library-search", text); await wait(400);
  return page.evaluate(() => [...document.querySelectorAll("#library li")].filter(li => !li.hidden && li.offsetParent !== null).map(li => li.textContent.trim())); };
let rows = await find("puppetmaster");
check("search \"puppetmaster\" finds Strings Attached", rows.length === 1 && rows[0].includes("CANDESCENCE – Strings Attached | GILDED EMPIRE"), J(rows));
rows = await find("(VANA AFTER HOURS)");
check("search \"(VANA AFTER HOURS)\", the older ending of 14 titles, finds the 14 songs", rows.length === 14 && rows.every(r => !r.includes("(VANA AFTER HOURS)")), J(rows));
rows = await find("J-NULL × NOX Roots");
check("search by the older credit finds Roots", rows.some(r => r.includes("J-NULL × NØX – Roots | ")), J(rows));
rows = await find("vol. xx");
check("search \"vol. xx\" finds the four Vol. XX entries, the bonus with its badge",
  rows.length === 4 && rows.filter(r => r.startsWith("Bonus Track")).length === 1
    && rows.some(r => r.includes("Vol. XX — J-NULL × NØX – The First Experiment (Origin Story)")), J(rows));
await snap("library-search-vol-xx");
rows = await find("linkshell calls");
check("search \"linkshell calls\" finds Vol. VI's three themes", rows.length === 3 && rows.every(r => r.includes("Vol. VI — The Linkshell Calls")), J(rows));
rows = await find("call14");
check("search \"call14\" finds {No more MP!} <call14>", rows.length === 1 && rows[0].includes("J-NULL × NØX – {No more MP!} <call14> | The Dunes"), J(rows));
rows = await find("");
const battleRows = rows.filter(r => /^(Bonus Track )?(Solo|Party|Alliance|Vol\. XX) — /.test(r)).map(r => r.replace(/^NEW\s*/, ""));
check("the Library lists the Solo themes Vol. I to VI and then XX",
  J(battleRows.filter(r => r.startsWith("Solo")).map(r => r.split(" — ")[1])) === J(["Vol. I", "Vol. II", "Vol. III", "Vol. IV", "Vol. V", "Vol. VI", "Vol. XX"]),
  J(battleRows));
await snap("library-all");

// ---------- settings survive a restart of the page ----------
await set("mode", "Resonance:v6"); await wait(400);
await page.reload(); await wait(1500);
await page.click("#enable").catch(() => {});
await wait(800);
if (await page.evaluate(() => !document.getElementById("standby").hidden)) { await page.click("#play-here"); await wait(900); }
check("after a restart the Battle music menu still shows Vol. VI — The Linkshell Calls",
  (await page.evaluate(() => document.getElementById("mode").value)) === "Resonance:v6" && (await stored()).battleSet === "v6", J(await stored().then(p => p.battleSet)));
await fight(0, true);
a = await playing();
check("... and a fight alone plays One Blade Out", a.length === 1 && a[0].id === SETS["Resonance:v6"][1][0], J(a));
await fight(0, false);
await set("mode", "Resonance"); await wait(300);

check("no error on the page", errors.length === 0, J(errors.slice(0, 5)));
const failed = results.filter(r => r[0] === "FAIL");
out("\n" + (results.length - failed.length) + " passed, " + failed.length + " failed");
await browser.close();
process.exit(failed.length ? 1 : 0);
