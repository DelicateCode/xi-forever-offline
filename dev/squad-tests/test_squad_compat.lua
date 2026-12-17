-- The Squads menu across versions (alliances, 2026-12-14): one kit's real servermenu.lua (and squadally.lua, panel_feed.lua
-- when that kit has them) is fed the lines one server version really says (compat_server_lines.lua made them from that
-- server's squad.lua and alliance_plans.lua), in the stand-in Ashita / ImGui of test_squad_menu_ui.lua.
-- dev/squad-tests/run_compat.py runs it for every pairing.
--   luajit test_squad_compat.lua <kit>/addons-src/servermenu <panel lines file> [<plan lines file> | -]
-- Checks: no error; every squadpanel: line is kept out of the chat log; a menu that does not know the alliance lines shows
-- nothing of them; a server without alliance1 / alliance2 gets no Alliance tab, no Raid bar and no alliance command; the
-- Bots tab's botpt line does not disturb a menu that does not know it.
local HERE = (arg and arg[0] and arg[0]:match('^(.*)[/\\][^/\\]*$')) or (debug.getinfo(1, 'S').source:match('^@(.*)[/\\][^/\\]*$')) or '.'
local KIT, PANEL, PLAN = arg[1], arg[2], arg[3]
assert(KIT and PANEL, 'usage: test_squad_compat.lua <kit servermenu folder> <panel lines file> [<plan lines file> | -]')
local function readLines(p)
    local out = {}
    if p == nil or p == '-' then return out end
    local f = assert(io.open(p, 'rb'), 'cannot read ' .. p)
    for l in f:read('*a'):gsub('\r\n', '\n'):gmatch('[^\n]+') do out[#out + 1] = l end
    f:close()
    return out
end
local function exists(p) local f = io.open(p, 'rb'); if f then f:close() end return f ~= nil end
local panelLines, planLines = readLines(PANEL), readLines(PLAN)
local libFile = HERE .. '/test_squad_menu_ui.lua'
if not exists(libFile) then HERE = 'dev/squad-tests'; libFile = HERE .. '/test_squad_menu_ui.lua' end
rawset(_G, 'SQUAD_MENU_UI_LIB', true)
local args = arg; arg = { [0] = libFile }
local LIB = assert(loadfile(libFile))()
arg = args
-- the kit's own modules (xifo_ui, panel_feed, squadally, squadkeep) come from the menu's folder, as the menu finds them itself
-- (not through package.path: the stand-in Ashita keeps one handler per event, and squadkeep.lua found by require would
-- take the menu's text_in)
for _, m in ipairs({ 'xifo_ui', 'panel_feed', 'squadally', 'squadkeep' }) do package.loaded[m] = nil end

local passed, failed = 0, 0
local function check(c, label) if c then passed = passed + 1 else failed = failed + 1 io.write('FAIL: ', label, '\n') end end
local function note(l) io.write('  note: ', l, '\n') end
local function section(n) io.write('\n== ', n, '\n') end
local function has(text, needle) return tostring(text):find(needle, 1, true) ~= nil end
local panelText = table.concat(panelLines, '\n')
-- (servermenu 1.86 reads the words on a cap4 line too: there the first word follows the bar, "cap4|alliance1,alliance2")
local serverAlly = panelText:find('[,|]alliance1') ~= nil and panelText:find('[,|]alliance2') ~= nil and #planLines > 0
local kitSrc = assert(io.open(KIT .. '/servermenu.lua', 'rb')):read('*a')
local kitAlly = has(kitSrc, 'alliance1')
-- (servermenu 1.82b) the new menu is drawn only with the server's plans1 word; alliance1-7 alone draw the release's menu
local serverPlans = panelText:find('[,|]plans1') ~= nil
local kitPlans = has(kitSrc, 'plans1')
io.write(string.format('menu %s (alliance lines: %s), server lines %s (alliance: %s)\n', KIT, tostring(kitAlly), PANEL, tostring(serverAlly)))

local errors = {}
local function safe(label, fn, ...)
    local ok, err = pcall(fn, ...)
    if not ok then errors[#errors + 1] = label .. ': ' .. tostring(err) end
    return ok
end
local W
local function frame(dt) safe('frame', W.frame, dt) end
local function frames(n, dt) for _ = 1, n do frame(dt or 2.5) end end
local hidden, shownLines = 0, {}
local function feed(lines)
    for _, l in ipairs(lines) do
        local e = { message = l, message_modified = l, mode = 121, blocked = false }
        safe('line ' .. l:sub(1, 30), W.handlers.text_in, e)
        if e.blocked then hidden = hidden + 1 else shownLines[#shownLines + 1] = l end
    end
end
local function drawn(needle)
    for _, e in ipairs(W.texts) do if has(e.text, needle) then return e.text end end
    for _, b in ipairs(W.buttons) do if has(b, needle) then return b end end
    for _, t in ipairs(W.tips) do if has(t, needle) then return t end end
end
local function sentLike(pat) local out = {} for _, s in ipairs(W.sent) do if s:find(pat) then out[#out + 1] = s end end return out end
local function printedErrors()
    local out = {}
    for _, p in ipairs(W.prints) do if p:lower():find('error') or p:find('traceback') or p:find('attempt to') then out[#out + 1] = p end end
    return out
end

W = LIB.world({ file = KIT .. '/servermenu.lua' })
section('the panel answer')
safe('open', W.command, '/menu squad'); frame()
feed(panelLines); frames(3)
check(#errors == 0, 'the panel answer is read without an error: ' .. table.concat(errors, ' | '))
check(#shownLines == 0, 'every panel line is kept out of the chat: ' .. table.concat(shownLines, ' | '))
check(drawn('Mira') ~= nil and drawn('Koten') ~= nil, 'both squad mates are shown')
-- each card's Settings open (Range, Position ...): the alliance server may say a position of its own (front 5, away 112)
W.clicks['##more1'], W.clicks['##more2'] = true, true; frames(2, 0.05)
check(#errors == 0, 'the cards\' Settings draw: ' .. table.concat(errors, ' | '))
if has(panelText, 'pos|1|5') then
    note('positions said: front and away 12; Position shows ' .. tostring(W.combos['##position1']) .. ' / ' .. tostring(W.combos['##position2']))
end

section('the tabs')
for _, tab in ipairs({ 'squad', 'bots', 'alliance', 'squad' }) do
    safe('/menu ' .. tab, W.command, '/menu ' .. tab); frames(4)
end
check(#errors == 0, 'every tab draws: ' .. table.concat(errors, ' | '))
local allyTab = W.button('##tabAlliance')
if serverPlans and kitPlans then
    check(W.button('##tabPlan') ~= nil and allyTab == nil, 'a plans menu on a plans server offers the Plan tab (no Alliance tab)')
elseif serverAlly and kitAlly and not kitPlans then
    check(allyTab ~= nil or #sentLike('plan ui') > 0, 'an alliance menu (before 1.82b) on the alliance server offers the Alliance tab')
else
    check(allyTab == nil and W.button('##tabPlan') == nil, 'no Alliance tab, no Plan tab')
    check(W.wins['Raid bar###sm_raidbar'] == nil and W.button('##raidholdmelee') == nil, 'no Raid bar')
end

section('the alliance lines')
local before = #W.sent
if #planLines > 0 then
    hidden, shownLines = 0, {}
    safe('/menu alliance', W.command, '/menu alliance'); frame()
    feed(planLines); frames(4)
    safe('/menu squad', W.command, '/menu squad'); frames(4)
    check(#errors == 0, 'the alliance lines (' .. #planLines .. ') are read without an error: ' .. table.concat(errors, ' | '))
    check(#shownLines == 0, 'none reaches the chat log: ' .. table.concat(shownLines, ' | '))
    if not kitAlly then
        for _, word in ipairs({ 'Korrigan', 'Fafnir', 'tiamat', 'alst', 'alrl', 'squadpanel' }) do
            check(drawn(word) == nil, 'nothing of the alliance lines is drawn by a menu that does not know them: ' .. word .. ' ' .. tostring((drawn(word))))
        end
    end
else
    note('this server says no alliance lines')
end
-- the Bots tab's answer (bots.lua !bots party panel; the alliance server says botpt before a bot of party 2 or 3)
hidden, shownLines = 0, {}
safe('/menu bots', W.command, '/menu bots'); frame()
feed({ 'squadpanel:botopt|Paku|0|0', 'squadpanel:botp|Paku|BLM|75|WHM|37|0|', 'squadpanel:botend|1' }); frames(3)
check(#errors == 0 and #shownLines == 0, 'the Bots tab\'s answer is read and kept out of the chat: ' .. table.concat(errors, ' | ') .. table.concat(shownLines, ' | '))
check(drawn('Paku') ~= nil, 'the Bots tab shows the bot')
frames(30, 3)
local new = {}
for i = 1, #W.sent do
    local s = W.sent[i]
    if s:find('!squad plan') or s:find('!squad call') or s:find('^/p ') or s:find('alliance') or s:find('!squad form') then new[#new + 1] = s end
end
if not serverAlly or (kitPlans and not serverPlans) then
    check(#new == 0, 'nothing alliance is sent to a server without alliances (1.82b: or without plans1): ' .. table.concat(new, ' | '))
    check(#sentLike(' k%d+$') == 0 or has(panelText, ',paneldiff'), 'no short-answer question to a server without paneldiff')
end
note(#W.sent .. ' commands sent in all; alliance ones: ' .. #new)
check(#printedErrors() == 0, 'no error printed: ' .. table.concat(printedErrors(), ' | '))
check(W.begins == W.ends, 'ImGui windows balanced')
W.close()
failed = failed + STRICT_DONE()   -- (servermenu 1.88) what the strict ImGui watcher found (imstrict.lua)
io.write(string.format('\n%d passed, %d failed\n', passed, failed))
if failed > 0 then os.exit(1) end
