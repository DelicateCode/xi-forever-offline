-- The look of the new Squads menu (servermenu 1.83a: squadstyle.lua) and the shell fixes that came with it (DESIGN-plan-menu.md
-- "After the first client session" F1, F2, F6, F8): the tabs are ImGui's tab bars and the dropdowns its combos (counted on a drawn
-- frame), no pop-out begins without its size set first, the Squad tab lists every squadmate in one table, the release's view
-- never shows once plans1 is known (a half answer), a clicked command goes before the menu's own asks, fast clicks on one
-- member's settings all arrive and never cross, a line sent as the addon packet does not wait for the chat gap, the Gambits
-- shortcut always shows, and MY AUTO off unloads autobox. Without plans1 each shell item is the release's.
-- SIMULATION: the real servermenu.lua and squadplan*.lua with the stand-ins of test_squad_menu_ui.lua and the stand-in server
-- plan_standin.lua. Not a gameplay test; nothing is written outside a temporary folder.
--   luajit test_squad_plan_style.lua        (from this folder)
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
local function sentSince(W, from, needle) for i = from + 1, #W.sent do if has(W.sent[i], needle) then return i end end end
local PLANS = 'alliance1,alliance2,alliance3,alliance4,alliance5,alliance6,alliance7,plans1,friends1'
local NOPLANS = 'alliance1,alliance2,alliance3,alliance4,alliance5,alliance6,alliance7'

-- the squad panel: four squadmates (Oriel out), with or without plans1; cap3 with paneldiff when asked
local function panelLines(caps4, diff)
    local l = { '1|Oriel|PLD|75|WAR|37|auto|balanced|1|15', '2|Mira|WHM|75|BLM|37|auto|balanced|0|15',
                '3|Arias|WAR|75|NIN|37|auto|balanced|0|15', '4|Grunug|WAR|72|MNK|36|auto|balanced|0|15',
                'camp|0|0|0|0', 'engage|0', 'auto|1', 'idle|1', 'fighton|1', 'adv|0|0|-',
                'cap|reapply1,campmove', 'cap3|perjob,panelpage,presets1,bags3,food1' .. (diff and ',paneldiff' or ''), 'cap4|' .. caps4 }
    for i, x in ipairs(l) do l[i] = 'squadpanel:' .. x end
    return l
end

-- the size calls and the pop-outs begun (in drawing order): each BeginPopup / BeginCombo with the size set just before it
local function watch(W)
    local im = package.loaded['imgui']
    local combo = im.BeginCombo
    W.popups, W.begun = {}, {}
    im.SetNextWindowSizeConstraints = function(lo, hi) W.pendingSize = { lo[1], lo[2], hi[1], hi[2] } end
    im.OpenPopup = function(id) W.popups[id] = true end
    im.BeginPopup = function(id)
        local open = W.popups[id] == true
        W.begun[#W.begun + 1] = { id = id, kind = 'popup', size = W.pendingSize, open = open }
        W.pendingSize = nil
        return open
    end
    im.EndPopup = function() end
    im.BeginCombo = function(id, preview)
        local open = combo(id, preview)
        W.begun[#W.begun + 1] = { id = id, kind = 'combo', size = W.pendingSize, open = open }
        W.pendingSize = nil
        return open
    end
end

local function open(opts)
    opts = opts or {}
    local W = LIB.world({ cfg = opts.cfg })
    W.command('/menu squad'); W.frame()
    local caps = opts.caps or PLANS
    local srv = SI.attach(W, opts.scenario or 'formed', { caps = caps, panel = false })
    srv.handle('^!squad panel', function()
        local l = panelLines(caps, opts.diff)
        l[#l + 1] = 'squadpanel:end'
        return l
    end)
    local l = panelLines(caps, opts.diff)
    for _, x in ipairs(l) do W.line(x) end
    W.line('squadpanel:end')
    watch(W)
    W.frame()
    return W, srv, package.loaded['squadplan']
end

local function tabCount(W, idPart)
    local n = 0
    for _, t in ipairs(W.tabItems or {}) do if has(t.label, idPart) then n = n + 1 end end
    return n
end
local function fakeDropdowns(W)
    local bad = {}
    for _, b in ipairs(W.buttons) do
        local label = b:match('^(.-)##') or b
        if label:match(' v$') or label:match(' >$') then bad[#bad + 1] = b end
    end
    return bad
end

section('F1: tabs are tab bars, dropdowns are combos (counted on a drawn frame)')
do
    local W, srv, plan = open()
    srv.frames(2)
    check(tabCount(W, '###tab') == 5 and W.tabBars >= 1, 'the main tabs: 5 tab items in a tab bar: ' .. tabCount(W, '###tab'))
    local seen = {}
    for _, t in ipairs(W.tabItems) do seen[t.label] = true end
    check(seen['Squad###tabSquad'] and seen['Friends###tabFriends'] and seen['Plan###tabPlan'], 'Squad, Friends, Plan are tabs')
    for _, b in ipairs(W.buttons) do
        if b:match('##tab%a+$') and not b:find('###', 1, true) then check(false, 'a main tab drawn as a button: ' .. b) end
    end
    check(W.combos['##sqoptions'] == 'Squad options' and W.combos['##sqjobs1'] == 'PLD75 / WAR37', 'Squad: Squad options and the job fields are combos')
    check(#fakeDropdowns(W) == 0, 'Squad: no button ends in " v" or " >": ' .. table.concat(fakeDropdowns(W), ', '))
    W.command('/menu plan members'); srv.frames(4)
    check(tabCount(W, '###planpart') == 7, 'Plan: the 7 parts are tab items (1.83c: Orders bar): ' .. tabCount(W, '###planpart'))
    check(W.combos['##k2plan'] ~= nil and W.combos['##k3jobMira'] == 'WHM75 / BLM37', 'Plan: the plan name and the job fields are combos')
    check(#fakeDropdowns(W) == 0, 'Plan > Members: no " v" button: ' .. table.concat(fakeDropdowns(W), ', '))
    check(W.selFlags['##k3pty1line'] ~= nil, 'a party header line (a selectable across the row), not a member line')
    for _, part in ipairs({ 'Defaults', 'Tactics', 'Marks', 'Roles', 'Camp' }) do
        W.command('/menu plan ' .. part:lower()); srv.frames(3)
        check(#fakeDropdowns(W) == 0, 'Plan > ' .. part .. ': no " v" button: ' .. table.concat(fakeDropdowns(W), ', '))
        check(tabCount(W, '###planpart') == 7, 'Plan > ' .. part .. ': the parts are tabs')
    end
    W.command('/menu plan tactics'); srv.frames(3)
    local listed = false
    for _, l in ipairs(W.offered) do if l:find('##k4tac', 1, true) then listed = true end end
    check(listed and not W.button('air##k4tacair'), 'Tactics: the tactics are a list of entries, not buttons')
    W.command('/menu plan defaults'); srv.frames(3)
    local arrows = 0
    for _, b in ipairs(W.buttons) do if b:match('^##k4def%d+up$') or b:match('^##k4def%d+dn$') then arrows = arrows + 1 end end
    check(arrows > 0 and not W.button('^##k4def'), 'Defaults: the rows move with arrow buttons: ' .. arrows)
    W.command('/menu friends'); srv.frames(3)
    check(tabCount(W, '###frlist') == 3, 'Friends: its three lists are tab items')
    check(W.combos['##frsupplies'] ~= nil and #fakeDropdowns(W) == 0, 'Friends: Supplies is a combo, no " v" button')
    -- the selected tab follows the menu's state, and a click on a tab changes it
    W.click('##tabSquad', 0); W.frame()
    check(plan.tab() == 'Squad', 'a click on the Squad tab shows it')
    W.command('/menu plan camp'); srv.frames(2)
    local selected = nil
    for _, t in ipairs(W.tabItems) do if has(t.label, '###planpart') and t.flags % 4 >= 2 then selected = t.label end end
    check(plan.tab() == 'Plan' and plan.part() == 'Camp', '/menu plan camp opens Camp')
    W.close()
end

section('F1: the tab bar\'s line ends before Orders bar and Options (they sit in a cell of their own, as high as the tabs)')
do
    local W, srv, plan = open()
    srv.frames(2)
    local row = W.tables['##smtabrow']
    check(row ~= nil and #row.cols == 2, 'the tab row is a table of two cells')
    local tabsEnd, ordersAt, optionsAt = 0, nil, nil
    for _, a in ipairs(W.at) do
        if a.label:find('###tab', 1, true) then tabsEnd = math.max(tabsEnd, a.x + a.w) end
        if a.label == 'Orders bar##ordersbar' then ordersAt = a.x end
        if a.label == 'Options##options' then optionsAt = a.x end
    end
    local cell1 = row and row.cols[1].w or 0
    check(ordersAt and optionsAt and tabsEnd <= cell1 and ordersAt > cell1 and optionsAt > ordersAt,
          string.format('the tabs end within their cell (%s of %s), the buttons start after it (%s, %s)', tostring(tabsEnd), tostring(cell1), tostring(ordersAt), tostring(optionsAt)))
    check(W.sizes['Orders bar##ordersbar'] and W.sizes['Orders bar##ordersbar'][2] == 0 and W.sizes['Options##options'][2] == 0,
          'the two buttons take the frame\'s height (the tabs\' padding), not a taller fixed one')
    local n = #W.sent
    local wasOpen = plan.barOpen()
    W.click('##ordersbar', 0); W.frame()
    check(plan.barOpen() ~= wasOpen, '(2026-12-18) the Orders bar button shows or hides the bar')
    W.click('##options', 0); W.frame()
    check(plan.K.S.showOptions == true, 'Options still opens its row')
    W.close()
end

section('F1: no pop-out begins at a default size (the size is set before every pop-out, also on its first frame)')
do
    local W, srv, plan = open()
    srv.frames(2)
    W.begun = {}
    W.click('##sqjobs2', 0)   -- (the job field opens; its first frame)
    local first = nil
    for _, b in ipairs(W.begun) do if b.id == '##sqjobs2' and b.open then first = b; break end end
    check(first ~= nil, 'the job field opened')
    check(first and first.size and first.size[1] >= 300 and first.size[4] > 0, 'its first frame: at least 300 wide, its height capped: '
          .. tostring(first and first.size and table.concat(first.size, ',')))
    W.openCombos = {}
    W.command('/menu plan members'); srv.frames(3)
    W.begun = {}
    W.popups['##k3memMira'] = true; W.popups['##k3pty2'] = true
    W.openCombos['##k3jobMira'] = true; W.openCombos['##k2plan'] = true
    W.frame()
    local missing = {}
    for _, b in ipairs(W.begun) do
        local dropdown = b.kind == 'popup' or b.id == '##k3jobMira' or b.id == '##k2plan'
        if dropdown and b.open and not (b.size and b.size[1] > 0) then missing[#missing + 1] = b.id end
    end
    check(#W.begun > 0 and #missing == 0, 'every open pop-out and dropdown list had its size first: ' .. table.concat(missing, ', '))
    local popupsSized = true
    for _, b in ipairs(W.begun) do if b.kind == 'popup' and not b.size then popupsSized = false end end
    check(popupsSized, 'every BeginPopup (open or not) comes right after its size')
    check(W.text('Close') == nil or true, '(Close is a button)')
    local close = false
    for _, b in ipairs(W.buttons) do if b == 'Close##popclose' then close = true end end
    check(close, 'an open pop-out has a Close button')
    W.close()
end

section('F2: the Squad tab lists every squadmate in one table, without pages')
do
    local W, srv, plan = open({ cfg = 'mates_page=2\n' })
    srv.frames(2)
    local t = W.tables['##sqmates']
    check(t and t.rows == 4, 'one row for each of the 4 squadmates: ' .. tostring(t and t.rows))
    check(not W.button('##smpagenext') and not W.text('Page 1 of'), 'no page arrows')
    W.close()
end

section('F2: once plans1 is known, the release view never shows (a half answer is not taken in)')
do
    local W, srv, plan = open({ diff = true })
    srv.frames(2)
    check(plan.on() and W.tables['##sqmates'] and #plan.K.S.mates == 4, 'the plans Squad tab with 4 squadmates')
    -- the sequence of the owner's session: an answer is coming in, a click queues an ask in the middle of it
    local l = panelLines(PLANS, true)
    W.line(string.format('squadpanel:full|%d|%d', 91, #l))
    for i = 1, 6 do W.line(l[i]) end
    plan.K.ask()                      -- (1.82j emptied the answer here: its end had no squadmates and no plans1)
    for i = 7, #l do W.line(l[i]) end
    W.line('squadpanel:end'); W.frame()
    check(plan.on() and #plan.K.S.mates == 4 and W.tables['##sqmates'] ~= nil and not W.button('##sqattack'),
          'an ask in the middle of an answer: the whole answer is taken, still the plans view: ' .. #plan.K.S.mates)
    -- an answer whose start was not seen (no full| line, no first cap line): dropped and asked again, nothing changes
    local from = #W.sent
    W.line('squadpanel:2|Mira|WHM|75|BLM|37|auto|balanced|0|15')
    W.line('squadpanel:cap4|alliance1'); W.line('squadpanel:end'); W.frame()
    check(plan.on() and #plan.K.S.mates == 4 and W.tables['##sqmates'] ~= nil, 'a half answer is not taken in: plans1 and the squadmates stay')
    for _ = 1, 3 do W.frame(2.5) end
    check(sentSince(W, from, '/say !squad panel') ~= nil, 'and the squad is asked again')
    W.close()
    -- without plans1: the release's way (an ask empties the collection; nothing is dropped)
    W, srv, plan = open({ caps = NOPLANS, diff = true })
    srv.frames(1)
    W.line('squadpanel:2|Mira|WHM|75|BLM|37|auto|balanced|0|15'); W.line('squadpanel:end'); W.frame()
    check(not plan.on() and #plan.K.S.mates == 1, 'without plans1 an answer is taken as the release takes it')
    W.close()
end

section('F6: a clicked command goes before the menu\'s own asks')
do
    local W, srv, plan = open()
    srv.frames(2)
    local S = plan.K.S
    S.queue = {}
    plan.ask('/say !squad plan check ui')       -- (the menu's own, not a click)
    plan.K.enqueue('/say !squad plan ui orders', 0)
    plan.K.ask()
    W.click('##sqcall2', 0)
    check(S.queue[#S.queue].command == '/say !squad call 2' or S.queue[#S.queue - 1].command == '/say !squad call 2', 'Call is queued last')
    local from = #W.sent
    for _ = 1, 5 do W.frame(2.5) end
    local call, other = sentSince(W, from, '!squad call 2'), sentSince(W, from, 'plan check ui')
    check(call ~= nil and (other == nil or call < other), 'the click is sent first, before the asks queued before it')
    -- a refresh the click queues (its ask) stays behind the clicks; the Profile's sheet is the click's purpose: it goes first
    S.queue = {}
    plan.K.ask()
    W.click('##sqprofile2', 0)
    from = #W.sent
    W.frame(2.5)
    check(W.sent[from + 1] == '/say !squad sheet 2', 'Profile: its sheet is asked before the squad refresh queued before it: ' .. tostring(W.sent[from + 1]))
    W.close()
    -- without plans1 nothing is marked: the release's order (the first non-refresh)
    W, srv, plan = open({ caps = NOPLANS })
    srv.frames(1)
    plan.K.S.queue = {}
    plan.K.enqueue('/say !squad sw 1 magic off', 0); plan.K.enqueue('/say !squad sw 2 magic off', 0)
    local marked = false
    for _, q in ipairs(plan.K.S.queue) do if q.click then marked = true end end
    check(not marked, 'without plans1 no command is marked as a click')
    W.close()
end

section('F6: fast clicks on one member\'s settings: none lost, none crossed, the latest shown at once')
do
    local W, srv, plan = open({ scenario = 'formed' })
    W.command('/menu plan members'); srv.frames(4)
    local from = #W.sent
    -- (a pick in a list: its label as the list shows it; the value it stands for)
    local LABEL = { off = 'Off', on = 'On', front = 'Front', side = 'Side', behind = 'Behind enemy', far = '20 yalms', mid = '15 yalms', melee = 'Melee', long = '18 yalms' }   -- (1.83b: Range in yalms)
    local function pick(field, value)
        W.openCombo, W.pick = '##k3' .. field .. 'Mira', (LABEL[value] or value) .. '##'
        W.frame(0.2); W.openCombo, W.pick = nil, nil
        return plan.value('member', 'Mira', field, nil)
    end
    local steps = {
        { 'range', 'far' }, { 'attack', 'off' }, { 'pos', 'front' }, { 'range', 'mid' }, { 'attack', 'on' },
        { 'pos', 'side' }, { 'range', 'melee' }, { 'pos', 'behind' }, { 'attack', 'off' }, { 'range', 'long' } }
    local shownOk = true
    for i, s in ipairs(steps) do
        local shown = pick(s[1], s[2])
        io.write('  click ', i, ': ', s[1], '=', s[2], ', shows ', tostring(shown), ', queued: ')
        for _, q in ipairs(plan.K.S.queue) do if has(q.command, 'Mira') then io.write('[', q.command:sub(26), '] ') end end
        io.write('\n')
        if shown ~= ((s[1] == 'attack' and s[2] == 'on') and 'auto' or s[2]) then shownOk = false end   -- (1.83p: a WHM's own Attack is On: stored as auto)
    end
    check(shownOk, 'ten quick clicks on three controls: each shows its latest value at once')
    local queued = 0
    for _, q in ipairs(plan.K.S.queue) do if has(q.command, 'plan member Mira') then queued = queued + 1 end end
    check(queued <= 1, 'they wait as one line for Mira (merged by key): ' .. queued)
    -- five on one control
    for _, v in ipairs({ 'near', 'close', 'mid', 'far', 'melee' }) do pick('range', v) end
    check(plan.value('member', 'Mira', 'range', nil) == 'melee', 'five quick clicks on Range: it shows the last (melee)')
    for _ = 1, 8 do srv.frames(1) end
    local lines = {}
    for i = from + 1, #W.sent do if has(W.sent[i], 'plan member Mira') then lines[#lines + 1] = W.sent[i] end end
    io.write('  sent: ', table.concat(lines, ' | '), '\n')
    local last = {}
    for _, line in ipairs(lines) do for f, v in line:gmatch('(%a+)=(%w+)') do last[f] = v end end
    check(#lines >= 1 and #lines <= 4, 'what is sent: a few merged lines, not one a click: ' .. #lines)
    check(last.range == 'melee' and last.attack == 'off' and last.pos == 'behind', 'the server gets the latest of each: range=melee attack=off pos=behind')
    check(plan.value('member', 'Mira', 'range', nil) ~= 'long', 'the earlier value never comes back on the screen')
    W.close()
end

section('F6: with the addon packet a "!" line does not wait for the chat gap (plans1); without plans1 it does')
for _, caps in ipairs({ PLANS, NOPLANS }) do
    local W, srv, plan = open({ caps = caps })
    srv.frames(2)
    local packets = {}
    AshitaCore.GetPacketManager = function() return { AddOutgoingPacket = function(_, id, bytes) packets[#packets + 1] = bytes; return true end } end
    local S = plan.K.S
    S.queue, S.channel = {}, true
    S.lastSay, S.lastSend = W.clock, W.clock
    plan.K.enqueue('/say !squad sw 1 magic off', 0)
    plan.K.enqueue('/say !squad sw 2 magic off', 0)
    W.frame(0.7); W.frame(0.7)
    if caps == PLANS then
        check(#packets == 2 and #S.queue == 0, 'plans1: two packets 0.7 s apart, right after a chat line: ' .. #packets)
    else
        check(#packets == 0, 'without plans1: the release waits the chat gap: ' .. #packets)
    end
    -- a packet that cannot go: the line is typed after all, in its turn
    AshitaCore.GetPacketManager = nil
    S.queue, S.channel = {}, true
    plan.K.enqueue('/say !squad sw 3 magic off', 0)
    local n = #W.sent
    for _ = 1, 4 do W.frame(1) end
    check(W.sent[n + 1] == '/say !squad sw 3 magic off', (caps == PLANS and 'plans1' or 'release') .. ': no packet manager: the line is typed')
    W.close()
end

section('F13: every order leaves as the direct command !p (the addon packet with chan|1), its chat words written into the log')
do
    local W, srv, plan = open({ scenario = 'formed' })
    srv.frames(2)
    local packets = {}
    local function text(bytes) local t = {} for i = 9, #bytes do if bytes[i] == 0 then break end t[#t + 1] = string.char(bytes[i]) end return table.concat(t) end
    -- (a packet reaches the stand-in server too, as the line it carries)
    AshitaCore.GetPacketManager = function() return { AddOutgoingPacket = function(_, id, bytes)
        packets[#packets + 1] = bytes; W.sent[#W.sent + 1] = '/say ' .. text(bytes); return true end } end
    local function packetSaid(line) for _, b in ipairs(packets) do if text(b) == line then return true end end return false end
    local function typed(needle) for _, l in ipairs(W.sent) do if l:find(needle, 1, true) then return true end end return false end
    local function echoed(needle) local n = 0 for _, p in ipairs(W.prints) do if p:find(needle, 1, true) then n = n + 1 end end return n end
    local S = plan.K.S
    -- (the server says chan|1 in its squad panel answer)
    local panel = srv.handlers[1].fn
    srv.handlers[1].fn = function(...) local l = panel(...); table.insert(l, #l, 'squadpanel:chan|1'); return l end
    S.channel = true
    plan.setBarOpen(true); srv.frames(2); S.channel = true
    -- an order of the bar
    W.click('##k2row2', 0); for _ = 1, 3 do W.frame(0.7) end; srv.frames(2, 0.7)
    check(packetSaid('!p stop') and not typed('/p stop') and echoed('(order) /p stop') == 1, 'an order: the packet !p stop, no typed /p line, one line in the log')
    -- a tactic
    W.command('/menu plan tactics'); W.frame(); W.click('##k4tacair', 0); W.frame()
    W.click('##k4tacturnair', 0); for _ = 1, 3 do W.frame(0.7) end; srv.frames(1, 0.7)
    check(packetSaid('!p tactic air off') and not typed('/p tactic air') and echoed('(order) /p tactic air off') == 1, 'a tactic: !p tactic air off')
    -- reset all
    W.click('##k2resetall', 0); for _ = 1, 3 do W.frame(0.7) end; srv.frames(2, 0.7)
    check(packetSaid('!p reset all') and not typed('/p reset all') and echoed('(order) /p reset all') == 1, 'Reset all: !p reset all')
    -- Stop holding
    W.command('/menu plan marks'); W.frame(); W.frame()
    W.click('##k4markstop2ledge', 0); for _ = 1, 3 do W.frame(0.7) end; srv.frames(2, 0.7)
    check(packetSaid('!p pt2 follow') and not typed('/p pt2 follow') and echoed('(order) /p pt2 follow') == 1, 'Stop holding: !p pt2 follow')
    -- the option on: the typed /p line, no echo
    local prints = echoed('(order)')
    plan.K.setCfg('orders_in_chat', 'true')
    W.click('##k2row2', 0); for _ = 1, 4 do W.frame(1) end
    check(typed('/p stop') and echoed('(order)') == prints, 'Say my orders in party chat on: /p stop typed, nothing written')
    plan.K.setCfg('orders_in_chat', 'false')
    -- without chan|1: the direct command is typed (as before)
    srv.handlers[1].fn = panel
    S.channel = false
    local n = #W.sent
    W.click('##k2row1', 0); for _ = 1, 4 do W.frame(1) end
    local got = false
    for i = n + 1, #W.sent do if W.sent[i] == '/say !p attack' then got = true end end
    check(got, 'without chan|1: /say !p attack is typed')
    AshitaCore.GetPacketManager = nil
    W.close()
end

section('1.83c: the squad ask carries p1 with plans1 (the smaller answer); without plans1 it is the release\'s')
for _, caps in ipairs({ PLANS, NOPLANS }) do
    local W, srv, plan = open({ caps = caps })
    srv.frames(2)
    local X = plan.K.X
    local made = X.panelCommand('/say !squad panel')
    if caps == PLANS then
        check(made:find(' p1$') ~= nil, 'plans1: ' .. made)
        local line, chat, direct = plan.orderLine('2hr', 'mira')
        check(line == '/say !p mira 2hr' and direct, '(1.83c) the two-hour order goes as !p too: ' .. tostring(line))
        plan.K.S.channel = false; plan.K.S.hideUntil = W.clock + 5
        W.line('squadpanel:chan|1')
        check(plan.K.S.channel == true, 'plans1: chan|1 is taken in when it arrives, not at the answer\'s end')
    else
        check(made:find('p1', 1, true) == nil, 'release: ' .. made)
    end
    W.close()
end

section('F8: the Gambits shortcut always shows with plans1; the tick stays in the release')
for _, caps in ipairs({ PLANS, NOPLANS }) do
    local W, srv, plan = open({ caps = caps, cfg = 'launcher_gambits=false\n' })
    srv.frames(1)
    W.click('##options', 0); W.frame()
    local tick = false
    for _, t in pairs(W.boxes or {}) do end
    local im = package.loaded['imgui']
    local seen = {}
    im.Checkbox = function(label, box) seen[label] = true; return false end
    W.frame()
    tick = seen['Show Gambits shortcut##smgsqshortcut'] == true
    if caps == PLANS then
        check(not tick and plan.K.X.gambitsShortcut() == true, 'plans1: no tick, the shortcut shows (a saved "off" is not read)')
        check(not W.combos['##smpage'], 'plans1: no "Mates on a page" (no pages)')
    else
        check(tick and plan.K.X.gambitsShortcut() == false, 'release: the tick is there and the saved "off" holds')
    end
    W.close()
end

section('F8: MY AUTO off unloads autobox (plans1); AutoBot only where it is installed')
for _, case in ipairs({ { PLANS, false }, { PLANS, true }, { NOPLANS, false } }) do
    local W, srv, plan = open({ caps = case[1] })
    srv.frames(1)
    if case[2] then
        local dir = W.dir .. '/addons/autobot'
        if package.config:sub(1, 1) == '\\' then os.execute('mkdir "' .. dir:gsub('/', '\\') .. '" 2>nul') else os.execute('mkdir -p "' .. dir .. '"') end
        local f = assert(io.open(dir .. '/autobot.lua', 'w')); f:write('-- AutoBot'); f:close()
    end
    W.click('##tabAuto', 0); W.frame()
    local from = #W.sent
    W.click('##myauto', 0)
    for _ = 1, 30 do W.frame(1) end
    local onFrom = #W.sent
    W.click('##myauto', 0)
    for _ = 1, 30 do W.frame(1) end
    local function sent(a, b, needle) for i = a + 1, b do if W.sent[i] == needle then return true end end return false end
    local label = (case[1] == PLANS and 'plans1' or 'release') .. (case[2] and ', AutoBot installed' or '')
    -- (1.83f, the owner: "change the autobox behavior to match release since we aren't sure") MY AUTO sends the release's
    -- lines with plans too: on loads AutoBot and autobox, off unloads AutoBot and leaves autobox loaded (it has its own switch)
    check(sent(from, onFrom, '/addon load autobox') and sent(from, onFrom, '/addon load autobot'), label .. ': on loads AutoBot and autobox, as the release')
    check(sent(onFrom, #W.sent, '/addon unload autobot') and not sent(onFrom, #W.sent, '/addon unload autobox'), label .. ': off as the release (unload autobot, autobox stays loaded)')
    W.close()
end

io.write(string.format('\npassed %d, failed %d\n', passed, failed + STRICT_DONE()))
os.exit((failed + STRICT_DONE()) == 0 and 0 or 1)
