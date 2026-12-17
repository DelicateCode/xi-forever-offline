-- (0.4.58f: sections 7-11, the addon channel packet 0x1F0: the same lines as packets, no 1.0 s gap; a packet the client does not
-- take is typed; a lost part is still found.)
-- Gambits 0.4.58e (2026-12-16, the owner: "gambit loading and changes tends to feel sluggish"): what the plans window
-- (server cap savenow1) sends for a member change and a Save, and how long it takes, asserted so it cannot creep back.
--   Before 0.4.58e (same harness: 1.0 s between chat lines, 0.2 s answer latency):
--     member seen before picked again: mates, list, pln 0, get, pln <n>  - 5 lines, its rules shown after 3.25 s
--     Save of a 2-rule set (2 parts): x, x, pln, list, mates, pln       - 6 lines, saved shown 2.0 s, quiet after 6.0 s
--     Save clicked while a list or the members were loading: refused ("Wait a moment")
--   From 0.4.58e: the member's set and list from what the window holds (0 s), then list (quiet), mates (quiet), pln
--   (quiet); a Save: its parts and one quiet mates; a Save during a read goes right after the line under way.
-- Also: the player's request goes ahead of a quiet question waiting in the queue; a part of a save that never arrives is
-- sent again (same token), the later parts never go before it, and the player is told when it is not confirmed; without
-- savenow1 the release's lines are sent (list after a Save).
-- SIMULATION: the real add-on and the real server modules with the stand-in game client of test_gambitsv2_addon.lua. The
-- server's pln request and now line are stand-ins (as in test_gambits_plan_window.lua).
--   luajit test_gambits_timing.lua <server>/modules/custom/lua <server>/scripts/globals/gambits.lua
--                                  <server>/scripts/enum/job_ability.lua <kit>/addons-src/Gambits <work folder>
local here = (arg and arg[0] and arg[0]:match('^(.*)[/\\][^/\\]*$')) or '.'
local f = assert(io.open(here .. '/test_gambitsv2_addon.lua', 'rb'))
local base = f:read('*a'):gsub('\r\n', '\n')
f:close()
local cut = assert(base:find('\nevents.load.gv2_load()\n', 1, true), 'test_gambitsv2_addon.lua: the load line was not found')
local prefix = base:sub(1, cut) .. 'events.load.gv2_load()\n'

local body = [==[
-- ================================================================= from here: this file's own checks
do
local S = Ed._S
local TOL = { slot = 2, id = 12, name = 'Tol', mjob = 1, sjob = 0, jobs = { [1] = { level = 30 } } }
GetSquad = function() return { MIRA, TOL } end
-- STUB: the server's side of savenow1 (pln and the now line after a save's ok)
local realHandle = Gs.handle
Gs.handle = function(p, line)
    local id = line:match('^pln (%d+) %-?%d+')
    if id then
        p:printToPlayer(string.format('GSQ|%s|pln|General|1', id))
        p:printToPlayer(string.format('GSQ|%s|ptc|air.burn', id))
        p:printToPlayer(string.format('GSQ|%s|end|2', id))
        return
    end

    local before = #game.served
    realHandle(p, line)
    for i = before + 1, #game.served do
        local okId = game.served[i]:match('^GSQ|(%d+)|ok|')
        if okId and Ed.cap('savenow1') then p:printToPlayer(string.format('GSQ|%s|now|1|Mira', okId)) end
    end
end

local function idle() return not Ed.busy() and S.apply == nil and not S.pendingApply and not S.afterSaveRun and S.progress == nil and not Tr.busy() end
local function lines_since(n0)
    local out = {}
    for i = n0 + 1, #game.sends do out[#out + 1] = game.sends[i] end
    return out
end
local function verbs(list)
    local out = {}
    for _, s in ipairs(list) do out[#out + 1] = s.line:match('^/say !gsq (%S+)') or s.line:match('^/say (!%S+ %S+)') or s.line end
    return table.concat(out, ',')
end
local function typical() return { on = true, target = 'PARTY', cond = 'HPP_LT', arg = '50', kind = 'family', name = 'CURE' } end

cmd('/gv2')
run_until(function() return S.server ~= nil and S.cat ~= nil and #S.sets > 0 end, 30)
run_until(idle, 30)
S.server.caps.ally1, S.server.caps.ally2, S.server.caps.savenow1 = true, true, true
Ed.open_set(1, true); run_until(idle, 30)
check(Ed.save(), 'a set of Mira\'s own is saved')
run_until(idle, 60)
local miraSet = S.draft.num
Ed.use_for(Ed.mate(), miraSet); run_until(idle, 60)
for _ = 1, 40 do step() end
run_until(idle, 30)

section('1. a member seen before: its rules at once, the questions after (quiet)')
Ed.switch_mate(2); run_until(idle, 30)
Ed.switch_mate(1); run_until(function() return S.draft ~= nil end, 30); run_until(idle, 30) -- (Mira's set read once: it is held now)
Ed.switch_mate(2); run_until(idle, 30)
local n0, t0 = #game.sends, clock
Ed.switch_mate(1)
check(S.draft ~= nil and S.draft.num == miraSet and S.cat ~= nil, 'the same frame: Mira\'s set and choices are shown (never a blank form)')
run_until(idle, 30)
local sent = lines_since(n0)
check(#sent <= 3 and not verbs(sent):find('get', 1, true), 'then at most 3 questions, no get (the set held is the one listed): ' .. verbs(sent))
local quietOnly = true
for _, s in ipairs(sent) do
    local v = s.line:match('^/say !gsq (%S+)')
    if v ~= 'list' and v ~= 'mates' and v ~= 'pln' then quietOnly = false end
end
check(quietOnly, 'only the checks: list, mates, pln (before: mates, list, pln 0, get, pln - 5 lines, shown after 3.25 s)')
check(clock - t0 <= 3.5, string.format('quiet again after %.2f s', clock - t0))

section('2. a Save of two parts: its parts and one quiet question; never list or pln again for a set saved again')
S.draft.rules = { typical(), typical() }
S.draft.rules[2].arg = '75'
S.draft.dirty = true
n0, t0 = #game.sends, clock
check(Ed.save(), 'Save accepted')
check(Ed.saving_text() ~= nil and Ed.saving_text():find('^Saving%.%.%.'), 'the band says Saving...: ' .. tostring(Ed.saving_text()))
local shownAt
run_until(function() if not S.draft.dirty and shownAt == nil then shownAt = clock - t0 end return idle() end, 60)
sent = lines_since(n0)
local parts = 0
for _, s in ipairs(sent) do if s.line:find('^/say !gsq x ') then parts = parts + 1 end end
check(parts >= 1 and #sent == parts + 1 and verbs(sent):find('mates$'), 'the parts and one mates (before: x.., pln, list, mates, pln): ' .. verbs(sent))
check(not verbs(sent):find('list', 1, true) and not verbs(sent):find('pln', 1, true), 'no list and no pln after the save')
check(shownAt ~= nil and shownAt <= parts * 1.0 + 0.3, string.format('saved shown after %.2f s (%d parts)', shownAt or -1, parts))
check(clock - t0 <= parts * 1.0 + 1.3, string.format('quiet again after %.2f s (before: 6.0 s for 2 parts)', clock - t0))
check(S.message and S.message:find('Mira uses it now.', 1, true), 'the result line: ' .. tostring(S.message))
local listed
for _, set in ipairs(S.sets) do if set.num == S.draft.num then listed = set end end
check(listed and listed.rev == S.draft.rev and listed.rules == 2 and listed.name == S.draft.name, 'the set list was brought up to date from the ok')

section('3. a click during a refresh is sent next')
S.draft.rules[1].arg = '29'
S.draft.dirty = true
n0 = #game.sends
Ed.load_mates() -- (Refresh: mates, then list and the catalog)
step()
check(Ed.save(), 'Save is accepted while the members are being read (it was refused: "Wait a moment")')
run_until(idle, 60)
sent = lines_since(n0)
check(sent[1] and sent[1].line:find('^/say !gsq mates ') and sent[2] and sent[2].line:find('^/say !gsq x '),
    'the line under way (mates), then at once the save\'s first part, before the refresh\'s list: ' .. verbs(sent))
check(not S.draft.dirty, 'saved')

section('4. the player\'s request goes ahead of a quiet question waiting')
local order = {}
local function job(id, quiet)
    return { id = id, lines = { '/say !gsq ping ' .. id .. ' 1' }, quiet = quiet,
             on_line = function(fl) if fl[3] == 'pong' then order[#order + 1] = id; return 'done' end end }
end
Ed.enqueue(job('900001', true))
Ed.enqueue(job('900002', true))
Ed.enqueue(job('900003', false))
run_until(idle, 30)
check(table.concat(order, ',') == '900003,900001,900002' or table.concat(order, ',') == '900001,900003,900002',
    'the player\'s job before the waiting quiet ones (one may be under way already): ' .. table.concat(order, ','))

section('5. a part that never arrives: sent again, never overtaken, the player told')
S.draft.rules = {}
for i = 1, 6 do S.draft.rules[i] = typical(); S.draft.rules[i].arg = tostring(30 + i) end
S.draft.dirty = true
local lostSeen = 0
game.policy = function(line)
    if line:match('^/say !gsq x %d+ 2 ') then lostSeen = lostSeen + 1; return 'lost' end
    return 'auto'
end
n0 = #game.sends
check(Ed.save(), 'Save accepted')
run_until(idle, 120)
game.policy = nil
sent = lines_since(n0)
local after2 = false
for _, s in ipairs(sent) do if s.line:match('^/say !gsq x %d+ [3-9] ') then after2 = true end end
check(lostSeen == 3, 'part 2 was sent 3 times with the same token (1 + 2 resends): ' .. lostSeen)
check(not after2, 'no later part went before part 2 was answered')
check(S.draft.dirty and S.message and (S.message:find('NOT confirmed', 1, true) or S.message:find('Not saved', 1, true)),
    'the rows are kept and the player is told: ' .. tostring(S.message))
S.draft.rules = { typical() }

section('6. without savenow1: the release\'s lines (a Save reads the list again)')
S.server.caps.savenow1 = nil
S.draft.rules[1].arg = '41'
S.draft.dirty = true
run_until(idle, 30)
n0 = #game.sends
check(Ed.save(), 'Save accepted')
run_until(idle, 60)
sent = lines_since(n0)
check(verbs(sent):find('list', 1, true) ~= nil, 'the list is read after a Save, as in the release: ' .. verbs(sent))
check(balanced(gui), 'ImGui pushes and pops balanced')

-- ================================================================= 0.4.58f: the addon channel (packet 0x1F0)
-- The stand-in packet manager: Ashita's AddOutgoingPacket(id, bytes). The server runs the text as a "!" chat line
-- (0x1f0_addon_channel.cpp: the leading '!' cut, CCommandHandler::call): here Gs.handle / the !squad stand-in, with no echo.
section('7. the addon channel: learnt, then every line of the plans window leaves as the packet, none typed')
check(#(game.packets or {}) == 0 and Ed._S.chan == 'no', 'without a packet manager (sections 1-6): every line typed, the probe failed quietly')
game.packets = {}
local pmRefuse, pmLose = nil, nil
AshitaCore.GetPacketManager = function()
    return { AddOutgoingPacket = function(_, id, bytes)
        if id ~= 0x1F0 or type(bytes) ~= 'table' then error('not the addon channel') end
        local chars = {}
        for i = 9, #bytes do if bytes[i] == 0 then break end chars[#chars + 1] = string.char(bytes[i]) end
        local text = table.concat(chars)
        if pmRefuse and pmRefuse(text) then error('the client refused the packet') end
        game.packets[#game.packets + 1] = { text = text, at = clock, size = bytes[2], len = #bytes }
        if pmLose and pmLose(text) then return end
        if text:match('^!gsq ') then Gs.handle(player, text:sub(6)) elseif text:match('^!squad ') then squad_command(text:sub(8)) end
    end }
end
S.server.caps.savenow1 = true
S.chan = nil
step()
check(#game.packets == 1 and game.packets[1].text:match('^!gsq ping %d+ 0$'), 'one probe: "!gsq ping" as the packet, not typed')
run_until(function() return S.chan ~= 'probe' end, 10)
check(S.chan == 'yes' and Tr.channel(), 'its pong came: the channel is on')
local p1 = game.packets[1]
check(p1.size % 2 == 1 and (p1.size - 1) / 2 * 4 == p1.len and p1.len % 4 == 0, 'the size byte: dwords x 2 plus the ninth bit of 0x1F0')
run_until(idle, 30)
-- the passive way: the Squads menu's panel answer says it
S.chan = nil
Ed.text_in('squadpanel:chan|1', 'squadpanel:chan|1')
check(S.chan == 'yes', '"squadpanel:chan|1" (the Squads menu\'s answer) also turns it on, without a probe')
local function packets_since(k0) local out = {} for i = k0 + 1, #game.packets do out[#out + 1] = game.packets[i] end return out end

section('8. a member change and a Save by packet: seconds before (typed) and after')
Ed.switch_mate(2); run_until(idle, 30)
Ed.switch_mate(1); run_until(idle, 30) -- (Mira's set read again after the release-path save of section 6: held now)
Ed.switch_mate(2); run_until(idle, 30)
local k0
n0, k0, t0 = #game.sends, #game.packets, clock
Ed.switch_mate(1)
check(S.draft ~= nil, 'Mira\'s rules at once, as with typing')
run_until(idle, 30)
local pk = packets_since(k0)
check(#game.sends == n0 and #pk <= 3, string.format('member change: %d packets, 0 typed (0.4.58j: a set list read moments ago is not asked again)', #pk))
io.write(string.format('   member change by packet: %d packets, quiet after %.2f s\n', #pk, clock - t0))
check(clock - t0 <= 1.0, string.format('quiet again after %.2f s (typed: about 3 s)', clock - t0))

S.draft.rules = { typical(), typical() }
S.draft.rules[2].arg = '76'
S.draft.dirty = true
n0, k0, t0 = #game.sends, #game.packets, clock
shownAt = nil
check(Ed.save(), 'Save accepted')
run_until(function() if not S.draft.dirty and shownAt == nil then shownAt = clock - t0 end return idle() end, 60)
pk = packets_since(k0)
parts = 0
for _, p in ipairs(pk) do if p.text:find('^!gsq x ') then parts = parts + 1 end end
check(#game.sends == n0 and parts == 2, string.format('2-part save: %d parts as packets, 0 typed', parts))
io.write(string.format('   2-part save by packet: %d packets, saved shown %.2f s, quiet %.2f s\n', #pk, shownAt or -1, clock - t0))
check(shownAt and shownAt <= 0.8, string.format('saved shown after %.2f s (typed: 2.0 s)', shownAt or -1))
check(clock - t0 <= 1.2, string.format('quiet again after %.2f s (typed: 3.0 s)', clock - t0))

local longJa = 'PROVOKE'
for _, ja in ipairs(S.cat.jas or {}) do if #ja.name > #longJa then longJa = ja.name end end
local function longRule() return { on = true, target = 'MASTER', cond = 'NOT_STATUS', arg = 'TRUST_AURA_MAGIC_ATTACK', cond2 = 'NOT_STATUS',
                                   arg2 = 'GEO_MAGIC_EVASION_BOOST', kind = 'ja', name = longJa, retry = '3600' } end
S.draft.rules = {}
for i = 1, 32 do S.draft.rules[i] = longRule() end
S.draft.dirty = true
n0, k0, t0 = #game.sends, #game.packets, clock
shownAt = nil
check(Ed.save(), 'Save of 32 long rules accepted')
run_until(function() if not S.draft.dirty and shownAt == nil then shownAt = clock - t0 end return idle() end, 120)
pk = packets_since(k0)
parts = 0
local inOrder, lastSeq = true, 0
for _, p in ipairs(pk) do
    local seq = p.text:match('^!gsq x %d+ (%d+) ')
    if seq then parts = parts + 1; if tonumber(seq) ~= lastSeq + 1 then inOrder = false end; lastSeq = tonumber(seq) end
end
check(#game.sends == n0 and parts == 35 and inOrder, string.format('35-part save: %d parts as packets in order, 0 typed', parts))
io.write(string.format('   35-part save by packet: %d packets, saved shown %.2f s, quiet %.2f s\n', #pk, shownAt or -1, clock - t0))
check(shownAt and shownAt <= 9.0, string.format('saved shown after %.2f s (typed: 35 s)', shownAt or -1))
check(not S.draft.dirty and S.message:find('Mira uses it now.', 1, true), 'saved: ' .. tostring(S.message))
local maxLen = 0
for _, p in ipairs(pk) do maxLen = math.max(maxLen, #p.text) end
check(maxLen <= 120, 'every packet\'s text is at most 120 characters (the server reads 124 bytes, NUL included): ' .. maxLen)

section('9. a packet the client does not take: that line is typed, the save completes in order')
S.draft.rules = { typical(), typical() }
S.draft.rules[2].arg = '77'
S.draft.dirty = true
pmRefuse = function(text) return text:match('^!gsq x %d+ 2 ') ~= nil end
n0, k0 = #game.sends, #game.packets
check(Ed.save(), 'Save accepted')
run_until(idle, 60)
pmRefuse = nil
pk = packets_since(k0)
sent = lines_since(n0)
check(#sent == 1 and sent[1].line:match('^/say !gsq x %d+ 2 2 '), 'part 2 was typed (once): ' .. verbs(sent))
check(pk[1] and pk[1].text:match('^!gsq x %d+ 1 2 ') and sent[1].at > pk[1].at, 'part 1 went first as the packet')
check(not S.draft.dirty and S.message:find('Saved', 1, true), 'saved: ' .. tostring(S.message))
check(Tr.channel(), 'the channel stays on for the next lines')

section('10. a part lost by packet: sent again (same token), never overtaken, the player told')
S.draft.rules = {}
for i = 1, 6 do S.draft.rules[i] = typical(); S.draft.rules[i].arg = tostring(50 + i) end
S.draft.dirty = true
local lostTimes = 0
pmLose = function(text) if text:match('^!gsq x %d+ 2 ') then lostTimes = lostTimes + 1; return true end return false end
n0, k0 = #game.sends, #game.packets
check(Ed.save(), 'Save accepted')
run_until(idle, 120)
pmLose = nil
pk = packets_since(k0)
local later = false
for _, p in ipairs(pk) do if p.text:match('^!gsq x %d+ [3-9] ') then later = true end end
check(lostTimes == 3 and not later and #game.sends == n0, 'part 2 sent 3 times by packet, no later part, nothing typed: ' .. lostTimes)
check(S.draft.dirty and S.message and (S.message:find('NOT confirmed', 1, true) or S.message:find('Not saved', 1, true)),
    'the rows are kept and the player is told: ' .. tostring(S.message))

section('11. without savenow1 the channel is not used (the release window types)')
S.server.caps.savenow1 = nil
step()
check(not Tr.channel(), 'channel off without savenow1')
S.draft.rules = { typical() }
S.draft.rules[1].arg = '42'
S.draft.dirty = true
n0, k0 = #game.sends, #game.packets
check(Ed.save(), 'Save accepted')
run_until(idle, 60)
check(#game.packets == k0 and #game.sends > n0, 'typed, no packets')
check(balanced(gui), 'ImGui pushes and pops balanced')

-- ================================================================= 0.4.58g (review): the member's set as it runs NOW
section('12. a choice changed elsewhere: the set shown at once is checked, and the one it runs now is opened')
S.server.caps.savenow1 = true
step(); run_until(idle, 30)
Ed.switch_mate(1); run_until(idle, 30)
Ed.open_set(1, true); run_until(idle, 30)
check(Ed.save(), 'a second set of Mira\'s')
run_until(idle, 60)
local setB = S.draft.num
check(setB ~= miraSet, 'two sets: ' .. tostring(miraSet) .. ' and ' .. tostring(setB))
local function choose(num) squad_command('ruleset 1 ' .. tostring(num)) end -- (the server's word, as Plan > Members or chat sends it)
local function wait(seconds) local t = clock while clock - t < seconds do step(0.05) end end
choose(miraSet)
Ed.switch_mate(2); run_until(idle, 30); wait(6)
Ed.switch_mate(1); run_until(idle, 30)
check(S.draft and S.draft.num == miraSet, 'Mira shows the set she runs: ' .. tostring(S.draft and S.draft.num))
-- unchanged choice: still shown in the same frame, and it stays
Ed.switch_mate(2); run_until(idle, 30); wait(6)
n0 = #game.sends + #game.packets
Ed.switch_mate(1)
check(S.draft and S.draft.num == miraSet and S.choiceCheck == 1, 'unchanged: the same frame shows her set, marked as being checked')
local fr = {}
local labels = {}
local bt = gui.Button
gui.texts = {}
step()
check((function() for _, t in ipairs(gui.texts) do if tostring(t):find('checking what Mira runs now...', 1, true) then return true end end end)(),
    'the band says "checking what Mira runs now..."')
run_until(idle, 30)
check(S.draft and S.draft.num == miraSet and S.choiceCheck == nil, 'confirmed: the same set stays, the mark is gone')
-- changed in the Squads menu while another member was shown
Ed.switch_mate(2); run_until(idle, 30)
choose(setB)
wait(6)
local s0, k1 = #game.sends, #game.packets
Ed.switch_mate(1)
check(S.draft and S.draft.num == miraSet and S.choiceCheck == 1, 'the set held is shown at once (marked as being checked)')
run_until(idle, 30)
local firstOut = (game.packets[k1 + 1] and game.packets[k1 + 1].text) or (game.sends[s0 + 1] and game.sends[s0 + 1].line) or ''
check(firstOut:find('!gsq mates', 1, true) ~= nil, 'what she runs is asked first: ' .. firstOut)
check(S.draft and S.draft.num == setB and not S.draft.dirty and S.choiceCheck == nil, 'then the set she runs now is open: ' .. tostring(S.draft and S.draft.num))
-- changed again, this time with edits in the shown set: the edits stay, the player is told
Ed.switch_mate(2); run_until(idle, 30)
choose(miraSet)
wait(6)
Ed.switch_mate(1)
S.draft.rules[1].arg = '23'
S.draft.dirty = true
run_until(idle, 30)
check(S.draft.num == setB and S.draft.dirty, 'the shown set with its edits stays open')
check(S.message and S.message:find('Mira runs "', 1, true) and S.message:find('unsaved changes', 1, true), 'and one line says so: ' .. tostring(S.message))
S.draft.dirty = false
-- changed while the window stays on Mira: the quiet read every 30 s brings it
Ed.select_set(miraSet); run_until(idle, 30)
S.autoOpen = { slot = 1, num = miraSet }
choose(setB)
wait(Ed.LIVE_EVERY + 2)
run_until(idle, 30)
check(S.draft and S.draft.num == setB, 'within one quiet read (30 s) the set she runs is open: ' .. tostring(S.draft and S.draft.num))
-- a set the player opened himself is never replaced
Ed.select_set(miraSet); run_until(idle, 30)
check(S.autoOpen == nil or S.autoOpen.num ~= miraSet, 'opened by the player: not marked as hers')
wait(Ed.LIVE_EVERY + 2); run_until(idle, 30)
check(S.draft and S.draft.num == miraSet, 'a set the player opened stays open')

section('12b. (0.4.58h, review) a Stock view the player opens stays; the one the window opened follows; a stale list reopens once')
choose(setB)
Ed.switch_mate(2); run_until(idle, 30); wait(6)
Ed.switch_mate(1); run_until(idle, 30)
check(S.draft and S.draft.num == setB, 'Mira shows the set she runs (' .. tostring(setB) .. ')')
local stockT = Ed.STOCK_TEMPLATES and Ed.STOCK_TEMPLATES[Ed.mate().job]
local stockLabel = stockT and (stockT.name .. '##gsq-set-stock')
S.server.caps.stock1 = true -- (the Stock row in the list; the stand-in server's default sets file is not in this harness)
gui.clicks[stockLabel or '?'] = true
step(); step()
check(stockT ~= nil and S.draft and S.draft.stockView, 'the player clicked the Stock row: the Stock view is open')
wait(Ed.LIVE_EVERY + 2); run_until(idle, 30)
Ed.switch_mate(2); run_until(idle, 30)
Ed.switch_mate(1); run_until(idle, 30)
gui.clicks[stockLabel or '?'] = true
step(); step()
wait(Ed.LIVE_EVERY + 2); run_until(idle, 30)
check(S.draft and S.draft.stockView, 'after a quiet members read naming set ' .. tostring(setB) .. ': the Stock view the player opened is still open')
-- the Stock view the window opens by itself (she runs no set of her own) follows her choice
choose('off')
Ed.select_set(setB); run_until(idle, 30)
S.autoOpen = { slot = 1, num = setB }
wait(Ed.LIVE_EVERY + 2); run_until(idle, 30); step(); step()
check(S.draft and S.draft.stockView and S.autoStock and S.autoStock.d == S.draft, 'she runs no set: the Stock view opens by itself, marked as hers')
choose(setB)
wait(Ed.LIVE_EVERY + 2); run_until(idle, 30)
check(S.draft and S.draft.num == setB and not S.draft.stockView, 'she runs set ' .. tostring(setB) .. ' again: it replaces the automatic Stock view')
-- a list read before the set changed elsewhere: the set is read again once, not at every quiet read
for _, set in ipairs(S.sets) do if set.num == setB then set.rev = 'stale' end end
local gets = 0
local function count_gets(from) local c = 0
    for i = from.s + 1, #game.sends do if game.sends[i].line:find('!gsq get ', 1, true) then c = c + 1 end end
    for i = from.p + 1, #game.packets do if game.packets[i].text:find('!gsq get ', 1, true) then c = c + 1 end end
    return c end
local from = { s = #game.sends, p = #game.packets }
wait(Ed.LIVE_EVERY + 2); run_until(idle, 30)
wait(Ed.LIVE_EVERY + 2); run_until(idle, 30)
wait(Ed.LIVE_EVERY + 2); run_until(idle, 30)
gets = count_gets(from)
check(gets == 1, 'three quiet reads, the set read again once: ' .. gets)
check(S.draft and S.draft.num == setB, 'and it is still open')

section('12c. (0.4.58i, F17) a rule that still names the gone Sleep adds switch: no gate shown, saved without it, said once')
Ed.switch_mate(1); run_until(idle, 30)
-- a set as an older server or editor kept it, met through the editor's own load (the held copy of a listed set)
local oldRows = { { on = true, target = 'SELF', cond = 'HPP_LT', arg = '40', kind = 'family', name = 'CURE', tacticsIn = 'sleepadds' },
                  { on = true, target = 'SELF', cond = 'HPP_LT', arg = '30', kind = 'family', name = 'CURE', tacticsIn = 'air.sleepadds' } }
local oldTexts = {}
for i, r in ipairs(oldRows) do oldTexts[i] = Ed.encode_rule(r) end
check(oldTexts[1]:find('sleepadds', 1, true) and oldTexts[2]:find('air.sleepadds', 1, true), 'the rows as stored before: ' .. oldTexts[2])
S.sets[#S.sets + 1] = { num = 77, job = 'WHM', rules = 2, flags = 'o', rev = 'r77', id = 'old.sleep', name = 'Old sleep rules' }
S.setCache = S.setCache or {}
S.setCache[77] = { hdr = { num = 77, job = 'WHM', flags = 'o', rev = 'r77', id = 'old.sleep', name = 'Old sleep rules' }, texts = oldTexts }
S.message = nil
Ed.select_set(77)
local r1, r2 = S.draft.rules[1], S.draft.rules[2]
check(S.draft.num == 77 and r1.tacticsIn == nil and r2.tacticsIn == 'air', 'opened: no sleepadds left, air kept')
check(not S.draft.dirty, 'not marked as changed by the load')
check(S.message and S.message:find('"Sleep adds" is no switch any more. Rule 1 waited for Sleep adds: it runs by its own conditions now; '
    .. 'rule 2 waited for Sleep adds: it runs by its own conditions now (it still waits for its tactics: air).', 1, true), 'said once: ' .. tostring(S.message))
check(r1.on ~= false and r2.on ~= false, '"only while on": the rules stay switched on')
S.message = nil
step(); step()
check(S.message == nil, 'and not again')
local lines = Ed.pack(S.draft, '12345')
check(lines and not table.concat(lines, '\n'):find('sleepadds', 1, true), 'what Save sends has no sleepadds')
check(Ed.encode_rule(r1) == Ed.encode_rule({ on = true, target = 'SELF', cond = 'HPP_LT', arg = '40', kind = 'family', name = 'CURE' }),
    'the first rule is the plain rule now, byte for byte')
for i = #S.sets, 1, -1 do if S.sets[i].num == 77 then table.remove(S.sets, i) end end
S.draft = nil
-- (0.4.58k, review) "only while Sleep adds is off": the name goes and the rule is switched OFF, as the server does
-- (squad_rulesets.lua R.dropSleepAdds); a rule with other tactics keeps them and the note says it still waits for them
local imported = { draft = { num = 0, job = 'WHM', name = 'Imported', flags = 'o', dirty = true,
                             rules = { { on = true, target = 'SELF', cond = 'ALWAYS', kind = 'family', name = 'CURE', tacticsNot = 'sleepadds' },
                                       { on = true, target = 'SELF', cond = 'ALWAYS', kind = 'family', name = 'CURE', tacticsNot = 'sleepadds.burn' },
                                       { on = true, target = 'SELF', cond = 'ALWAYS', kind = 'family', name = 'CURE', tacticsIn = 'sleepadds.air' } } } }
check(Ed.import_apply(imported), 'an imported code with the gate in three forms')
local ir = S.draft.rules
check(ir[1].tacticsNot == nil and ir[1].on == false, '"only while off", alone: switched off')
check(ir[2].tacticsNot == 'burn' and ir[2].on == false, '"only while off" beside burn: switched off, burn kept')
check(ir[3].tacticsIn == 'air' and ir[3].on ~= false, '"only while on" beside air: on, air kept')
check(S.message and S.message:find('Rule 1 ran only while Sleep adds was off: it is switched off now; switch it on again if you want it', 1, true)
    and S.message:find('rule 2 ran only while Sleep adds was off: it is switched off now; switch it on again if you want it (it still waits for its tactics: burn)', 1, true)
    and S.message:find('rule 3 waited for Sleep adds: it runs by its own conditions now (it still waits for its tactics: air)', 1, true),
    'the note names each rule and what it still waits for: ' .. tostring(S.message))
-- the same from the wire form (a set read, a code decoded): the decoder does the same
local wireOff = Ed.encode_rule({ on = true, target = 'SELF', cond = 'ALWAYS', kind = 'family', name = 'CURE', tacticsNot = 'burn' }):gsub('%-burn$', '-sleepadds-burn')
local dr = Ed.decode_rule(wireOff)
check(dr and dr.on == false and dr.tacticsNot == 'burn', 'decoded "only while off": switched off, burn kept: ' .. tostring(wireOff))
-- (0.4.58k, review) a count left by a decode that was never opened (an import preview) is not said about the next set opened
Ed.decode_rule(wireOff)
S.message = nil
S.sets[#S.sets + 1] = { num = 78, job = 'WHM', rules = 1, flags = 'o', rev = 'r78', id = 'clean', name = 'Clean rules' }
S.setCache[78] = { hdr = { num = 78, job = 'WHM', flags = 'o', rev = 'r78', id = 'clean', name = 'Clean rules' },
                   texts = { Ed.encode_rule({ on = true, target = 'SELF', cond = 'HPP_LT', arg = '40', kind = 'family', name = 'CURE' }) } }
S.draft.dirty = false
Ed.select_set(78)
check(S.draft.num == 78 and not tostring(S.message):find('Sleep adds', 1, true), 'a clean set opened after a preview: no Sleep adds note: ' .. tostring(S.message))
for i = #S.sets, 1, -1 do if S.sets[i].num == 78 then table.remove(S.sets, i) end end
check(#Ed.strip_reserved({ { tacticsIn = 'sleepadds.burn' }, { tacticsNot = 'air' } }) == 1, 'strip_reserved reports what it took off, per load')
S.draft.dirty = false
S.draft = nil
run_until(idle, 30)

section('13. chan1 on the caps line: the channel without the probe')
S.chan = nil
S.server.caps.chan1 = true
local kp = #game.packets
step()
check(S.chan == 'yes' and Tr.channel(), 'chan1: the channel is on')
check(#game.packets == kp, 'no "!gsq ping" probe was sent')
S.server.caps.chan1 = nil
S.chan = nil
run_until(function() return #game.packets > kp end, 10)
check(#game.packets == kp + 1 and game.packets[kp + 1].text:match('^!gsq ping '), 'savenow1 without chan1: the probe (section 7)')
run_until(idle, 30)
check(balanced(gui), 'ImGui pushes and pops balanced')
end

io.write(string.format('\npassed %d, failed %d\n', passed, failed))
os.exit(failed == 0 and 0 or 1)
]==]

local chunk, err = (loadstring or load)(prefix .. body, '=test_gambits_timing')
assert(chunk, err)
chunk()
