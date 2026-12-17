-- Gambits 0.4.55 (2026-12-15, alliances switched off on the server): held rows. A saved Rule Set can hold rows that need
-- alliances; with the switch off the server keeps them, leaves them out of play and sends each as
-- GSQ|n|held|<i>|<text> in place of its rule lines when the editor asks "get <n> <num> h". The editor shows them at their
-- places, greyed and read-only, and a Save sends only the other rows (the server puts the held ones back).
-- SIMULATION: the real add-on and the real server modules with the stand-in game client of test_gambitsv2_addon.lua. The
-- server here does not know held rows: this test rewrites its "get" answer for one set into the new form (its rules
-- renumbered around the held positions), and leaves every other request to the real server, which also shows that a
-- server without held rows ignores the extra "h".
--   luajit test_gambits_held_rows.lua <server>/modules/custom/lua <server>/scripts/globals/gambits.lua
--                                     <server>/scripts/enum/job_ability.lua <kit>/addons-src/Gambits <work folder>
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
local function idle() return not Ed.busy() and S.apply == nil and not S.pendingApply and not S.afterSaveRun and S.progress == nil end
local function settle(limit) return run_until(idle, limit or 60) end

-- the server's "get" for set SIM.num, as a server with held rows answers it: SIM.held = { [position] = text }
local SIM = { num = nil, held = nil, gets = {} }
local realHandle = Gs.handle
Gs.handle = function(p, line)
    local id, num = line:match('^get (%d+) (%d+)')
    if id then SIM.gets[#SIM.gets + 1] = line end
    if not (id and SIM.held and tonumber(num) == SIM.num) then return realHandle(p, line) end
    local out, send = {}, p.printToPlayer
    p.printToPlayer = function(_, l) out[#out + 1] = l end
    realHandle(p, line)
    p.printToPlayer = send
    local hdr, rules = nil, {}
    for _, l in ipairs(out) do
        local i, rest = l:match('^GSQ|%d+|rule|(%d+)|(.*)$')
        if i then
            i = tonumber(i)
            rules[i] = rules[i] or {}
            rules[i][#rules[i] + 1] = rest
        elseif l:match('^GSQ|%d+|hdr|') then
            hdr = l
        end
    end
    local heldCount = 0
    for _ in pairs(SIM.held) do heldCount = heldCount + 1 end
    send(p, hdr)
    local nextRule = 1
    for pos = 1, #rules + heldCount do
        if SIM.held[pos] then
            send(p, string.format('GSQ|%s|held|%d|%s', id, pos, SIM.held[pos]))
        else
            for _, rest in ipairs(rules[nextRule]) do send(p, string.format('GSQ|%s|rule|%d|%s', id, pos, rest)) end
            nextRule = nextRule + 1
        end
    end
    send(p, string.format('GSQ|%s|end|%d', id, #rules + heldCount))
end

-- what the rule list drew in one frame: the labels of its rows, in order
local function list_rows()
    local labels, sel = {}, gui.Selectable
    gui.Selectable = function(label, ...)
        if label:match('##sel$') or label:match('##held$') then labels[#labels + 1] = label end
        return sel(label, ...)
    end
    step()
    gui.Selectable = sel
    return labels
end
local function drawn(needle)
    gui.texts, gui.tips = {}, {}
    step()
    for _, t in ipairs(gui.texts) do if tostring(t):find(needle, 1, true) then return true end end
    for _, t in ipairs(gui.tips) do if tostring(t):find(needle, 1, true) then return true end end
    return false
end
local function open_fresh(num)
    S.setCache = {}
    S.draft = nil
    Ed.select_set(num)
    settle()
end

cmd('/gv2')
settle()
run_until(function() return S.server ~= nil and #S.sets > 0 end, 30)
Ed.switch_mate(1)
settle()
-- a set of the player's own (the stand-in store's sets have no owner, so they open read-only): a saved copy of set 1
Ed.open_set(1, true)
settle()
Ed.save()
settle(120)
local NUM = S.draft and S.draft.num or 0
check(NUM > 0 and not S.draft.dirty, 'a set of the player\'s own to work with: ' .. tostring(NUM))

-- ---------------------------------------------------------------- 1. a server without held rows: as before
section('1. a get answer without held rows: unchanged; the editor sends "h", the server ignores it')
open_fresh(NUM)
local d = S.draft
check(d and d.num == NUM and #d.rules == 2 and d.held == nil and not d.readonly, 'the set opens with its two rules, no held rows, editable')
check(SIM.gets[#SIM.gets] and SIM.gets[#SIM.gets]:match('^get %d+ ' .. NUM .. ' h$') ~= nil, 'the request carries the word h: ' .. tostring(SIM.gets[#SIM.gets]))
local rows = list_rows()
check(#rows == 2 and rows[1]:match('^1%. .*##sel$') and rows[2]:match('^2%. .*##sel$'), 'two numbered rows: ' .. table.concat(rows, ' | '))
check(not drawn('[held]') and not drawn('needs alliances'), 'nothing is said about held rows')

-- ---------------------------------------------------------------- 2. held rows in the answer
section('2. a get answer with held rows: shown at their places, read-only')
SIM.num, SIM.held = NUM, { [2] = 'PARTY -> family CURE', [4] = 'SELF -> 2hr (in turn)' }
open_fresh(NUM)
d = S.draft
check(d and #d.rules == 2 and d.held and #d.held == 2 and d.held[1].pos == 2 and d.held[2].pos == 4, 'two rules to edit, two held rows at 2 and 4')
check(d and not d.readonly and not d.uneditable, 'the set stays editable')
rows = list_rows()
check(#rows == 4 and rows[1]:match('^1%. ') and rows[2] == 'PARTY -> family CURE##held' and rows[3]:match('^2%. ')
      and rows[4] == 'SELF -> 2hr (in turn)##held', 'the rows in the set\'s order: ' .. table.concat(rows, ' | '))
check(drawn('[held]') and drawn(Ed.HELD_WORDS), 'a held row is marked [held] and says what it is')
check(drawn('needs alliances, which are switched off on this server: kept, and back in play when they are on'), 'with the exact words')
check(drawn('4 of '), 'the rule count includes the held rows')
S.sel = 1
gui.clicks['PARTY -> family CURE##held'] = true
step()
check(S.sel == 1 and S.message == Ed.HELD_REFUSE, 'a click on a held row selects nothing and says why in one line: ' .. tostring(S.message))
check(Ed.HELD_REFUSE:find('\n', 1, true) == nil, 'one line')

-- the cache: opened again without asking the server, the held rows are still there
local asked = #SIM.gets
S.draft = nil
Ed.select_set(NUM)
settle()
check(#SIM.gets == asked and S.draft and S.draft.held and #S.draft.held == 2, 'opened again from the cache: still two held rows')

-- a copy would lose them: refused
Ed.open_set(NUM, true)
settle()
check(S.draft and S.draft.num == NUM and S.message:find('Not copied: 2 rows of this set need alliances', 1, true) ~= nil,
      'Copy is refused: ' .. tostring(S.message))

-- moving the editable rows keeps the held rows where they stand
local held = Ed.rows_in_order({ rules = { 'a', 'b', 'c' }, held = { { pos = 1, text = 'h1' }, { pos = 3, text = 'h3' } } })
local seq = {}
for _, r in ipairs(held) do seq[#seq + 1] = r.held and r.held.text or r.r end
check(table.concat(seq, ',') == 'h1,a,h3,b,c', 'the interleaving follows the positions: ' .. table.concat(seq, ','))
check(Ed.set_position({ rules = { 'a', 'b', 'c' }, held = { { pos = 1 }, { pos = 3 } } }, 2) == 4, 'rule 2 of the editor is row 4 of the set')

-- ---------------------------------------------------------------- 3. Save sends only the other rows
section('3. Save: only the editable rows, counted without the held ones')
d = S.draft
d.rules[1].on = false
d.rules[2].on = true
d.dirty = true
local from = #game.sends + 1
Ed.save()
settle(120)
local chunks, token = {}, nil
for i = from, #game.sends do
    local tok, seq2, data = game.sends[i].line:match('^/say !gsq x (%d+) (%d+) %d+ (.*)$')
    if tok and game.sends[i].decision ~= 'reject' then token = token or tok; if tok == token then chunks[tonumber(seq2)] = data end end
end
local text = table.concat(chunks)
local items = {}
for item in text:gmatch('[^;]+') do items[#items + 1] = item end
local header = {}
for field in (items[1] or ''):gmatch('[^,]+') do header[#header + 1] = field end
check(token ~= nil and #items == 3, 'the save carries a header and two rules: ' .. #items .. ' items')
check(header[4] == '2', 'the announced rule count is 2 (held rows not counted): ' .. tostring(header[4]))
check(not text:find('held', 1, true) and not text:find('2hr', 1, true), 'no held row is sent')
check(S.message and S.message:find('Saved', 1, true) ~= nil, 'the server took it: ' .. tostring(S.message))
check(S.draft and S.draft.held and #S.draft.held == 2, 'the held rows stay shown after the save')

-- ---------------------------------------------------------------- 4. the limit counts the held rows
section('4. the server\'s rule limit counts the held rows')
d = S.draft
local keep = d.rules
local many = {}
for i = 1, Ed.MAX_RULES - 1 do many[i] = keep[1 + (i % 2)] end
d.rules = many
check(Ed.check_draft(d, S.cat) ~= nil and Ed.check_draft(d, S.cat):find('of them held', 1, true) ~= nil,
      'one row too many with the held ones: ' .. tostring(Ed.check_draft(d, S.cat)))
d.rules = keep
SIM.held = nil
end

check(balanced(gui), 'ImGui pushes and pops balanced')
io.write(string.format('\npassed %d, failed %d\n', passed, failed))
os.exit(failed == 0 and 0 or 1)
]==]

local chunk, err = (loadstring or load)(prefix .. body, '=test_gambits_held_rows')
assert(chunk, err)
chunk()
