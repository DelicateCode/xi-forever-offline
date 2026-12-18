-- The new Squads menu's core (servermenu 1.82b, squadplan.lua; PROTOCOL-plans1.md): the plans1 switch, the tab row, the
-- Plan tab's parts and the registration API, the one reader of every panel line and its keyed store, the send helpers
-- (a value shown at once, queued edits merged, alok / alno, 120 bytes), the polls, the shared widgets, the exports for the
-- other parts, and the stand-in server (plan_standin.lua). SIMULATION: the real servermenu.lua and squadplan.lua with the
-- stand-ins of test_squad_menu_ui.lua. Not a gameplay test; nothing is written outside a temporary folder.
--   luajit test_squad_plan_ui.lua        (from this folder)
local HERE = (arg and arg[0] and arg[0]:match('^(.*)[/\\][^/\\]*$')) or '.'
rawset(_G, 'SQUAD_MENU_UI_LIB', true)
local args = arg; arg = { [0] = HERE .. '/test_squad_menu_ui.lua' }
local LIB = assert(loadfile(HERE .. '/test_squad_menu_ui.lua'))()
arg = args
local SI = dofile(HERE .. '/plan_standin.lua')
local passed, failed = 0, 0
local function check(c, label) if c then passed = passed + 1 else failed = failed + 1 io.write('FAIL: ', label, '\n') end end
local function section(n) io.write('\n== ', n, '\n') end
local function has(text, needle) return tostring(text):find(needle, 1, true) ~= nil end
local function said(W, needle) local n = 0 for _, l in ipairs(W.sent) do if has(l, needle) then n = n + 1 end end return n end
local function lastSaid(W, needle) for i = #W.sent, 1, -1 do if has(W.sent[i], needle) then return W.sent[i] end end end

-- a world with the server's words; the window's size calls are kept
local function open(scenario, opts)
    local W = LIB.world({ cfg = opts and opts.cfg })
    local im = package.loaded['imgui']
    im.SetNextWindowSize = function(size, cond) W.nextSize = { size[1], size[2], cond } end
    -- (servermenu 1.83a: a pop-out's size is set the same way before its first frame, at most 900 wide: not the window's)
    im.SetNextWindowSizeConstraints = function(lo, hi) if hi[1] >= 1000 then W.minSize, W.maxSize = lo, hi end end
    W.command('/menu squad'); W.frame()
    local srv = SI.attach(W, scenario or 'formed', opts)
    W.frame()
    return W, srv, package.loaded['squadplan']
end

section('without plans1: the release menu, nothing of the plan')
for _, caps in ipairs({ 'gearsave1', 'alliance1,alliance2,alliance3,alliance4,alliance5,alliance6,alliance7' }) do
    local W, srv, plan = open('formed', { caps = caps })
    srv.frames(3)
    check(plan ~= nil and not plan.on(), caps .. ': squadplan.lua is loaded and off')
    check(W.button('##tabBots') and not W.button('##tabFriends') and not W.button('##tabPlan') and not W.button('##tabAlliance'),
          caps .. ': the release tabs Squad, Bots, Dualbox, Auto')
    check(not W.button('##ordersbar'), caps .. ': no Orders bar button')
    check(W.nextSize and W.nextSize[1] == 620 and W.minSize and W.minSize[1] == 600, caps .. ': the release window size (620, minimum 600)')
    W.command('/menu plan'); srv.frames(2)
    check(not W.button('##tabPlan') and said(W, 'plan ui') == 0, caps .. ': /menu plan is an unknown word (toggles); nothing asked about a plan')
    W.line('squadpanel:almb|1|2|Oriel|m|1|o|PLD|75|WAR|37|s|0|0|0|0|j|-|A/T|m|-')
    check(next(plan.data.members.byName) == nil, caps .. ': a plan line is not kept')
    -- a key in the queue changes nothing without plans1: two lines queue as two (the release's queue)
    local q = plan.K.S.queue
    local n = #q
    plan.K.enqueue('/say !squad plan member Mira range far', 0, nil, 'member:Mira')
    plan.K.enqueue('/say !squad plan member Mira range mid', 0, nil, 'member:Mira')
    check(#q == n + 2, caps .. ': a key merges nothing (two commands queued)')
    for i = #q, n + 1, -1 do table.remove(q, i) end
    W.close()
end

section('with plans1: the tab row, the Orders bar button, the window size')
do
    local W, srv, plan = open('formed')
    W.frame()
    check(plan.on() and plan.friendsOn(), 'plans1 and friends1 are on')
    local order = {}
    for _, b in ipairs(W.buttons) do local id = b:match('##tab(%a+)$'); if id then order[#order + 1] = id end end
    check(table.concat(order, ',') == 'Squad,Friends,Plan,Dualbox,Auto', 'tabs in the design\'s order: ' .. table.concat(order, ','))
    check(W.button('Orders bar##ordersbar') and W.button('Options##options'), 'the Orders bar button, then Options')
    check(W.nextSize and W.nextSize[1] == 860 and W.nextSize[2] == 600 and W.minSize[1] == 640, 'first use 860 x 600, never narrower than 640 (1.83p)')
    W.command('/menu plan members'); W.frame(); W.frame()
    check(W.minSize[1] == 640, 'the same minimum on Plan > Members (1.83p)')
    W.command('/menu squad'); W.frame()
    local unlit = W.look['Orders bar##ordersbar']
    W.click('##ordersbar', 1)
    check(plan.tab() == 'Squad' and plan.barOpen() and has(W.cfg(), 'orders_bar=true'), '(2026-12-18) a click shows the bar, the tab stays')
    W.frame()
    check(W.look['Orders bar##ordersbar'] ~= unlit, 'lit while shown (the button)')
    W.click('##ordersbar', 1)
    check(not plan.barOpen() and plan.tab() == 'Squad', 'a second click hides it')
    W.frame()
    plan.openBarTab(); W.frame()
    check(plan.tab() == 'Plan' and plan.part() == 'Orders bar', 'Plan > Orders bar is still there')
    W.click('##k6show', 1)
    check(plan.barOpen() and has(W.cfg(), 'orders_bar=true'), 'its Show the bar shows the bar (kept in the settings)')
    W.frame()
    check(W.look['Orders bar##ordersbar'] ~= unlit, 'lit while shown')
    W.click('##k6show', 1)
    check(not plan.barOpen() and W.button('Show the bar##k6show'), 'Hide the bar hides it')
    W.width = 780; W.command('/menu plan'); W.frame()
    check(#W.over == 0, 'at the narrowest the new path allows (780), the tab row and the part switch fit: ' .. table.concat(W.over, '; '))
    W.width = 620
    local shown = 0
    plan.registerOptions(function() shown = shown + 1 end)
    W.click('##options', 1); W.frame()
    check(shown > 0, 'Options draws what a part registered under the release\'s row')
    W.close()
end

section('the settings file: the new keys only once the server said plans1')
do
    local W = LIB.world({ cfg = 'button_wide=true\ntheme=squad\n' })
    W.command('/menu squad'); W.frame()
    SI.attach(W, 'formed', { caps = 'gearsave1' })
    W.frame(1.2); W.frame(1.2)
    check(not has(W.cfg(), 'plan_part') and not has(W.cfg(), 'orders_bar'), 'no plans1: plan_part and orders_bar are not written')
    W.close()
    local W2, srv, plan = open('formed')
    W2.command('/menu plan defaults'); W2.frame(1.2); W2.frame(1.2)
    check(has(W2.cfg(), 'plan_part=Defaults') and has(W2.cfg(), 'orders_bar=false'), 'plans1: written')
    W2.close()
end

section('the Plan tab: the part switch, placeholders, the registration API')
do
    local W, srv, plan = open('formed')
    W.command('/menu plan'); W.frame()
    local order = {}
    for _, b in ipairs(W.buttons) do local id = b:match('##planpart(%a+)$'); if id then order[#order + 1] = id end end
    check(table.concat(order, ',') == 'Members,Defaults,Tactics,Marks,Roles,Camp', 'the parts in order: ' .. table.concat(order, ','))
    plan.registerPart('Members', nil); W.frame()   -- (1.82d: Members is registered by squadplan_members.lua)
    check(W.text('Members: this part is not in this kit yet.'), 'a part nobody registered: one placeholder line')
    check(W.text('Plan: ') or W.button('##k2plan') or W.combos['##k2plan'], 'the plan bar: the plan\'s name in one line (squadplan_bar.lua\'s bar when it is there)')
    local drawn = {}
    plan.registerPart('Defaults', function() drawn.defaults = true; plan.K.dimText('defaults drawn') end)
    plan.registerPlanBar(function() drawn.bar = true end)
    W.click('##planpartDefaults', 1); W.frame()
    check(drawn.defaults and drawn.bar and W.text('defaults drawn') and not W.text('Defaults: this part'), 'a registered part and plan bar are drawn')
    check(plan.part() == 'Defaults', 'the part is kept')
    W.command('/menu plan camp'); W.frame()
    -- (1.82e: Camp is registered by squadplan_parts.lua; its own drawing, else the placeholder)
    check(plan.tab() == 'Plan' and plan.part() == 'Camp' and (W.text('Camp: this part is not in this kit yet.') or W.text('Hunt from one spot')),
          '/menu plan camp opens that part')
    plan.registerTab('Friends', nil); plan.registerTab('Squad', nil)   -- (the core's own placeholders: F2's files register both)
    W.command('/menu friends'); W.frame()
    check(plan.tab() == 'Friends' and W.text('Friends: this tab is not in this kit yet.'), '/menu friends')
    plan.registerTab('Friends', function() plan.K.dimText('friends drawn') end)
    W.command('/menu bots'); W.frame()
    check(plan.tab() == 'Friends' and W.text('friends drawn'), '/menu bots opens Friends (it took the Bots tab\'s place); a registered tab is drawn')
    W.command('/menu squad'); W.frame()
    check(W.button('##sqattack') ~= nil, 'Squad, not registered: the release\'s Squad tab')
    local bars = 0
    plan.registerBar(function() bars = bars + 1 end)
    W.command('/menu'); W.frame()
    check(bars > 0, 'a registered bar is called also with the menu closed')
    -- (1.82g) the Gambits window's jumps: the words its squad_editor.lua sends (M.to_squads('<part>') -> "/menu plan <part>"),
    -- each with the menu closed on another tab: it opens on that part of the Plan tab
    do
        local f = assert(io.open(HERE .. '/../../addons-src/Gambits/squad_editor.lua', 'rb'))
        local src = f:read('*a')
        f:close()
        local parts, seen = {}, {}
        for part in src:gmatch("M%.to_squads%('(%a+)'%)") do if not seen[part] then seen[part] = true; parts[#parts + 1] = part end end
        check(src:find("'/menu plan ' .. part", 1, true) ~= nil and seen.roles and seen.tactics, 'the Gambits window sends /menu plan roles and /menu plan tactics')
        for _, part in ipairs(parts) do
            W.command('/menu squad'); W.frame(); W.command('/menu'); W.frame()
            local closed = not plan.K.S.open[1]
            W.command('/menu plan ' .. part); W.frame()
            check(closed and plan.K.S.open[1] and plan.tab() == 'Plan' and plan.part():lower() == part,
                  'the jump /menu plan ' .. part .. ' opens the menu on Plan > ' .. plan.part())
        end
    end
    W.close()
    W, srv, plan = open('formed', { caps = 'alliance1,plans1' })
    W.command('/menu friends'); W.frame()
    check(W.text('Friends: not on this server.') or W.text('This server has no friends list yet.'), 'plans1 without friends1: the Friends tab says so')
    W.close()
end

section('the reader: every line of a whole answer, by key')
do
    local W, srv, plan = open('formed')
    W.command('/menu plan members'); srv.frames(6)
    local D = plan.data
    check(D.plan and D.plan.formed and D.plan.name == 'tiamat' and D.plan.state == 'f' and D.plan.out == 17 and D.plan.checks == 2
          and D.plan.general == false and D.plan.calls, 'al with the plans1 fields')
    check(#D.members.list == 18 and D.members.byName.Testcharone.kind == 'y', '18 rows: you and 17 members')
    local m = D.members.byName.Paku
    check(m and m.party == 2 and m.place == 1 and m.job == 'WAR' and m.sub == 'SAM' and m.pos == '115' and plan.word('pos', m.pos) == 'away15',
          'a row\'s fields (a stored Away 15 reads as away15)')
    check(D.members.byName.Zed.state == 'd' and D.members.byName.Lyss.state == 'z' and D.members.byName.Tarn.flags == 'f', 'down, elsewhere, job waits (flag f)')
    check(D.members.byName.Oriel.proles == 'A' and D.members.byName.Oriel.roleBy == 'T', 'party roles: chosen / by job')
    check(D.sets.WHM and D.sets.WHM[1].num == 3 and D.sets.WHM[1].name == 'My WHM', 'algs: the Rule Sets per job')
    check(#D.orders.list == 29 and D.orders.byId.tankswap.who == 'member' and D.orders.byId.kill.who == 'none' and D.orders.byId.hold.who == 'all' and D.orders.byId.standback.kind == 'away' and D.orders.byId.attack.once and #D.orders.byId.follow.values == 3,
          'aldw: the catalogue of orders (asked once)')
    check(#D.defaults.list == 8 and not D.defaults.list[1].base and D.defaults.list[3].base and D.defaults.list[1].who == 'pt2' and D.defaults.list[1].value == 'ledge',
          'aldf (1.83b; F17): two own rows first, then six base rows, with who / kind / id / value')
    local burn = D.tactics.byName.burn
    check(#D.tactics.list == 2 and burn.pinned and burn.on[1].id == nil and burn.on[1].call == '2hr' and burn.once[1] == 1 and burn.use.inRows == 2,
          'alt / alts / altu / alto / altw by tactic')
    check(#D.chips == 1 and D.chips[1].who == 'pt2' and D.chips[1].kind == 'hold', 'alin with who and kind')
    check(D.rl.healers and #D.rl.healers.names == 2 and D.rl.healers.byJob and D.parties[2].place == 'ledge' and D.parties[2].mark == 'ledge',
          'alrl, alas, alpm')
    check(#D.marks == 3 and D.markd[3].name == 'camp' and #D.avail == 2 and D.getUpOwn.Orrin == 'call' and D.getUp == 'safe', 'marks, avail, getting up')
    check(#D.live.members == 17, 'the live lines are kept too (not drawn)')
    -- (1.82g) al field 14: the camp row tick, one reader for the Camp part and the orders bar
    check(D.plan.camprow == nil and plan.campRowShown() == true, 'al without field 14: the camp row follows the plan\'s camp (mark camp here)')
    W.line('squadpanel:al|1|tiamat|0|pt1|north|south|105|c|0|f|17|0|2|0'); W.frame()
    check(D.plan.camprow == false and plan.campRowShown() == false, 'al field 14 = 0: no camp row')
    W.line('squadpanel:al|1|tiamat|0|pt1|north|south|105|c|0|f|17|0|2|1'); W.frame()
    check(D.plan.camprow == true and plan.campRowShown() == true, 'al field 14 = 1: the camp row')
    -- (1.82g) a bot player's own jobs: the job pop-up offers only these when the server sends them
    check(plan.botJobs('Quill') ~= nil, 'a bot player out: its own jobs (almj)')
    check(plan.botJobs('Friend09') == nil, 'no list from the server (a friend not out): every job offered (the fallback)')
    W.line('squadpanel:almj|Hana|0|1/1|RDM73,BLM40,WHM12'); W.frame()
    local own = plan.botJobs('Hana')
    check(own and #own == 3 and own[2].job == 'BLM' and own[2].lvl == 40, 'almj: a bot player\'s own jobs with levels')
    check(plan.data.botSubs.Hana == false, 'almj: sub jobs not unlocked')
    W.line('squadpanel:almj|Hana|1|1/2|WAR75'); W.line('squadpanel:almj|Hana|1|2/2|THF30'); W.frame()
    check(#plan.botJobs('Hana') == 2 and plan.botJobs('Hana')[2].job == 'THF' and plan.data.botSubs.Hana == true, 'almj in two parts: part 1 starts afresh')
    W.close()
end

section('the reader: a whole answer replaces, a single row merges, rows of an interleaved push are kept')
do
    local W, srv, plan = open('formed')
    local D = plan.data
    for _, l in ipairs(SI.answer('formed', '!squad plan ui members')) do W.line(l) end
    check(#D.members.list == 18, 'a members answer: 18 rows')
    -- an answer with two rows, and a push between them (fix round 3: a full answer begins with almbs)
    W.line('squadpanel:almbs|3')
    W.line('squadpanel:almb|1|2|Oriel|m|1|o|PLD|75|WAR|37|s|3|0|0|0|j|-|A/T|m|-')
    W.line('squadpanel:almb|2|1|Paku|m|6|o|WAR|75|SAM|37|s|0|0|0|0|j|-|A/M|-|-')
    W.line('squadpanel:almb|1|1|Testcharone|y|99|o|RDM|75|WHM|37|-|-|-|-|-|-|-|-|-|-')
    W.line('squadpanel:alok|members|3')
    check(#D.members.list == 3 and D.members.byName.Oriel.range == '3', 'an answer with fewer rows drops the others (P 7)')
    W.line('squadpanel:almb|2|2|Zed|m|7|o|BLM|75|RDM|37|s|0|0|0|0|j|-|A/C|-|-')
    check(#D.members.list == 4, 'a pushed row merges by name')
    -- Defaults: numbers move after an edit
    for _, l in ipairs(SI.answer('formed', '!squad plan ui')) do W.line(l) end
    check(#D.defaults.list == 8, 'eight Defaults rows')
    W.line('squadpanel:aldf|1|1|follow close|all|follow|follow|close')
    for n = 2, 6 do W.line(string.format('squadpanel:aldf|%d|1|x|all|k%d|k%d|v', n, n, n)) end
    W.line('squadpanel:alok|default|6')
    check(#D.defaults.list == 6 and D.defaults.list[1].value == 'close', 'a Defaults edit\'s answer replaces the rows (two removed)')
    -- a tactic edit merges; a ui answer drops what it does not name
    W.line('squadpanel:alt|newone|0|about it|0')
    W.line('squadpanel:alok|tactic|1')
    check(D.tactics.byName.newone and D.tactics.byName.burn, 'a tactic edit adds its tactic, the others stay')
    for _, l in ipairs(SI.answer('formed', '!squad plan ui')) do W.line(l) end
    check(D.tactics.byName.newone == nil and #D.tactics.list == 2, 'the next ui answer drops a tactic it does not name')
    -- comma list continuation
    W.line('squadpanel:alk|a,b'); W.line('squadpanel:alk|c'); W.line('squadpanel:alend|0')
    check(#D.marks == 3 and D.marks[3] == 'c', 'a comma list in parts adds up')
    W.line('squadpanel:alend|0')
    check(#D.marks == 0 and #D.chips == 0, 'an answer without them: no marks, no chips')
    -- plans, presets, check, code
    for _, l in ipairs(SI.answer('formed', '!squad plan ui plans')) do W.line(l) end
    check(#D.plans.list == 3 and D.plans.list[1].general and D.plans.list[2].inUse and #D.plans.presets == 2 and D.plans.presets[1].names[3] == 'Koten',
          'alp (general, in use), alps')
    for _, l in ipairs(SI.answer('formed', '!squad plan check ui')) do W.line(l) end
    check(D.check.count == 2 and D.check.lines[1].part == 'members' and D.check.lines[1].who == 'Tarn' and D.check.lines[2].who == nil, 'alck with part and who')
    W.line('squadpanel:alcode|1|2|AP1abc'); W.line('squadpanel:alcode|2|2|def')
    check(D.code and D.code.text == 'AP1abcdef', 'a share code in parts')
    W.close()
end

section('the reader: friends in pages')
do
    local W, srv, plan = open('formed')
    plan.ask('/say !bots friends panel'); srv.frames(2)
    local F = plan.data.friends
    check(#F.list == 20 and F.page == 1 and F.pages == 2 and #F.party == 2 and #F.know == 3 and F.counts.requests == 2, 'page 1: 20 friends, the party and know-you-well lists, 2 requests')
    plan.ask('/say !bots friends panel 2'); srv.frames(2)
    check(#F.list == 25 and F.byName.Friend25 and F.byName.Friend03.state == 'rest' and F.byName.Friend04.state == 'bf' and #F.party == 2,
          'page 2 adds 5 (25); page 1\'s lists stay')
    plan.ask('/say !bots friends panel'); srv.frames(2)
    check(#F.list == 20, 'page 1 again starts the list afresh')
    W.close()
end

section('sending: shown at once, two edits of one member in one command, alok, alno')
do
    local W, srv, plan = open('formed')
    W.command('/menu plan members'); srv.frames(6)
    local before = #W.sent
    -- hold the queue: something else waits first
    plan.say('/say !squad alliance fill')
    check(plan.member('Mira', 'range', 'far') and plan.member('Mira', 'rest', '40'), 'two edits accepted')
    check(plan.value('member', 'Mira', 'range', 'auto') == 'far' and plan.sending('member', 'Mira', 'range'), 'the new value is shown at once, "sending"')
    plan.member('Mira', 'range', 'mid')
    local waiting = 0
    for _, item in ipairs(plan.K.S.queue) do if has(item.command, 'plan member Mira') then waiting = waiting + 1 end end
    check(waiting == 1, 'one command waits for Mira')
    srv.frames(4)
    check(said(W, 'plan member Mira') == 1 and lastSaid(W, 'plan member Mira') == '/say !squad plan member Mira range=mid rest=40',
          'sent as one: ' .. tostring(lastSaid(W, 'plan member Mira')))
    check(srv.state.members.Mira.range == '2' and plan.data.members.byName.Mira.range == '2' and not plan.sending('member', 'Mira'),
          'the server\'s almb and alok: stored, no longer "sending"')
    -- refused
    srv.refuse('member', 'Koten', 'job', 'Koten cannot change job here (no town).')
    plan.member('Koten', 'job', 'WAR')
    check(plan.value('member', 'Koten', 'job', 'NIN') == 'WAR', 'the job shown at once')
    srv.frames(2)
    local r = plan.refusal('member', 'Koten')
    check(plan.value('member', 'Koten', 'job', plan.data.members.byName.Koten.job) == 'NIN' and r and r.field == 'job' and has(r.why, 'no town'),
          'alno: back to the stored value, the reason kept for the row')
    W.frame(6)
    check(plan.refusal('member', 'Koten') == nil, 'the reason goes after 5 s')
    -- an edit of another member queues apart
    plan.member('Oriel', 'attack', 'off'); plan.member('Paku', 'attack', 'on')
    srv.frames(4)
    check(said(W, 'plan member Oriel attack=off') == 1 and said(W, 'plan member Paku attack=on') == 1, 'two members, two commands')
    -- a bad word is not sent
    check(not plan.member('Mira', 'range', 'far away'), 'a value with a blank is refused by the menu')
    W.close()
end

section('sending: 120 bytes')
do
    local W, srv, plan = open('formed')
    srv.frames(2)
    plan.say('/say !squad alliance fill')   -- (the edits below wait behind it)
    local name = 'Abigailfortunat'
    for _, fv in ipairs({ { 'range', 'melee' }, { 'attack', 'auto' }, { 'pos', 'withyou' }, { 'rest', '60' }, { 'wait', '10' },
                          { 'getup', 'default' }, { 'job', 'COR' }, { 'sub', 'NIN' }, { 'gambit', 'alliance' } }) do
        plan.member(name, fv[1], fv[2])
    end
    local lines = {}
    for _, item in ipairs(plan.K.S.queue) do if has(item.command, 'plan member ' .. name) then lines[#lines + 1] = item.command end end
    local ok = #lines == 2
    for _, l in ipairs(lines) do ok = ok and #l <= 120 end
    check(ok, 'nine fields of a 15-letter name: split into ' .. #lines .. ' commands of at most 120 bytes')
    check(has(lines[1] or '', 'range=melee') and has(lines[2] or '', 'gambit=alliance'), 'in the order they were first changed')
    -- (1.82g) the server's !squad takes ten words: one command holds at most 7 field=value tokens
    local most = 0
    for _, l in ipairs(lines) do local n = 0; for _ in l:gmatch('%a+=%S+') do n = n + 1 end; most = math.max(most, n) end
    check(most <= 7 and not has(lines[1] or '', ' range melee'), 'each field one field=value token, at most 7 to a command: ' .. most)
    local okSay, why = plan.say('/say !squad alliance add ' .. string.rep('x', 120))
    check(not okSay and has(why, '120'), 'a longer line is not queued, and says why')
    W.close()
end

section('keyed edits of other kinds (Defaults row, tactic, plan rename)')
do
    local W, srv, plan = open('formed')
    srv.frames(2)
    plan.say('/say !squad alliance fill')
    plan.edit('default', 7, 'default:7', '/say !squad plan default set 7 pt2 to wall', { value = 'wall' })
    plan.edit('default', 7, 'default:7', '/say !squad plan default set 7 pt3 to wall', { who = 'pt3' })
    local n = 0
    for _, item in ipairs(plan.K.S.queue) do if has(item.command, 'default set 7') then n = n + 1 end end
    check(n == 1 and plan.value('default', 7, 'value') == 'wall' and plan.value('default', 7, 'who') == 'pt3', 'the second edit of row 7 replaced the first in the queue; both values shown')
    srv.handle('^!squad plan default ', function() return { 'squadpanel:aldf|7|0|to wall|pt3|position|tomark|wall', 'squadpanel:alok|default|1' } end)
    srv.frames(4)
    check(said(W, 'default set 7 pt3 to wall') == 1 and said(W, 'default set 7 pt2') == 0 and not plan.sending('default', 7), 'sent once; alok ends "sending"')
    W.close()
end

section('keeping it current: what is asked, and how often')
do
    local W, srv, plan = open('formed')
    srv.frames(4)
    check(said(W, 'plan ui') == 0, 'the Squad tab asks nothing about the plan')
    W.command('/menu plan tactics'); srv.frames(3)
    check(said(W, '!squad plan ui orders') == 1 and said(W, '/say !squad plan ui') >= 2 and said(W, 'ui members') == 0,
          'the Plan tab: the plan and the catalogue of orders; no members on Tactics')
    W.click('##planpartMembers', 1); srv.frames(3)
    check(said(W, 'ui members') == 1, 'Members: the members at once')
    local n = said(W, 'ui members')
    for _ = 1, 14 do srv.frames(1, 2.5) end
    check(said(W, 'ui members') == n + 1, 'again after 30 s')
    local ui = 0
    for _, l in ipairs(W.sent) do if l == '/say !squad plan ui' then ui = ui + 1 end end
    check(ui >= 3, 'the plan every 9 s while shown (' .. ui .. ')')
    check(said(W, 'ui orders') == 1, 'the catalogue only once a session')
    W.command('/menu'); srv.frames(8)
    local after = 0
    for _, l in ipairs(W.sent) do if l == '/say !squad plan ui' then after = after + 1 end end
    W.frame(30); srv.frames(8)
    local later = 0
    for _, l in ipairs(W.sent) do if l == '/say !squad plan ui' then later = later + 1 end end
    check(later == after, 'menu closed, bar hidden: nothing more')
    plan.setBarOpen(true); srv.frames(6)
    local withBar = 0
    for _, l in ipairs(W.sent) do if l == '/say !squad plan ui' then withBar = withBar + 1 end end
    check(withBar > later, 'the bar shown in a formed alliance keeps the plan current')
    W.close()
end

section('widgets: table, greyed combo, two clicks, tag, row select')
do
    local W, srv, plan = open('formed')
    local K = plan.K
    local picked, clicked, confirmed = 'none', false, 0
    plan.registerPart('Members', function()
        plan.table('memtest', { { 'Member', 90 }, { 'Job', 105 }, { 'Range', 66 } }, { height = 200 }, function(T)
            for _, m in ipairs(plan.data.members.list) do
                T.row(); T.col()
                if plan.rowSelect(m.name, 'sel' .. m.name, m.name == 'Mira') then clicked = m.name end
                if m.kind == 'b' then K.imgui.SameLine(0, 4); plan.tag('bot') end
                T.col(); K.dimText(tostring(m.job))
                T.col()
                local p = plan.combo('rng' .. m.name, plan.word('range', m.range) or 'auto', plan.ORDER.range, 66,
                    { greyed = { far = 'Too far for a healer', melee = true } })
                if p then picked = p end
            end
        end)
        if plan.confirm('Recruit', 'rec', 80, 'Sure? It becomes your squadmate') then confirmed = confirmed + 1 end
    end)
    W.command('/menu plan members'); srv.frames(5)
    local t = W.tables['##memtest']
    check(t and #t.cols == 3 and t.freeze and t.freeze[1] == 1 and t.freeze[2] == 1 and t.rows == 18, 'a table: 3 columns, heading and first column kept in view, 18 rows')
    check(table.concat(W.headers, ',') == 'Member,Job,Range', 'the heading row')
    check(W.text(' bot ') ~= nil, 'a tag')
    local spans = W.selFlags['Mira##selMira']
    check(spans and spans % 4 >= 2, 'the row\'s selectable spans all columns')
    W.openCombo, W.pick = '##rngMira', 'Far'
    W.frame(); W.frame()
    check(picked == 'none', 'a greyed item cannot be picked')
    W.pick = 'mid'; W.frame()
    check(picked == 'mid', 'another item can')
    W.openCombo, W.pick = nil, nil
    W.hover = true; W.openCombo = '##rngMira'; W.frame()
    local tip = false
    for _, tx in ipairs(W.tips) do tip = tip or has(tx, 'Too far for a healer') end
    check(tip, 'the greyed item\'s reason is its tooltip')
    W.hover = false; W.openCombo = nil
    W.click('##rec', 0)
    W.frame()
    check(W.button('Sure? It becomes your squadmate##rec') and confirmed == 0, 'first click: the question')
    W.click('##rec', 0)
    check(confirmed == 1, 'second click: done')
    W.close()
end

section('exports for the other parts')
do
    local W, srv, plan = open('formed')
    local X = plan.K.X
    check(type(X.campSettings) == 'function' and type(X.restAtCamp) == 'function' and type(X.pullLevels) == 'function'
          and type(X.sendOrder) == 'function' and type(X.openGambits) == 'function' and type(X.arrangeList) == 'function',
          'X.campSettings, X.restAtCamp, X.pullLevels, X.sendOrder, X.openGambits, X.arrangeList')
    check(type(plan.K.enqueue) == 'function' and type(plan.K.combo) == 'function' and type(plan.K.ask) == 'function' and plan.K.ally ~= nil,
          'enqueue, combo, ask, the squadally library')
    X.openGambits(21000003, 'Hana')
    check(W.sent[#W.sent] == '/gambits show 21000003 Hana', 'with who it is, for the window to name: ' .. tostring(W.sent[#W.sent]))
    X.openGambits(21000003)
    check(W.sent[#W.sent] == '/gambits show 21000003', 'the Gambits window on a member by its gid: ' .. tostring(W.sent[#W.sent]))
    W.close()
end

section('the files that register: loaded beside the menu, one that fails is named')
do
    local dir = os.tmpname(); os.remove(dir)
    local win = package.config:sub(1, 1) == '\\'
    if win then os.execute('mkdir "' .. dir .. '" 2>nul') else os.execute('mkdir -p "' .. dir .. '"') end
    local function put(name, text) local f = assert(io.open(dir .. '/' .. name, 'w')); f:write(text); f:close() end
    put('squadplan_members.lua', 'return { init = function(plan) plan.registerPart("Members", function() end); plan.membersLoaded = true end }')
    put('squadplan_rows.lua', 'return { init = function(plan) error("broken on purpose") end }')
    put('squadplan_friends.lua', 'return 5')
    -- (servermenu 1.83a) the look of the plan path, which squadplan.lua loads first, beside it
    do local h = assert(io.open(HERE .. '/../../addons-src/servermenu/squadstyle.lua', 'rb')); put('squadstyle.lua', h:read('*a')); h:close() end
    local P = dofile(HERE .. '/../../addons-src/servermenu/squadplan.lua')
    P.init({ S = { cfg = {}, cfgCapKeys = {}, queue = {} }, X = {}, dir = dir .. '/', now = function() return 0 end })
    check(P.membersLoaded == true, 'a file that registers is loaded')
    check(#P.loadErrors == 2 and has(P.loadErrors[1] .. P.loadErrors[2], 'broken on purpose') and has(P.loadErrors[1] .. P.loadErrors[2], 'no init'),
          'a broken one and one without init are named: ' .. table.concat(P.loadErrors, ' / '))
    if win then os.execute('rmdir /s /q "' .. dir:gsub('/', '\\') .. '" 2>nul') else os.execute('rm -rf "' .. dir .. '"') end
end

section('the stand-in server: lines within the protocol\'s limits')
do
    local ok, n = true, 0
    for _, sc in ipairs(SI.SCENARIOS) do
        for _, req in ipairs({ '!squad plan ui', '!squad plan ui members', '!squad plan ui orders', '!squad plan ui plans', '!squad plan check ui',
                               '!bots friends panel', '!bots friends panel 2' }) do
            for _, l in ipairs(SI.answer(sc, req)) do n = n + 1; ok = ok and #l <= 140 end
        end
    end
    check(ok and n > 100, 'every line of every scenario is at most 140 bytes (' .. n .. ' lines)')
    local rows = 0
    for _, l in ipairs(SI.answer('party', '!squad plan ui members')) do if has(l, 'almb|') then rows = rows + 1 end end
    check(rows == 5, 'one party: you and 4')
    rows = 0
    for _, l in ipairs(SI.answer('lined', '!squad plan ui members')) do if has(l, '|l|') then rows = rows + 1 end end
    check(rows == 12, 'lined up: 12 at home in parties 2 and 3')
end

io.write(string.format('\npassed %d, failed %d\n', passed, failed + STRICT_DONE()))
os.exit((failed + STRICT_DONE()) == 0 and 0 or 1)
