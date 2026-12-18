// The page in a real browser: a small web server with the page's files and a stand-in for hub + launcher + game
// (the answers come from the server's own Rule Set code, after a wait like the real trip's).
import http from 'http'; import fs from 'fs'; import path from 'path';
import { makeServer } from './rig.mjs';
import puppeteer from 'puppeteer-core';
const D = new URL('../armory/static/gambits/', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1');
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.wasm': 'application/wasm', '.lua': 'text/plain', '.txt': 'text/plain' };
const world = await makeServer();
const sessions = new Map(); let askId = 1000; const LAG = +(process.env.LAG || 300); const asksSeen = [];
const srv = http.createServer((req, res) => {
  const url = new URL(req.url, 'http://x');
  if (url.pathname === '/armory/api/gambits') { res.setHeader('Content-Type', 'application/json'); return res.end(JSON.stringify({ chars: ['Hurami'], in_game: ['Hurami'] })); }
  if (url.pathname === '/armory/api/gambits/talk') {
    let body = ''; req.on('data', (c) => body += c); req.on('end', () => {
      const b = JSON.parse(body); let s = sessions.get(b.sid); if (!s) sessions.set(b.sid, s = { n: 0, answers: [] });
      for (const line of b.lines || []) {
        const id = ++askId; asksSeen.push(line);
        setTimeout(() => { if (line.startsWith('gsq ')) for (const r of world.handle(line.slice(4))) s.answers.push([++s.n, id + '\t' + r]); s.answers.push([++s.n, id + '\t.']); }, LAG);
      }
      res.setHeader('Content-Type', 'application/json');
      res.end(JSON.stringify({ answers: s.answers.filter((a) => a[0] > (b.after || 0)), launcher: 1, in_game: ['Hurami'], who_age: 2, waiting: 0 }));
    });
    return;
  }
  const rel = url.pathname.replace(/^\/armory\/gambits\/?/, '') || 'index.html';
  const full = path.join(D, rel);
  if (!full.startsWith(D) || !fs.existsSync(full)) { res.statusCode = 404; return res.end('no'); }
  res.setHeader('Content-Type', TYPES[path.extname(full)] || 'application/octet-stream');
  res.end(fs.readFileSync(full));
});
await new Promise((r) => srv.listen(8765, r));
const browser = await puppeteer.launch({ executablePath: process.env.CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: 'new', args: ['--no-sandbox', '--disable-gpu'] });
async function run(name, vw, vh, opts = {}) {
  const page = await browser.newPage();
  await page.setViewport({ width: vw, height: vh, deviceScaleFactor: opts.dpr || 1, hasTouch: !!opts.touch, isMobile: !!opts.touch });
  const logs = []; page.on('console', (m) => logs.push(m.text())); page.on('pageerror', (e) => logs.push('ERR ' + e.message));
  const t0 = Date.now();
  await page.goto('http://localhost:8765/armory/gambits/#k=testkey', { waitUntil: 'load' });
  await page.waitForFunction(() => document.getElementById('bar').className === 'ok' && /connected/.test(document.getElementById('bar').textContent), { timeout: 30000 }).catch(() => {});
  await new Promise((r) => setTimeout(r, opts.wait || 16000));
  console.log(name, 'bar:', await page.$eval('#bar', (e) => e.textContent), '| ms', Date.now() - t0, '| asks', asksSeen.splice(0).length, '| logs', logs.slice(0, 6));
  if (opts.act) await opts.act(page);
  await page.screenshot({ path: name + '.png' });
  return page;
}
const which = process.argv[2] || 'desk';
if (which === 'desk') {
  const p = await run('web-desk', 1100, 680, { act: async (page) => {
    await page.mouse.click(520, 418 + 0); await new Promise((r) => setTimeout(r, 600));       // somewhere in the rule editor
  } });
  // a second open: what was asked the first time is fetched ahead in one trip
  await new Promise((r) => setTimeout(r, 500)); const t0 = Date.now(); await p.reload({ waitUntil: 'load' });
  await p.waitForFunction(() => /connected/.test(document.getElementById('bar').textContent), { timeout: 30000 }).catch(() => {});
  console.log('second open ms', Date.now() - t0, 'asks', asksSeen.splice(0));
} else {
  await run('web-phone', 390, 780, { touch: true, dpr: 2 });
}
await browser.close(); srv.close();
