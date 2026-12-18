// gambits.js: the Gambits add-on's own window as a page (XI: Forever Offline, XIFO app).
//
// The add-on's files (addon/*.lua, the same files the game's Ashita loads) run here unchanged in a Lua 5.1 engine
// (wasmoon-lua5.1). host.lua gives them what the game client gives them, xgui.lua lays their window out, draw.js draws
// it. What the add-on would type into the game's chat goes to the hub (/armory/api/gambits/talk), on to the player's
// launcher and into the player's own game, which answers with the same code that answers a typed line.
import { Lua } from 'wasmoon-lua5.1';
import { draw, measure, esc } from './draw.js';

const FILES = ['Gambits.lua', 'squad_editor.lua', 'transport.lua', 'share_code.lua', 'xifo_ui.lua', 'gambits_data.lua',
  'enemy_names.lua', 'trust_spells.lua', 'xgui.lua'];
const FAMILY = 'Verdana, "DejaVu Sans", Tahoma, Geneva, sans-serif';
const MIN_W = 720;                 // the add-on's own smallest window
const READS = new Set(['hello', 'mates', 'list', 'cat', 'catm', 'get', 'awd', 'prl']);   // asks that change nothing
const hash = new URLSearchParams(location.hash.slice(1));
const KEY = hash.get('k') || '';
const API = hash.get('api') || '/armory/api';
const $ = (id) => document.getElementById(id);
const bar = $('bar'), wrap = $('wrap'), canvas = $('view'), fields = $('fields');
const ctx = canvas.getContext('2d');
const touchDevice = matchMedia('(pointer: coarse)').matches;

let lua = null, char = hash.get('c') || '', W = 0, H = 0, dpr = 1;
let mx = -1, my = -1, down = false, wheel = 0;
const edges = [];                  // presses and releases, one a frame, in their order
const edits = new Map(), blurs = [];
const inbox = [];                  // the game's lines for the add-on
let pendingFrames = 0, raf = 0, dead = false;

// ---------------------------------------------------------------- the status line
function say(text, kind) {
  bar.textContent = text;
  bar.className = kind || '';
}

// ---------------------------------------------------------------- saved files (the add-on's settings and its draft)
const storeKey = (path) => `xifo-gambits/${char}/${path}`;
function savedFiles() {
  const out = [];
  try {
    const prefix = `xifo-gambits/${char}/`;
    for (let i = 0; i < localStorage.length; i++) {
      const k = localStorage.key(i);
      if (k && k.startsWith(prefix)) out.push([k.slice(prefix.length), localStorage.getItem(k) || '']);
    }
  } catch { /* no storage here: nothing is remembered */ }
  return out;
}
function keep(path, text) {
  try {
    if (text === null) localStorage.removeItem(storeKey(path));
    else localStorage.setItem(storeKey(path), text);
  } catch { /* full or not allowed */ }
}

// ---------------------------------------------------------------- talking to the game
const sid = Array.from(crypto.getRandomValues(new Uint8Array(12)), (b) => 'abcdefghijklmnopqrstuvwxyz0123456789'[b % 36]).join('');
let after = 0, outbox = [], asked = 0, done = 0, doneSeen = 0, talking = false, lastTalk = Date.now(), talkTimer = 0;
let link = { launcher: null, inGame: false, whoAge: null, ok: true };
const cache = new Map();           // "verb args" -> { lines, at }: answers fetched ahead for this open
const ahead = new Map();           // the id of an ask sent ahead -> its "verb args"
const aheadLines = new Map();
const wanted = new Map();          // "verb args" the add-on asked for while the same ask sent ahead is on its way -> its request id
let aheadId = 900000 + Math.floor(Math.random() * 90000);
const learnKey = () => `xifo-gambits/${char}/reads`;

function norm(line) {
  const w = line.replace(/^!/, '').split(/\s+/);
  if (w[0] !== 'gsq' || !READS.has(w[1]) || !/^\d+$/.test(w[2] || '')) return null;
  return { verb: w[1], id: w[2], key: [w[1], ...w.slice(3)].join(' ') };
}

function send(line) {
  line = line.replace(/^!/, '');
  const n = norm(line);
  if (n) {
    const hit = cache.get(n.key);
    if (hit && Date.now() - hit.at < 90000) {
      cache.delete(n.key);                       // once: the next time the add-on asks, the game answers afresh
      for (const l of hit.lines) inbox.push(l.replace(/^GSQ\|[^|]*\|/, `GSQ|${n.id}|`));
      wake();
      return;
    }
    learn(n.key);
    // the same thing was asked ahead a moment ago and is on its way: its answer is this ask's answer
    for (const key of ahead.values()) {
      if (key === n.key) {
        wanted.set(n.key, n.id);
        return;
      }
    }
  }
  outbox.push(line);
  asked++;
  lastTalk = Date.now();
  talkSoon(0);
}

function learn(key) {
  try {
    const list = JSON.parse(localStorage.getItem(learnKey()) || '[]').filter((k) => k !== key);
    list.push(key);
    localStorage.setItem(learnKey(), JSON.stringify(list.slice(-24)));
  } catch { /* nothing is learnt */ }
}

// at the start: what this window asked for the last time it was opened, all at once (one trip instead of one each)
function askAhead() {
  let list = [];
  try { list = JSON.parse(localStorage.getItem(learnKey()) || '[]'); } catch { list = []; }
  for (const key of list) {
    const [verb, ...rest] = key.split(' ');
    if (!READS.has(verb)) continue;
    const id = String(++aheadId);
    ahead.set(id, key);
    outbox.push(['gsq', verb, id, ...rest].join(' '));
    asked++;
  }
  if (list.length) talkSoon(0);
}

function talkSoon(ms) {
  clearTimeout(talkTimer);
  talkTimer = setTimeout(talk, ms);
}

async function talk() {
  if (talking || dead) return;
  talking = true;
  const lines = outbox.splice(0);
  try {
    const r = await fetch(`${API}/gambits/talk`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Armory-Phone': KEY },
      body: JSON.stringify({ char, sid, after, lines }),
    });
    const j = await r.json();
    if (j.error) throw new Error(j.error);
    link = { launcher: j.launcher, inGame: (j.in_game || []).includes(char) && j.who_age !== null && j.who_age < 30, whoAge: j.who_age, ok: true };
    for (const [n, row] of j.answers || []) {
      after = Math.max(after, n);
      const tab = row.indexOf('\t');
      take(row.slice(0, tab), row.slice(tab + 1));
    }
    if (j.more) outbox.length || talkSoon(0);
  } catch (e) {
    outbox.unshift(...lines);
    link.ok = false;
    link.why = String(e.message || e);
  }
  talking = false;
  if (done !== doneSeen) { doneSeen = done; lastTalk = Date.now(); }
  status();
  // waiting for the game: often; nothing came for a while (the game is not running): less often; idle: now and then
  talkSoon(outbox.length ? 150 : (asked > done ? (Date.now() - lastTalk < 20000 ? 450 : 2500) : 4000));
}

const askOf = new Map();           // the hub's ask id -> the request id of an ask sent ahead (learnt from its answers)
function take(askId, text) {
  if (text === '.') {
    done++;
    const id = askOf.get(askId);
    if (id && ahead.has(id)) {
      const key = ahead.get(id);
      if (wanted.has(key)) {
        for (const l of aheadLines.get(id) || []) inbox.push(l.replace(/^GSQ\|[^|]*\|/, `GSQ|${wanted.get(key)}|`));
        wanted.delete(key);
        wake();
      } else cache.set(key, { lines: aheadLines.get(id) || [], at: Date.now() });
      ahead.delete(id);
      aheadLines.delete(id);
    }
    askOf.delete(askId);
    return;
  }
  if (text === '!offline') {
    done++;
    link.inGame = false;
    return;
  }
  if (text.startsWith('!')) {
    done++;
    console.warn('Gambits:', text);
    return;
  }
  const id = (text.match(/^GSQ\|([^|]*)\|/) || [])[1];
  if (id && ahead.has(id)) {
    askOf.set(askId, id);
    if (!aheadLines.has(id)) aheadLines.set(id, []);
    aheadLines.get(id).push(text);
    return;                                      // kept for the add-on's own ask
  }
  inbox.push(text);
  wake();
}

function status() {
  if (!link.ok) return say(`Can't reach xiforever.com (${link.why || 'no answer'}). Trying again...`, 'bad');
  if (link.launcher === null || link.launcher > 60) {
    return say(`${char}: the launcher on your PC is not open (or not paired). You can look around; loading and saving need the game running.`, 'warn');
  }
  if (!link.inGame) return say(`${char} is not in game. You can look around; loading and saving need ${char} logged in.`, 'warn');
  say(asked > done ? `${char}: talking to your game...` : `${char}: connected to your game.`, 'ok');
}

// ---------------------------------------------------------------- the frame
function wake(n = 3) {
  pendingFrames = Math.max(pendingFrames, n);
  if (!raf) raf = requestAnimationFrame(frame);
}

function size() {
  dpr = Math.min(3, window.devicePixelRatio || 1);
  W = Math.max(wrap.clientWidth, MIN_W);
  H = Math.max(320, wrap.clientHeight);
  canvas.style.width = fields.style.width = W + 'px';
  canvas.style.height = fields.style.height = H + 'px';
  canvas.width = Math.round(W * dpr);
  canvas.height = Math.round(H * dpr);
  wake();
}

const live = new Map();            // the text fields on the page now: id -> element
function syncFields(inputs) {
  const seen = new Set();
  for (const inp of inputs) {
    if (inp.flags.includes('h') || !inp.shown) continue;
    seen.add(inp.id);
    let el = live.get(inp.id);
    const multi = inp.flags.includes('m');
    if (!el) {
      el = document.createElement(multi ? 'textarea' : 'input');
      if (!multi) el.type = 'text';
      if (inp.flags.includes('n')) el.inputMode = 'numeric';
      el.autocomplete = 'off';
      el.autocapitalize = 'off';
      el.spellcheck = false;
      el.value = inp.text;
      el.addEventListener('input', () => { edits.set(inp.id, el.value); wake(); });
      el.addEventListener('blur', () => { blurs.push(inp.id); wake(); });
      if (!multi) el.addEventListener('keydown', (e) => { if (e.key === 'Enter') el.blur(); });
      fields.appendChild(el);
      live.set(inp.id, el);
    }
    el.readOnly = inp.flags.includes('r');
    const s = el.style;
    s.left = inp.x + 'px';
    s.top = inp.y + 'px';
    s.width = inp.w + 'px';
    s.height = inp.h + 'px';
    s.font = `${inp.size}px ${FAMILY}`;
    s.color = `rgba(${inp.color})`;
    s.padding = multi ? `3px ${inp.pad}px` : `0 ${inp.pad}px`;
    if (document.activeElement !== el && el.value !== inp.text && !edits.has(inp.id)) el.value = inp.text;
  }
  for (const [id, el] of live) {
    if (!seen.has(id)) {
      el.remove();
      live.delete(id);
    }
  }
}

function frame() {
  raf = 0;
  if (!lua || dead) return;
  const edge = edges.shift();
  let flags = down ? 'd' : '';
  let x = mx, y = my;
  if (edge) {
    x = edge.x; y = edge.y;
    flags = edge.flags;
  }
  const extra = [];
  for (const l of inbox.splice(0)) extra.push('L\t' + esc(l));
  for (const [id, text] of edits) extra.push('E\t' + esc(id) + '\t' + esc(text));
  edits.clear();
  for (const id of blurs.splice(0)) extra.push('B\t' + esc(id));
  let out;
  try {
    out = String(lua.global.call('xifo_frame', performance.now(), W, H, x, y, flags, wheel, extra.join('\n'))[0]);
  } catch (e) {
    dead = true;
    say('The Gambits window stopped: ' + (e.message || e), 'bad');
    return;
  }
  wheel = 0;
  const ops = [];
  for (const line of out.split('\n')) {
    const kind = line[0];
    if (line[1] !== '\t') { ops.push(line); continue; }
    if (kind === 'S') send(unescape2(line.slice(2)));
    else if (kind === 'P') { const t = line.indexOf('\t', 2); keep(unescape2(line.slice(2, t)), unescape2(line.slice(t + 1))); }
    else if (kind === 'X') keep(unescape2(line.slice(2)), null);
    else if (kind === 'G') console.log('Gambits:', unescape2(line.slice(2)));
    else ops.push(line);
  }
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, W, H);
  const res = draw(ctx, ops, FAMILY);
  canvas.style.cursor = res.cursor;
  if (res.clipboard !== null) navigator.clipboard?.writeText(res.clipboard).catch(() => {});
  syncFields(res.inputs);
  if (edge || edges.length) pendingFrames = Math.max(pendingFrames, 3);
  if (--pendingFrames > 0 || edges.length) raf = requestAnimationFrame(frame);
}

function unescape2(s) {
  return s.replace(/\\(.)/g, (m, c) => (c === 'n' ? '\n' : c === 't' ? '\t' : c === 'r' ? '\r' : c));
}

// ---------------------------------------------------------------- the pointer
function pos(e) {
  const r = canvas.getBoundingClientRect();
  return { x: e.clientX - r.left, y: e.clientY - r.top };
}

let touch = null, holdTimer = 0;
canvas.addEventListener('pointerdown', (e) => {
  const p = pos(e);
  if (document.activeElement && document.activeElement !== document.body) document.activeElement.blur();
  if (e.pointerType === 'touch') {
    touch = { id: e.pointerId, x: p.x, y: p.y, lx: p.x, ly: p.y, moved: false, held: false };
    clearTimeout(holdTimer);
    holdTimer = setTimeout(() => {           // a finger that rests shows the help text of what is under it
      if (touch && !touch.moved) { touch.held = true; mx = touch.x; my = touch.y; wake(); }
    }, 450);
    return;
  }
  canvas.setPointerCapture(e.pointerId);
  mx = p.x; my = p.y; down = true;
  edges.push({ x: p.x, y: p.y, flags: 'cd' + (e.detail === 2 ? 'b' : '') });
  wake();
});
canvas.addEventListener('pointermove', (e) => {
  const p = pos(e);
  if (e.pointerType === 'touch') {
    if (!touch || touch.id !== e.pointerId) return;
    if (!touch.moved && Math.abs(p.y - touch.y) < 8 && Math.abs(p.x - touch.x) < 8) return;
    touch.moved = true;
    clearTimeout(holdTimer);
    mx = touch.x; my = touch.y;              // what is under the finger scrolls
    wheel += touch.ly - p.y;
    touch.ly = p.y;
    wake();
    return;
  }
  mx = p.x; my = p.y;
  wake(2);
});
function lift(e, cancelled) {
  const p = pos(e);
  if (e.pointerType === 'touch') {
    clearTimeout(holdTimer);
    if (touch && touch.id === e.pointerId) {
      if (!touch.moved && !touch.held && !cancelled) {
        edges.push({ x: touch.x, y: touch.y, flags: '' }, { x: touch.x, y: touch.y, flags: 'cd' }, { x: touch.x, y: touch.y, flags: 'r' });
      }
      touch = null;
      mx = -1; my = -1;
      wake(4);
    }
    return;
  }
  down = false;
  mx = p.x; my = p.y;
  edges.push({ x: p.x, y: p.y, flags: 'r' });
  wake();
}
canvas.addEventListener('pointerup', (e) => lift(e, false));
canvas.addEventListener('pointercancel', (e) => lift(e, true));
canvas.addEventListener('pointerleave', (e) => { if (e.pointerType !== 'touch' && !down) { mx = -1; my = -1; wake(2); } });
canvas.addEventListener('wheel', (e) => {
  if (Math.abs(e.deltaY) < Math.abs(e.deltaX)) return;      // sideways: the page itself scrolls
  e.preventDefault();
  wheel += e.deltaMode === 1 ? e.deltaY * 18 : e.deltaY;
  wake();
}, { passive: false });
window.addEventListener('resize', size);

// ---------------------------------------------------------------- the start
async function api(path) {
  const r = await fetch(`${API}${path}`, { headers: { 'X-Armory-Phone': KEY } });
  return r.json();
}

function pick(names, inGame) {
  return new Promise((resolve) => {
    const box = $('pick');
    box.innerHTML = '<h1>Gambits</h1><p>Whose Rule Sets?</p>';
    for (const name of names) {
      const b = document.createElement('button');
      b.textContent = name + (inGame.includes(name) ? '  (in game)' : '');
      b.onclick = () => { box.hidden = true; resolve(name); };
      box.appendChild(b);
    }
    box.hidden = false;
  });
}

async function start() {
  if (!KEY) return say('Open Gambits from the XIFO app (this page needs your paired app).', 'bad');
  say('Loading Gambits...');
  let me;
  try {
    me = await api('/gambits');
  } catch (e) {
    return say("Can't reach xiforever.com. Check your connection and open Gambits again.", 'bad');
  }
  if (me.error) return say(me.error, 'bad');
  const names = me.chars || [];
  if (!names.length) return say('No characters yet: press SYNC NOW on the launcher\'s Characters page, then open Gambits again.', 'warn');
  if (!names.includes(char)) {
    const inGame = (me.in_game || []).filter((n) => names.includes(n));
    char = inGame.length === 1 ? inGame[0] : (names.length === 1 ? names[0] : await pick(names, inGame));
  }
  const [host, ...texts] = await Promise.all(['host.lua', ...FILES.map((f) => 'addon/' + f)].map(async (f) => {
    const r = await fetch(f, { cache: 'no-cache' });
    if (!r.ok) throw new Error(f + ': ' + r.status);
    return r.text();
  }));
  lua = await Lua.create({ customWasmUri: new URL('liblua5.1.wasm', location.href).href });
  lua.doStringSync(host);
  FILES.forEach((f, i) => lua.global.call('xifo_put', 'addon/' + f, texts[i]));
  for (const [path, text] of savedFiles()) if (path.startsWith('xifo/')) lua.global.call('xifo_put', path, text);
  size();
  const m = measure(ctx, FAMILY);
  const version = String(lua.global.call('xifo_start', [`w=${W}`, `h=${H}`, 'font=14', `touch=${touchDevice ? 1 : 0}`, `adv=${m.adv}`,
    `advOther=${m.advOther}`, `name=${char}`, `epoch=${Math.floor(Date.now() / 1000 - performance.now() / 1000)}`].join('\n'))[0]).split('\n')[0];
  document.title = `Gambits ${version} - ${char}`;
  askAhead();
  status();
  talkSoon(0);
  wake(6);
  setInterval(() => wake(1), 250);          // the add-on's own timers (its waits, its quiet reads)
}

window.addEventListener('message', (e) => { if (e.data === 'gambits:pause') wake(1); });
start().catch((e) => say('Gambits could not start: ' + (e.message || e), 'bad'));
