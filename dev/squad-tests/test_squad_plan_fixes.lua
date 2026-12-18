-- The plans menu's fix pass (servermenu 1.82h, 2026-12-16): one check for each finding of the two reviews of the add-on side
-- and for the server's contract changes of its own fix round (the numbers are the review's: A1-A16, C1-C6). Each check fails
-- on servermenu 1.82g. SIMULATION: the real servermenu.lua and squadplan*.lua with the stand-ins of test_squad_menu_ui.lua
-- and the stand-in server plan_standin.lua. Not a gameplay test.
--   luajit test_squad_plan_fixes.lua        (from this folder)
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
local function said(W, needle, from) local n = 0 for i = (from or 1), #W.sent do if has(W.sent[i], needle) then n = n + 1 end end return n end
local function queued(plan, needle) local n = 0 for _, q in ipairs(plan.K.S.queue) do if has(q.command, needle) then n = n + 1 end end return n end

-- a world with pop-ups that open, tick boxes and the stand-in server; scenario 'formed' unless named
local function open(scenario, opts)
    local W = LIB.world({ cfg = opts and opts.cfg })
    local im = package.loaded['imgui']
    W.popups = {}; W.openCombos = {}
    im.OpenPopup = function(id) W.popups[id] = true end
    im.BeginPopup = function(id) W.curPopup = id; return W.popups[id] == true end
    im.EndPopup = function() end
    -- (servermenu 1.83a: inside a dropdown, the dropdown closes)
    im.CloseCurrentPopup = function() local top = W.comboStack[#W.comboStack]; if top then W.openCombos[top] = nil elseif W.curPopup then W.popups[W.curPopup] = nil end end
    im.IsItemClicked = function() return W.openOn ~= nil and W.lastButton ~= nil and has(W.lastButton, W.openOn) end
    local button = im.Button
    im.Button = function(label, size) W.lastButton = label; return button(label, size) end
    im.InputTextMultiline = function(id, buf) if W.inputs[id] then buf[1] = W.inputs[id] end return false end
    W.ticks = {}
    im.Checkbox = function(label, t)
        W.ticks[label] = t[1]
        if W.clicks[label] then W.clicks[label] = nil; t[1] = not t[1]; return true end
        return false
    end
    W.who = { 'Testcharone', 1 }
    W.command('/menu squad'); W.frame()
    local srv = SI.attach(W, scenario or 'formed', opts)
    W.frame()
    return W, srv, package.loaded['squadplan']
end
-- the full id of the first button whose id starts with prefix (ids now name their subject)
local function idOf(W, prefix)
    for _, b in ipairs(W.buttons) do local id = b:match('(##' .. prefix .. '.*)$'); if id then return id end end
end
local function click(W, id) W.clicks[id] = true; W.frame(0.2) end
local function pick(W, id, item) W.openCombo, W.pick = id, item; W.frame(0.2); W.openCombo, W.pick = nil, nil end

-- ======================================================================== A1, A2: a two-click button and its subject
section('A1: a tactic\'s Delete and two-hour Turn on are not armed for another tactic')
do
    local W, srv, plan = open()
    srv.handle('^!squad plan tactic ', function() return {} end)
    W.command('/menu plan tactics'); srv.frames(4)
    click(W, '##k4tacburn'); W.frame(0.2)
    local del = idOf(W, 'k4tacdel')
    click(W, del); W.frame(0.2)
    check(W.button('Sure?' .. del) ~= nil, 'burn\'s Delete: the first click asks')
    click(W, '##k4tacair'); W.frame(0.2)
    click(W, idOf(W, 'k4tacdel')); W.frame(0.2); srv.frames(2)
    check(said(W, 'tactic air delete') == 0, 'air\'s Delete after burn\'s first click: one click deletes nothing')
    -- the helper itself: armed for one subject, not for another under the same id
    local hits = 0
    plan.registerPart('Marks', function()
        if plan.confirm('Same', 'k9same', 0, nil, plan.testSubject) then hits = hits + 1 end
    end)
    W.command('/menu plan marks'); W.frame(0.2)
    plan.testSubject = 'a'; click(W, '##k9same')
    plan.testSubject = 'b'; click(W, '##k9same')
    check(hits == 0, 'plan.confirm: a second click for another subject is a first click')
    W.close()
end

section('A2: the selected friend\'s Recruit is not armed for the next friend')
do
    local W, srv, plan = open()
    W.command('/menu friends'); srv.frames(3)
    W.pick = 'Friend05'; W.frame(); W.pick = nil; W.frame()
    click(W, idOf(W, 'frrecruit'))
    W.pick = 'Friend06'; W.frame(); W.pick = nil; W.frame()
    click(W, idOf(W, 'frrecruit')); srv.frames(2)
    check(said(W, '!recruit add') == 0, 'Recruit on Friend06 after a first click on Friend05: nothing sent')
    W.close()
end

-- ======================================================================== (1.83c, review X2 / X3) rows keep their identity
-- A small Defaults server: it applies add / set / up / down / remove to its list and answers every aldf line and alok, held
-- back until released (late answers); refuse = { [command] = why }
local FIELDS = { ['pt2 to ledge'] = 'pt2|place|tomark|ledge', ['pt2 to wall'] = 'pt2|place|tomark|wall', ['hold 2hr'] = 'all|hold2hr|hold2hr|on',
                 ['hold 2hr off'] = 'all|hold2hr|hold2hr|off', ['hold all'] = 'all|hold|hold|all', ['pt1 hold all'] = 'pt1|hold|hold|all' }
local BASE = { 'follow|all|place|follow|normal', 'join engage|all|join|join|engage', 'defend on|all|defend|defend|on',
               'getup now|all|getup|getup|now', 'rest 100|all|rest|rest|100', 'restfight off|all|restfight|restfight|off' }
local function rowsServer(srv, refuse)
    local D = { list = { 'pt2 to ledge', 'hold 2hr' }, held = {}, got = {} }
    local function lines()
        local out = {}
        for i, c in ipairs(D.list) do out[#out + 1] = string.format('squadpanel:aldf|%d|0|%s|%s', i, c, FIELDS[c] or 'all|-|-|-') end
        for i, b in ipairs(BASE) do out[#out + 1] = string.format('squadpanel:aldf|%d|1|%s', #D.list + i, b) end
        out[#out + 1] = 'squadpanel:alok|default|' .. (#D.list + #BASE)
        return out
    end
    srv.handle('^!squad plan default ', function(cmd)
        D.got[#D.got + 1] = cmd:sub(#'!squad plan default ' + 1)
        -- (D.lose: the answers of the next so many commands are lost; the command itself is done)
        local lose = (D.lose or 0) > 0
        if lose then D.lose = D.lose - 1 end
        local why = refuse and refuse[D.got[#D.got]]
        if why then
            local no = { 'squadpanel:alno|default|-|-|' .. why }
            if D.auto then return no end
            D.held[#D.held + 1] = no; return {}
        end
        local op, rest = cmd:match('^!squad plan default (%a+)%s*(.*)$')
        local n = tonumber(rest:match('^(%d+)'))
        if op == 'add' then table.insert(D.list, 1, (rest:gsub('_', ' ')))
        elseif op == 'set' then D.list[n] = (rest:gsub('^%d+%s+', ''):gsub('_', ' '))
        elseif op == 'up' then D.list[n], D.list[n - 1] = D.list[n - 1], D.list[n]
        elseif op == 'down' then D.list[n], D.list[n + 1] = D.list[n + 1], D.list[n]
        elseif op == 'remove' then table.remove(D.list, n) end
        if lose then return {} end
        if D.auto then return lines() end
        D.held[#D.held + 1] = lines()
        return {}
    end)
    -- (answers held back: released, a frame, and again, until every line has gone and been answered)
    function D.drain(W) for _ = 1, 12 do srv.frames(1, 1); D.release(W) end end
    function D.release(W) for _, l in ipairs(D.held) do for _, x in ipairs(l) do W.line(x) end end D.held = {}; W.frame(0.01) end
    srv.handle('^!squad plan ui$', function()
        local out = {}
        for _, l in ipairs(SI.answer('formed', '!squad plan ui')) do if not l:find('^squadpanel:aldf|') and not l:find('^squadpanel:alend|') then out[#out + 1] = l end end
        for _, l in ipairs(lines()) do if not l:find('alok|') then out[#out + 1] = l end end
        out[#out + 1] = 'squadpanel:alend|0'
        return out
    end)
    return D
end

section('A3 (1.83d): rows addressed by number never land on the wrong row; the lines of a list leave one at a time')
do
    -- (a) Remove row 1, then Remove on the row now first: two removes of row 1
    local W, srv, plan = open()
    local D = rowsServer(srv); D.auto = true
    W.command('/menu plan defaults'); srv.frames(4)
    click(W, '##k4def1rm'); W.frame(0.01)
    check(W.combos['##k4def1what'] == 'Hold two-hours', '(a) the first row went at once: the second is row 1 now')
    click(W, '##k4def1rm'); for _ = 1, 8 do srv.frames(1, 1) end
    check(table.concat(D.got, ' ; ') == 'remove 1 ; remove 1' and #D.list == 0, '(a) two removes of row 1: ' .. table.concat(D.got, ' ; '))
    check(W.combos['##k4def1what'] == nil and W.combos['##k4def1val'] ~= nil, '(a) both gone: the base rows are 1 on')
    W.close()
    -- (c) up, then the first row has no up
    W, srv, plan = open()
    D = rowsServer(srv); D.auto = true
    W.command('/menu plan defaults'); srv.frames(4)
    click(W, '##k4def2up'); W.frame(0.01)
    check(W.combos['##k4def1what'] == 'Hold two-hours' and W.combos['##k4def2what'] == 'Go to mark', '(c) up: the rows swap at once')
    click(W, '##k4def1up'); for _ = 1, 6 do srv.frames(1, 1) end
    check(table.concat(D.got, ' ; ') == 'up 2', '(c) the first row has no up: one up sent')
    W.close()
    -- a value edit made just before a remove goes first
    W, srv, plan = open()
    D = rowsServer(srv); D.auto = true
    W.command('/menu plan defaults'); srv.frames(4)
    plan.say('/say !squad alliance fill')   -- (hold the queue)
    pick(W, '##k4def1val', 'wall'); click(W, '##k4def2rm'); for _ = 1, 8 do srv.frames(1, 1) end
    check(table.concat(D.got, ' ; ') == 'set 1 pt2 to_wall ; remove 2', 'a value edit made just before a remove goes first: ' .. table.concat(D.got, ' ; '))
    W.close()
end

section('rows (1.83c, review X2): a value edit and a move while both wait: each lands on its own row')
do
    local W, srv, plan = open()
    local D = rowsServer(srv)
    W.command('/menu plan defaults'); srv.frames(4)
    plan.say('/say !squad alliance fill')   -- (hold the queue)
    pick(W, '##k4def1val', 'wall'); W.frame(0.01)
    click(W, '##k4def2up'); W.frame(0.01)
    check(W.combos['##k4def1what'] == 'Hold two-hours' and W.combos['##k4def2val'] == 'wall', 'shown at once: Hold two-hours first, ledge -> wall second')
    pick(W, '##k4def1val', 'off##'); W.frame(0.01)
    check(W.combos['##k4def1val'] == 'off' and W.combos['##k4def2val'] == 'wall', 'the third click shows on the row it was made on')
    for _ = 1, 8 do srv.frames(1, 1) end
    D.drain(W)
    check(table.concat(D.got, ' ; ') == 'set 1 pt2 to_wall ; up 2 ; set 1 hold_2hr_off', 'sent, each naming the row as the server has it then: ' .. table.concat(D.got, ' ; '))
    check(D.list[1] == 'hold 2hr off' and D.list[2] == 'pt2 to wall', 'the server\'s rows: ' .. table.concat(D.list, ', '))
    W.frame(0.01)
    check(W.combos['##k4def1val'] == 'off' and W.combos['##k4def2val'] == 'wall' and W.text('sending') == nil, 'the answers: the same rows, nothing sending')
    W.close()
end

section('rows (1.83c, review X2 / X3): add, edit the new row, move it, remove another, late answers, one refused')
do
    local W, srv, plan = open()
    local D = rowsServer(srv, { ['down 1'] = 'Not kept: row 1 cannot move now.' })
    W.command('/menu plan defaults'); srv.frames(4)
    plan.say('/say !squad alliance fill')
    click(W, '##k4defadd'); W.frame(0.01)
    check(W.combos['##k4def1what'] == 'Hold' and W.combos['##k4def2what'] == 'Go to mark', 'add: the new row first at once')
    pick(W, '##k4def1who', 'PT1'); W.frame(0.01)
    check(W.combos['##k4def1who'] == 'PT1' and W.combos['##k4def1what'] == 'Hold' and W.combos['##k4def2who'] == 'PT2', 'X3: PT1 shows on the new row, the row under it unchanged')
    click(W, '##k4def1dn'); W.frame(0.01)
    check(W.combos['##k4def2who'] == 'PT1' and W.combos['##k4def1what'] == 'Go to mark', 'down: the new row second at once')
    click(W, '##k4def3rm'); W.frame(0.01)
    check(W.combos['##k4def3what'] == nil and W.combos['##k4def2who'] == 'PT1', 'remove Hold two-hours: gone at once')
    for _ = 1, 12 do srv.frames(1, 1) end
    local seenNote = false
    for _ = 1, 12 do srv.frames(1, 1); D.release(W); seenNote = seenNote or W.text('row 1 cannot move now') ~= nil end
    check(table.concat(D.got, ' ; ') == 'add hold_all ; set 1 pt1 hold_all ; down 1 ; remove 3',
          'sent in click order, numbered as the server has them: ' .. table.concat(D.got, ' ; '))
    check(table.concat(D.list, ', ') == 'pt1 hold all, pt2 to ledge', 'the server\'s rows (the move refused): ' .. table.concat(D.list, ', '))
    W.frame(0.01)
    check(W.combos['##k4def1who'] == 'PT1' and W.combos['##k4def2what'] == 'Go to mark' and W.combos['##k4def3what'] == nil,
          'the rows as the server has them: the refused move undone')
    check(seenNote, 'the refusal\'s reason under the list')
    W.close()
end

section('review 4 / 5 / 9 (1.83c): the echo when an order leaves, a plan answer asked before a click, a refused kick')
do
    -- 4: a tactic switched and switched back while the first still waits: no line in the log
    local W, srv, plan = open()
    W.command('/menu plan tactics'); srv.frames(6)
    click(W, '##k4tacair')
    plan.say('/say !squad alliance fill')   -- (hold the queue)
    local prints = #W.prints
    click(W, '##k4tacturnair'); click(W, '##k4tacturnair')
    for _ = 1, 4 do srv.frames(1, 1) end
    local echo = 0
    for i = prints + 1, #W.prints do if W.prints[i]:find('(order)', 1, true) then echo = echo + 1 end end
    check(echo == 0 and said(W, 'tactic air') == 0, 'switched back before it left: nothing sent, nothing written in the log')
    click(W, '##k4tacturnair'); for _ = 1, 4 do srv.frames(1, 1) end
    echo = 0
    for i = prints + 1, #W.prints do if W.prints[i]:find('(order) /p tactic air off', 1, true) then echo = echo + 1 end end
    check(echo == 1 and said(W, '!p tactic air off') == 1, 'sent: one line in the log, when it left')
    W.close()
    -- 5: an answer to a plan ask that left before the delete does not bring the mark back
    W, srv, plan = open()
    W.command('/menu plan marks'); srv.frames(6)
    local held = {}
    srv.handle('^!squad plan ui$', function() local l = SI.answer('formed', '!squad plan ui'); held[#held + 1] = l; return {} end)
    plan.ask('/say !squad plan ui'); for _ = 1, 3 do srv.frames(1, 1) end
    check(#held == 1, 'a plan ask left, its answer not in yet')
    click(W, '##k4markdelwall'); click(W, '##k4markdelwall')
    for _ = 1, 3 do srv.frames(1, 1) end
    for _, x in ipairs(held[1]) do W.line(x) end
    W.frame(0.01); W.frame(0.01)
    check(not W.button('##k4markrenwall') and W.text('was not deleted') == nil, 'the answer of the ask from before the click does not settle the delete')
    W.close()
    -- 9: a refused kick: Kick again at once, with the reason
    W, srv, plan = open()
    srv.handle('^!squad alliance kick Friend07', function() return { 'squadpanel:alno|lineup|Friend07|-|Not in your party now.' } end)
    W.command('/menu friends'); srv.frames(3)
    W.pick = 'Friend07'; W.frame(); W.pick = nil; W.frame()
    W.click('##frkickFriend07', 0); W.click('##frkickFriend07', 0); W.frame(0.01)
    check(W.button('Invite##frinvite') ~= nil, 'Kick: Invite shown at once')
    for _ = 1, 3 do srv.frames(1, 1) end
    W.frame(0.01)
    check(W.button('Kick##frkickFriend07') ~= nil and W.text('Not in your party now.') ~= nil, 'refused (alno|lineup): Kick back at once, the reason shown')
    W.close()
end

section('rows (1.83d, review 1 / 2): two moves then an edit, answers late or at once; a refused add or move and the edits behind it')
for _, auto in ipairs({ false, true }) do
    local W, srv, plan = open()
    local D = rowsServer(srv); D.auto = auto
    D.list = { 'pt2 to ledge', 'hold 2hr', 'hold all' }
    W.command('/menu plan defaults'); srv.frames(4)
    plan.say('/say !squad alliance fill')   -- (hold the queue)
    click(W, '##k4def1dn'); W.frame(0.01)
    click(W, '##k4def3up'); W.frame(0.01)
    check(W.combos['##k4def1what'] == 'Hold two-hours' and W.combos['##k4def2what'] == 'Hold' and W.combos['##k4def3what'] == 'Go to mark', 'two moves shown at once')
    pick(W, '##k4def1val', 'off##'); W.frame(0.01)
    D.drain(W)
    local tag = auto and 'answers at once' or 'answers late'
    check(table.concat(D.got, ' ; ') == 'down 1 ; up 3 ; set 1 hold_2hr_off', tag .. ': one line at a time, each numbered after the last answer: ' .. table.concat(D.got, ' ; '))
    check(table.concat(D.list, ', ') == 'hold 2hr off, hold all, pt2 to ledge', tag .. ': the server\'s rows: ' .. table.concat(D.list, ', '))
    W.close()
end
for _, away in ipairs({ false, true }) do
    -- an add refused late, a value edit of the new row behind it (on the tab, and with the player on another tab)
    local W, srv, plan = open()
    local D = rowsServer(srv, { ['add hold_all'] = 'Not kept: 16 rows at most: remove a row first.' })
    W.command('/menu plan defaults'); srv.frames(4)
    plan.say('/say !squad alliance fill')
    click(W, '##k4defadd'); W.frame(0.01)
    pick(W, '##k4def1who', 'PT1'); W.frame(0.01)
    if away then W.command('/menu squad'); W.frame(0.01) end
    D.drain(W)
    local tag = away and 'on another tab' or 'on the tab'
    check(table.concat(D.got, ' ; ') == 'add hold_all', tag .. ': the refused add\'s edit is dropped, not sent: ' .. table.concat(D.got, ' ; '))
    check(table.concat(D.list, ', ') == 'pt2 to ledge, hold 2hr', tag .. ': no other row changed: ' .. table.concat(D.list, ', '))
    W.close()
end
do
    -- a refused move, then an edit of the row it moved: the edit names the row where it really is
    local W, srv, plan = open()
    local D = rowsServer(srv, { ['down 1'] = 'Not kept: no.' })
    W.command('/menu plan defaults'); srv.frames(4)
    plan.say('/say !squad alliance fill')
    click(W, '##k4def1dn'); W.frame(0.01)
    pick(W, '##k4def2val', 'wall'); W.frame(0.01)   -- (pt2 to ledge, shown second)
    D.drain(W)
    check(table.concat(D.got, ' ; ') == 'down 1 ; set 1 pt2 to_wall', 'the move refused: the edit goes to row 1, where the row is: ' .. table.concat(D.got, ' ; '))
    check(table.concat(D.list, ', ') == 'pt2 to wall, hold 2hr', 'the server\'s rows: ' .. table.concat(D.list, ', '))
    W.close()
end

section('final review 2: held row lines are never overtaken; a plan change waits behind them; a dropped list sends nothing')
for _, lost in ipairs({ false, true }) do
    -- B: remove two Defaults rows, then Load another plan: the load waits behind both removes
    local W, srv, plan = open()
    local D = rowsServer(srv)
    if lost then D.lose = 1 end   -- (the first remove's answer is lost)
    srv.handle('^!squad plan load ', function(cmd) D.got[#D.got + 1] = cmd; return {} end)
    W.command('/menu plan defaults'); srv.frames(4)
    plan.say('/say !squad alliance fill')
    click(W, '##k4def1rm'); click(W, '##k4def1rm')
    plan.rows.after(nil, function() plan.say('/say !squad plan load tiamat keep') end)
    for _ = 1, 12 do srv.frames(1, 2); D.release(W) end
    local tag = lost and 'a lost answer' or 'a slow answer'
    check(D.got[1] == 'remove 1' and D.got[2] == 'remove 1' and D.got[3] == '!squad plan load tiamat keep',
          tag .. ': both removes, then the load: ' .. table.concat(D.got, ' ; '))
    W.close()
end
do
    -- (b) the plan in use changes (in chat) while a row line is held: dropped, nothing sent, with a note
    local W, srv, plan = open()
    local D = rowsServer(srv)
    W.command('/menu plan defaults'); srv.frames(4)
    plan.say('/say !squad alliance fill')
    click(W, '##k4def1rm'); click(W, '##k4def1rm')
    for _ = 1, 3 do srv.frames(1, 1) end
    check(#D.got == 1, 'the first remove went, the second waits for its answer')
    W.line('squadpanel:al|0|other|0|pt1|pt2|pt3|105|c|1|o|4|0|0|-'); W.frame()
    D.release(W)
    local note = false
    for _ = 1, 6 do srv.frames(1, 1); note = note or W.text('Not sent: the plan in use or this list changed') ~= nil end
    check(#D.got == 1 and note, 'the held line is dropped: ' .. table.concat(D.got, ' ; '))
    W.close()
end
for _, lost in ipairs({ false, true }) do
    -- A: two rows added to a tactic, then the tactic deleted: the second add is dropped, the delete goes
    local W, srv, plan = open()
    local got, held = {}, {}
    srv.handle('^!squad plan tactic burn ', function(cmd)
        got[#got + 1] = cmd
        if cmd:find(' add ') then
            if not lost then held[#held + 1] = 'squadpanel:alok|tactic|1' end
            return {}
        end
        return { 'squadpanel:alok|tactic|0' }
    end)
    W.command('/menu plan tactics'); srv.frames(6)
    click(W, '##k4tacburn')
    plan.say('/say !squad alliance fill')
    click(W, '##k4tacburnadd'); click(W, '##k4tacburnadd')
    for _ = 1, 6 do srv.frames(1, 1) end
    W.clicks['##k4tacdelburn'] = true; W.frame(0.1); W.clicks['##k4tacdelburn'] = true; W.frame(0.1)
    for _ = 1, 4 do srv.frames(1, 1) end
    for _, l in ipairs(held) do W.line(l) end
    for _ = 1, 8 do srv.frames(1, 2) end
    local adds, del = 0, false
    for _, c in ipairs(got) do if c:find(' add ') then adds = adds + 1 end if c:find(' delete$') then del = true end end
    check(adds == 1 and del, (lost and 'a lost answer' or 'a slow answer') .. ': one add, the delete, the second add never sent: ' .. table.concat(got, ' ; '))
    W.close()
end

-- ======================================================================== A4: a tactic's text never dropped
section('A4: what a tactic is for fits the line for its name, and nothing typed is dropped silently')
do
    local W, srv, plan = open()
    local long = 'abcdefghijklmnop'
    srv.handle('^!squad plan ui$', function()
        local out = {}
        for _, l in ipairs(SI.answer('formed', '!squad plan ui')) do
            if l:find('alend|', 1, true) then out[#out + 1] = 'squadpanel:alt|' .. long .. '|0||0'; out[#out + 1] = 'squadpanel:alts|' .. long .. '|off|-' end
            out[#out + 1] = l
        end
        return out
    end)
    srv.handle('^!squad plan tactic ', function() return { 'squadpanel:alok|tactic|1' } end)
    W.command('/menu plan tactics'); srv.frames(4)
    click(W, '##k4tac' .. long); W.frame(0.2)
    W.inputs['##k4tacabout'] = string.rep('word ', 18); W.frame(0.2); W.inputs['##k4tacabout'] = nil
    W.frame(2); srv.frames(3)
    local line = nil
    for _, l in ipairs(W.sent) do if has(l, 'tactic ' .. long .. ' about') then line = l end end
    check(line ~= nil and #line <= 120, 'a 90-character text for a 16-letter tactic is sent, within 120 bytes: ' .. tostring(line and #line))
    check(W.text('Cut to') ~= nil or W.text('left') ~= nil, 'the box says how much fits (and what was cut)')
    W.close()
end

-- ======================================================================== A5, A6, A16: edits and their answers
section('A5: an edit whose line left the queue in this frame is not lost')
do
    local W, srv, plan = open()
    W.command('/menu plan members'); srv.frames(6)
    local K = plan.K
    plan.member('Mira', 'range', 'far')
    -- (the queue sends its line in this frame, before the sent-watch runs)
    for i = #K.S.queue, 1, -1 do if K.S.queue[i].key == 'member:Mira' then table.remove(K.S.queue, i) end end
    plan.member('Mira', 'attack', 'off')
    for i = #K.S.queue, 1, -1 do if K.S.queue[i].key == 'member:Mira' then table.remove(K.S.queue, i) end end
    W.frame(0.1)
    W.line('squadpanel:alok|member|1'); W.line('squadpanel:alok|member|1'); W.frame(0.1)
    check(not plan.sending('member', 'Mira', 'range') and not plan.sending('member', 'Mira', 'attack'),
          'both edits answered: neither shows "sending" any more')
    W.close()
end

section('A6: a refusal is matched to the row it names')
do
    local W, srv, plan = open()
    W.command('/menu plan defaults'); srv.frames(6)
    local K = plan.K
    plan.edit('default', 7, 'default:7', '/say !squad plan default set 7 pt2 to_wall', { value = 'wall' })
    plan.edit('default', 8, 'default:8', '/say !squad plan default set 8 hold_magic', { value = 'magic' })
    K.S.queue = {}; W.frame(0.1)
    W.line('squadpanel:alno|default|8|value|Row 8 cannot hold that.'); W.frame(0.1)
    check(not plan.sending('default', 8) and plan.sending('default', 7), 'alno naming row 8: row 8 back, row 7 still on its way')
    check(plan.refusal('default', 8) ~= nil, 'the reason kept for row 8')
    W.close()
end

section('A16: one member\'s partly refused edit leaves another member\'s edit pending')
do
    local W, srv, plan = open()
    W.command('/menu plan members'); srv.frames(6)
    local K = plan.K
    plan.member('Mira', 'range', 'far'); plan.member('Mira', 'job', 'RDM')
    plan.member('Koten', 'range', 'mid')
    K.S.queue = {}; W.frame(0.1)
    local mira = plan.data.members.byName.Mira
    W.line('squadpanel:alno|member|Mira|job|No town here.')
    W.line(string.format('squadpanel:almb|%d|%d|Mira|m|%d|o|WHM|75|BLM|37|s|3|0|0|0|j|-|A/M|-|-', mira.party, mira.place, mira.gid))
    W.line('squadpanel:alok|member|1'); W.frame(0.1)
    check(plan.sending('member', 'Koten', 'range'), 'Koten\'s edit is still on its way after Mira\'s answer')
    W.close()
end

-- ======================================================================== A7: polls
section('A7: polls')
do
    -- (a) the orders bar alone, the menu closed: at most one plan ask per 30 s
    local W, srv, plan = open()
    W.command('/menu plan members'); srv.frames(4)   -- (the plan read: formed)
    plan.setBarOpen(true); W.command('/menu'); srv.frames(2)
    local from = #W.sent
    for _ = 1, 24 do srv.frames(1, 2.5) end   -- (60 s)
    local n = 0
    for i = from + 1, #W.sent do if W.sent[i] == '/say !squad plan ui' then n = n + 1 end end
    check(not plan.K.S.open[1] and plan.data.plan and plan.data.plan.formed and n >= 1 and n <= 3, '(a) the menu closed, an alliance formed: ' .. n .. ' plan asks in 60 s')
    -- and once right after an order the bar sent
    from = #W.sent
    -- (the bar's own send: an order, then plan.barOrdered; the bar's window is not drawn in this stand-in while the menu is closed)
    plan.order('stop'); plan.barOrdered(); for _ = 1, 3 do srv.frames(1, 2.5) end
    n = 0
    for i = from + 1, #W.sent do if W.sent[i] == '/say !squad plan ui' then n = n + 1 end end
    check(said(W, '/say !p stop', from + 1) == 1 and n == 1, '(a) an order from the bar: the plan asked once after it: ' .. n)
    W.close()
    -- (b) the catalogue answer lost: asked again
    W, srv, plan = open()
    local first = true
    srv.handle('^!squad plan ui orders$', function() if first then first = false; return {} end return SI.answer('formed', '!squad plan ui orders') end)
    W.command('/menu plan defaults'); for _ = 1, 6 do srv.frames(1, 2.5) end
    check(said(W, 'ui orders') >= 2 and #plan.data.orders.list > 0, '(b) a lost catalogue answer is asked again: ' .. said(W, 'ui orders'))
    W.close()
    -- (c) another character: nothing of the last one's plan
    W, srv, plan = open()
    W.command('/menu plan members'); srv.frames(6)
    check(plan.data.plan ~= nil and #plan.data.members.list > 0, 'the plan read')
    W.who = { 'Othercharone', 2 }
    srv.handle('.', function() return {} end)
    W.frame(3); W.frame(3)
    check(plan.data.plan == nil and #plan.data.members.list == 0, '(c) another character logged in: the plan is forgotten')
    W.close()
end

-- ======================================================================== A8, A13, A14: whole answers
section('A8: a ui answer cut off (no alend) does not run on into the next')
do
    local W, srv, plan = open()
    W.command('/menu plan roles'); srv.frames(6)
    local before = #plan.data.roles
    W.line('squadpanel:al|1|tiamat|0|pt1|north|south|105|c|0|f|17|0|2|-')
    W.line('squadpanel:alr|tanks|Oriel,Koten')   -- (and no alend)
    for _, l in ipairs(SI.answer('formed', '!squad plan ui')) do W.line(l) end
    W.frame(0.1)
    check(#plan.data.roles == before, 'the turn orders once, not twice: ' .. #plan.data.roles .. ' (was ' .. before .. ')')
    W.close()
end

section('A13: a member taken out leaves Plan > Members with the next members answer')
do
    local W, srv, plan = open()
    W.command('/menu plan members'); srv.frames(6)
    -- Mira's setter answer marks her; then the server takes her out
    local mira = plan.data.members.byName.Mira
    W.line(string.format('squadpanel:almb|%d|%d|Mira|m|%d|o|WHM|75|BLM|37|s|3|0|0|0|j|-|A/M|-|-', mira.party, mira.place, mira.gid))
    W.line('squadpanel:alok|member|1')
    srv.state.members.Mira = nil
    for i, n in ipairs(srv.state.order) do if n == 'Mira' then table.remove(srv.state.order, i) end end
    plan.ask('/say !squad plan ui members'); srv.frames(3)
    check(plan.data.members.byName.Mira == nil, 'the members answer without Mira: her row is gone at once')
    W.close()
end

section('A14: a plan renamed from the list is listed once')
do
    local W, srv, plan = open()
    plan.ask('/say !squad plan ui plans'); srv.frames(3)
    local n = #plan.data.plans.list
    W.line('squadpanel:al|1|tiamat|0|pt1|north|south|105|c|0|f|17|0|2|-')
    W.line('squadpanel:alp|kirin|0|6|0|0|1765900000|0|0')   -- (the list form's answer: one row, no alpend)
    W.line('squadpanel:alok|plan|1')
    srv.handle('^!squad plan ui plans$', function()
        local out = {}
        for _, l in ipairs(SI.answer('formed', '!squad plan ui plans')) do out[#out + 1] = (l:gsub('alp|shared01|', 'alp|kirin|')) end
        return out
    end)
    plan.ask('/say !squad plan ui plans'); srv.frames(3)
    local kirin = 0
    for _, p in ipairs(plan.data.plans.list) do if p.name == 'kirin' then kirin = kirin + 1 end end
    check(kirin == 1 and #plan.data.plans.list == n, 'kirin once, the list as long as before: ' .. kirin .. ', ' .. #plan.data.plans.list)
    W.close()
end

-- ======================================================================== A9, A10: plan bar
section('A9: two renames are two edits')
do
    local W, srv, plan = open()
    plan.say('/say !squad alliance fill')
    plan.edit('plan', 'tiamat', 'plan:rename:tiamat', '/say !squad plan rename tia', { name = 'tia' })
    W.command('/menu plan members'); srv.frames(1, 0.1)
    local bar = package.loaded['squadplan']
    -- the list's rename of another plan, through the bar's own code path
    local B = nil
    for _, f in ipairs({ 'squadplan_bar' }) do B = dofile(HERE .. '/../../addons-src/servermenu/' .. f .. '.lua') end
    check(B ~= nil, 'the bar file')
    plan.edit('plan', 'shared01', 'plan:rename:shared01', '/say !squad plan rename shared01 kirin', { name = 'kirin' })
    check(queued(plan, 'plan rename tia') == 1 and queued(plan, 'plan rename shared01 kirin') == 1, 'both renames wait in the queue')
    -- and the bar's code uses one key per plan
    local src = assert(io.open(HERE .. '/../../addons-src/servermenu/squadplan_bar.lua', 'rb')):read('*a')
    check(not src:find("'plan:rename'", 1, true), 'squadplan_bar.lua has no shared key plan:rename')
    W.close()
end

section('A10: an import goes part by part behind the player\'s clicks, shows how far it is, and can be cancelled')
do
    local W, srv, plan = open()
    W.command('/menu plan'); srv.frames(4)
    W.clicks['##k2plan'] = true; W.frame(); srv.frames(2)
    W.inputs['##k2import'] = 'AP1' .. string.rep('a', 797); W.inputs['##k2importname'] = 'big'
    click(W, '##k2importgo'); W.inputs = {}
    srv.frames(2)
    plan.say('/say !squad alliance form')
    local at = #W.sent
    srv.frames(3)
    local form, before = nil, 0
    for i = at + 1, #W.sent do
        if has(W.sent[i], 'alliance form') and not form then form = i end
        if has(W.sent[i], 'code ') and not form then before = before + 1 end
    end
    check(form ~= nil and before <= 1, 'a click during an import goes ahead of the parts still to send (at most the one queued already): ' .. before)
    W.openCombos['##k2plan'] = true; W.frame(0.1)
    check(W.text('importing') ~= nil, 'the list says how far the import is')
    click(W, '##k2importcancel'); local n = said(W, 'code part')
    srv.frames(6)
    check(said(W, 'code part') == n and said(W, 'code end') == 0, 'Cancel: nothing more of the code is sent')
    W.close()
end

-- ======================================================================== A11: a guarded child
section('A11: a card that fails ends the Squad tab\'s list child')
do
    local W, srv, plan = open()
    W.command('/menu squad'); W.frame()
    plan.registerTab('Squad', nil)
    local S = package.loaded['squadplan']
    local sq = dofile(HERE .. '/../../addons-src/servermenu/squadplan_squad.lua')
    sq.init(S)
    local real = plan.K.X.grabCard
    plan.K.X.grabCard = function() error('a card failed') end
    local before = W.childEnds or 0
    local im = package.loaded['imgui']
    local began = 0
    local realBegin = im.BeginChild
    im.BeginChild = function(...) began = began + 1; return realBegin(...) end
    W.lax = true
    W.frame(0.1)
    plan.K.X.grabCard = real
    im.BeginChild = realBegin
    check(began == 0 or (W.childEnds or 0) - before >= began, 'every child begun is ended: ' .. began .. ' / ' .. ((W.childEnds or 0) - before))
    W.close()
end

-- ======================================================================== A12: per-frame cost
section('A12: the orders bar builds its entries and chips once per change')
do
    local W, srv, plan = open()
    plan.setBarOpen(true); srv.frames(6)
    local O = plan.orders
    check(O.buildEntries ~= nil and O.buildChips ~= nil, 'the builders are apart from the per-frame readers')
    if O.buildEntries then
        local n, real = 0, O.buildEntries
        O.buildEntries = function() n = n + 1; return real() end
        for _ = 1, 10 do W.frame(0.05) end
        check(n <= 1, 'ten frames with no new line: the entries built at most once: ' .. n)
        O.buildEntries = real
    end
    W.close()
end

-- ======================================================================== A15: the release's tabs
section('A15: /menu diagnostics and every release tab on the plans path')
do
    local W, srv, plan = open()
    W.command('/menu diagnostics'); W.frame()
    check(plan.K.S.tab == 'Diagnostics', '/menu diagnostics opens Diagnostics: ' .. tostring(plan.K.S.tab))
    W.command('/menu dualbox'); W.frame()
    check(plan.K.S.tab == 'Dualbox', '/menu dualbox')
    W.command('/menu auto'); W.frame()
    check(plan.K.S.tab == 'Auto', '/menu auto')
    W.command('/menu bots'); W.frame()
    check(plan.K.S.tab == 'Friends', '/menu bots: the Friends tab took its place')
    W.command('/menu squad'); W.frame()
    check(plan.K.S.tab == 'Squad', '/menu squad')
    W.close()
end

-- ======================================================================== C1, C2: the server's new fields
section('C1: where a member is (almb\'s last field), and Call for one at home')
do
    local W, srv, plan = open()
    srv.handle('^!squad plan ui members$', function()
        local out = {}
        for _, l in ipairs(SI.answer('formed', '!squad plan ui members')) do
            if l:find('^squadpanel:almb|') then
                local tail = (l:find('|Paku|', 1, true) and 'home') or (l:find('|Brakk|', 1, true) and 'cannot:in a Mog House')
                    or (l:find('|Sena|', 1, true) and 'wait-town') or 'out'
                l = l:gsub('|[^|]*$', '|' .. tail)
            end
            out[#out + 1] = l
        end
        return out
    end)
    W.command('/menu plan members'); srv.frames(6)
    check(W.text('at home') ~= nil and W.text('could not come: in a Mog House') ~= nil and W.text('waiting outside town') ~= nil,
          'the rows say where: at home, could not come, waiting outside town')
    check(W.button('Call##k3callPaku') ~= nil and W.button('Call##k3callBrakk') ~= nil and W.button('##k3callMira') == nil,  -- (formed: every party)
          'Call on a member at home or one that could not come, not on one out')
    click(W, '##k3callPaku'); srv.frames(2)
    check(said(W, '!squad alliance add Paku pt2') == 1, 'Call: !squad alliance add Paku pt2')
    W.close()
end

section('C2: the catalogue says which orders take off and which may be a Defaults row')
do
    local W, srv, plan = open()
    srv.handle('^!squad plan ui orders$', function()
        return { 'squadpanel:aldw|follow|Follow me|place|0|follow {v}|normal,close,far|1|-|1', 'squadpanel:aldw|side|Side of the enemy|side|0|side|-|0|1|1',
                 'squadpanel:aldw|hold|Hold|hold|0|hold {v}|all,melee,magic,off|0|-|1', 'squadpanel:aldw|kill|Set primary target|kill|0|kill it|-|0|0|0',
                 'squadpanel:aldw|spread|Spread out|spread|0|spread|-|0|1|1', 'squadpanel:alok|orders|5' }
    end)
    W.command('/menu plan defaults'); srv.frames(6)
    W.openCombo = '##k4def2what'; W.frame()
    local kill = false
    for _, l in ipairs(W.offered) do if has(l, 'Set primary target') then kill = true end end
    check(not kill, 'an order that may not be a Defaults row (row 0) is not offered there')
    W.openCombo = nil; W.frame()
    local rows = plan.rows
    local R = rows and rows.valuesOf or nil
    check(R ~= nil, 'the rows editor exports valuesOf')
    if R then
        local spread = R(plan.data.orders.byId.spread)
        local kill2 = R(plan.data.orders.byId.kill)
        check(#spread == 2 and #kill2 == 0, 'off 1: on / off; off 0: no values (' .. #spread .. ', ' .. #kill2 .. ')')
    end
    W.close()
end

-- ======================================================================== fix round 2
section('R2-1: a pushed members answer replaces the set (a row read since the last ask does not keep a member)')
do
    local W, srv, plan = open()
    W.command('/menu plan members'); srv.frames(6)
    local mira = plan.data.members.byName.Mira
    W.line(string.format('squadpanel:almb|%d|%d|Mira|m|%d|o|WHM|75|BLM|37|s|3|0|0|0|j|-|A/M|-|-|out', mira.party, mira.place, mira.gid))
    W.line('squadpanel:alok|member|1')
    -- the server's push after a take out: every row but Mira's, then alok|members (no ask by the menu)
    for _, l in ipairs(SI.answer('formed', '!squad plan ui members')) do if not l:find('|Mira|', 1, true) then W.line(l) end end
    W.frame(0.1)
    check(plan.data.members.byName.Mira == nil, 'the pushed answer without Mira: her row is gone')
    -- a single pushed row with no alok|members after it updates in place
    W.line(string.format('squadpanel:almb|%d|%d|Oriel|m|1|o|PLD|75|WAR|37|s|3|0|0|0|j|-|A/T|-|-|out', 1, 2))
    W.frame(0.1)
    check(plan.data.members.byName.Oriel.range == '3' and plan.data.members.byName.Koten ~= nil, 'a single row: updated in place, the others kept')
    W.close()
end

section('R2-2: a tactic delete answer drops only the tactic its own delete named')
do
    local W, srv, plan = open()
    W.command('/menu plan tactics'); srv.frames(6)
    -- (a) an edit of burn gets no answer; then air is deleted
    plan.edit('tactic', 'burn', 'tactic:burn:pin', '/say !squad plan tactic burn unpin', { pinned = false })
    plan.edit('tactic', 'air', 'tactic:air:delete', '/say !squad plan tactic air delete', {})
    plan.K.S.queue = {}; W.frame(0.1)
    W.line('squadpanel:alok|tactic|0'); W.frame(0.1)
    check(plan.data.tactics.byName.burn ~= nil, '(a) burn stays (its own edit got no answer)')
    -- (b) a delete typed in chat, with an edit of the menu's own in flight: nothing dropped by guess, the plan asked
    W.close()
    W, srv, plan = open()
    W.command('/menu plan tactics'); srv.frames(6)
    plan.edit('tactic', 'burn', 'tactic:burn:pin', '/say !squad plan tactic burn unpin', { pinned = false })
    plan.K.S.queue = {}; W.frame(0.1)
    local asks = said(W, '/say !squad plan ui')
    W.line('squadpanel:alok|tactic|0'); W.frame(0.1); srv.frames(2)
    check(plan.data.tactics.byName.burn ~= nil, '(b) a delete typed in chat: burn is not dropped')
    check(said(W, '/say !squad plan ui') > asks, '(b) the plan is asked again')
    W.close()
end

section('R2-3: each line of a split member edit owns its fields')
do
    local W, srv, plan = open()
    W.command('/menu plan members'); srv.frames(6)
    plan.say('/say !squad alliance fill')
    for _, fv in ipairs({ { 'range', 'melee' }, { 'attack', 'auto' }, { 'pos', 'withyou' }, { 'rest', '60' }, { 'wait', '10' },
                          { 'getup', 'call' }, { 'job', 'COR' }, { 'sub', 'NIN' }, { 'gambit', 'alliance' } }) do
        plan.member('Abigailfortunat', fv[1], fv[2])
    end
    plan.K.S.queue = {}; W.frame(0.1)
    W.line('squadpanel:alok|member|1'); W.frame(0.1)
    local second = 0
    for _, f in ipairs({ 'range', 'attack', 'pos', 'rest', 'wait', 'getup', 'job', 'sub', 'gambit' }) do
        if plan.sending('member', 'Abigailfortunat', f) then second = second + 1 end
    end
    check(second >= 1 and second <= 2, 'the first line\'s answer ends its own fields only (' .. second .. ' still on their way)')
    W.close()
end

section('R2-4 (R3-2): an alok after another member\'s row leaves this edit; one naming nobody ends the oldest')
do
    local W, srv, plan = open()
    W.command('/menu plan members'); srv.frames(6)
    plan.member('Mira', 'range', 'far')
    plan.K.S.queue = {}; W.frame(0.1)
    W.line('squadpanel:almb|1|2|Somebodyelse|m|77|o|WAR|75|-|0|s|0|0|0|0|j|-|A/M|-|-|out')
    W.line('squadpanel:alok|member|1'); W.frame(0.1)
    -- (fix round 3: an answer that names a member with nothing in flight ends no other member's edit)
    check(plan.sending('member', 'Mira', 'range'), 'an answer for another member leaves Mira\'s edit waiting')
    W.line('squadpanel:alok|member|1'); W.frame(0.1)
    check(not plan.sending('member', 'Mira', 'range'), 'an answer that names no member ends the oldest: Mira\'s')
    W.close()
end

section('R2-5: a change of character stops an import and clears the plans path\'s queue')
do
    local W, srv, plan = open()
    W.command('/menu plan'); srv.frames(4)
    W.clicks['##k2plan'] = true; W.frame(); srv.frames(2)
    W.inputs['##k2import'] = 'AP1' .. string.rep('a', 797); W.inputs['##k2importname'] = 'big'
    click(W, '##k2importgo'); W.inputs = {}
    srv.frames(2)
    plan.say('/say !squad alliance form')
    W.who = { 'Othercharone', 2 }
    W.frame(3); W.frame(3)
    local n = said(W, 'code ')
    srv.frames(8)
    check(said(W, 'code ') == n, 'nothing more of the import is sent for the other character')
    check(queued(plan, 'alliance form') == 0 and said(W, 'alliance form') == 0, 'the last character\'s queued command is dropped')
    W.close()
end

section('R2-6: a lost edit refreshes what it touched; the catalogue asks back off')
do
    local W, srv, plan = open()
    plan.setBarOpen(true); W.command('/menu plan members'); srv.frames(6)
    local v = plan.version
    plan.edit('inforce', 'pt2:hold', 'inforce:pt2:hold', '/say !squad plan inforce off pt2 hold', { gone = true })
    plan.K.S.queue = {}; W.frame(0.1)
    local asks = said(W, '/say !squad plan ui')
    srv.handle('^!squad plan ui$', function() return {} end)
    for _ = 1, 8 do W.frame(2.5) end
    check(plan.version > v and not plan.sending('inforce', 'pt2:hold'), 'the edit lost: its chip comes back (the store drawn again)')
    srv.step()
    check(said(W, '/say !squad plan ui') > asks, 'and the plan is asked once')
    W.close()
    W, srv, plan = open()
    srv.handle('^!squad plan ui orders$', function() return { 'squadpanel:alok|orders|0' } end)
    W.command('/menu plan defaults')
    for _ = 1, 40 do srv.frames(1, 2.5) end   -- (100 s)
    local n = said(W, 'ui orders')
    check(n >= 3 and n <= 5, 'an empty catalogue: asked again a few times, then no more: ' .. n)
    check(W.text('The orders did not load') ~= nil, 'the part says so in one line')
    W.close()
end

section('1.83p: on Plan > Members the window has the minimum of the other tabs (R2-7 had a wider one)')
do
    local W, srv, plan = open()
    package.loaded['imgui'].SetNextWindowSizeConstraints = function(lo, hi) if hi[1] >= 1000 then W.minSize = lo end end   -- (1.83a: not a pop-out's)
    W.command('/menu plan members'); srv.frames(2)
    check(W.minSize and W.minSize[1] == 640, 'the minimum width on Members: ' .. tostring(W.minSize and W.minSize[1]))
    W.close()
end

-- ======================================================================== fix round 3
section('R3-1: a single row with no alok after it is never counted into the next full answer (almbs opens one)')
do
    local W, srv, plan = open()
    W.command('/menu plan members'); srv.frames(6)
    local mira = plan.data.members.byName.Mira
    -- a refused setter answer (alno, then her row, no alok), then the server's pushed full answer without her
    W.line('squadpanel:alno|member|Mira|job|cannot')
    W.line(string.format('squadpanel:almb|%d|%d|Mira|m|%d|o|WHM|75|BLM|37|s|3|0|0|0|j|-|A/M|-|-|out', mira.party, mira.place, mira.gid))
    W.frame(0.1)
    for _, l in ipairs(SI.answer('formed', '!squad plan ui members')) do if not l:find('|Mira|', 1, true) then W.line(l) end end
    W.line('squadpanel:al|1|x|0|a|b|c|100|-|0|f|6|6|0|-'); W.line('squadpanel:alok|lineup|1')
    W.frame(0.1)
    check(plan.data.members.byName.Mira == nil, 'a refused edit of Mira, then the pushed answer without her: her row is gone')
    W.close()
    W, srv, plan = open()
    W.command('/menu plan members'); srv.frames(6)
    mira = plan.data.members.byName.Mira
    -- the after-fight job push: one row, no alok
    W.line(string.format('squadpanel:almb|%d|%d|Mira|m|%d|o|BLM|75|WHM|37|s|3|0|0|0|j|-|A/M|-|-|out', mira.party, mira.place, mira.gid))
    W.frame(0.5)
    check(plan.data.members.byName.Mira.job == 'BLM', 'the single row updates in place')
    for _, l in ipairs(SI.answer('formed', '!squad plan ui members')) do if not l:find('|Mira|', 1, true) then W.line(l) end end
    W.frame(0.1)
    check(plan.data.members.byName.Mira == nil, 'the after-fight push, then the pushed answer without her: gone')
    -- an answer cut off (almbs, some rows, no alok) is thrown away at the next almbs, never merged
    W.line('squadpanel:almbs|17'); W.line(string.format('squadpanel:almb|%d|%d|Mira|m|%d|o|BLM|75|WHM|37|s|3|0|0|0|j|-|A/M|-|-|out', mira.party, mira.place, mira.gid))
    for _, l in ipairs(SI.answer('formed', '!squad plan ui members')) do if not l:find('|Mira|', 1, true) then W.line(l) end end
    W.frame(0.1)
    check(plan.data.members.byName.Mira == nil, 'a cut-off answer\'s rows are not merged into the next one')
    W.close()
end

section('R3-2: an answer naming a member with no edit in flight ends no other member\'s edit')
do
    local W, srv, plan = open()
    W.command('/menu plan members'); srv.frames(6)
    plan.member('Mira', 'range', 'far'); plan.member('Koten', 'range', 'mid'); plan.member('Paku', 'range', 'near')
    plan.K.S.queue = {}; W.frame(0.1)
    -- (a member edit typed in chat for Oriel: its row, then alok)
    W.line('squadpanel:almb|1|2|Oriel|m|1|o|PLD|75|WAR|37|s|3|0|0|0|j|-|A/T|-|-|out'); W.line('squadpanel:alok|member|1')
    W.line('squadpanel:alno|member|Oriel|range|refused'); W.frame(0.1)
    check(plan.sending('member', 'Mira', 'range') and plan.sending('member', 'Koten', 'range') and plan.sending('member', 'Paku', 'range'),
          'answers for Oriel leave Mira\'s, Koten\'s and Paku\'s edits waiting')
    W.line('squadpanel:alno|member|Koten|range|refused'); W.frame(0.1)
    check(not plan.sending('member', 'Koten', 'range') and plan.sending('member', 'Paku', 'range'), 'a refusal for Koten ends Koten\'s only')
    W.close()
end

section('R3-3: a new second line keeps the fields of the second line still waiting')
do
    local W, srv, plan = open()
    W.command('/menu plan members'); srv.frames(6)
    local K = plan.K
    plan.say('/say !squad alliance fill')
    local nine = { { 'range', 'melee' }, { 'attack', 'auto' }, { 'pos', 'withyou' }, { 'rest', '60' }, { 'wait', '10' },
                   { 'getup', 'call' }, { 'job', 'COR' }, { 'sub', 'NIN' }, { 'gambit', 'alliance' } }
    for _, fv in ipairs(nine) do plan.member('Abigailfortunat', fv[1], fv[2]) end
    -- the first line leaves the queue, the second waits
    for i = #K.S.queue, 1, -1 do if K.S.queue[i].key == 'member:Abigailfortunat' then table.remove(K.S.queue, i) end end
    local burst = { { 'range', 'far' }, { 'attack', 'on' }, { 'pos', 'front' }, { 'rest', '20' }, { 'wait', '2' }, { 'getup', 'safe' },
                    { 'job', 'THF' }, { 'sub', 'WAR' } }
    for _, fv in ipairs(burst) do plan.member('Abigailfortunat', fv[1], fv[2]) end
    local all = ''
    for _, q in ipairs(K.S.queue) do if has(q.command, 'plan member Abigailfortunat') then all = all .. ' ' .. q.command end end
    check(has(all, 'gambit=alliance'), 'the waiting second line\'s gambit=alliance is still sent: ' .. all)
    W.close()
end

section('R3-4: a text-only cell shows one tooltip')
do
    local W, srv, plan = open()
    srv.handle('^!squad plan ui members$', function()
        local out = {}
        for _, l in ipairs(SI.answer('formed', '!squad plan ui members')) do
            if l:find('|Quill|', 1, true) then l = l:gsub('|[^|]*$', '|home') end
            out[#out + 1] = l
        end
        return out
    end)
    W.command('/menu plan members'); srv.frames(6)
    W.hover = true; W.frame(); W.hover = false
    local gambitTip = false
    for _, t in ipairs(W.tips) do if has(t, 'gambit Quill') or has(t, 'member Quill gambit') then gambitTip = true end end
    check(not gambitTip, 'a bot player not out: no gambit tooltip under the text cell')
    W.close()
end

section('R3-5: the bar\'s Orders pop-up asks for a missing catalogue')
do
    local W, srv, plan = open()
    srv.handle('^!squad plan ui orders$', function() return { 'squadpanel:alok|orders|0' } end)
    plan.setBarOpen(true)
    for _ = 1, 40 do srv.frames(1, 2.5) end   -- (the back-off gives up)
    local n = said(W, 'ui orders')
    W.clicks['##k2orders'] = true; W.frame(0.2); srv.frames(2)
    check(said(W, 'ui orders') == n + 1, 'Orders v: the catalogue asked once more')
    W.close()
end

io.write(string.format('\npassed %d, failed %d\n', passed, failed))
if failed > 0 then os.exit(1) end
