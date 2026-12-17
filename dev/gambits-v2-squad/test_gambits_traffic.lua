-- Gambits 0.4.58j (2026-12-16, the owner: "check to make sure commands are not being sent excessively or repetitively from the
-- addon"): every line the plans window (server cap savenow1) sends, per situation, over 5 minutes of stand-in time, asserted.
-- The numbers of 0.4.58i stand in brackets in the checks. Without savenow1 the window keeps the release's traffic (z).
-- SIMULATION: the real add-on and the real server modules with the stand-in game client of test_gambitsv2_addon.lua; pln, the
-- now line and rst are stand-ins (the server's answers), six squad mates of five jobs.
--   luajit test_gambits_traffic.lua <server>/modules/custom/lua <server>/scripts/globals/gambits.lua
--                                   <server>/scripts/enum/job_ability.lua <kit>/addons-src/Gambits <work folder>
local here = (arg and arg[0] and arg[0]:match('^(.*)[/\\][^/\\]*$')) or '.'
local f = assert(io.open(here .. '/test_gambitsv2_addon.lua', 'rb'))
local base = f:read('*a'):gsub('\r\n', '\n')
f:close()
local cut = assert(base:find('\nevents.load.gv2_load()\n', 1, true), 'test_gambitsv2_addon.lua: the load line was not found')
local prefix = base:sub(1, cut) .. 'events.load.gv2_load()\n'

local body = [==[
do
local S = Ed._S
local JOBS = { 3, 1, 4, 5, 7, 6 }
local MATES6 = { MIRA }
for i = 2, 6 do MATES6[i] = { slot = i, id = 10 + i, name = 'Mate' .. i, mjob = JOBS[i], sjob = 0, jobs = { [JOBS[i]] = { level = 30 } } } end
GetSquad = function() return MATES6 end
local realHandle = Gs.handle
Gs.handle = function(p, line)
    local id = line:match('^pln (%d+) %-?%d+')
    if id then p:printToPlayer(string.format('GSQ|%s|pln|General|1', id)); p:printToPlayer(string.format('GSQ|%s|ptc|air', id)); p:printToPlayer(string.format('GSQ|%s|end|2', id)); return end
    local rid = line:match('^rst (%d+) ')
    if rid and S._rstOk then p:printToPlayer(string.format('GSQ|%s|rst|1:1:0:3:-', rid)); p:printToPlayer(string.format('GSQ|%s|end|1|%d|2|1', rid, S._rstOk)); return end
    local before = #game.served
    realHandle(p, line)
    for i = before + 1, #game.served do
        local okId = game.served[i]:match('^GSQ|(%d+)|ok|')
        if okId and Ed.cap('savenow1') then p:printToPlayer(string.format('GSQ|%s|now|1|Mira', okId)) end
    end
end
local function idle() return not Ed.busy() and S.apply == nil and not S.pendingApply and not S.afterSaveRun and S.progress == nil and not Tr.busy() end
local function wait(sec) local t = clock while clock - t < sec do step(0.05) end end
local function scenario(name, fn, secs)
    local n0, t0 = #game.sends, clock
    fn()
    if secs then local left = secs - (clock - t0) if left > 0 then wait(left) end end
    local counts, order = {}, {}
    for i = n0 + 1, #game.sends do
        local v = game.sends[i].line:match('^/say !gsq (%S+)') or game.sends[i].line:match('^/say (!%S+ %S+)') or game.sends[i].line
        if not counts[v] then order[#order + 1] = v end
        counts[v] = (counts[v] or 0) + 1
    end
    local parts = {}
    for _, v in ipairs(order) do parts[#parts + 1] = v .. '=' .. counts[v] end
    io.write(string.format('TRAFFIC %-48s %3d lines in %5.0f s: %s\n', name, #game.sends - n0, clock - t0, table.concat(parts, ' ')))
    counts.total = #game.sends - n0
    return counts
end
cmd('/gv2')
run_until(function() return S.server ~= nil and S.cat ~= nil and #S.sets > 0 end, 30)
run_until(idle, 30)
S.server.caps.ally1, S.server.caps.ally2, S.server.caps.savenow1, S.server.caps.stock1, S.server.caps.rulestat1 = true, true, true, true, true
Ed.open_set(1, true); run_until(idle, 30); Ed.save(); run_until(idle, 60)
local miraSet = S.draft.num
Ed.use_for(Ed.mate(), miraSet); run_until(idle, 60)
wait(5); run_until(idle, 30)
local R = {}
R.a = scenario('(a) window closed', function() cmd('/gv2') end, 300)
cmd('/gv2'); wait(3); run_until(idle, 30)
Ed.switch_mate(2); run_until(idle, 30)
R['b'] = scenario('(b) open, idle on a member without a set', function() end, 300)
Ed.switch_mate(1); run_until(idle, 30)
R['c'] = scenario('(c) open, the member\'s set shown, nobody out', function() end, 300)
R['d'] = scenario('(d) 6 members and back, 3 s apart', function()
    for _, slot in ipairs({ 2, 3, 4, 5, 6, 5, 4, 3, 2, 1 }) do Ed.switch_mate(slot); wait(3) end
    run_until(idle, 60)
end)
R['e'] = scenario('(e) editing 2 minutes without saving', function()
    for i = 1, 24 do S.draft.rules[1].arg = tostring(20 + i); S.draft.dirty = true; wait(5) end
end, 120)
R['f'] = scenario('(f) a save, then idle', function() Ed.save() end, 300)
R['g'] = scenario('(g) zoning with the window open', function() Tr.zone(true); wait(10); Tr.zone(false) end, 300)
R['h'] = scenario('(h) Squads menu panel lines every 10 s', function()
    for i = 1, 30 do
        Ed.text_in('squadpanel:rs|1|set|-|' .. miraSet .. '|x|' .. (i % 2 == 0 and miraSet or 1) .. '|', nil)
        wait(10)
    end
end, 300)
R['h2'] = scenario('(h2) Squads menu panel lines every 10 s, nothing changed', function()
    for i = 1, 30 do
        Ed.text_in('squadpanel:rs|1|set|-|' .. miraSet .. '|x|' .. miraSet .. '|', nil)
        wait(10)
    end
end, 300)
R['h3'] = scenario('(h3) a set word typed in chat', function() events.command.gv2_command({ command = '/say !squad ruleset 1 ' .. miraSet, blocked = false }); wait(5) end, 300)
-- (0.4.58k, review) the Squads menu typing its own asks (no packet): about every 9 s; and one plan word that changes something
local function typed(line) events.command.gv2_command({ command = line, blocked = false }) end
R['h4'] = scenario('(h4) the Squads menu types its plan asks every 9 s', function()
    for i = 1, 33 do
        typed(i % 3 == 0 and '/say !squad plan ui members' or (i % 3 == 1 and '/say !squad plan ui' or '/say !squad plan check'))
        wait(9)
    end
end, 300)
local nLoad, tLoad = #game.sends, clock
typed('/say !squad plan load raid')
wait(5)
local loadReads = 0
for i = nLoad + 1, #game.sends do if game.sends[i].line:find('!gsq mates', 1, true) then loadReads = loadReads + 1 end end
wait(120)
game.party = { (function() return { getObjType = function() return xi.objType.TRUST end, getLocalVar = function(_, k) return k == 'SQUAD_ID' and 11 or 0 end } end)() }
S._rstOk = miraSet
for _, m in ipairs(S.mates) do if m.slot == 1 then m.out = true; m.live = { state = 'set', num = miraSet, why = '-', fb = 0, dropped = 0 } end end
R['i'] = scenario('(i) a member out, its set shown', function() end, 300)

local function n(c, k) return c[k] or 0 end
section('traffic over 5 minutes per situation (0.4.58j), with the numbers of 0.4.58i in brackets')
check(R.a.total == 0, 'window closed: nothing sent (0)')
check(R.b.total <= 4 and n(R.b, 'mates') <= 3 and n(R.b, 'pln') <= 3, 'open and idle: at most 4 lines (19): ' .. R.b.total)
check(R.c.total <= 4, 'the member\'s set shown, nobody out: at most 4 (19): ' .. R.c.total)
check(R.d.total <= 22 and n(R.d, 'cat') <= 5 and n(R.d, 'list') <= 6 and n(R.d, 'pln') <= 3,
    string.format('6 members and back: at most 22 lines, cat 5, list 6, pln 3 (33; cat 7, list 10, pln 7): %d, cat %d, list %d, pln %d',
        R.d.total, n(R.d, 'cat'), n(R.d, 'list'), n(R.d, 'pln')))
check(R.e.total <= 3, 'editing 2 minutes: at most 3 (8): ' .. R.e.total)
check(R.f.total <= 8 and n(R.f, 'list') == 0, 'a save and idle: at most 8, no list (21): ' .. R.f.total)
check(R.g.total <= 6, 'zoning with the window open: at most 6 (20): ' .. R.g.total)
check(R.h2.total <= 6, 'the Squads menu\'s panel lines, nothing changed: at most 6 (20): ' .. R.h2.total)
check(n(R.h, 'mates') == 30 and n(R.h, 'pln') <= 8, 'a change in every panel answer: one members read each, the plan facts at most every 30 s (pln 10): ' .. n(R.h, 'pln'))
check(n(R.h3, 'mates') >= 2 and R.h3.total <= 6, 'a set word typed in chat: read again at once, at most 6 in all: ' .. R.h3.total)
check(R.h4.total <= 4, 'the Squads menu\'s typed asks (ui, ui members, check) every 9 s: no read of their own, at most the timers\' 4: ' .. R.h4.total)
check(loadReads == 1, 'a typed "!squad plan load raid": one members read within 5 s: ' .. loadReads)
check(Ed.PLAN_CHANGE_VERBS.load and not Ed.PLAN_CHANGE_VERBS.ui and not Ed.PLAN_CHANGE_VERBS.check and not Ed.PLAN_CHANGE_VERBS.inforce,
    'the plan words that start a read: changes only')
check(n(R.i, 'rst') >= 1, 'a member out with its set shown: rule status asked (' .. n(R.i, 'rst') .. ')')
-- without savenow1: the release's window has no timers of its own
S.server.caps.savenow1 = nil
for _, m in ipairs(S.mates) do m.out = false end
local rel = scenario('(z) release window (no savenow1), idle', function() end, 300)
check(n(rel, 'mates') == 0 and n(rel, 'pln') == 0, 'without savenow1: no members or plan reads by timer (as the release): ' .. rel.total)
check(balanced(gui), 'ImGui pushes and pops balanced')
end
]==]

local chunk, err = (loadstring or load)(prefix .. body .. "\nio.write(string.format('\\npassed %d, failed %d\\n', passed, failed))\nos.exit(failed == 0 and 0 or 1)\n", '=test_gambits_traffic')
assert(chunk, err)
chunk()
