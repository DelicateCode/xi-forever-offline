// The game's part (app_gambits.lua) with the server's own Rule Set code: asks in a file, answers in a file.
import { Lua } from 'wasmoon-lua5.1';
import fs from 'fs';
import { mountServer } from './rig.mjs';
const lua = await Lua.create();
mountServer(lua);
lua.doStringSync(fs.readFileSync(new URL('./devserver.lua', import.meta.url), 'utf8'));
lua.doStringSync(`
  local over = {}
  Module = { new = function() return { addOverride = function(self, name, fn) over[name] = fn end } end }
  package.preload['modules/module_utils'] = function() return true end
  super = function() end
  GetPlayerByID = function(id) return id == 6 and DEV_PLAYER or nil end
  DEV_PLAYER.isBot = function() return false end
  xi.squad.command = function(player, ...) DEV_SQUAD = table.concat({ ... }, ' ') end
  dofile('modules/custom/lua/app_gambits.lua')
  function dev_tick() over['xi.server.onTimeServerTick']() end
  function dev_login() over['xi.player.onGameIn'](DEV_PLAYER, false, false) end
  function dev_append(p, t) local f = io.open(p, 'ab'); f:write(t); f:close() end
  function dev_read(p) local f = io.open(p, 'rb'); if not f then return '' end local t = f:read('*a'); f:close(); return t end
`);
const g = lua.global; let pass = 0, fail = 0;
const check = (c, what) => { if (c) pass++; else { fail++; console.log('FAIL:', what); } };
const answers = () => String(g.call('dev_read', 'modules/custom/lua/app_gambits_answers.txt')[0]).split('\n').filter(Boolean).map(l => l.split('\t'));
const ASKS = 'modules/custom/lua/app_gambits_asks.txt';
g.call('dev_append', ASKS, '100\tHurami\tgsq hello 1\n');            // waited from before the start: never carried out
g.call('dev_tick');
check(answers().filter(a => a[0] === '100').length === 0, 'an ask from before the start is not carried out');
g.call('dev_append', ASKS, '101\tHurami\tgsq hello 2\n');
g.call('dev_tick');
check(answers().some(a => a[0] === '101' && a[2] === '!offline'), 'not in game: !offline');
g.call('dev_login');
g.call('dev_append', ASKS, '102\tHurami\tgsq hello 3\n103\tHurami\tgsq mates 4\n104\tHurami\tsquad ruleset 1 1\n105\tHurami\tsquad equip 1 2\n106\tHurami\tgm hide\n107\tSomeone\tgsq hello 9\n108\tHurami\tgsq li');
g.call('dev_tick');
let a = answers();
check(a.some(x => x[0] === '102' && x[2].startsWith('GSQ|3|hello|')), 'hello answered: ' + JSON.stringify(a.filter(x => x[0] === '102')));
check(a.filter(x => x[0] === '103' && x[2].startsWith('GSQ|4|mate|')).length === 5 && a.some(x => x[0] === '103' && x[2] === '.'), 'mates: five mates and the end mark');
check(String(g.get('DEV_SQUAD')) === 'ruleset 1 1' && a.some(x => x[0] === '104' && x[2] === '.'), '!squad ruleset passed on: ' + g.get('DEV_SQUAD'));
check(a.some(x => x[0] === '105' && x[2].startsWith('!refused')), '!squad equip is not passed on');
check(a.some(x => x[0] === '106' && x[2].startsWith('!refused')), 'another command is not passed on');
check(a.some(x => x[0] === '107' && x[2] === '!offline'), 'a character that is not in game');
check(!a.some(x => x[0] === '108'), 'half a line waits');
lua.doStringSync('local t = os.time() + 60; xi.appGambits.clock = function() return t end');
g.call('dev_append', ASKS, 'st 5 WHM\n');
g.call('dev_tick');
a = answers();
check(a.some(x => x[0] === '108' && x[2].startsWith('GSQ|5|set|')), 'the line finished later is carried out: ' + JSON.stringify(a.filter(x => x[0] === '108').slice(0, 2)));
check(a.some(x => x[0] === '0' && x[2].startsWith('!who ') && x[2].endsWith(' Hurami')), 'who is in game');
// the chat stays clean: nothing of the app's asks was printed to the player
check(String(lua.doStringSync('return #DEV_PLAYER.printed')) === '0', 'nothing went into the chat');
// a typed line in game still answers into the chat
check(String(lua.doStringSync('return dev_handle("hello 77")')).includes('GSQ|77|hello|'), 'a line typed in game is answered in the chat as before');
console.log(`${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
