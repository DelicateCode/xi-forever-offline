-- The plans menu's widths (servermenu 1.83p): one minimum for every tab, at which nothing of any tab is cut off; a tab change never
-- changes the window; the size limits are never the wrong way round (the window at Size 100 that grew past the screen and
-- flickered); every control of a table ends inside its cell, at Size 80, 100 and 130 % and with a font 15 % wider than usual; what
-- gives first in a narrow Members row. SIMULATION: the real servermenu.lua and squadplan*.lua with the stand-ins of
-- test_squad_menu_ui.lua, here with a window that clamps its size as ImGui does. Not a gameplay test.
--   luajit test_squad_plan_width.lua [<server root>]       (from this folder; with a server root the lines are the real server's:
--   plan_real_server.lua, else the stand-in's, a server of before round 3)
local HERE = (arg and arg[0] and arg[0]:match('^(.*)[/\\][^/\\]*$')) or '.'
rawset(_G, 'SQUAD_MENU_UI_LIB', true)
local SERVER = arg and arg[1]
local args = arg; arg = { [0] = HERE .. '/test_squad_menu_ui.lua' }
local LIB = assert(loadfile(HERE .. '/test_squad_menu_ui.lua'))()
arg = args
local SI = dofile(HERE .. '/plan_standin.lua')
local RS = SERVER and dofile(HERE .. '/plan_real_server.lua') or nil
local passed, failed = 0, 0
local function check(c, label) if c then passed = passed + 1 else failed = failed + 1 io.write('FAIL: ', label, '\n') end end
local function section(n) io.write('\n== ', n, '\n') end
local function has(text, needle) return tostring(text):find(needle, 1, true) ~= nil end

-- a world whose menu window keeps a size of its own and clamps it as ImGui's CalcWindowSizeAfterConstraint does
-- opts = { size = the Size setting (1 = 100 %), screen = { w, h }, win = { w, h } in pixels, text = how much wider the font }
local function open(scenario, opts)
    opts = opts or {}
    -- opts.font = { size = px, char = px of one letter }: the font of the owner's game (measured on his screenshot of 2026-12-17: at
    -- Size 100 % a letter is 9 px wide, px() is 1.43, so the font is 18.6 px)
    local us = opts.size or 1
    local base = opts.font and opts.font.size or 13
    local scale = math.max(1, base / 13) * us   -- (what px() makes of 1)
    if opts.font then opts.text = opts.font.char / 7 end
    local W = LIB.world({ cfg = string.format('scale=%s\n', tostring(us)) })
    W.scale, W.textMul = us, opts.text
    local im = package.loaded['imgui']
    local screen = opts.screen or { 1920, 1080 }
    W.win = opts.win or { math.floor(640 * scale + 0.5), math.floor(600 * scale + 0.5) }
    W.limits, W.bad = {}, {}
    -- (outside a window the font is the usual one; inside, the menu has pushed the scaled one)
    im.GetFontSize = function() return base * ((#W.fontPushes > W.fontPops) and us or 1) end
    im.GetIO = function() return { DisplaySize = { x = screen[1], y = screen[2] } } end
    local pending
    im.SetNextWindowSizeConstraints = function(lo, hi)
        pending = { lo, hi }
        if lo[1] > hi[1] or lo[2] > hi[2] then W.bad[#W.bad + 1] = string.format('min %d x %d, max %d x %d', lo[1], lo[2], hi[1], hi[2]) end
        if lo[1] > screen[1] or lo[2] > screen[2] then W.bad[#W.bad + 1] = string.format('min %d x %d on a screen of %d x %d', lo[1], lo[2], screen[1], screen[2]) end
    end
    local begin = im.Begin
    im.Begin = function(title, ...)
        if title:find('###sm_menu', 1, true) then
            local function clamp(v, lo, hi) if v < lo then return lo elseif v > hi then return hi end return v end
            if pending then W.win = { clamp(W.win[1], pending[1][1], pending[2][1]), clamp(W.win[2], pending[1][2], pending[2][2]) } end
            W.width = W.win[1] / us
        end
        pending = nil
        return begin(title, ...)
    end
    im.GetWindowSize = function() return W.win[1], W.win[2] end
    W.command('/menu squad'); W.frame()
    local srv = RS and RS.attach(W, SERVER, scenario) or SI.attach(W, scenario)
    srv.frames(4)
    return W, srv, package.loaded['squadplan']
end

local PARTS = { 'members', 'defaults', 'tactics', 'marks', 'roles', 'camp', 'orders' }
local TABS = { 'squad', 'friends', 'dualbox', 'auto' }
-- every tab and part, each tactic opened, a friend chosen; look(where) after each
local function walk(W, srv, plan, look)
    for _, part in ipairs(PARTS) do
        W.command('/menu plan ' .. part); srv.frames(5); look('Plan > ' .. part)
        if part == 'tactics' then for _, t in ipairs(plan.data.tactics.list) do W.click('##k4tac' .. t.name, 1); srv.frames(2); look('Plan > tactics, ' .. t.name) end end
    end
    for _, t in ipairs(TABS) do W.command('/menu ' .. t); srv.frames(5); look(t) end
    W.command('/menu friends'); srv.frames(3)
    local first = plan.data.friends.list[1]
    if first then W.pick = first.name; W.frame(); W.pick = nil; W.frame(); look('friends, one chosen') end
    for i = 2, 3 do W.click('##frlist' .. i, 1); srv.frames(2); look('friends, list ' .. i) end
    W.command('/menu squad'); W.click('##options', 1); W.frame(); look('Options')
end

section('at the minimum width nothing of any tab is cut off')
for _, us in ipairs({ 0.8, 1, 1.3 }) do
    local all = {}
    for _, st in ipairs({ 'party', 'lined', 'formed' }) do
        local W, srv, plan = open(st, { size = us })
        check(W.win[1] == math.floor(plan.MIN_W * us + 0.5), string.format('Size %d %%: the window stands at its minimum, %d', us * 100, W.win[1]))
        walk(W, srv, plan, function(where) for _, o in ipairs(W.over) do all[where .. ': ' .. o] = true end end)
        W.close()
    end
    local l = {}; for k in pairs(all) do l[#l + 1] = k end; table.sort(l)
    check(#l == 0, string.format('Size %d %%: %d cut off: %s', us * 100, #l, table.concat(l, ' | ')))
end

section('every control of a table ends inside its cell (Size 80, 100, 130 %, the usual font and one 15 % wider; narrow and wide)')
for _, us in ipairs({ 0.8, 1, 1.3 }) do
    for _, text in ipairs({ 1, 1.15 }) do
        for _, width in ipairs({ 640, 860, 1200 }) do
            local all, short = {}, {}
            for _, st in ipairs({ 'party', 'lined', 'formed' }) do
                local W, srv, plan = open(st, { size = us, text = text, win = { math.floor(width * us), math.floor(600 * us) }, screen = { 2560, 1440 } })
                W.cellOver = {}
                walk(W, srv, plan, function(where)
                    for _, o in ipairs(W.cellOver) do all[where .. ': ' .. o] = true end
                    W.cellOver = {}
                    -- and no button of the plans tables is narrower than its label
                    for label, size in pairs(W.sizes) do
                        local shown = label:gsub('##.*$', '')
                        if label:find('##k3', 1, true) or label:find('##sq', 1, true) or label:find('##fr', 1, true) or label:find('##k4', 1, true) then
                            if #shown * 7 * us * text > size[1] + 0.5 then short[label] = true end
                        end
                    end
                end)
                W.close()
            end
            local l = {}; for k in pairs(all) do l[#l + 1] = k end; for k in pairs(short) do l[#l + 1] = 'label cut: ' .. k end; table.sort(l)
            check(#l == 0, string.format('Size %d %%, font x%.2f, %d wide: %d: %s', us * 100, text, width, #l, table.concat(l, ' | '):sub(1, 900)))
        end
    end
end

section('the owner\'s screen (1918 x 1075, his font) at Size 85, 100 and 105 %: nothing is cut off, nothing lies under its neighbour')
do
    local FONT = { size = 18.6, char = 9 }
    for _, us in ipairs({ 0.85, 1, 1.05 }) do
        for _, width in ipairs({ false, 1200, 1900 }) do
            local all = {}
            for _, st in ipairs({ 'party', 'lined', 'formed' }) do
                local W, srv, plan = open(st, { size = us, font = FONT, screen = { 1918, 1075 }, win = width and { width, 900 } or nil })
                W.cellOver = {}
                walk(W, srv, plan, function(where)
                    for _, o in ipairs(W.cellOver) do all[where .. ': ' .. o] = true end
                    for _, o in ipairs(W.over) do all[where .. ', past the edge: ' .. o] = true end
                    W.cellOver = {}
                end)
                if us == 1 and width == 1900 and st == 'formed' then
                    W.command('/menu plan members'); srv.frames(4)
                    local t, l, sum = W.tables['##k3members'], {}, 0
                    for i, c in ipairs(t.cols) do l[#l + 1] = (c.label ~= '' and c.label or 'Remove') .. ' ' .. c.w end
                    io.write('  Members at 100 % on his screen, 1900 wide: ', table.concat(l, ', '), '\n')
                    io.write(string.format('  the whole row: %d px of window\n', math.ceil(plan.members.needW * 18.6 / 13)))
                    plan.setBarOpen(true); srv.frames(3)
                    for _, m in ipairs(plan.K.S.mates) do m.out = true end
                    for _, c in ipairs({ { on = false, puller = 0 }, { on = true, pulls = 3, puller = 0, state = 'fighting' }, { on = true, pulls = 3, puller = 0, state = 'idle', wait = true } }) do
                        plan.K.S.camp, plan.K.X.campWait = c, c.wait and 'waiting for MP' or nil; W.frame()
                        local rows, cur = {}, nil
                        for _, e in ipairs(W.at) do if e.x == 0 then cur = { e.label, 0 }; rows[#rows + 1] = cur end if cur then cur[2] = math.max(cur[2], e.x + e.w) end end
                        local out = {}
                        for _, r in ipairs(rows) do if r[1] == 'For' or r[1] == '##k2orders' or r[1] == 'Tactics' or r[1] == 'Camp' then
                            check(r[1] ~= 'Camp' or math.ceil(r[2]) + 16 <= 660, 'the Camp row on his screen: 660 px at most')
                             out[#out + 1] = r[1]:gsub('#', '') .. ' ' .. math.ceil(r[2]) + 16 end end
                        io.write('  the orders bar, camp ', c.on and 'on' or 'off', ': ', table.concat(out, ', '), '\n')
                    end
                end
                W.close()
            end
            local l = {}; for k in pairs(all) do l[#l + 1] = k end; table.sort(l)
            check(#l == 0, string.format('his screen, Size %d %%, %s wide: %d: %s', us * 100, tostring(width or 'the least'), #l, table.concat(l, ' | '):sub(1, 900)))
        end
    end
end

section('the value column of the Defaults holds the new values in his font (round 3)')
do
    local W, srv, plan = open('party', { font = { size = 18.6, char = 9 }, screen = { 1918, 1075 } })
    for _, l in ipairs({ 'With me, or if attacked', 'On my order', 'Act normally' }) do
        local need = plan.style.comboNeed({ l })
        check(need <= plan.rows.R.ROW_W.value, l .. ': ' .. math.ceil(need) .. ' of ' .. plan.rows.R.ROW_W.value)
    end
    -- (1.87) and round 4's, as its server has them
    plan.data.noPos = true
    local R = plan.rows.R
    local labels = { R.valueLabel({ id = 'tankpos' }, 'front'), 'close together' }
    for _, v in pairs(R.MEMBER_LABELS4.pos) do labels[#labels + 1] = v end
    for _, j in ipairs({ 'RNG', 'WHM', 'WAR' }) do labels[#labels + 1] = R.jobDefault('attack', j) end
    for _, l in ipairs(labels) do
        local need = plan.style.comboNeed({ l })
        check(need <= R.ROW_W.value, l .. ': ' .. math.ceil(need) .. ' of ' .. R.ROW_W.value)
    end
    W.close()
end

section('a tab change never changes the window, and its limits are never the wrong way round')
for _, us in ipairs({ 0.8, 0.9, 1, 1.1, 1.25, 1.5 }) do
    for _, screen in ipairs({ { 1280, 720 }, { 1920, 1080 } }) do
        for _, win in ipairs({ { 300, 300 }, { 900, 600 }, { 2600, 1500 } }) do
            local W, srv, plan = open('formed', { size = us, screen = screen, win = { win[1], win[2] } })
            local w, h = W.win[1], W.win[2]
            local moved = {}
            walk(W, srv, plan, function(where) if W.win[1] ~= w or W.win[2] ~= h then moved[#moved + 1] = string.format('%s: %d x %d', where, W.win[1], W.win[2]) end end)
            W.command('/menu plan members')
            for _ = 1, 10 do W.frame(); if W.win[1] ~= w then moved[#moved + 1] = 'ten frames on Members: ' .. W.win[1] end end
            check(#moved == 0 and #W.bad == 0 and w <= screen[1] and h <= screen[2], string.format('Size %d %%, screen %d, saved %d: %d x %d; moved: %s; limits: %s',
                us * 100, screen[1], win[1], w, h, table.concat(moved, ', '):sub(1, 300), table.concat(W.bad, ', '):sub(1, 300)))
            W.close()
        end
    end
end

section('a window saved past the screen comes back inside it, once')
do
    local W, srv = open('formed', { screen = { 1280, 720 }, win = { 2600, 900 } })
    local im = package.loaded['imgui']
    local sets = {}
    local real = im.SetNextWindowPos
    im.SetNextWindowPos = function(p, cond, ...) if cond == 1 then sets[#sets + 1] = { p[1], p[2] } end return real(p, cond, ...) end
    W.command('/menu squad'); W.frame(); W.command('/menu squad')
    if not W.wins['Squads - XI: Forever Offline###sm_menu'] then W.command('/menu') end
    for title in pairs(W.wins) do if has(title, '###sm_menu') then W.winPos[title] = { 217, 136 } end end
    W.command('/menu scale 1.1'); srv.frames(6)
    local back = sets[#sets]
    check(W.win[1] <= 1280 and back ~= nil and back[1] >= 0 and back[1] + W.win[1] <= 1280 and back[2] + W.win[2] <= 720, 'all of it is on the screen: ' .. W.win[1] .. ' wide at ' .. tostring(back and back[1]))
    local n = #sets
    srv.frames(6)
    check(#sets == n, 'not moved again while it is open (the player may push it past the edge)')
    W.close()
end

section('Members: what gives first in a narrow window, and where the room of a wide one goes')
do
    local function cells(width) local W, srv, plan = open('formed', { win = { width, 600 }, screen = { 2560, 1440 } }); W.command('/menu plan members'); srv.frames(5)
        local c = {}; for k, v in pairs(plan.members.cellW) do c[k] = v end; c.needW = plan.members.needW
        c.table = W.tables['##k3members']; c.gambits = W.sizes['Gambits##k3editMira'][1]; W.hover = true; W.frame()
        for _, t in ipairs(W.tips) do if has(t, 'Behind enemy: ') then c.tip = true end end
        W.close(); return c end
    local full = cells(1400)
    local need = full.needW
    io.write(string.format('  the Members row needs %d (17 members, PT1 to PT3)\n', need))
    -- (the real server's members all stand Normal: their Position is as narrow as it gets, and nothing of it is cut)
    local exact, less, least = cells(need), cells(need - 12), cells(640)
    check(full.gambit > exact.gambit and full.pos == exact.pos and full.range == exact.range and full.attack == exact.attack, 'wide: the room goes to the Gambit dropdown: ' .. full.gambit .. ', ' .. exact.gambit)
    check(less.gambit < exact.gambit and less.pos == exact.pos, '12 less: the Gambit dropdown gives first: ' .. less.gambit)
    check(least.gambit < less.gambit and (exact.pos == nil or least.pos < exact.pos or (SERVER and least.pos == exact.pos)) and least.range == exact.range and least.attack == exact.attack, '640: then Position; Range and Attack never: ' .. least.gambit .. ', ' .. tostring(least.pos))
    check(least.gambits == full.gambits and (least.tip or exact.pos == nil or SERVER ~= nil), 'the Gambits button is whole at any width; a Position shown cut is whole in its tooltip')
    check(least.table.freeze[1] == 1 and least.table.flags % (2 * 16777216) >= 16777216, 'then the table scrolls sideways with the Member column kept')
end

failed = failed + STRICT_DONE()
io.write(string.format('\npassed %d, failed %d\n', passed, failed))
os.exit(failed == 0 and 0 or 1)
