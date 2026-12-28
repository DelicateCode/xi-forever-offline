// The page's Lua (the add-on) and a stand-in world (the server's own Rule Set code), talking to each other.
import { Lua } from 'wasmoon-lua5.1';
import fs from 'fs';
import path from 'path';
// where things are: the kit's add-on folder, this folder, the server (set XIFO_SERVER and XIFO_ADDON when they are elsewhere)
const HERE = new URL('.', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1');
const slash = (p) => p.replace(/\\/g, '/').replace(/\/?$/, '/');
export const SRC = slash(process.env.XIFO_ADDON || HERE + '../../addons-src/Gambits'), PAGE = HERE, SRV = slash(process.env.XIFO_SERVER || 'C:/ffxi-local/server');
const NEED = ['scripts/globals/gambits.lua', 'scripts/enum/effect.codegen.lua', 'scripts/enum/mod.codegen.lua', 'scripts/enum/magic.lua',
  'scripts/enum/spell.codegen.lua', 'scripts/enum/magic_spell.codegen.lua', 'scripts/enum/magic_spell_family.codegen.lua', 'scripts/enum/job_ability.codegen.lua',
  ...['squad_rulesets', 'squad_ability_rules', 'squad_ja_jobs_data', 'squad_rulesets_store', 'squad_spell_jobs_data', 'squad', 'squad_default_sets',
    'squad_gearsets', 'squad_item_rule', 'squad_jobs', 'squad_summoner', 'squad_ws_pref', 'squad_wsset', 'gambits_member', 'bots_pets', 'gambits_squad',
    'app_gambits', 'app_squad', 'squad_rulesets_data'].map((n) => `modules/custom/lua/${n}.lua`)];
export function mountServer(lua) {
  for (const rel of NEED) if (fs.existsSync(SRV + rel)) lua.mountFile(rel, fs.readFileSync(SRV + rel));
}

export async function makeServer() {
  const lua = await Lua.create();
  mountServer(lua);
  lua.doStringSync(fs.readFileSync(new URL('./devserver.lua', import.meta.url), 'utf8'));
  return { lua, handle: (line) => String(lua.global.call('dev_handle', line)[0] || '').split('\n').filter(Boolean) };
}
export async function makePage(opts = {}) {
  const lua = await Lua.create();
  const g = lua.global;
  lua.doStringSync(fs.readFileSync(PAGE + 'host.lua', 'utf8'));
  for (const f of fs.readdirSync(SRC).filter((n) => n.endsWith('.lua'))) g.call('xifo_put', 'addon/' + f, fs.readFileSync(SRC + f, 'utf8'));
  g.call('xifo_put', 'addon/xgui.lua', fs.readFileSync(PAGE + 'xgui.lua', 'utf8'));
  const W = opts.w || 1080, H = opts.h || 640;
  const adv = opts.adv || Array.from({ length: 95 }, () => 0.55).join(',');
  const started = String(g.call('xifo_start', `w=${W}\nh=${H}\nfont=${opts.font || 14}\ntouch=${opts.touch ? 1 : 0}\nadv=${adv}\nadvOther=0.56\nname=Hurami\nepoch=1797500000`)[0]);
  const page = { lua, now: 1000, mx: -1, my: -1, W, H, sent: [], log: [], inbox: [], version: started.split('\n')[0] };
  page.frame = (flags = '', extra = [], wheel = 0) => {
    page.now += 100;
    const ex = [...page.inbox.map(l => 'L\t' + l.replace(/\\/g, '\\\\').replace(/\n/g, '\\n').replace(/\t/g, '\\t')), ...extra].join('\n');
    page.inbox = [];
    const lines = String(g.call('xifo_frame', page.now, page.W, page.H, page.mx, page.my, flags, wheel, ex)[0]).split('\n');
    const ops = [];
    for (const l of lines) {
      if (l.startsWith('S\t')) page.sent.push(l.slice(2));
      else if (l.startsWith('G\t')) page.log.push(l.slice(2));
      else ops.push(l);
    }
    page.ops = ops;
    return ops;
  };
  page.click = (x, y) => { page.mx = x; page.my = y; page.frame(); page.frame('cd'); page.frame('r'); page.frame(); };
  return page;
}
// frames until the page has nothing more to ask; the world answers each line at once
export function settle(page, server, max = 400) {
  let quiet = 0, n = 0;
  while (quiet < 12 && n < max) {
    page.frame(); n++;
    if (page.sent.length) {
      for (const line of page.sent.splice(0)) for (const r of server.handle(line.replace(/^!gsq /, ''))) page.inbox.push(r);
      quiet = 0;
    } else quiet++;
  }
  return n;
}
export const texts = (ops) => ops.filter(l => l.startsWith('T\t')).map(l => l.split('\t')[5]);
