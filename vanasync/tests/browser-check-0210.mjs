// (0.21.0) A headless Chrome run of the real player page against the real host: Boss Chronicles Vol. 01 and the Boss
// Victory Fanfare. This script plays the game's part (the snapshots of add-on 0.8.1). No game, no Windows, nobody
// listening. Start a host with an EMPTY data folder first:
//   python server.py --port 8765 --no-open --game-port 8766 --data <an empty folder>
// then:  node tests/browser-check-0210.mjs        (VANASYNC_CHROME, VANASYNC_SHOTS as in browser-check-0190.mjs)
import dgram from "node:dgram";
import { chromium } from "playwright";
const [GUIVRE, ONE, TWO, CUE] = ["2b190d9a7646adcb2a7902a1fa92cf22", "a8fb0eb71cb8e3d150e5f6e3c315616b",
  "5f2fa97a978bb7917a386ba7e0e00bd6", "73d37f318716d69c13e26110a5c93d6e"];
const url = process.env.VANASYNC_URL || "http://127.0.0.1:8765/", port = Number(process.env.VANASYNC_GAME_PORT || 8766);
const udp = dgram.createSocket("udp4");
let reply = {}, state = {};
udp.on("message", data => { reply = JSON.parse(data); });
const timer = setInterval(() => udp.send(JSON.stringify({ v: 1, engaged: false, cutscene: false, members: 1, alliance: false, zone: 165,
  threat: false, battle: false, addon: "0.8.1", ...state }), port, "127.0.0.1"), 200);
const lord = (phase, now = "active", ep = 7) => ({ key: "shadow_lord", phase, state: now, ep, id: 17453057, hp: 50 });
const guivre = (now = "active", ep = 20) => ({ key: "guivre", phase: 1, state: now, ep, id: 17490234, hp: 50 });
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
const hears = async (name, id, next, ms = 1200) => { if (next) state = next; await wait(ms); const now = await playing();
  check(name, id ? now.length === 1 && now[0][0] === id : now.length === 0, now); return now[0]?.[1]; };
const until = async (id, there, most) => { const t = Date.now();
  while ((await playing()).some(([x]) => x === id) !== there && Date.now() - t < most) await wait(25); return Date.now() - t; };
const snap = async name => { if (process.env.VANASYNC_SHOTS) await page.screenshot({ path: process.env.VANASYNC_SHOTS + "/" + name + ".png", fullPage: true }); };
const drawn = { engaged: true, battle: true, threat: true };

await page.goto(url + "?live"); await wait(1500);
if (await page.evaluate(() => document.getElementById("enable").offsetParent !== null)) await page.click("#enable");
await set("grace", 1); await set("fade", 0.3);
await page.click("#boss-section > summary"); await page.click("#boss-on"); await wait(200);
check("the game's own music and no fanfare to begin with", await page.evaluate(() => document.getElementById("boss-mode").value === "native"
  && document.getElementById("fanfare-source").value === "off" && document.getElementById("fanfare-delay").offsetParent === null));
await hears("on, nothing chosen: the game's own music", null, { boss: lord(1) });
state = {}; await set("boss-mode", "vanasync"); await set("fanfare-source", "vanasync"); await wait(300); await snap("settings-0210");
await hears("Part I", ONE, { boss: lord(1, "active", 8) });
await hears("the cutscene is the game's", null, { boss: lord(1, "gap", 8), cutscene: true });
await hears("Part II", TWO, { boss: lord(2, "active", 8), ...drawn });
state = { boss: lord(2, "won", 8), ...drawn };
const quiet = await until(TWO, false, 3000), came = await until(CUE, true, 6000);
console.log("     victory: the theme is gone after", quiet, "ms, the fanfare is heard after", quiet + came, "ms");
check("the fanfare comes about 2.5 s after the victory", quiet + came > 2200 && quiet + came < 3800, quiet + came);
await wait(600);
check("VanaSync holds the music for it", reply.own === true, reply);
const why = await page.evaluate(() => document.body.innerText.includes("Victory fanfare"));
check("the page says what plays", why);
state = {};
const long = 600 + await until(CUE, false, 12000);
console.log("     the fanfare played for about", long, "ms");
check("whole: about 8.4 s", long > 7600 && long < 9200, long);
await wait(500); check("and hands the music back", reply.own === false, reply);
await hears("once: nothing follows", null, {}, 3000);
await set("fanfare-source", "custom"); await set("fanfare-track", GUIVRE); await set("fanfare-from", 60); await set("fanfare-length", 3);
await set("fanfare-delay", 0.5); await wait(300); await snap("fanfare-custom");
await hears("Guivre's theme", GUIVRE, { zone: 174, boss: guivre(), ...drawn });
state = { zone: 174, boss: guivre("won") };
await until(GUIVRE, false, 2000); await until(GUIVRE, true, 3000);
const at = (await playing())[0]?.[1];
check("a custom track starts at its place", at >= 59.5 && at < 62, at);
state = { zone: 174 }; const part = await until(GUIVRE, false, 8000);
check("and stops after its length", part > 2000 && part < 4200, part);
await set("fanfare-source", "vanasync"); await set("fanfare-delay", 2.5);
await hears("again", GUIVRE, { zone: 174, boss: guivre("active", 21), ...drawn });
state = { zone: 174, boss: guivre("won", 21) }; await wait(900);
await hears("a new area: no fanfare", null, { zone: 100 }, 4000);
await page.evaluate(() => document.querySelector('[data-listen="radio"]').click()); await wait(500); await snap("radio-0210");
check("Radio does not list the album", await page.evaluate(() => { const t = document.getElementById("radio-albums").innerText;
  return t.includes("The Dunes") && !t.includes("Boss Chronicles"); }));
await page.evaluate(() => document.querySelector('[data-listen="playlist"]').click()); await wait(300);
check("Playlist Mode does", await page.evaluate(() => [...document.getElementById("active-list").options].some(o => o.value === "set:A009")));
await set("active-list", "set:A009"); await wait(300);
check("in J's order", await page.evaluate(() => document.body.innerText.indexOf("The Tunnels Have Teeth") >= 0)); await snap("playlist-0210");
check("no errors on the page", !errors.length, errors);
console.log(bad ? bad + " FAILED" : "all passed");
clearInterval(timer); udp.close(); await browser.close();
process.exit(bad ? 1 : 0);
