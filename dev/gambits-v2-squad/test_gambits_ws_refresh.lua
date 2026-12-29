-- luajit dev/gambits-v2-squad/test_gambits_ws_refresh.lua from the kit root
-- Exercise the real member and weapon skill replies. No server writes.
local dir = 'addons-src/Gambits/'
package.path = dir .. '?.lua;' .. package.path
local M = dofile(dir .. 'squad_editor.lua')
M.init({ now = function() return 10 end, queue_command = function() error('unexpected send') end })
local S, jobs, passed, failed = M._S, {}, 0, 0
function M.enqueue(job) jobs[#jobs + 1] = job; return true end
local function check(ok, name)
    if ok then passed = passed + 1 else failed = failed + 1; print('FAIL: ' .. name) end
end
local function receive(j, kind, ...)
    j.on_line({ 'GSQ', j.id, kind, ... })
    assert(j.on_line({ 'GSQ', j.id, 'end', '1' }) == 'done')
end
S.server = { version = 12, caps = { members1 = true, wsonly1 = true, wspref1 = true } }
S.mateSlot = 1
local function list(id, job, level, out)
    M.read_mates(function() end)
    receive(jobs[#jobs], 'mate', '1', id, 'Mira', job, level, '-', '1', out)
end
local function ask()
    M.ws_load(1)
    local wsl = jobs[#jobs]
    M.wp_load(1)
    return wsl, jobs[#jobs]
end
list('11', 'SAM', '73', '0')
local wsl, wp = ask()
wsl.on_fail('call first', 'reply', { code = 'notout' })
receive(wp, 'wp', '1', 'SAM', '-', '0', '0', '0')
check(S.ws and S.ws.listWhy == 'notout', 'initial refusal recorded')
list('11', 'SAM', '73', '1')
check(S.ws == nil and S.wp == nil, 'calling the Samurai clears the away and preferred lists')
wsl, wp = ask()
receive(wsl, 'wsl', '144:Tachi_Enpi,150:Tachi_Yukikaze,151:Tachi_Gekko')
receive(wp, 'wp', '1', 'SAM', '144:Tachi_Enpi', '1', '1', '1')
local previous, pref = S.ws, S.wp
local n = #jobs
list('11', 'SAM', '73', '1')
check(S.ws == previous and S.wp == pref and #jobs == n + 1, 'unchanged roster causes no extra reads')
check(S.ws.list[3].name == 'Tachi_Gekko', 'the full list remains available with Enpi preferred')
list('11', 'SAM', '75', '1')
check(S.ws == nil and S.wp == nil, 'level change releases the old list')
wsl, wp = ask()
list('11', 'PLD', '75', '1')
local current, currentWP = ask()
receive(current, 'wsl', '46:Atonement')
receive(currentWP, 'wp', '1', 'PLD', '46:Atonement', '1', '1', '1')
receive(wsl, 'wsl', '144:Tachi_Enpi')
receive(wp, 'wp', '1', 'SAM', '144:Tachi_Enpi', '1', '1', '1')
check(S.ws and S.ws.list and S.ws.list[1].name == 'Atonement', 'late Samurai list cannot replace the Paladin list')
check(S.wp and S.wp.data.job == 'PLD', 'late preferences cannot replace Paladin preferences')
wsl.on_fail('obsolete', 'reply', {code='notout'})
check(S.ws and S.ws.list ~= nil, 'late refusal cannot remove a new list')
list('13', 'PLD', '75', '1')
check(S.ws == nil and S.wp == nil, 'same job in a reused slot gets its own choices')
S.server.caps.wsonly1 = false
S.ws = {slot=1, edit={ws=46}}
list('13', 'PLD', '75', '0')
check(S.ws and S.ws.edit.ws == 46, 'legacy unsaved settings survive')
S.wp = { slot = 1, data = { job = 'PLD' } }
M.switch_mate(1)
check(S.wp ~= nil, 'no-op switch preserves current preferences')
M.switch_mate(2)
check(S.wp == nil, 'switching with the panel closed retires cached preferences')
print(('passed %d, failed %d'):format(passed,failed))
os.exit(failed == 0 and 0 or 1)
