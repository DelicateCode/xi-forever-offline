// Builds the page the armory serves at /armory/gambits/ (dev/armory/static/gambits): the bundled script, the Lua engine,
// host.lua, and a copy of the add-on's own files as they are in addons-src/Gambits right now (plus xgui.lua).
// Run it before the hub package is made, so the page always carries the add-on that is being published.
import { build } from 'esbuild';
import fs from 'fs';
import path from 'path';
import { createRequire } from 'module';
const here = path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1'));
const out = path.join(here, '..', 'armory', 'static', 'gambits');
const addon = path.join(here, '..', '..', 'addons-src', 'Gambits');
fs.mkdirSync(path.join(out, 'addon'), { recursive: true });
await build({ entryPoints: [path.join(here, 'gambits.js')], bundle: true, format: 'esm', minify: true, target: 'es2020', platform: 'browser',
  external: ['node:module'], outfile: path.join(out, 'gambits.bundle.js') });
const wasm = createRequire(import.meta.url).resolve('wasmoon-lua5.1/dist/liblua5.1.wasm');
fs.copyFileSync(wasm, path.join(out, 'liblua5.1.wasm'));
fs.copyFileSync(path.join(path.dirname(wasm), '..', 'LICENSE'), path.join(out, 'LICENSE-wasmoon-lua5.1.txt'));
for (const f of ['index.html', 'host.lua']) fs.copyFileSync(path.join(here, f), path.join(out, f));
fs.copyFileSync(path.join(here, 'xgui.lua'), path.join(out, 'addon', 'xgui.lua'));
const names = fs.readdirSync(addon).filter((n) => n.endsWith('.lua'));
for (const f of names) fs.copyFileSync(path.join(addon, f), path.join(out, 'addon', f));
const version = (fs.readFileSync(path.join(addon, 'Gambits.lua'), 'utf8').match(/addon\.version\s*=\s*'([^']+)'/) || [])[1];
console.log(`Gambits page built: add-on ${version}, ${names.length} add-on files`);
