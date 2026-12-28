// (0.20.0) A headless Chrome run of the real player page against the real host: Boss Encounter Melodies. The game is
// played by this script: it sends the snapshots add-on 0.8.0 sends, over the same local port. No game, no Windows and
// nobody listening; what is checked is which recording the page plays, what the host answers and what the page shows.
// Start a host with an EMPTY data folder first:
//   python server.py --port 8765 --no-open --game-port 8766 --data <an empty folder>
// then:  node tests/browser-check-0200.mjs        (VANASYNC_CHROME, VANASYNC_SHOTS as in browser-check-0190.mjs)
import dgram from "node:dgram";
import { chromium } from "playwright";
const [A, B, SOLO] = ["2c61edc3579de86bc1c2fac46c852337", "a3c76d99ec204d8805fde04fe87ad068", "78d5829eb5edc85aaea418f897e9e4bc"];
const url = process.env.VANASYNC_URL || "http://127.0.0.1:8765/", port = Number(process.env.VANASYNC_GAME_PORT || 8766);
const udp = dgram.createSocket("udp4");
let reply = {}, state = {};
udp.on("message", data => { reply = JSON.parse(data); });
const timer = setInterval(() => udp.send(JSON.stringify({ v: 1, engaged: false, cutscene: false, members: 1, alliance: false, zone: 165,
  threat: false, battle: false, addon: "0.8.0", ...state }), port, "127.0.0.1"), 200);
const boss = (phase, now = "active", hp = 90) => ({ key: "shadow_lord", phase, state: now, ep: 7, id: 17453057, hp });
const browser = await chromium.launch({ executablePath: process.env.VANASYNC_CHROME || "/usr/bin/google-chrome", headless: true,
  args: ["--autoplay-policy=no-user-gesture-required", "--no-sandbox"] });
const page = await (await browser.newContext({ viewport: { width: 560, height: 1100 } })).newPage();
const errors = [];
page.on("pageerror", e => errors.push(e.message));
page.on("response", r => { if (r.status() >= 400) errors.push(r.status() + " " + new URL(r.url()).pathname); });
await page.addInitScript(() => { const Real = window.Audio; window.__a = [];
  window.Audio = function (...a) { const el = new Real(...a); window.__a.push(el); return el; }; window.Audio.prototype = Real.prototype; });
const wait = ms => page.waitForTimeout(ms);
const playing = () => page.evaluate(() => window.__a.filter(a => a.src && !a.paused && a.volume > 0.02).map(a => [a.src.split("/").pop(), a.currentTime]));
const set = (id, value) => page.evaluate(([id, value]) => { const el = document.getElementById(id);
  if (el.type === "checkbox") el.checked = value; else el.value = value; el.dispatchEvent(new Event("change", { bubbles: true })); }, [id, value]);
let bad = 0;
const check = (name, ok, detail) => { if (!ok) bad++; console.log(ok ? "PASS" : "FAIL", name, ok ? "" : JSON.stringify(detail)); };
const hears = async (name, id, next, ms = 2200) => { state = next; await wait(ms); const now = await playing();
  check(name, id ? now.length === 1 && now[0][0] === id : now.length === 0, now); return now[0]?.[1]; };
const snap = async name => { if (process.env.VANASYNC_SHOTS) await page.screenshot({ path: process.env.VANASYNC_SHOTS + "/" + name + ".png", fullPage: true }); };

await page.goto(url + "?live"); await wait(1500);
if (await page.evaluate(() => document.getElementById("enable").offsetParent !== null)) await page.click("#enable");
await set("mode", "Resonance"); await set("grace", 3); await set("fade", 0.3);
check("off to begin with", await page.evaluate(() => !document.getElementById("boss-on").checked && document.getElementById("boss-rows").hidden));
await hears("off: the fight has the ordinary theme", SOLO, { engaged: true, battle: true, threat: true, boss: boss(1) });
check("off: no skull", reply.hud?.context === "battle", reply.hud);
await hears("off: and it ends as always", null, {}, 5000);
await page.click("#boss-section > summary"); await page.click("#boss-on");
await set("boss-shadow_lord-mode", "custom"); await set("boss-shadow_lord-1", A); await set("boss-shadow_lord-2", B);
await page.waitForTimeout(300); await snap("settings");
check("each menu lists the library", await page.evaluate(() => document.getElementById("boss-guivre-all").options.length > 100));
let t0 = Date.now(); state = { boss: boss(1) };
while (!(await playing()).some(([id]) => id === A) && Date.now() - t0 < 5000) await wait(25);
console.log("     Part I heard after", Date.now() - t0, "ms");
await hears("Part I on entering, nobody drew", A, { boss: boss(1) });
check("the skull and the ownership reach the add-on", reply.own === true && reply.hud?.context === "boss", reply);
const one = await hears("drawing, HP and adds change nothing", A, { boss: boss(1, "active", 40), engaged: true, battle: true, threat: true });
check("and it was not started again", one > 3, one); await snap("fight");
await hears("the first form fell", A, { boss: boss(1, "gap", null) }, 600);
await hears("the cutscene has the game's music", null, { boss: boss(1, "gap", null), cutscene: true }, 900);
check("handed back to the game", reply.own === false, reply);
await hears("the second form waits for the cutscene", null, { boss: boss(2), cutscene: true }, 900);
t0 = Date.now(); state = { boss: boss(2) };
while (!(await playing()).some(([id]) => id === B) && Date.now() - t0 < 5000) await wait(25);
console.log("     Part II heard after", Date.now() - t0, "ms");
await hears("Part II", B, { boss: boss(2), engaged: true, battle: true, threat: true });
await hears("victory: the game's music, no ordinary theme", null, {}, 1500);
check("no skull any more", reply.hud?.context === "", reply.hud);
await hears("the next ordinary fight", SOLO, { zone: 100, engaged: true, battle: true, threat: true });
await hears("over", null, { zone: 100 }, 5000);
await set("boss-shadow_lord-mode", "vanasync");
// (0.21.0) J's recordings are out: "VanaSync version" plays Part I's
await hears("VanaSync version: J's Part I", "a8fb0eb71cb8e3d150e5f6e3c315616b", { boss: boss(1), engaged: true, battle: true, threat: true });
check("the skull, and VanaSync holds the music", reply.hud?.context === "boss" && reply.own === true, reply);
state = {}; await wait(5000);
await page.reload(); await wait(1500);
check("the choices survive a restart", await page.evaluate(([a, b]) => document.getElementById("boss-on").checked
  && document.getElementById("boss-shadow_lord-1").value === a && document.getElementById("boss-shadow_lord-2").value === b
  && document.getElementById("mode").value === "Resonance", [A, B]));
await page.evaluate(() => { document.getElementById("boss-section").open = true; }); await set("boss-shadow_lord-mode", "custom");
await page.click("#boss-shadow_lord-1 >> xpath=../following-sibling::button"); await wait(1200);
check("Listen plays the track", (await playing())[0]?.[0] === A, await playing());
await page.click("#boss-shadow_lord-1 >> xpath=../following-sibling::button"); await wait(200);
check("and stops it", (await playing()).length === 0);
await page.click("#boss-reset"); await wait(200);
check("reset: only the boss settings", await page.evaluate(() => document.getElementById("boss-on").checked && document.getElementById("boss-shadow_lord-1").value === ""
  && document.getElementById("mode").value === "Resonance" && document.getElementById("grace").value === "3"));
check("no errors on the page", !errors.length, errors);
clearInterval(timer); udp.close(); await browser.close();
console.log(bad ? bad + " FAILED" : "ALL PASS"); process.exit(bad ? 1 : 0);
