-- The plan bar and the orders bar of the new Squads menu (servermenu 1.82c, squadplan_bar.lua and squadplan_orders.lua;
-- PROTOCOL-plans1.md 4.1, 4.4, 5.1, 5.6 and the owner's changes of 2026-12-16): the plan list and its states, the load
-- question, New / Save as / Rename / Delete / Share / Import sending the right words and refusing a bad name first, Check
-- and its jumps, the orders bar with one party, with pinned tactics, with the camp row, with In force chips, in an
-- alliance, chip removal, the row of the player's choice, when it comes up by itself, and nothing at all without plans1.
-- SIMULATION: the real servermenu.lua, squadplan.lua and the two files with the stand-ins of test_squad_menu_ui.lua and the
-- stand-in server plan_standin.lua. Not a gameplay test; nothing is written outside a temporary folder.
--   luajit test_squad_plan_bar_ui.lua        (from this folder)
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
local function saidExactly(W, line) local n = 0 for _, l in ipairs(W.sent) do if l == line then n = n + 1 end end return n end
local function tipHas(W, needle) for _, t in ipairs(W.tips) do if has(t, needle) then return true end end return false end

-- a world with the server's words and pop-ups that open (OpenPopup / BeginPopup / CloseCurrentPopup), text boxes that take
-- what W.inputs says (InputTextMultiline too)
local function open(scenario, opts)
    local W = LIB.world({ cfg = opts and opts.cfg })
    local im = package.loaded['imgui']
    W.popups = {}; W.openCombos = {}
    im.OpenPopup = function(id) W.popups[id] = true end
    im.BeginPopup = function(id) W.curPopup = id; return W.popups[id] == true end
    -- (servermenu 1.83a: inside a dropdown, the dropdown closes)
    im.CloseCurrentPopup = function() local top = W.comboStack[#W.comboStack]; if top then W.openCombos[top] = nil elseif W.curPopup then W.popups[W.curPopup] = nil end end
    im.InputTextMultiline = function(id, buf) if W.inputs[id] then buf[1] = W.inputs[id] end return false end
    -- (1.83g) a collapsing header: open unless W.moreClosed (the Orders bar tab's "Not on the bar (n)" is closed by default in the game)
    W.drawnHeaders = {}
    im.CollapsingHeader = function(label) W.drawnHeaders[#W.drawnHeaders + 1] = label; return not W.moreClosed end
    W.command('/menu squad'); W.frame()
    local srv = SI.attach(W, scenario or 'formed', opts)
    W.frame()
    return W, srv, package.loaded['squadplan']
end

-- the plan ui answer of a scenario with some lines changed (pattern -> replacement, or a line added before alend)
local function uiWith(srv, scenario, changes, extra)
    srv.handle('^!squad plan ui$', function()
        local out = {}
        for _, l in ipairs(SI.answer(scenario, '!squad plan ui')) do
            for from, to in pairs(changes or {}) do l = l:gsub(from, to) end
            if l:find('alend|', 1, true) then for _, e in ipairs(extra or {}) do out[#out + 1] = 'squadpanel:' .. e end end
            out[#out + 1] = l
        end
        return out
    end)
end

local BAR = 'Orders bar###sm_ordersbar'

section('the plan bar: General in one party')
do
    local W, srv, plan = open('party')
    check(plan.loadErrors and #plan.loadErrors == 0, 'both files load: ' .. table.concat(plan.loadErrors or {}, '; '))
    W.command('/menu plan'); srv.frames(6)
    check(W.combos['##k2plan'] == 'general', 'Plan: <name> (1.83a: a dropdown)')
    check(W.text('Changes autosave') ~= nil, '"Changes autosave"')
    check(W.button('Check 2##k2check') ~= nil, 'Check with its count')
    check(W.button('New##k2new') and W.button('Save as...##k2saveas') and W.button('Share...##k2sharebar'), 'New, Save as..., Share...')
    local plain = false
    for _, b in ipairs(W.buttons) do if b:match('^Save##') then plain = true end end
    check(not plain and not W.text('changed'), 'no plain Save, no "changed" mark')
    W.hover = true; W.frame(); W.hover = false
    check(tipHas(W, 'General cannot be renamed'), 'Rename is grey for General, and says why')
    W.click('##k2renamebar', 1)
    check(not W.popups['##k2renamepop'], 'a grey Rename opens nothing')
    W.close()
end

section('the plan list: rows, the plan in use, General, presets')
do
    local W, srv, plan = open('party')
    W.command('/menu plan'); srv.frames(6)
    local before = said(W, 'plan ui plans')
    W.click('##k2plan', 1); srv.frames(2)
    check(said(W, '/say !squad plan ui plans') == before + 1 and W.openCombos['##k2plan'], 'the name opens the list and asks for it')
    check(W.text('in use - General - ') ~= nil, 'General is marked in use')
    check(not W.button('##k2loadgeneral') and W.button('Load##k2loadtiamat') and W.button('Load##k2loadshared01'), 'Load on every plan but the one in use')
    check(not W.button('##k2renamegeneral') and not W.button('##k2delgeneral'), 'General: no Rename, no Delete')
    check(W.button('Rename##k2renametiamat') and W.button('Share##k2sharetiamat') and W.button('Delete##k2deltiamat'), 'another plan: Rename, Share, Delete')
    local copy = false
    for _, b in ipairs(W.buttons) do if b:match('^Copy##k2') then copy = true end end
    check(not copy, 'no Copy in the list')
    check(W.text('Party presets from before') and W.text('Oriel, Mira, Koten') and W.button('Load##k2preset1') and W.button('Make it a plan##k2presetplan3'),
          'the release presets with Load and Make it a plan')
    W.click('##k2preset1', 1); srv.frames(1)
    check(said(W, '/say !squad preset call 1') == 1, 'preset Load: !squad preset call 1')
    W.openCombos['##k2plan'] = true
    W.click('##k2presetplan3', 1); srv.frames(1)
    check(said(W, '/say !squad plan preset 3') == 1, 'Make it a plan: !squad plan preset 3')
    W.openCombos['##k2plan'] = true
    W.click('##k2presetdel3', 0); W.frame()
    check(said(W, 'preset delete') == 0, '(1.83p) a preset\'s Delete asks first')
    W.click('##k2presetdel3', 1); srv.frames(2)
    check(said(W, '/say !squad preset delete 3') == 1, 'and deletes at the second click: !squad preset delete 3')
    W.close()
end

section('the plan list: the load question both ways, Delete, Rename')
do
    local W, srv, plan = open('party')
    W.command('/menu plan'); srv.frames(6)
    W.click('##k2plan', 1); srv.frames(2)
    W.click('##k2loadtiamat', 1)
    check(W.button('With its members (calls them; sends the others home)##k2loadmembers')
          and W.button('Keep who is out (they join party 1; nobody is called or sent home)##k2loadkeep')
          and W.text('Tactics turn off and your active commands are cancelled.'), 'Load asks one thing, and says what each does')
    check(said(W, 'plan load') == 0, 'nothing is loaded before the answer')
    W.click('##k2loadmembers', 1); srv.frames(1)
    check(saidExactly(W, '/say !squad plan load tiamat members') == 1, 'With its members: load tiamat members')
    check(not W.openCombos['##k2plan'], 'the list closes')
    W.openCombos['##k2plan'] = true; W.frame()
    W.click('##k2loadshared01', 1); W.click('##k2loadkeep', 1); srv.frames(1)
    check(saidExactly(W, '/say !squad plan load shared01 keep') == 1, 'Keep who is out: load shared01 keep')
    W.openCombos['##k2plan'] = true; W.frame()
    W.click('##k2deltiamat', 1)
    check(said(W, 'plan delete') == 0 and W.button('Sure?##k2deltiamat'), 'Delete asks first')
    W.click('##k2deltiamat', 1); srv.frames(1)
    check(saidExactly(W, '/say !squad plan delete tiamat') == 1, 'the second click: plan delete tiamat')
    W.click('##k2renametiamat', 1)
    W.inputs['##k2listrename'] = 'two words'
    W.click('##k2listrenamego', 1)
    check(said(W, 'plan rename') == 0 and W.text('letters and digits only'), 'a name with a blank is refused here, with the reason')
    W.inputs['##k2listrename'] = 'Kirin'
    W.click('##k2listrenamego', 1); srv.frames(1)
    check(saidExactly(W, '/say !squad plan rename tiamat kirin') == 1, 'Rename from the list: plan rename tiamat kirin (lower case)')
    W.close()
end

section('New, Save as, Rename, names refused before sending')
do
    local W, srv, plan = open('formed')
    W.command('/menu plan'); srv.frames(6)
    W.click('##k2plan', 1); srv.frames(2)   -- (the list: names already used are known)
    W.popups = {}; W.openCombos = {}
    W.click('##k2new', 1)
    check(W.popups['##k2newpop'] and W.text('a new plan\'s defaults, no tactics or marks'), 'New asks a name and says what it makes')
    for _, bad in ipairs({ { '', 'Type a name first' }, { 'dyn amis', 'letters and digits only' }, { 'abcdefghijklmnopq', '16 letters' },
                           { 'general', 'word of the plan commands' }, { 'copy', 'word of the plan commands' }, { 'Tiamat', 'already' } }) do
        W.inputs['##k2namenew'] = bad[1]
        W.click('##k2gonew', 1)
        check(said(W, 'plan new') == 0 and W.text(bad[2]), string.format('"%s" refused: %s', bad[1], bad[2]))
    end
    W.inputs['##k2namenew'] = 'Dynamis'
    W.click('##k2gonew', 1); srv.frames(1)
    check(saidExactly(W, '/say !squad plan new dynamis') == 1 and not W.popups['##k2newpop'], 'New: plan new dynamis; the pop-up closes')
    W.click('##k2saveas', 1)
    check(W.text('tiamat stays as it is from here on') ~= nil, 'Save as says the plan in use stays as it is')
    W.inputs['##k2namesaveas'] = 'tiamat2'
    W.click('##k2gosaveas', 1); srv.frames(1)
    check(saidExactly(W, '/say !squad plan save tiamat2') == 1, 'Save as: plan save tiamat2')
    W.click('##k2renamebar', 1)
    W.inputs['##k2namerename'] = 'tia'
    W.click('##k2gorename', 0); W.frame()
    check(W.combos['##k2plan'] == 'tia', 'the new name shows at once')
    srv.frames(1)
    check(saidExactly(W, '/say !squad plan rename tia') == 1, 'Rename on the bar: plan rename tia')
    W.close()
end

section('Share and Import')
do
    local W, srv, plan = open('formed')
    srv.handle('^!squad plan export ', function() return { 'squadpanel:alcode|1|2|AP1abc', 'squadpanel:alcode|2|2|def' } end)
    W.command('/menu plan'); srv.frames(6)
    W.click('##k2sharebar', 1); srv.frames(2)
    check(saidExactly(W, '/say !squad plan export tiamat ui') == 1, 'Share...: plan export tiamat ui')
    check(W.text('Share code of tiamat') and W.text('9 characters') and W.button('Copy##k2copy'), 'the code with Copy')
    W.popups = {}; W.openCombos = {}
    W.click('##k2plan', 1); srv.frames(2)
    W.inputs['##k2import'] = 'not a code'; W.inputs['##k2importname'] = 'fromdisc'
    W.click('##k2importgo', 1)
    check(said(W, 'plan code') == 0 and W.text('not a plan share code'), 'a text that is no code is refused')
    local code = 'AP1' .. string.rep('a', 100)
    W.inputs['##k2import'] = code
    W.click('##k2importgo', 1); srv.frames(4)
    check(saidExactly(W, '/say !squad plan code begin 2') == 1 and said(W, '/say !squad plan code part 1 AP1') == 1
          and said(W, '/say !squad plan code part 2 ') == 1 and saidExactly(W, '/say !squad plan code end fromdisc') == 1,
          'Import: begin 2, two parts, end fromdisc')
    W.close()
end

section('Check: its lines and the jumps')
do
    local W, srv, plan = open('formed')
    W.command('/menu plan tactics'); srv.frames(6)
    W.click('##k2check', 1); srv.frames(2)
    check(said(W, '/say !squad plan check ui') == 1, 'Check asks: plan check ui')
    check(W.text('Tarn: its job change waits for a town') and W.button('Members##k2checkjump1') and W.button('Camp##k2checkjump2'),
          'each line with a button to its part')
    W.click('##k2checkjump1', 1)
    check(plan.part() == 'Members' and not W.popups['##k2checkpop'], 'the jump opens Members and closes Check')
    W.click('##k2check', 1); srv.frames(2)
    W.click('##k2checkjump2', 1)
    check(plan.part() == 'Camp', 'the second line opens Camp')
    W.close()
    -- (1.85a) a line the server cut into parts is one entry: one mark, one button, the count as the server says it
    W, srv, plan = open('formed')
    srv.handle('^!squad plan check ui$', function() return { 'squadpanel:alck|Tarn has Provoke but is not in the|members|Tarn', 'squadpanel:alck|... Tanks, and so has|members|Tarn',
        'squadpanel:alck|... Paku|members|Tarn', 'squadpanel:alck|The camp has no puller|camp|-', 'squadpanel:alckend|2' } end)
    W.command('/menu plan tactics'); srv.frames(6)
    local function marks() local n = 0 for _, t in ipairs(W.texts or {}) do if (type(t) == 'table' and t.text or t) == '!' then n = n + 1 end end return n end
    local before = marks()
    W.click('##k2check', 1); srv.frames(2)
    check(W.text('Tanks, and so has') and W.text('Paku') and not W.text('... Tanks'), 'the further parts are shown, without the dots')
    check(W.button('Members##k2checkjump1') and not W.button('##k2checkjump2') and not W.button('##k2checkjump3') and W.button('Camp##k2checkjump4'), 'one button for the entry, one for the next')
    check(marks() - before == 2, 'two marks for two entries: ' .. (marks() - before))
    check(plan.data.check.count == 2, 'the count is the server\'s')
    W.close()
end

section('the orders bar with one party: one row')
do
    local W, srv, plan = open('party')
    uiWith(srv, 'party', { ['nukes|1$'] = 'nukes|0' })
    plan.setBarOpen(true); srv.frames(6)
    check(W.wins[BAR] ~= nil, 'the bar is its own window')
    check(W.combos['##k2orders'] == 'Orders', 'the Orders row')
    check(not W.button('##k2for0') and not W.button('##k2tac') and not W.button('##k2resetall'), 'no For, no Tactics, no In force')
    -- (1.83h, the owner) a brand-new character: the four basic orders and the Camp row
    check(W.button('##k2camphere') ~= nil, '(1.83h) a plan that never chose: the Camp row is on')
    local order = {}
    for _, b in ipairs(W.buttons) do local l = b:match('^(.-)##k2row%d+$'); if l then order[#order + 1] = l end end
    check(table.concat(order, ',') == 'Attack my target,Stop,Position here,Follow', '(1.83h) the start row of a new character: ' .. table.concat(order, ','))
    -- the rest of this section with the longer row a player made
    plan.orders.setRow({ 'attack', 'stop', 'here', 'follow', 'tomarks', 'holdmelee', 'holdmagic', 'swap' }); W.frame()
    local n = #W.sent
    for i = 1, 8 do W.click('##k2row' .. i, 0) end
    srv.frames(10)
    -- (feedback round 1, F13) each order leaves as the direct command !p, its chat words written into the log
    local want = { 'attack', 'stop', 'stay', 'follow', 'to marks', 'hold melee', 'hold magic', 'tank swap' }
    local ok, echoed = true, true
    for _, l in ipairs(want) do
        ok = ok and saidExactly(W, '/say !p ' .. l) == 1 and saidExactly(W, '/p ' .. l) == 0
        local seen = false
        for _, p in ipairs(W.prints) do if p:find('(order) /p ' .. l, 1, true) then seen = true end end
        echoed = echoed and seen
    end
    check(ok, 'each button sends its order as !p, for everyone, and types no /p line')
    check(echoed, 'and its party chat words are written into the log')
    W.close()
end

section('the orders bar: the tactic buttons keep their places when a tactic is heard again (2026-12-17)')
do
    local W, srv, plan = open('party')
    plan.setBarOpen(true); srv.frames(6)
    local function order()
        local got = {}
        for _, b in ipairs(W.buttons) do got[#got + 1] = b:match('##k2tac(%a+)') end
        return table.concat(got, ' ')
    end
    W.line('squadpanel:alt|fallback|0|Step back|1'); W.line('squadpanel:alt|nomagic|0|No magic|1'); W.frame()
    check(order() == 'burn fallback nomagic', 'as the server lists them: ' .. order())
    W.line('squadpanel:alt|burn|0|Burn it down: two-hours and nukes|1'); W.frame()
    check(order() == 'burn fallback nomagic', 'in the middle of a refresh: ' .. order())
    W.line('squadpanel:alt|fallback|0|Step back|1'); W.frame()
    check(order() == 'burn fallback nomagic', 'one tactic heard again alone: ' .. order())
    W.close()
end

section('the orders bar: pinned tactics, In force for a tactic that is on')
do
    local W, srv, plan = open('party')
    plan.setBarOpen(true); srv.frames(6)
    check(W.button('burn##k2tacburn') and not W.button('##k2tacair'), 'Tactics: the pinned one only')
    check(not W.button('##k2resetall'), 'nothing in force yet: no In force row')
    W.click('##k2tacburn', 1); srv.frames(1)
    check(saidExactly(W, '/say !p tactic burn') == 1, 'a click turns it on: !p tactic burn')
    uiWith(srv, 'party', { ['alts|burn|off|%-'] = 'alts|burn|all|-' })
    plan.ask('/say !squad plan ui'); srv.frames(6)
    check(W.look['burn##k2tacburn'] ~= nil and W.button('tactic burn x##k2chiptburn') and W.button('Reset all##k2resetall'),
          'on: lit, and its chip in force with Reset all')
    W.click('##k2chiptburn', 1); srv.frames(1)
    check(saidExactly(W, '/say !p tactic burn off') == 1, 'its chip: !p tactic burn off')
    check(not W.button('##k2chiptburn'), '(F6) the chip goes in the frame of the click')
    W.line('squadpanel:alts|burn|off|-'); W.frame()   -- (the server's answer at once)
    W.click('##k2tacburn', 1); srv.frames(1)
    check(saidExactly(W, '/say !p tactic burn') == 2, 'a click on it: on again')
    W.click('##k2resetall', 1); srv.frames(1)
    check(saidExactly(W, '/say !p reset all') == 1, 'Reset all: !p reset all')
    W.close()
end

section('the orders bar: chips of orders by hand, removed by who and kind')
do
    local W, srv, plan = open('formed')
    plan.setBarOpen(true); srv.frames(6)
    local chip = nil
    for _, b in ipairs(W.buttons) do local id = b:match('^Party 2: Hold, magic x(##k2chip%d+)$'); if id then chip = id end end
    check(chip ~= nil and W.button('tactic air x##k2chiptair'), 'a chip for an order by hand (and one for the tactic that is on)')
    W.hover = true; W.frame(); W.hover = false
    check(tipHas(W, '/p pt2 hold magic'), 'its tooltip: the chat line that made it')
    W.click(chip, 0); W.frame()
    check(not W.button('Party 2: Hold, magic x##k2chip'), 'it goes at once')
    srv.frames(6)
    check(saidExactly(W, '/say !squad plan inforce off pt2 hold') == 1, 'removed by who and kind: plan inforce off pt2 hold')
    -- (1.83s) who is stopped: shown with its members, its x ends it
    local function stopChip(who)
        W.line('squadpanel:alin|-|Stopped: until you attack or engage again|' .. who .. '|stop'); W.line('squadpanel:alend|0'); W.frame()
        for _, b in ipairs(W.buttons) do local l, id = b:match('^(.*[Ss]topped.*) x(##k2chip%d+)$'); if id then return l, id end end
    end
    check(stopChip('pt2') == 'PT2 stopped: until you attack or engage again' and stopChip('pt2_and_mira') == 'PT2, Mira stopped: until you attack or engage again'
          and stopChip('mira_wabu_koten_paku') == 'Some stopped: until you attack or engage again', 'stopped: a part of them is named')
    local said1, stopId = stopChip('all')
    check(said1 == 'Stopped: until you attack or engage again', 'stopped: everyone')
    W.hover = true; W.frame(); W.hover = false
    check(tipHas(W, 'Everyone was told to stop.') and not tipHas(W, '/p until you attack'), 'stopped: its tooltip')
    W.click(stopId, 0); W.frame()
    check(not W.button('Stopped: until you attack or engage again x##k2chip'), 'stopped: gone at once')
    srv.frames(6)
    check(saidExactly(W, '/say !squad plan inforce off all stop') == 1, 'stopped: its x: plan inforce off all stop')
    -- (1.83t) holds an attack lifts
    local function liftChip(who)
        W.line('squadpanel:alin|-|Holds lifted for the attack on Ouryu|' .. who .. '|lift'); W.line('squadpanel:alend|0'); W.frame()
        for _, b in ipairs(W.buttons) do local l, id = b:match('^(.*olds lifted.*) x(##k2chip%d+)$'); if id then return l, id end end
    end
    check(liftChip('pt2') == 'PT2: holds lifted for Ouryu' and liftChip('mira_wabu_koten_paku') == 'Some: holds lifted for Ouryu', 'holds lifted: a part of them is named')
    W.hover = true; W.frame(); W.hover = false
    check(tipHas(W, 'Attacking in spite of a hold: Mira, Wabu, Koten, Paku.'), 'holds lifted: the tooltip names them all')
    local lifted, liftId = liftChip('all')
    check(lifted == 'Holds lifted for the attack on Ouryu', 'holds lifted: everyone')
    W.click(liftId, 0); W.frame()
    check(not W.button('Holds lifted for the attack on Ouryu x##k2chip'), 'holds lifted: gone at once')
    srv.frames(6)
    check(saidExactly(W, '/say !squad plan inforce off all lift') == 1, 'holds lifted: its x: plan inforce off all lift')
    W.line('squadpanel:alin|stop|attack on|-|-'); W.line('squadpanel:alend|0')
    W.frame()
    for _, b in ipairs(W.buttons) do local id = b:match('^attack on x(##k2chip%d+)$'); if id then chip = id end end
    W.click(chip, 1); srv.frames(1)
    check(saidExactly(W, '/say !p stop') == 1, 'a chip without who and kind (an older server): the call that ends it')
    W.close()
end

section('the orders bar in an alliance: For')
do
    local W, srv, plan = open('formed')
    plan.setBarOpen(true); srv.frames(6)
    check(W.button('All##k2for0') and W.button('PT1##k2for1') and W.button('PT2##k2for2') and W.button('PT3##k2for3'), 'For: All, PT1, PT2, PT3')
    plan.orders.setRow({ 'attack', 'stop', 'here', 'follow', 'tomarks', 'holdmelee', 'holdmagic', 'swap' }); W.frame()
    W.click('##k2for2', 0)
    W.click('##k2row3', 0); W.click('##k2row8', 0); W.click('##k2tacburn', 0)
    srv.frames(4)
    check(saidExactly(W, '/say !p pt2 stay') == 1, 'an order for the party chosen: !p pt2 stay')
    check(saidExactly(W, '/say !p tank swap') == 1 and saidExactly(W, '/say !p tactic burn') == 1, 'Swap tank and a tactic go to everyone')
    plan.setOrdersFor(0); W.click('##k2row1', 0); srv.frames(2)
    check(saidExactly(W, '/say !p attack') == 1, 'the party heading\'s hook (plan.setOrdersFor) sets For')
    W.close()
end

section('the orders bar: the camp row')
do
    local W, srv, plan = open('formed')
    plan.setBarOpen(true); srv.frames(6)
    local O = plan.orders
    check(W.text('Camp') and W.button('Camp here##k2camphere') and W.button('Camp: off##k2campon') and not W.text('No camp') and W.button('Pull target##k2pulltarget'), 'the plan has a camp spot: the row, no camp on (1.83p: "Camp: off" says it)')
    W.click('##k2camphere', 0); W.click('##k2campon', 0); W.click('##k2pull', 0); srv.frames(4)
    check(said(W, '/say !squad camp here') == 1 and said(W, '/say !squad camp on') == 1 and said(W, 'camp start') == 0,
          'Camp here: camp here; Camp: off: camp on; Pulls is grey without a camp')
    plan.K.S.camp = { on = true, paused = true, pulls = 0, puller = 0, state = 'idle' }
    for _, m in ipairs(plan.K.S.mates) do m.out = m.name == 'Oriel' end
    W.frame()
    check(W.button('Pulls: off##k2pull') and W.button('Camp: on##k2campon') and O.campShort(plan.K.S.camp) == '', 'a new camp: Camp: on, Pulls: off, and nothing that says it again')
    W.click('##k2camphere', 0); W.click('##k2pull', 0); W.click('##k2campon', 0); srv.frames(4)
    check(said(W, '/say !squad camp move') == 1 and said(W, '/say !squad camp start') == 1 and said(W, '/say !squad camp off') == 1,
          'with a camp: camp move, camp start, camp off')
    plan.K.S.camp = { on = true, paused = false, pulls = 3, puller = 0, state = 'idle' }
    W.frame()
    check(W.text('Camp') and not W.text('Ready') and W.button('Pulls: on##k2pull'), 'pulling: Pulls: on, the row keeps its name')
    W.hover = true; W.frame(); W.hover = false
    check(tipHas(W, 'Ready for the next pull. 3 pulls so far.'), 'the state in the Pulls button\'s tooltip')
    plan.K.X.campWait = 'waiting for pops: no Exoray up'; W.hover = true; W.frame(); W.hover = false
    check(W.button('Pulls: wait##k2pull') and tipHas(W, 'Waiting for pops: no Exoray up. The puller goes on by itself when this changes. 3 pulls so far.'), 'what the puller waits for: Pulls: wait, the reason in its tooltip')
    plan.K.X.campWait = nil
    -- the bar keeps its width as the state changes, and a long name does not widen it
    local function barWidth() W.frame(); local at, w = nil, 0
        for i, e in ipairs(W.at) do if e.label:find('##k2camphere', 1, true) then at = i elseif at and e.x == 0 then at = nil end if at then w = math.max(w, e.x + e.w) end end return w end
    local widths, words = {}, {}
    for _, c in ipairs({ { state = 'idle', pulls = 3 }, { state = 'pulling', pulls = 3 }, { state = 'fighting', pulls = 4 }, { state = 'idle', pulls = 1, paused = true }, { state = 'idle', pulls = 0, paused = true } }) do
        plan.K.S.camp = { on = true, paused = c.paused or false, pulls = c.pulls, puller = 0, state = c.state }
        widths[barWidth()] = true; words[#words + 1] = (O.campShort(plan.K.S.camp))
    end
    local n, width = 0, nil
    for w in pairs(widths) do n, width = n + 1, w end
    check(n == 1 and table.concat(words, ',') == 'Ready,Pulling,Fighting,1 pull,', 'one width for every state (' .. tostring(width) .. '): ' .. table.concat(words, ','))
    local was = plan.K.S.mates[1].name
    plan.K.S.mates[1].out, plan.K.S.mates[1].name = true, 'Maximilianusxxx'
    plan.K.S.camp = { on = true, paused = false, pulls = 3, puller = plan.K.S.mates[1].slot, state = 'idle' }
    check(barWidth() == width and W.combos['##k2puller'] == 'Maximilianusxxx', 'a puller of 15 letters: the same width')
    W.hover = true; W.frame(); W.hover = false
    check(tipHas(W, 'Maximilianusxxx pulls. Pick who pulls.'), 'its whole name in the tooltip')
    plan.K.S.mates[1].name = was
    plan.K.S.camp = { on = true, paused = false, pulls = 3, puller = 0, state = 'idle' }; W.frame()
    W.click('##k2pull', 0); srv.frames(2)
    check(said(W, '/say !squad camp pause') == 1 and said(W, 'pull off') == 0, 'Pulling: on -> camp pause (never "pull off")')
    W.click('##k2pulltarget', 0); srv.frames(2)
    check(said(W, '!squad camp pull') == 0 and tipHas(W, 'You are the puller: set a puller first') or said(W, '!squad camp pull') == 0,
          'Pull target: grey while you are the puller, sends nothing')
    W.openCombo, W.pick = '##k2puller', 'Oriel'; W.frame(); W.openCombo, W.pick = nil, nil; srv.frames(2)
    check(said(W, '/say !squad pull 1') == 1, 'the Puller: pull <slot>')
    plan.K.S.camp.puller = 1; W.frame()
    W.click('##k2pulltarget', 0); srv.frames(2)
    check(saidExactly(W, '/say !squad camp pull') == 1, 'Pull target with a puller: !squad camp pull')
    plan.K.S.camp = { on = true, paused = true, pulls = 3, puller = 1, state = 'idle' }; W.frame()   -- (the panel answer replaced it)
    W.click('##k2pulltarget', 0); srv.frames(2)
    check(saidExactly(W, '/say !squad camp pull') == 2, 'and with Pulling off')
    check(O.chipText('mira rest 80') == 'mira rest below 80%' and O.chipText('pt2 restfight 40; mages rest off') == 'pt2 rest in fights below 40%; mages rest off' and O.chipText('hold melee') == 'hold melee',
          '(1.83q) the rest commands in force are in words: ' .. O.chipText('mira rest 80') .. ', ' .. O.chipText('pt2 restfight 40; mages rest off'))
    check(O.campText({ on = false }) == 'No camp' and O.campText({ on = true, paused = true, pulls = 2 }) == 'Paused'
          and O.campText({ on = true, state = 'pulling' }) == 'Pulling' and O.campText({ on = true, state = 'fighting' }) == 'Fighting',
          'the state words')
    plan.data.plan.camprow = false; W.frame()
    check(not W.button('##k2camphere'), 'the plan\'s camprow off: no Camp row')
    W.close()
    W, srv, plan = open('party')
    plan.setBarOpen(true); srv.frames(6)
    check(W.button('##k2camphere') ~= nil, '(1.83h) no camp spot, no camp, never chosen: the Camp row is on (Camp here sets one)')
    W.close()
end

section('Orders v: every other order, and the row of the player\'s choice')
do
    local W, srv, plan = open('party')
    plan.setBarOpen(true); srv.frames(6)
    W.click('##k2orders', 1)
    check(W.openCombos['##k2orders'] ~= nil, 'the label opens every order')
    local join, stopAt = nil, nil
    for _, b in ipairs(W.buttons) do
        local i = b:match('^Join fights: order##k2o(%d+)$'); if i then join = i end
        local s = b:match('^Stop##k2o(%d+)$'); if s then stopAt = s end
    end
    check(join ~= nil and W.button('Stand back: 15##k2o') and W.button('Follow me: close##k2o') and W.button('Two-hour now##k2o'),
          'the server\'s catalogue, a button per value')
    check(not W.button('Attack my target##k2o1' .. '0'), 'an order already on the bar is not listed twice')
    W.click('##k2o' .. join, 1); srv.frames(1)
    check(saidExactly(W, '/say !p join order') == 1, 'a catalogue order: /p join order')
    W.openCombos['##k2orders'] = true; W.frame()
    W.click('##k2orow' .. join, 0)
    check(has(table.concat(plan.orders.rowKeys(), ','), 'c:join:order'), 'Not on the row -> on the row (kept in the character\'s file)')
    W.click('##k2orow' .. stopAt, 0)
    W.popups = {}; W.frame()
    local labels = {}
    for _, b in ipairs(W.buttons) do local l = b:match('^(.-)##k2row%d+$'); if l then labels[#labels + 1] = l end end
    local row = table.concat(labels, ',')
    check(has(row, 'Join fights: order') and not has(row, 'Stop'), 'the row: Join fights added at the end, Stop taken off: ' .. row)
    W.openCombos['##k2orders'] = true; W.frame()
    W.click('##k2orowdefault', 0)
    check(table.concat(plan.orders.rowKeys(), ',') == plan.orders.DEFAULT_ROW, 'Back to the usual row (1.83d: written into this character\'s file)')
    W.close()
end

section('Orders shortcut and bar share one window')
do
    local W, srv, plan = open('party', { cfg = 'orders_bar=true\nbutton_wide=true\nbutton_x=650\nbutton_y=160\n' })
    local X, im = plan.K.X, plan.K.imgui
    local id = 'Orders##sm_orders'
    W.command('/menu'); W.frame()
    check(not plan.K.S.open[1] and W.button(id) and not plan.barOpen(), 'manual Orders starts closed, accessible without Squads')
    check(W.sizes[id] and W.sizes[id][2] == 20 and not W.button('##sm_trove'), 'names only works without Trove')
    local function lit()
        local face, selected = W.look[id], plan.K.C.sel
        return face and face[1] == selected[1] and face[2] == selected[2] and face[3] == selected[3] and face[4] == selected[4]
    end
    check(not lit(), 'closed Orders starts unlit')
    W.click('##sm_orders', 1)
    check(plan.barOpen() and W.wins[BAR] == 1 and not plan.K.S.open[1] and lit(), 'click opens only the bar and lights Orders')
    W.click('##sm_orders', 1)
    check(not plan.barOpen() and not W.wins[BAR] and W.button(id) and not lit(), 'click closes and unlights it')
    W.command('/menu squad'); W.frame()
    W.click('##ordersbar', 1)
    check(plan.barOpen() and lit() and W.wins[BAR] == 1, 'the Squads toggle lights the same shortcut')
    local begin = im.Begin
    im.Begin = function(title, state, flags)
        if title == BAR then state[1] = false end
        return begin(title, state, flags)
    end
    W.frame(); im.Begin = begin; W.frame()
    check(not plan.barOpen() and W.button(id) and not lit() and not W.wins[BAR], 'X clears the shortcut highlight')
    W.command('/menu'); W.frame()
    W.dragOn, W.dragDelta = id, { -40, 20 }; W.frame()
    W.dragOn = nil; W.clicks[id] = true; W.frame(); W.frame(1.2)
    check(not plan.barOpen() and W.winPos['##servermenu_button'][1] == 610, 'drag moves the launcher without opening the bar')
    -- Supply the four managed textures in the stand-in. The game normally loads them through d3d8.
    X.troveLoaded = function() return true end
    X.barIcon = function(name) return { ptr = name } end
    local icons, labels, getList = {}, {}, im.GetWindowDrawList
    im.GetWindowDrawList = function()
        local d = getList()
        d.AddImage = function(_, ptr) icons[#icons + 1] = ptr end
        d.AddText = function(_, _, _, text) labels[#labels + 1] = text end
        return d
    end
    im.GetIO = function() return { DisplaySize = { x = 800, y = 600 } } end
    W.frame()
    check(table.concat(icons, ',') == 'squads,gambits,trove,orders' and table.concat(labels, ',') == 'Squads,Gambits,Trove,Orders',
          'stacked pictures and captions in launcher order')
    W.frame()
    check(W.sizes['##sm_orders'] and W.sizes['##sm_orders'][2] == 45 and W.winPos['##servermenu_button'][1] + 237 <= 800,
          'stacked Orders stays on the right edge of the screen')
    W.click('##sm_orders', 1)
    check(plan.barOpen() and W.wins[BAR] == 1 and not plan.K.S.open[1], 'stacked icon toggles the same bar')
    W.click('##sm_orders', 1)
    X.barIcon = function(name) if name ~= 'orders' then return { ptr = name } end end
    W.frame()
    check(W.button(id) and W.button('Trove##sm_trove'), 'missing sprite leaves working labels')
    W.command('/menu plan orders'); W.frame()
    W.click('##k6shortcut', 1)
    check(not W.button('##sm_orders') and W.button('##ordersbar') and has(W.cfg(), 'launcher_orders=false'), 'hide only the shortcut')
    W.click('##k6shortcut', 1)
    check(W.button(id) and has(W.cfg(), 'launcher_orders=true'), 'restore the shortcut')
    W.close()
end

section('when the bar comes up by itself; Options')
do
    local W, srv, plan = open('party')
    local AL = 'squadpanel:al|0|general|0|pt1|pt2|pt3|105|c|1|o|%d|0|0'
    plan.K.S.mates = {}
    W.line(string.format(AL, 0)); W.frame()
    check(not plan.barOpen(), 'nobody out: no bar')
    W.line(string.format(AL, 2)); W.frame()
    check(not plan.barOpen() and not plan.orders.autoOn(), 'the first member out leaves the bar closed by default')
    plan.openBarTab(); W.frame()
    W.click('##k2optauto', 1)
    W.line(string.format(AL, 0)); W.frame(); W.line(string.format(AL, 2)); W.frame()
    check(plan.barOpen(), 'Show automatically still opens the bar when the first member comes out')
    W.command('/menu squad'); W.frame()
    plan.setBarOpen(false); W.line(string.format(AL, 3)); W.frame()
    check(not plan.barOpen(), 'closed by the player: it stays closed while members stay out')
    W.line(string.format(AL, 0)); W.frame(); W.line(string.format(AL, 1)); W.frame()
    check(plan.barOpen(), 'all home, then out again: up again')
    plan.setBarOpen(false)
    W.click('##options', 1)
    check(W.button('Orders bar options...##k2optbar') and not W.button('##k2optauto'), '(1.83c) Options points to Plan > Orders bar')
    W.click('##k2optbar', 1)
    check(plan.part() == 'Orders bar' and W.button('Show automatically: on##k2optauto') and W.button('Say my orders in party chat: off##k2optsilent'),
          'the two options, now on Plan > Orders bar (F13: orders go direct by default)')
    W.click('##k2optauto', 1)
    W.line(string.format(AL, 0)); W.frame(); W.line(string.format(AL, 2)); W.frame()
    check(not plan.barOpen(), 'Options says not to: it stays hidden')
    W.click('##k6show', 1)
    check(plan.barOpen() and W.wins[BAR], 'Show the bar (Plan > Orders bar) shows it')
    local prints = #W.prints
    W.click('##k2optsilent', 1)
    W.click('##k2row1', 0); srv.frames(2)
    local echo = false
    for i = prints + 1, #W.prints do if W.prints[i]:find('(order)', 1, true) then echo = true end end
    check(saidExactly(W, '/p attack') == 1 and saidExactly(W, '/say !p attack') == 0 and not echo,
          '(F13) Say my orders in party chat on: the typed /p line, no echo')
    W.close()
end

-- the labels drawn on the bar's Orders row (buttons and dropdown fields), in order
local function barRow(W)
    local out = {}
    for _, a in ipairs(W.at) do
        local l = a.label:match('^(.-)##k2row%d+$')
        if l then out[#out + 1] = l end
        -- (a dropdown field on the row: its preview)
        local id = a.label:match('^(##k2row%d+)$')
        if id and W.combos[id] then out[#out + 1] = W.combos[id] end
    end
    return out
end
local function onBar(W, label) for _, l in ipairs(barRow(W)) do if l == label then return true end end return false end

section('Orders bar tab (1.83c, F14): every order pinned and unpinned, defaults included; the bar follows')
do
    local W, srv, plan = open('formed')
    plan.setBarOpen(true)
    W.command('/menu plan orders'); srv.frames(6)
    local O = plan.orders
    check(plan.tab() == 'Plan' and plan.part() == 'Orders bar', '/menu plan orders opens the tab')
    check(W.text('The bar') and W.text('Orders') and W.text('Tactics') and W.text('Camp') and W.text('For'), 'its groups: the bar, Orders, Tactics, Camp, For')
    local bad, n = {}, 0
    for _, e in ipairs(O.entries()) do
        if not e.custom then
            n = n + 1
            local was = false
            for _, k in ipairs(O.rowKeys()) do if k == e.key then was = true end end
            W.click('##k6o' .. e.key .. 'pin', 0); W.frame()
            local nowIn = false
            for _, k in ipairs(O.rowKeys()) do if k == e.key then nowIn = true end end
            if nowIn == was then bad[#bad + 1] = e.key .. ' (pin)' end
            if nowIn ~= onBar(W, e.label) then bad[#bad + 1] = e.key .. ' (bar)' end
            W.click('##k6o' .. e.key .. 'pin', 0); W.frame()
            local back = false
            for _, k in ipairs(O.rowKeys()) do if k == e.key then back = true end end
            if back ~= was or back ~= onBar(W, e.label) then bad[#bad + 1] = e.key .. ' (back)' end
        end
    end
    check(n > 20 and #bad == 0, 'each of ' .. n .. ' orders pins and unpins, and the bar follows: ' .. table.concat(bad, ', '))
    W.click('##k6oattackpin', 0); W.frame()
    check(not onBar(W, 'Attack my target'), 'a default (Attack my target) unpinned: off the bar')
    -- moving: Stop before Position here's place ... and after a reload of the settings
    local row = O.rowKeys()
    check(row[1] == 'stop', 'Stop is first now: ' .. tostring(row[1]))
    W.click('##k6ostopdn', 0); W.frame()
    check(O.rowKeys()[2] == 'stop' and barRow(W)[2] == 'Stop', 'down: Stop second, on the bar too: ' .. table.concat(barRow(W), ','))
    O.reloadStore(); W.frame()
    check(O.rowKeys()[2] == 'stop' and O.rowKeys()[1] == 'here', 'the order survives a reload of the settings (this character\'s file)')
    -- Restore the default bar (two clicks)
    W.click('##k6restore', 0)
    check(O.rowKeys()[1] == 'here', 'Restore asks first')
    W.click('##k6restore', 0); W.frame()
    check(table.concat(O.rowKeys(), ',') == O.DEFAULT_ROW and onBar(W, 'Attack my target'), 'Restore the default bar: the usual row')
    -- the bar's options write the keys the old places wrote
    W.click('##k2optauto', 0)
    check(plan.K.S.cfg.orders_bar_auto == 'true', 'Show automatically: orders_bar_auto')
    W.click('##k2optsilent', 0)
    check(plan.K.S.cfg.orders_in_chat == 'true', 'Say my orders in party chat: orders_in_chat')
    plan.K.setCfg('orders_bar_x', '400'); plan.K.setCfg('orders_bar_y', '500'); W.click('##k6pos', 0); W.frame()
    check(plan.K.S.cfg.orders_bar_x == '260' and plan.K.S.cfg.orders_bar_y == '320', 'Reset its position: the bar back where it first comes up (orders_bar_x / _y): '
          .. tostring(plan.K.S.cfg.orders_bar_x))
    W.click('##k6show', 0)
    check(not plan.barOpen() and plan.K.S.cfg.orders_bar == 'false', 'Hide the bar: orders_bar')
    -- a tactic's pin from here: the plan's pin, the same command as on its row
    local before = #W.sent
    W.click('##k6tburnpin', 0); srv.frames(2)
    check(saidExactly(W, '/say !squad plan tactic burn unpin') == 1, 'a tactic\'s Unpin: !squad plan tactic burn unpin')
    W.close()
end

section('Orders bar tab (1.83c, F14b): your own buttons: a toggle lit by its chip, a press, an Advanced line, greyed')
do
    local W, srv, plan = open('formed')
    plan.setBarOpen(true)
    plan.orders.setRow({ 'attack', 'stop', 'here', 'follow', 'tomarks', 'holdmelee', 'holdmagic', 'swap' })
    srv.handle('^!squad plan inforce off ', function() return { 'squadpanel:alok|inforce|0' } end)
    W.command('/menu plan orders'); srv.frames(6)
    local O = plan.orders
    local function pick(id, label) W.openCombo, W.pick = id, label; W.frame(); W.openCombo, W.pick = nil, nil; W.frame() end
    -- PT2 Hold magic: the stand-in's plan has its chip in force (alin pt2 hold)
    pick('##k6order', 'Hold##')
    pick('##k6who', 'PT2')
    pick('##k6value', 'magic')
    W.click('##k6add', 0); srv.frames(3); W.frame()
    check(onBar(W, 'Party 2: Hold, magic'), 'the button is on the bar: ' .. table.concat(barRow(W), ','))
    local c = O.store().custom[1]
    check(O.customChip(c) ~= nil and W.look['pt2 hold magic##k2row9'] ~= W.look['Stop##k2row2'], 'lit: its chip (pt2, hold) is in force')
    local before = #W.sent
    W.click('##k2row9', 0); srv.frames(1)
    check(saidExactly(W, '/say !squad plan inforce off pt2 hold') == 1, 'a click on the lit button ends it with the chip\'s own line')
    check(O.customChip(c) == nil, 'and it is unlit at once (the chip is gone)')
    uiWith(srv, 'formed', { ['^squadpanel:alin|%-|pt2 hold magic|pt2|hold$'] = 'squadpanel:alm|9|9|x|-|0|-|0|0|0|0|-|1' })
    plan.ask('/say !squad plan ui'); srv.frames(4)
    check(O.customChip(c) == nil, 'no chip from the server: unlit')
    W.click('##k2row9', 0); srv.frames(1)
    check(saidExactly(W, '/say !p pt2 hold magic') == 1, 'unlit: a click gives the order by hand (!p pt2 hold magic)')
    -- ending the chip on In force unlights the button: the button reads only the chips
    W.line('squadpanel:alin|-|pt2 hold magic|pt2|hold'); W.line('squadpanel:alend|0'); W.frame()
    -- (an answer with only that chip)
    check(O.customChip(c) ~= nil, 'its chip came: lit')
    W.click('##k2chip1', 0); W.frame()
    check(O.customChip(c) == nil, 'the chip ended on In force: the button unlit')
    -- a press: Swap tank to Koten
    pick('##k6order', 'Swap tank')
    pick('##k6who', 'Koten')
    W.click('##k6add', 0); srv.frames(3); W.frame()
    W.click('##k2row10', 0); srv.frames(3)
    check(saidExactly(W, '/say !p koten tank swap') == 1, 'a press: !p koten tank swap')
    -- Advanced: an order line and a ! command
    W.click('##k6adv', 0); W.frame()
    W.inputs['##k6line'] = 'pt3 stay'; W.inputs['##k6label'] = 'Hold 3'; W.frame()
    W.click('##k6add', 0); srv.frames(3); W.inputs['##k6line'] = nil; W.inputs['##k6label'] = nil; W.frame()
    check(onBar(W, 'Hold 3'), 'the Advanced button with its label')
    W.click('##k2row11', 0); srv.frames(3)
    check(saidExactly(W, '/say !p pt3 stay') == 1, 'an Advanced order line: !p pt3 stay')
    W.click('##k6adv', 0); W.frame()
    W.inputs['##k6line'] = '!squad camp pull'; W.frame()
    W.click('##k6add', 0); srv.frames(3); W.inputs['##k6line'] = nil; W.frame()
    W.click('##k2row12', 0); srv.frames(3)
    check(saidExactly(W, '/say !squad camp pull') == 1, 'an Advanced ! command: as a command')
    -- greyed: a member not in the plan in use
    local st = O.store()
    st.custom[#st.custom + 1] = { id = 99, who = 'nuri', order = 'hold', value = 'melee' }
    local row = O.rowKeys(); row[#row + 1] = 'u:99'; O.setRow(row); st.ver = (st.ver or 0) + 1
    W.hover = true; W.frame(); W.hover = false
    check(tipHas(W, 'Nuri is not in this plan.'), 'a button naming a member who is not in the plan: greyed with the reason')
    local n = #W.sent
    W.click('##k2row13', 0); srv.frames(3)
    check(said(W, 'nuri hold') == 0, 'and a click sends nothing')
    -- kept for this character
    O.reloadStore(); W.frame()
    check(#O.store().custom == 5 and O.store().custom[1].order == 'hold', 'the buttons survive a reload (this character\'s file)')
    W.close()
end

section('Go to mark on the bar (1.83c, F15): a dropdown of the area\'s marks for the For target; greyed with no marks; a custom button to a mark')
do
    local W, srv, plan = open('formed')
    plan.setBarOpen(true)
    W.command('/menu plan orders'); srv.frames(6)
    local O = plan.orders
    W.click('##k6oc:tomarkpin', 0); W.frame()
    local at = nil
    for i, k in ipairs(O.rowKeys()) do if k == 'c:tomark' then at = i end end
    check(at ~= nil and W.combos['##k2row' .. at] == 'Go to mark', 'a pinned Go to mark is a dropdown field on the bar')
    W.openCombos['##k2row' .. at] = true; W.frame()
    check(W.button('ledge##k2row' .. at .. 'mledge') and W.button('wall##k2row' .. at .. 'mwall'), 'it lists this area\'s marks')
    W.click('##k2row' .. at .. 'mwall', 0); srv.frames(1)
    check(saidExactly(W, '/say !p to wall') == 1, 'for everyone: !p to wall')
    O.sel = 2
    W.openCombos['##k2row' .. at] = true; W.frame()
    W.click('##k2row' .. at .. 'mledge', 0); srv.frames(1)
    check(saidExactly(W, '/say !p pt2 to ledge') == 1, 'For PT2: !p pt2 to ledge')
    O.sel = 0
    -- a custom button: Party 2 go to mark ledge
    local function pick(id, label) W.openCombo, W.pick = id, label; W.frame(); W.openCombo, W.pick = nil, nil; W.frame() end
    pick('##k6order', 'Go to mark')
    pick('##k6who', 'PT2')
    pick('##k6value', 'ledge')
    W.inputs['##k6label'] = 'Party 2: ledge'; W.frame()
    W.click('##k6add', 0); srv.frames(3); W.inputs['##k6label'] = nil; W.frame()
    check(onBar(W, 'Party 2: ledge'), 'the custom button to ledge')
    W.click('##k2row' .. #O.rowKeys(), 0); srv.frames(1)
    check(saidExactly(W, '/say !p pt2 to ledge') == 2, 'its click: !p pt2 to ledge')
    -- an area without marks
    uiWith(srv, 'formed', { ['^squadpanel:alk|.*$'] = 'squadpanel:alfill|f', ['^squadpanel:alkd|.*$'] = 'squadpanel:alfill|f' })
    plan.ask('/say !squad plan ui'); srv.frames(4)
    W.hover = true; W.frame(); W.hover = false
    check(W.combos['##k2row' .. at] == nil and tipHas(W, 'No marks in this area. Make one on Plan > Marks.'), 'no marks here: Go to mark greyed with the reason')
    check(tipHas(W, 'No mark named ledge in this area.'), 'the custom button to ledge: greyed with the reason')
    W.close()
end

section('your buttons (1.83d): checked by the server before they are saved; a refusal is not saved; "not an order" kept as a line')
do
    local W, srv, plan = open('formed')
    plan.setBarOpen(true)
    W.command('/menu plan orders'); srv.frames(6)
    local O = plan.orders
    local function pick(id, label) W.openCombo, W.pick = id, label; W.frame(); W.openCombo, W.pick = nil, nil; W.frame() end
    pick('##k6order', 'Hold##'); pick('##k6who', 'PT2'); pick('##k6value', 'magic')
    W.click('##k6add', 0); W.frame()
    check(W.text('Checking...') ~= nil and #O.store().custom == 0, 'checked first: nothing saved yet')
    srv.frames(3); W.frame()
    check(saidExactly(W, '/say !squad plan check call pt2_hold_magic') == 1, 'the check: !squad plan check call pt2_hold_magic')
    local c = O.store().custom[1]
    check(c and c.standing == true and c.kind == 'hold' and O.customOrder(c).toggle, 'alok: saved, standing and kind from the answer: a toggle')
    -- a refused order: shown, not saved
    W.click('##k6adv', 0); W.frame()
    W.inputs['##k6line'] = 'pt2 nonsense'; W.frame()
    W.click('##k6add', 0); srv.frames(3); W.frame()
    check(#O.store().custom == 1 and W.text('Not added: pt2 nonsense is not a call') ~= nil and W.button('##k6asline') ~= nil,
          '(final review) an Advanced line the server refuses: not saved yet, the reason as a warning, Keep offered')
    -- the ready check is yours to call: offered as an Advanced line
    W.inputs['##k6line'] = 'readycheck'; W.frame()
    W.click('##k6add', 0); srv.frames(3); W.frame()
    check(W.text('the ready check is yours to call') ~= nil and W.button('Add it anyway##k6asline') ~= nil, 'an order a tactic may not call: offered as an Advanced line')
    W.click('##k6asline', 0); W.frame()
    local last = O.store().custom[#O.store().custom]
    check(#O.store().custom == 2 and last.line == 'readycheck' and last.standing == false, 'kept as an Advanced line (a press)')
    -- an Advanced line that IS a standing order: a toggle by its chip (pt2 hold magic is in force in this plan)
    W.click('##k6adv', 0); W.frame()   -- (the form starts afresh after a save)
    W.inputs['##k6line'] = 'pt2 hold magic'; W.inputs['##k6label'] = 'PT2 magic'; W.frame()
    W.click('##k6add', 0); srv.frames(3); W.inputs['##k6line'] = nil; W.inputs['##k6label'] = nil; W.frame()
    last = O.store().custom[#O.store().custom]
    check(last.line == 'pt2 hold magic' and last.standing == true and O.customChip(last) ~= nil, 'an Advanced standing order: a toggle, lit by its chip')
    W.close()
end

section('your buttons (1.83d): the lit state by the chip\'s who in the server\'s spelling, every who-form')
do
    local W, srv, plan = open('formed')
    plan.setBarOpen(true)
    W.command('/menu plan orders'); srv.frames(6)
    local O = plan.orders
    check(O.canonWho('Mira and Wabu') == 'mira_wabu' and O.canonWho('wabu_and_mira') == 'mira_wabu' and O.canonWho('Party 2') == 'pt2'
          and O.canonWho('everyone') == 'all' and O.canonWho('') == 'all', 'the canonical spelling')
    local st = O.store()
    local forms = { 'all', 'pt2', 'mages', 'whm', 'mira', 'mira_and_wabu', 'wabu_and_mira' }
    for i, w in ipairs(forms) do st.custom[#st.custom + 1] = { id = 50 + i, who = w, order = 'hold', value = 'magic', standing = true, kind = 'hold' } end
    for _, who in ipairs({ 'all', 'pt2', 'mages', 'whm', 'mira', 'mira_wabu' }) do W.line('squadpanel:alin|-|' .. who .. ' hold magic|' .. who .. '|hold') end
    W.line('squadpanel:alend|0'); W.frame()
    local unlit = {}
    for i, w in ipairs(forms) do if O.customChip(st.custom[#st.custom - #forms + i]) == nil then unlit[#unlit + 1] = w end end
    check(#unlit == 0, 'each who-form lights with its chip (everyone, a party, a role, a job, one name, two names either way): ' .. table.concat(unlit, ','))
    W.line('squadpanel:alin|-|pt2 hold magic|pt2|hold'); W.line('squadpanel:alend|0'); W.frame()
    check(O.customChip(st.custom[#st.custom - #forms + 3]) == nil, 'Mages unlit once its chip is gone')
    W.close()
end

section('1.83d (review 4 / 5): a toggle is lit only by its own order; Restore keeps a character off the others\' row')
do
    local W, srv, plan = open('formed')
    plan.setBarOpen(true)
    W.command('/menu plan orders'); srv.frames(6)
    local O = plan.orders
    local st = O.store()
    st.custom = {
        { id = 71, who = 'pt2', order = 'tomark', value = 'ledge', standing = true, kind = 'place' },
        { id = 72, who = 'pt2', order = 'hold', value = 'melee', standing = true, kind = 'hold' },
        { id = 73, who = 'pt2', order = 'hold', value = 'magic', standing = true, kind = 'hold' },
        { id = 74, who = 'pt2', order = 'hold', value = 'all', standing = true, kind = 'hold' } }
    st.ver = (st.ver or 0) + 1
    local function feed(lines) for _, l in ipairs(lines) do W.line('squadpanel:' .. l) end W.line('squadpanel:alk|ledge,wall'); W.line('squadpanel:alend|0'); W.frame() end
    feed({ 'alin|-|pt2 to wall|pt2|place', 'alin|-|pt2 hold magic|pt2|hold' })
    check(O.customChip(st.custom[1]) == nil, 'PT2 to ledge is dark while pt2 to wall is in force')
    check(O.customChip(st.custom[2]) == nil and O.customChip(st.custom[3]) ~= nil and O.customChip(st.custom[4]) == nil,
          'hold magic in force: Hold magic lit, Hold melee and Hold (all) dark')
    local row = O.rowKeys(); row[#row + 1] = 'u:71'; O.setRow(row); st.ver = st.ver + 1; W.frame()
    local at = #O.rowKeys()
    local n = #W.sent
    W.click('##k2row' .. at, 0); srv.frames(2)
    check(said(W, 'inforce off') == 0 and saidExactly(W, '/say !p pt2 to ledge') == 1, 'a click on the dark button gives its order (to ledge), it does not end to wall')
    feed({ 'alin|-|pt2 hold melee; pt2 hold magic|pt2|hold' })
    check(O.customChip(st.custom[2]) ~= nil and O.customChip(st.custom[3]) ~= nil and O.customChip(st.custom[4]) ~= nil, 'melee and magic held together: all three hold buttons lit')
    feed({ 'alin|-|pt2 hold|pt2|hold' })
    check(O.customChip(st.custom[2]) ~= nil and O.customChip(st.custom[4]) ~= nil, 'hold (all): lit for melee and for all')
    W.close()
    -- Restore on character B, then character A edits: B keeps the usual row
    W, srv, plan = open('formed')
    plan.setBarOpen(true)
    W.command('/menu plan orders'); srv.frames(6)
    O = plan.orders
    W.who = { 'Charb', 2 }; O.reloadStore(); W.frame()
    W.click('##k6restore', 0); W.click('##k6restore', 0); W.frame()
    W.who = { 'Testcharone', 1 }; O.reloadStore(); W.frame()
    W.click('##k6oattackpin', 0); W.frame()
    check(not table.concat(O.rowKeys(), ','):find('attack', 1, true) and (plan.K.S.cfg.orders_row or '') == '',
          'A unpinned Attack (1.83j: in its own file only; the shared start row is never written)')
    W.who = { 'Charb', 2 }; O.reloadStore(); W.frame()
    check(table.concat(O.rowKeys(), ',') == O.DEFAULT_ROW, 'B, after its Restore, keeps the usual row: ' .. table.concat(O.rowKeys(), ','))
    W.close()
end

section('1.83h (the owner): a smaller start row for a new character; a saved row is never replaced; the Camp row on by default')
do
    local W, srv, plan = open('formed')
    plan.setBarOpen(true)
    W.command('/menu plan orders'); srv.frames(6)
    local O = plan.orders
    local OLD = 'attack,stop,here,follow,tomarks,holdmelee,holdmagic,swap'
    local function as(name, id) W.who = { name, id }; O.reloadStore(); W.frame() end
    -- a character with a file and a row= line (the old eight, and one it made): kept exactly
    as('Charc', 3); O.setRow({ 'attack', 'stop', 'here', 'follow', 'tomarks', 'holdmelee', 'holdmagic', 'swap' })
    as('Chard', 4); O.setRow({ 'swap', 'attack', 'holdmagic' })
    as('Charc', 3)
    check(table.concat(O.rowKeys(), ',') == OLD, 'a saved row (the old eight) is kept: ' .. table.concat(O.rowKeys(), ','))
    as('Chard', 4)
    check(table.concat(O.rowKeys(), ',') == 'swap,attack,holdmagic', 'a saved row of its own is kept: ' .. table.concat(O.rowKeys(), ','))
    -- a character with a file but no row line (1.83j: written by hand here; the menu always writes the row): no row chosen yet
    local function rawFile(text)
        local dir = AshitaCore:GetInstallPath():gsub('[/\\]$', '') .. '/config/addons/xiforever/' .. O.store().id .. '/'
        local win = package.config:sub(1, 1) == '\\'
        os.execute(win and ('mkdir "' .. dir:gsub('/', '\\'):gsub('\\$', '') .. '" 2>nul') or ('mkdir -p "' .. dir .. '"'))
        local f = assert(io.open(dir .. O.FILE, 'w')); f:write(text); f:close()
        O.reloadStore(); W.frame()
    end
    as('Chare', 5); rawFile('tactics=burn\nnext=1\n')
    check(O.store().fromFile and O.store().row == nil and table.concat(O.rowKeys(), ',') == O.DEFAULT_ROW,
          'a file with no row line, no shared row: the four (' .. table.concat(O.rowKeys(), ',') .. ')')
    plan.K.setCfg('orders_row', 'attack,stop,tomarks')
    O.reloadStore(); W.frame()
    check(table.concat(O.rowKeys(), ',') == 'attack,stop,tomarks', '(1.83j) a file with no row line and a shared row the player made: that row')
    O.store().tactics = { 'burn', 'pull' }; O.saveStore(); O.reloadStore()
    check(table.concat(O.rowKeys(), ',') == 'attack,stop,tomarks', '(1.83j) and the next write of the file keeps it as its row')
    -- (1.83j) no file, a shared row the player made: every write of the file keeps that row
    local function fresh(name, id) plan.K.setCfg('orders_row', 'attack,stop,tomarks'); as(name, id)
        check(O.store().fromFile == nil and table.concat(O.rowKeys(), ',') == 'attack,stop,tomarks', name .. ': no file, the shared row shown') end
    local function kept(what, want)
        O.reloadStore(); W.frame()
        local got = table.concat(O.rowKeys(), ',')
        check(got == (want or 'attack,stop,tomarks'), '(1.83j) ' .. what .. ': the row is kept: ' .. got)
    end
    fresh('Chari', 9); local st = O.store(); st.tactics = { 'pull', 'burn' }; O.saveStore()   -- (as the Tactics arrows do)
    kept('a tactic moved')
    fresh('Charj', 10); W.click('##k6adv', 0); W.frame(); W.inputs['##k6line'] = '!squad camp pull'; W.frame()
    W.click('##k6add', 0); srv.frames(3); W.inputs['##k6line'] = nil; W.click('##k6adv', 0); W.frame()
    kept('a button added', 'attack,stop,tomarks,u:1')
    local c = O.store().custom[1]; local row = O.rowKeys(); table.remove(row, 4); O.setRow(row)
    for j = #O.store().custom, 1, -1 do table.remove(O.store().custom, j) end O.saveStore()   -- (as Remove does)
    kept('a button removed')
    fresh('Chark', 11); O.setRow({ 'tomarks', 'attack', 'stop' })
    kept('reordered', 'tomarks,attack,stop')
    -- a full row: adding a button cannot put it on the row (setRow skipped), the row is still written
    local full = {}
    for key in ('attack,stop,here,follow,tomarks,holdmelee,holdmagic,swap,rest,engage,join,support,burst,hold,pull'):gmatch('[^,]+') do full[#full + 1] = key end
    plan.K.setCfg('orders_row', table.concat(full, ','))
    as('Charl', 12)
    check(#O.rowKeys() == O.ROW_MAX and O.store().fromFile == nil, 'no file, a full shared row (15)')
    O.saveCustom({ who = 'all', line = '!squad camp pull' })
    kept('a button added to a full row', table.concat(full, ','))
    check(#O.store().custom == 1, 'and the button is saved, off the row')
    O.store().tactics = { 'burn' }; O.saveStore(); kept('then a tactic moved', table.concat(full, ','))
    plan.K.setCfg('orders_row', '')
    check((plan.K.S.cfg.orders_row or '') == '', '(1.83j) the shared row is never written by a character')
    local known = plan.data.plan
    plan.data.plan = nil; W.frame()
    check(plan.campRowShown() == false and W.button('##k2camphere') == nil, '(1.83j) before the plan is known: no Camp row (no flash)')
    plan.data.plan = known; W.frame()
    check(plan.campRowShown() == (known ~= nil and known.camprow ~= false), 'the plan known again: the Camp row as the plan says')
    -- no file: the shared start row of before per-character files. The old eight untouched: the four; a row the player made: kept
    plan.K.setCfg('orders_row', OLD)
    as('Charf', 6)
    check(table.concat(O.rowKeys(), ',') == 'attack,stop,here,follow', 'no file, the shared row still the old start row: the four')
    plan.K.setCfg('orders_row', 'attack,holdmagic,swap')
    as('Charg', 7)
    check(table.concat(O.rowKeys(), ',') == 'attack,holdmagic,swap', 'no file, a shared row the player made: taken as it is')
    plan.K.setCfg('orders_row', '')
    as('Charh', 8)
    check(table.concat(O.rowKeys(), ',') == 'attack,stop,here,follow', 'a brand-new character: Attack my target, Stop, Position here, Follow')
    W.frame()
    if plan.data.plan == nil then plan.ask('/say !squad plan ui'); srv.frames(4) end   -- (1.83j: no Camp row before the plan is known)
    local order = barRow(W)
    check(table.concat(order, ',') == 'Attack my target,Stop,Position here,Follow' and W.button('##k2camphere') ~= nil,
          'the bar of a brand-new character: the four buttons and the Camp row: ' .. table.concat(order, ','))
    -- Restore gives the four
    as('Chard', 4)
    W.click('##k6restore', 0); W.click('##k6restore', 0); W.frame()
    check(table.concat(O.rowKeys(), ',') == 'attack,stop,here,follow', 'Restore the default bar: the four')
    O.reloadStore()
    check(table.concat(O.rowKeys(), ',') == 'attack,stop,here,follow', 'and saved for the character')
    W.close()
end

section('F17: Keep my target asleep on the bar, in your buttons, and its chip; Sleep adds is no order')
do
    local W, srv, plan = open('formed')
    srv.handle('^!squad plan inforce off ', function() return { 'squadpanel:alok|inforce|0' } end)
    plan.setBarOpen(true)
    W.command('/menu plan orders'); srv.frames(6)
    local O = plan.orders
    local keys = {}
    for _, e in ipairs(O.entries()) do keys[e.key] = e end
    check(keys['c:keepasleep'] and keys['c:keepasleep'].label == 'Keep my target asleep' and keys['c:sleep'] == nil and keys['sleep'] == nil,
          'the catalogue\'s Keep my target asleep is offered, no Sleep adds')
    check(plan.rows.kindTip(plan.rows.entry('keepasleep')):find('take only your target', 1, true) ~= nil, 'its tooltip says what it does')
    W.click('##k6oc:keepasleeppin', 0); W.frame()
    local at = #O.rowKeys()
    W.click('##k2row' .. at, 0); srv.frames(2)
    check(saidExactly(W, '/say !p keep asleep it') == 1, 'pinned: !p keep asleep it')
    -- your button: checked, a toggle lit by its chip, ended by kind keepasleep
    local function pick(id, label) W.openCombo, W.pick = id, label; W.frame(); W.openCombo, W.pick = nil, nil; W.frame() end
    pick('##k6order', 'Keep my target asleep')
    W.click('##k6add', 0); srv.frames(3); W.frame()
    local c = O.store().custom[#O.store().custom]
    check(c and c.order == 'keepasleep' and c.standing == true and c.kind == 'keepasleep', 'checked: a standing order of kind keepasleep')
    W.line('squadpanel:alin|-|keep asleep it|all|keepasleep'); W.line('squadpanel:alk|ledge,wall'); W.line('squadpanel:alend|0'); W.frame()
    check(O.customChip(c) ~= nil, 'lit by its chip')
    W.click('##k2row' .. #O.rowKeys(), 0); srv.frames(2)
    check(saidExactly(W, '/say !squad plan inforce off all keepasleep') == 1, 'a click ends it by kind keepasleep')
    -- an Advanced "sleep adds": the server says it is no order now
    W.click('##k6adv', 0); W.frame()
    W.inputs['##k6line'] = 'sleep adds'; W.frame()
    W.click('##k6add', 0); srv.frames(3); W.frame()
    check(W.text('Sleep adds is no switch now') ~= nil and O.store().custom[#O.store().custom].line ~= 'sleep adds', 'sleep adds: refused, not saved')
    W.close()
end

section('final review 1 / 3 / 4: Advanced lines kept on any refusal, one check at a time, an Advanced toggle read by who and order')
do
    local W, srv, plan = open('formed')
    plan.setBarOpen(true)
    W.command('/menu plan orders'); srv.frames(6)
    local O = plan.orders
    local function pick(id, label) W.openCombo, W.pick = id, label; W.frame(); W.openCombo, W.pick = nil, nil; W.frame() end
    -- 1: zorbo is nobody in the roster: refused, kept as an Advanced line with the reason
    W.click('##k6adv', 0); W.frame()
    W.inputs['##k6line'] = 'zorbo nonsense'; W.frame()
    W.click('##k6add', 0); srv.frames(3); W.frame()
    check(W.text('Not added: zorbo nonsense is not a call') ~= nil and W.button('##k6asline') ~= nil, '1: refused, Keep offered with the reason')
    W.click('##k6asline', 0); W.frame()
    local last = O.store().custom[#O.store().custom]
    check(last and last.line == 'zorbo nonsense' and last.standing == false, '1: kept as a press')
    -- 1: a button of the editor that the server refuses stays refused
    srv.handle('^!squad plan check call pt2_hold_magic$', function() return { 'squadpanel:alno|call|-|-|PT2 is empty here' } end)
    pick('##k6order', 'Hold##'); pick('##k6who', 'PT2'); pick('##k6value', 'magic')
    W.click('##k6add', 0); srv.frames(3); W.frame()
    check(W.text('Not added: PT2 is empty here') ~= nil and not W.button('##k6asline'), '1: an editor button refused: not saved, no Keep')
    srv.handlers[#srv.handlers] = nil
    -- 3: a check with no answer: Add waits; its late answer is not taken for the next check
    local n0 = #O.store().custom
    srv.handle('^!squad plan check call pt3_stay$', function() return {} end)
    W.click('##k6adv', 0); W.frame()
    W.inputs['##k6line'] = 'pt3 stay'; W.frame()
    W.click('##k6add', 0); srv.frames(5, 2.5); W.frame()   -- (12 s: the check timed out, its answer may still come)
    check(O.form.checking == nil and W.button('##k6asline') ~= nil, '3: no answer in 10 s: Keep offered')
    W.inputs['##k6line'] = 'pt2 hold melee'; W.frame()
    check(W.look['Add the button##k6add'] ~= W.look['Add it anyway##k6asline'] or plan.sending('call', 'check'), '3: Add waits while the first check may still be answered')
    W.line('squadpanel:alok|call|1|0|-'); W.frame()   -- (the first check's late answer)
    check(#O.store().custom == n0, '3: the late answer is not saved onto any button')
    srv.frames(2); W.inputs['##k6line'] = 'pt2 hold melee'; W.frame()
    W.click('##k6add', 0); srv.frames(3); W.inputs['##k6line'] = nil; W.frame()
    last = O.store().custom[#O.store().custom]
    check(#O.store().custom == n0 + 1 and last.line == 'pt2 hold melee' and last.standing == true and last.kind == 'hold', '3: the next check gets its own answer')
    -- 4: an Advanced standing line is a toggle read by who and order
    W.line('squadpanel:alin|-|pt2 hold melee; pt2 hold magic|pt2|hold'); W.line('squadpanel:alk|ledge,wall'); W.line('squadpanel:alend|0'); W.frame()
    check(O.customChip(last) ~= nil, '4: lit by the chip that adds two holds up')
    local party = { id = 90, line = 'party 2  hold melee', standing = true, kind = 'hold' }
    check(O.customChip(party) ~= nil, '4: "party 2  hold melee" reads as pt2 hold melee')
    local bare = { id = 91, line = 'mira', standing = true, kind = 'hold' }
    check(O.lineToggle(bare) == nil and O.customChip(bare) == nil, '4: a line with no order left: a press')
    W.close()
end

section('1.83g (review): the orders not on the bar are in a closed header, in columns when it is open')
do
    local W, srv, plan = open('formed')
    W.moreClosed = true
    W.command('/menu plan orders'); srv.frames(6)
    local O = plan.orders
    local hdr = nil
    for _, l in ipairs(W.drawnHeaders) do if l:find('##k6more', 1, true) then hdr = l end end
    local more = 0
    for _, e in ipairs(O.entries()) do local pinned = false for _, k in ipairs(O.rowKeys()) do if k == e.key then pinned = true end end if not pinned then more = more + 1 end end
    check(hdr == string.format('Not on the bar (%d)##k6more', more), 'the header names how many: ' .. tostring(hdr))
    check(W.button('##k6oc:join:orderpin') == nil and W.button('Unpin##k6oattackpin') ~= nil, 'closed: no unpinned order drawn, the pinned ones still are')
    W.moreClosed = false; W.frame()
    local missing = {}
    for _, e in ipairs(O.entries()) do if not W.button('##k6o' .. e.key .. 'pin') then missing[#missing + 1] = e.key end end
    check(#missing == 0, 'open: every order reachable: ' .. table.concat(missing, ','))
    local xs = {}
    for _, a in ipairs(W.at) do if a.label:find('^Pin##k6oc:') then xs[a.x] = true end end
    local n = 0
    for _ in pairs(xs) do n = n + 1 end
    check(n >= 2, 'open: in columns (' .. n .. ' x positions)')
    W.close()
end

section('without plans1: nothing of the bars is drawn or sent')
do
    local W, srv, plan = open('formed', { caps = 'alliance1,alliance2,alliance3,alliance4,alliance5,alliance6,alliance7' })
    W.command('/menu plan'); srv.frames(6)
    plan.setBarOpen(true); srv.frames(6)
    local mine = false
    for _, b in ipairs(W.buttons) do if b:find('##k2', 1, true) then mine = true end end
    check(not mine and W.wins[BAR] == nil, 'no plan bar, no orders bar')
    check(not W.button('##sm_orders'), 'no Orders shortcut without plans1')
    check(said(W, 'plan ui') == 0 and said(W, '/p ') == 0, 'nothing asked or sent')
    W.close()
end

io.write(string.format('\npassed %d, failed %d\n', passed, failed + STRICT_DONE()))
os.exit((failed + STRICT_DONE()) == 0 and 0 or 1)
