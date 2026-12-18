-- Gambits editor <-> server across versions (alliances, 2026-12-14). Players update the kit and the server apart, so an
-- older Gambits meets the alliance server and this Gambits meets an older server. This test drives ONE kit's real editor
-- (squad_editor.lua, transport.lua, share_code.lua) against ONE server's real gambits_squad.lua (with squad_rulesets.lua,
-- the store and squad_rule_notes.lua): every request the editor sends goes to the server, every answer line comes back.
-- Any pairing works; dev/squad-tests/run_compat.py runs the four that matter (old kit + new server, new kit + old server).
--   luajit test_gambits_compat.lua <server root> <kit>/addons-src/Gambits <work folder> [<the newest kit's Gambits folder> | -]
--                                  [dump:<file> | compare:<file> | -] [alliances-off]
-- (2026-12-14) alliances-off: the server with alliances switched off (squad.lua xi.squad.alliancesOn false, the world rule
-- SQUAD_ALLIANCES 0): it still reads the alliance fields of a player's own set, but tells the editor none of the alliance
-- words, so this editor must behave as with a server before alliances (no alliance condition, control or Stock Alliance set)
-- The 4th argument (share codes between two kits) is optional. The 5th writes the Stock starters as this editor makes them
-- for this server (dump), or compares them with such a file (compare: the release's own kit against the same server).
-- Files are written only inside the work folder (and the dump file).
-- What it checks, whatever the versions:
--   1. hello / caps, the member list, the catalog for the flags this editor picks from the caps it saw: no error, it loads
--   2. a Rule Set holding the server's own Stock rows (the alliance rows on a new server) opens: each row is read exactly
--      as the server wrote it, or the set is read-only; a save from this editor never changes a row it did not edit
--   3. a rule with the alliance fields: this editor refuses it before an older server, and such a server refuses it too
--   4. rule status lines (also the alliance states 13-17) are read without an error
--   5. share codes: a newer format asks for an update, an older code still decodes in the newest kit
--   6. (dump / compare) the Stock starter of every job as the editor opens it for this server: on an older server the newest
--      kit's starters (with their alliance rows) must come out as the starters that server's own kit had
local SERVER, ADDON_DIR, WORK, NEWEST, STOCK = arg[1], arg[2], arg[3], arg[4], arg[5]
local OFF = arg[6] == 'alliances-off'
if STOCK == '-' then
    STOCK = nil
end
assert(SERVER and ADDON_DIR and WORK, 'usage: test_gambits_compat.lua <server root> <kit Gambits folder> <work folder> [<newest kit Gambits folder>]')
local LUA_DIR = SERVER .. '/modules/custom/lua'
package.path = ADDON_DIR .. '/?.lua;' .. package.path
local passed, failed, notes = 0, 0, {}
local function check(c, l) if c then passed = passed + 1 else failed = failed + 1; io.write('FAIL: ', l, '\n') end end
local function note(l) notes[#notes + 1] = l; io.write('  note: ', l, '\n') end
local function section(n) io.write('\n== ', n, '\n') end
local function readAll(p) local f = io.open(p, 'rb'); if not f then return nil end local s = f:read('*a'); f:close(); return s end
local function exists(p) local f = io.open(p, 'rb'); if f then f:close() end return f ~= nil end
local loadChunk = loadstring or load

-- ---------------------------------------------------------------- the server, from its own files
dofile(SERVER .. '/scripts/globals/gambits.lua')
xi = rawget(_G, 'xi') or {}
for _, e in ipairs({ 'effect', 'mod', 'job', 'merit', 'skill', 'inv', 'element', 'msg_basic', 'spell', 'spell_family', 'magic_spell', 'magic_spell_family' }) do
    local chunk = loadfile(SERVER .. '/scripts/enum/' .. e .. '.codegen.lua')
    if chunk then pcall(chunk) end
end
pcall(dofile, SERVER .. '/scripts/enum/magic.lua')
-- (2026-12-17) from v0.4.30 on the ability ids are generated
dofile(SERVER .. (exists(SERVER .. '/scripts/enum/job_ability.codegen.lua') and '/scripts/enum/job_ability.codegen.lua' or '/scripts/enum/job_ability.lua'))
xi.msg = xi.msg or {}
xi.msg.channel = xi.msg.channel or { SYSTEM_3 = 121 }
xi.module = xi.module or { registerCommand = function() end }
xi.objType = xi.objType or { PC = 1, TRUST = 2, MOB = 3 }
xi.effectFlag = xi.effectFlag or { DISPELABLE = 1, ERASABLE = 2 }
xi.settings = xi.settings or { main = { RESTRICT_CONTENT = 1, ENABLE_COP = 1, ENABLE_ROTZ = 1, ENABLE_TOAU = 1, ENABLE_WOTG = 1, ENABLE_ABYSSEA = 1, ENABLE_SOA = 1 } }
-- every map server engine the Lua asks for is there (the newest map server of that release)
local rulesSrc, gsqSrc = assert(readAll(LUA_DIR .. '/squad_rulesets.lua')), assert(readAll(LUA_DIR .. '/gambits_squad.lua'))
local squadSrc = readAll(LUA_DIR .. '/squad.lua') or ''
for engine in (rulesSrc .. gsqSrc .. (readAll(LUA_DIR .. '/squad_rule_notes.lua') or '')):gmatch("rawget%(_G, '(Squad%w+)'%)") do
    if rawget(_G, engine) == nil then _G[engine] = function() return 1 end end
end
SquadApplyWeaponSkills = function() return true end
SquadOwnerMerit = function() return 0 end
GetSquadWeaponSkillIds = function() return {} end
GetAbility = function(id) return { id = id } end
GetSpell = function() return { getSpellFamily = function() return 0 end } end
squadScrollsOn = function() return false end
GetSquadUnlocks = function() return {} end
local STORE = WORK .. '/squad_rulesets_data.lua'
table.insert(package.loaders or package.searchers, 2, function(name)
    if name == 'modules/custom/lua/squad_rulesets_data' then
        return function() local f = loadfile(STORE); if f then return f() end return { format = 'xifo-ruleset-store', version = 1, sets = {} } end
    end
    local file = name:match('^modules/custom/lua/([%w_]+)$')
    if file and exists(LUA_DIR .. '/' .. file .. '.lua') then
        return function() return dofile(LUA_DIR .. '/' .. file .. '.lua') end
    end
end)
do
    local a = squadSrc:find('local function jobLevel%(')
    local b = a and squadSrc:find('\nxi%.squad%.levelsFor = levelsFor', a)
    xi.squad = xi.squad or {}
    if a and b then
        xi.squad.levelsFor = assert(loadChunk('local SUB_UNLOCK_LEVEL = ' .. (squadSrc:match('local SUB_UNLOCK_LEVEL = (%d+)') or '30')
            .. '\n' .. squadSrc:sub(a, b) .. '\nreturn levelsFor', '=squad.lua levelsFor'))()
    end
end
local R = require('modules/custom/lua/squad_rulesets')
local St = require('modules/custom/lua/squad_rulesets_store')
St.PATH = STORE
local N = exists(LUA_DIR .. '/squad_rule_notes.lua') and dofile(LUA_DIR .. '/squad_rule_notes.lua') or nil
xi.squad.ruleNotes = N
-- (2026-12-14) the switch of alliances, as squad.lua defines it: on, unless this run is the server with them switched off
xi.squad.alliancesOn = function() return not OFF end

-- the squad: one White Mage, out (a trust in the party: the rule status needs one)
local WHM, BLM = 3, 4
GetSquad = function() return { { slot = 1, id = 101, name = 'Mira', mjob = WHM, sjob = BLM, jobs = { [WHM] = { level = 75 }, [BLM] = { level = 37 } } } } end
local REPORTS = {}
local mob = { vars = { SQUAD_ID = 101, SQUAD_RS_LIVE = 1 } }
function mob:getID() return 9001 end
function mob:getObjType() return xi.objType.TRUST end
function mob:getLocalVar(k) return self.vars[k] or 0 end
function mob:getName() return 'Mira' end
function mob:getGambitReports() return REPORTS end
setmetatable(mob, { __index = function() return function() return 0 end end })
local srv = { printed = {} }
function srv:getID() return 1 end
function srv:getName() return 'Testcharone' end
function srv:getCharVar() return 0 end
function srv:setCharVar() end
function srv:getLocalVar() return 0 end
function srv:setLocalVar() end
function srv:printToPlayer(text) self.printed[#self.printed + 1] = text end
function srv:getPartyWithTrusts() return { mob } end
function srv:getParty() return {} end
function srv:getObjType() return xi.objType.PC end
setmetatable(srv, { __index = function() return function() return 0 end end })
local G = dofile(LUA_DIR .. '/gambits_squad.lua')
local function run(line) srv.printed = {}; G.handle(srv, line); return srv.printed end

-- the store: set 1 holds the server's own Stock White Mage rows (on the alliance server: its alliance rows), set 2 a plain
-- set, set 3 (alliance server only) a short-form row about the new target Main tank beside a plain one
local stock = dofile(LUA_DIR .. '/squad_default_sets.lua').sets.WHM.rules
local function copyRules(rules) local out = {} for i, r in ipairs(rules) do out[i] = r end return out end
local ALLY = G.decodeRule('1,PARTY,HPP_LT,60,,,f,CURE,,,,,,,,t,,,,,,,,,,A,', 1) ~= nil -- (the server reads the 27 fields; v0.4.27: field 17 the gear set)
local CAPS = ALLY and not OFF -- (and tells the editor so)
local sets = {
    { format = 'xifo-ruleset', version = 1, num = 1, id = 'compat.whm.stock', name = 'Stock copy', job = 'WHM', readonly = false, owner = 1, rules = copyRules(stock) },
    { format = 'xifo-ruleset', version = 1, num = 2, id = 'compat.whm.plain', name = 'Plain', job = 'WHM', readonly = false, owner = 1,
      rules = { G.decodeRule('1,PARTY,HPP_LT,50,,,f,CURE,', 1), G.decodeRule('1,SELF,NOT_STATUS,PROTECT,,,f,PROTECTRA,', 2) } },
}
if ALLY then
    sets[3] = { format = 'xifo-ruleset', version = 1, num = 3, id = 'compat.whm.tank', name = 'Tank', job = 'WHM', readonly = false, owner = 1,
                rules = { G.decodeRule('1,MAIN_TANK,HPP_LT,50,,,f,CURE,', 1), G.decodeRule('1,PARTY,HPP_LT,40,,,f,CURE,', 2) } }
end
for _, set in ipairs(sets) do for i, r in ipairs(set.rules) do r.id = r.id or ('r' .. i) end end
local okWrite, whyWrite = St.write({ format = 'xifo-ruleset-store', version = 1, sets = sets }, STORE)
assert(okWrite, 'the work store: ' .. tostring(whyWrite))
local function storedLines(num)
    local set = R.load().byNum[num]
    local out = {}
    for i, r in ipairs(set and set.rules or {}) do out[i] = G.encodeRule(r, i) or '?' end
    return out
end

-- ---------------------------------------------------------------- the editor of the kit under test, wired to that server
local M = dofile(ADDON_DIR .. '/squad_editor.lua')
local T = require('transport')
local sent, clock, prefs, logs, long = {}, 100, {}, {}, 0
local api = { now = function() return clock end, queue_command = function(l) sent[#sent + 1] = l end,
              get_pref = function(k) return prefs[k] end, set_pref = function(k, v) prefs[k] = v end,
              log = function(text, bad) logs[#logs + 1] = { text = text, bad = bad } end }
M.init(api)
local S = M._S
local asked = {}
local function answer() -- everything the editor sent goes to the server, its lines come back as the chat would show them
    while #sent > 0 do
        local line = table.remove(sent, 1)
        local words = line:match('^/say !gsq (.*)$')
        if words then
            asked[#asked + 1] = words
            for _, out in ipairs(run(words)) do
                long = math.max(long, #out)
                M.on_reply(G.splitPlain(string.sub(out, 1, 150), '|'))
            end
        end
    end
end
local function pump(n)
    for _ = 1, n or 40 do
        clock = clock + 1.2
        M.tick(); M.tick()
        answer()
    end
end
local function askedLike(pat) for _, w in ipairs(asked) do if w:find(pat) then return w end end end
local function badLogs() local out = {} for _, l in ipairs(logs) do if l.bad then out[#out + 1] = l.text end end return table.concat(out, ' / ') end
local editorAlly = M.CAT_COND_KINDS ~= nil and M.cap ~= nil and (readAll(ADDON_DIR .. '/squad_editor.lua') or ''):find("M.cap('ally1')", 1, true) ~= nil
io.write(string.format('server %s (alliance fields: %s), editor %s (alliance fields: %s)\n', SERVER, tostring(ALLY), ADDON_DIR, tostring(editorAlly)))

section('1. hello, caps, members, the catalog')
local okRefresh, errRefresh = pcall(function() M.refresh(); pump() end)
check(okRefresh, 'the editor talks to this server without an error: ' .. tostring(errRefresh))
check(type(S.server) == 'table', 'the server is accepted: ' .. tostring(S.serverWhy))
check(long <= 150, 'every answer line fits a chat line (' .. long .. ')')
local caps = {}
for k in pairs(type(S.server) == 'table' and S.server.caps or {}) do caps[#caps + 1] = k end
table.sort(caps)
note('caps the editor read: ' .. #caps .. ' words, ally1 ' .. tostring(M.cap('ally1')) .. ', ally2 ' .. tostring(M.cap('ally2')))
check(S.mates and S.mates[1] and S.mates[1].name == 'Mira' and S.mates[1].job == 'WHM', 'the member list is read')
local catm = askedLike('^catm ')
local catFlags = catm and catm:match('^catm %d+ %d+ (%a+)') or ''
check(catm ~= nil, 'the catalog is asked for the member: ' .. tostring(catm))
note('catalog request: ' .. tostring(catm))
check(S.catError == nil and type(S.cat) == 'table' and #(S.cat.condNames or {}) > 20, 'the catalog loads: ' .. tostring(S.catError))
check(type(S.cat) == 'table' and #(S.cat.newer or {}) == 0, 'and holds no condition of a kind this editor does not know: '
      .. table.concat(type(S.cat) == 'table' and S.cat.newer or {}, ','))
if OFF then
    for _, word in ipairs({ 'ally1', 'ally2', 'allyhate1', 'allyset1' }) do
        check(not M.cap(word), 'alliances switched off: the server does not say ' .. word)
    end
end
if editorAlly and CAPS then
    check(catFlags:find('a', 1, true) ~= nil, 'an alliance editor asks the alliance server for the alliance conditions')
elseif not editorAlly then
    check(S.cat and S.cat.conds and S.cat.conds.NOT_FOUGHT == nil and S.cat.conds.ENEMY_WATCH == nil, 'an older editor is never sent the alliance conditions')
end
if not CAPS then
    check(not catFlags:find('[ab]'), 'nothing new is asked of an older server: ' .. catFlags)
    check(askedLike('^awd ') == nil, 'nor the list behind the Scope (awd): ' .. tostring((askedLike('^awd '))))
end
check(badLogs() == '', 'no error shown: ' .. badLogs())

-- (Gambits 0.4.58b, plans) savenow1: the plans window only when the server says the word; a pln request to a server that does
-- not know it is refused and the window goes on (an older Gambits never asks it, and ignores the word)
section('1b. savenow1 and pln, both ways')
if M.plan_path then
    local said = M.cap('savenow1')
    note('server says savenow1: ' .. tostring(said))
    check(askedLike('^pln ') == nil or said, 'no pln is asked of a server without savenow1')
    if type(S.server) == 'table' and S.server.caps then
        S.server.caps.savenow1 = true
        S.planInfo = nil
        local okP, errP = pcall(function() M.plan_info_want(M.mate(), nil); pump(10) end)
        check(okP, 'pln asked without an error: ' .. tostring(errP))
        if said then
            check(S.planInfo and S.planInfo.name ~= nil and S.planInfo.error == nil, 'this server answers pln: ' .. tostring(S.planInfo and S.planInfo.name))
        else
            check(S.planInfo and S.planInfo.error ~= nil and S.planInfo.name == nil, 'an older server refuses pln; the editor keeps why: '
                .. tostring(S.planInfo and S.planInfo.error))
            S.server.caps.savenow1 = nil
        end
        S.planInfo = nil
        check(badLogs() == '', 'no error shown: ' .. badLogs())
    end
else
    note('this Gambits has no plans window (older than 0.4.58b)')
end

section('2. a Rule Set with the server\'s Stock rows')
local before1, before3 = storedLines(1), ALLY and storedLines(3) or nil
local function open(num)
    logs = {}
    S.setCache = {}
    local ok, err = pcall(function() M.open_set(num); pump(10) end)
    check(ok, 'set ' .. num .. ' opens without an error: ' .. tostring(err))
    return S.draft
end
local d = open(1)
check(d ~= nil and d.num == 1 and #d.rules == #before1, 'set 1 is in the editor with every row')
local opaque, lossy = 0, {}
for i, r in ipairs(d and d.rules or {}) do
    if r.opaque then
        opaque = opaque + 1
        check(r.text == before1[i], 'row ' .. i .. ' that this editor cannot show is kept as the server wrote it')
    elseif M.encode_rule(r) ~= before1[i] then
        lossy[#lossy + 1] = i .. ': ' .. before1[i] .. ' -> ' .. tostring(M.encode_rule(r))
    end
end
check(#lossy == 0, 'every row the editor reads, it writes back unchanged: ' .. table.concat(lossy, ' | '))
local wide = 0
for _, line in ipairs(before1) do if select(2, line:gsub(',', ',')) == 25 then wide = wide + 1 end end
note(string.format('Stock copy: %d rows, %d in the 27-field form, %d not readable here', #before1, wide, opaque))
if opaque > 0 then
    check(d.readonly == true, 'a set with rows this editor cannot show is read-only')
    -- a save of such a set is refused by the editor itself, and nothing reaches the server
    d.dirty = true
    local saved = M.save()
    pump(10)
    check(saved == false and askedLike('^w ') == nil and askedLike('^x ') == nil, 'Save is refused here; nothing is sent')
    local ok, err = pcall(M.open_set, 1, true)
    pump(10)
    check(ok, 'Copy of that set: no error ' .. tostring(err))
    check(S.draft == nil or S.draft.num ~= 0 or #S.draft.rules == #before1, 'and no copy that loses the rows it cannot show')
else
    -- every row is readable: change the last one (off), save, and the server keeps every other row exactly
    local last = d.rules[#d.rules]
    last.on = not (last.on ~= false)
    d.dirty = true
    local why = M.check_draft(d, S.cat)
    if why then
        note('Save of the Stock copy refused by this editor: ' .. why)
    else
        M.save(); pump(20)
        local after = storedLines(1)
        local same = #after == #before1
        for i = 1, #before1 - 1 do same = same and after[i] == before1[i] end
        check(same, 'after a save of another row, every alliance row is on the server as it was')
        check(after[#after] ~= before1[#before1], 'and the edited row changed: ' .. tostring(after[#after]))
    end
end
if ALLY then
    -- set 3: the new target Main tank in the short form, beside a plain row: edit the plain one, save
    local d3 = open(3)
    check(d3 ~= nil and #d3.rules == 2, 'set 3 opens')
    local r1 = d3 and d3.rules[1]
    check(r1 and (r1.opaque or M.encode_rule(r1) == before3[1]), 'the Main tank row is read exactly or kept as it is: ' .. tostring(r1 and (r1.text or M.encode_rule(r1))))
    if d3 and not d3.readonly then
        d3.rules[2].arg = '35'
        d3.dirty = true
        local why = M.check_draft(d3, S.cat)
        if why then
            note('Save of set 3 refused by this editor: ' .. why)
        else
            M.save(); pump(20)
            local after = storedLines(3)
            check(after[1] == before3[1] and after[2] == '1,PARTY,HPP_LT,35,,,f,CURE,', 'saved: the Main tank row is kept, the other one changed: ' .. table.concat(after, ' / '))
        end
    else
        note('set 3 is read-only in this editor')
    end
end
check(badLogs() == '' or opaque > 0, 'no error shown: ' .. badLogs())

-- the editor drawn with every row of set 1 selected in turn (a stand-in ImGui that keeps what is shown): no error, ImGui
-- balanced; the alliance controls only where the server has them
local function stubGui()
    local g = { texts = {}, labels = {}, depth = 0, colors = 0, ids = 0, dis = 0, tt = 0, wraps = 0, y = 0 }
    local function shown(t) g.texts[#g.texts + 1] = tostring(t) end
    local function item(label) if label then g.labels[#g.labels + 1] = tostring(label) end g.y = g.y + 24 end
    g.Text = shown; g.TextUnformatted = shown; g.TextWrapped = shown; g.BulletText = shown
    g.TextColored = function(_, t) shown(t) end
    g.LabelText = function(_, t) shown(t) end
    g.SetTooltip = function() end
    g.BeginTooltip = function() g.tt = g.tt + 1; return true end
    g.EndTooltip = function() g.tt = g.tt - 1 end
    g.PushTextWrapPos = function() g.wraps = g.wraps + 1 end
    g.PopTextWrapPos = function() g.wraps = g.wraps - 1 end
    g.GetContentRegionAvail = function() return { 1000, 560 } end
    g.CalcTextSize = function(t) return { #tostring(t) * 7, 13 } end
    g.GetFrameHeightWithSpacing = function() return 24 end
    g.GetCursorPosY = function() return g.y end
    g.IsItemHovered = function() return false end
    g.Button = function(label) item(label); return false end
    g.SmallButton = g.Button
    g.Selectable = function(label) item(label); return false end
    g.Checkbox = function(label) item(label); return false end
    g.InputText = function(id) item(id); return false end
    g.InputInt = function(id) item(id); return false end
    g.BeginCombo = function(id) item(id); return false end
    g.PushStyleColor = function() g.colors = g.colors + 1 end
    g.PopStyleColor = function(k) g.colors = g.colors - (k or 1) end
    g.PushStyleVar, g.PopStyleVar = function() end, function() end
    g.PushID = function() g.ids = g.ids + 1 end
    g.PopID = function() g.ids = g.ids - 1 end
    g.BeginChild = function() g.depth = g.depth + 1; return true end
    g.EndChild = function() g.depth = g.depth - 1 end
    g.BeginDisabled = function() g.dis = g.dis + 1 end
    g.EndDisabled = function() g.dis = g.dis - 1 end
    g.CollapsingHeader = function(label) item(label); return true end
    return setmetatable(g, { __index = function(_, k)
        if type(k) == 'string' and k:find('^Get') then return function() return 0 end end
        return function() return false end
    end })
end
for _, name in ipairs({ 'ImGuiCol_Text', 'ImGuiCol_Border', 'ImGuiCol_Button', 'ImGuiCol_ButtonHovered', 'ImGuiCol_Header',
    'ImGuiCol_HeaderHovered', 'ImGuiChildFlags_Borders' }) do rawset(_G, name, rawget(_G, name) or 1) end
do
    local d1 = open(1)
    local g = stubGui()
    api.imgui, api.s = g, function(px) return px end
    M.init(api)
    S.draft = d1
    -- (Gambits 0.4.56) the alliance controls are behind "Show alliance fields" (off by default): ticked here, so an older
    -- server or the switch off must still hide them, and an alliance server shows them
    if M.ally_fields ~= nil then
        S.showAlly = true
    end

    local bad, seenAlly = {}, false
    for i = 1, #(d1 and d1.rules or {}) do
        S.sel = i
        g.texts, g.labels = {}, {}
        local ok, err = pcall(M.draw)
        if not ok then bad[#bad + 1] = 'row ' .. i .. ': ' .. tostring(err) end
        for _, l in ipairs(g.labels) do if l:find('In turn##', 1, true) or l:find('Fires on its own##', 1, true) then seenAlly = true end end
        for _, t in ipairs(g.texts) do if t == 'Scope' or t == 'Tactics' then seenAlly = true end end
    end
    check(#bad == 0, 'the editor draws the set with each row selected: ' .. table.concat(bad, ' | '))
    check(g.depth == 0 and g.colors == 0 and g.ids == 0 and g.dis == 0 and g.tt == 0 and g.wraps == 0, 'ImGui balanced')
    if not CAPS then
        check(not seenAlly, 'an older server (or alliances switched off): no Scope, Tactics, In turn or Fires on its own')
    elseif editorAlly then
        check(seenAlly, 'the alliance server: the alliance controls are there')
    end
    api.imgui = nil
    M.init(api)
end

-- (servermenu 1.88, 2026-12-14) the alliance parts of the editor in every state a player reaches, drawn through the strict
-- ImGui watcher of the add-ons (addons-src/servermenu/imstrict.lua: two controls with one id, a Begin without End, a nil
-- text, a % read as a format ...): the member's set list with the Stock and the Stock Alliance rows (active, chosen), the
-- Stock Alliance set opened as a view and then changed, a rule with "My hate below N% of the tank's", and the same on a
-- server that lacks allyset1 or allyhate1. A kit before 1.88 has no imstrict.lua: then this is skipped.
section('2b. the alliance parts drawn, with the strict watcher')
do
    local strictFile = ADDON_DIR .. '/../servermenu/imstrict.lua'
    if not exists(strictFile) then
        note('this kit has no imstrict.lua: the strict drawing is skipped')
    else
        local SI = dofile(strictFile)
        local st = SI.new({ match = 'addons%-src/' })
        local g = SI.proxy(st, stubGui())
        api.imgui, api.s = g, function(px) return px end
        M.init(api)
        local mate = S.mates and S.mates[1]
        local kept = mate and { out = mate.out, live = mate.live, builtin = mate.builtin, chosen = mate.chosen } or {}
        local keptCaps = {}
        for k, v in pairs(type(S.server) == 'table' and S.server.caps or {}) do keptCaps[k] = v end
        local drawn, errors = 0, {}
        local function frame(label)
            local rows = S.draft and S.draft.rules and #S.draft.rules or 0
            for sel = 1, math.max(1, rows) do
                S.sel = sel
                st:frameBegin(label)
                st:enter('Gambits###gambits')
                local ok, err = pcall(M.draw)
                st:leave()
                st:frameEnd()
                drawn = drawn + 1
                if not ok then errors[#errors + 1] = label .. ' (row ' .. sel .. '): ' .. tostring(err) end
            end
        end
        if mate then
            S.mateSlot = mate.slot
            S.draft = nil
            mate.out, mate.live, mate.builtin, mate.chosen = true, { state = 'job' }, nil, 0
            frame('the Stock set, in a party')
            mate.builtin = 'alliance'
            S.draft = nil
            frame('the Stock Alliance set runs (active)')
            mate.chosen, mate.builtin = M.ALLY_NUM, nil
            S.draft = nil
            frame('the Stock Alliance set chosen (Use always)')
            if M.open_stock and M.cap('allyset1') then
                local okOpen = pcall(M.open_stock, mate.job, S.cat, true)
                frame('the Stock Alliance set opened as a view' .. (okOpen and '' or ' (did not open)'))
                if S.draft and S.draft.rules and S.draft.rules[1] then
                    S.draft.rules[1].on = not (S.draft.rules[1].on ~= false)
                    pcall(M.stock_touched, S.draft)
                    frame('a rule of the Stock Alliance set changed: a set of your own')
                end
            end
            if M.cap('allyhate1') then
                local r = M.decode_rule('1,SELF,HATE_LT_TANK,50,,,f,CURE,')
                if r then
                    S.draft = { num = 0, name = 'Hate', job = mate.job, rules = { r }, dirty = true }
                    frame('a rule with My hate below N% of the tank\'s')
                else
                    note('this kit cannot read a HATE_LT_TANK rule line')
                end
            end
            for _, word in ipairs({ 'allyset1', 'allyhate1' }) do
                if keptCaps[word] then
                    S.server.caps[word] = nil
                    S.draft = nil
                    mate.builtin, mate.chosen = 'alliance', M.ALLY_NUM
                    frame('a server without ' .. word)
                    S.server.caps[word] = keptCaps[word]
                end
            end
            mate.out, mate.live, mate.builtin, mate.chosen = kept.out, kept.live, kept.builtin, kept.chosen
            S.draft = nil
        end
        check(#errors == 0, 'the alliance parts draw without an error: ' .. table.concat(errors, ' | '))
        if mate and M.cap('allyset1') then
            local seen = {}
            for _, l in ipairs(g.labels) do
                if l:find('##gsq-set-ally', 1, true) then seen[l:find('(active)', 1, true) and 'active' or (l:find('(chosen)', 1, true) and 'chosen' or 'plain')] = true end
            end
            check(seen.active and seen.chosen, 'the Stock Alliance row was drawn, "(active)" and "(chosen)"')
        end
        local faults = {}
        for _, v in ipairs(st:list()) do faults[#faults + 1] = v.state .. ': ' .. SI.describe(v) end
        check(#faults == 0, string.format('%d frames, no strict fault: %s', drawn, table.concat(faults, ' | ')))
        note(string.format('strict watcher: %d frames of the editor, %d ImGui calls watched', drawn, st.calls or 0))
        api.imgui = nil
        M.init(api)
    end
end

-- (0.4.62) the hate rules of the Stock Alliance sets carry "The main tank is not on this monster": a server without it gets the
-- same rules without that condition, never a set without its Provoke, Flash or Shield Bash
if M.NOT_MAIN_TANKS ~= nil then
    section('2c. the hate rules of the Stock Alliance sets')
    local knows = S.cat ~= nil and S.cat.conds ~= nil and S.cat.conds[M.NOT_MAIN_TANKS] ~= nil
    note('the server ' .. (knows and 'knows' or 'does not know') .. ' "The main tank is not on this monster"')
    for _, job in ipairs({ 'WAR', 'NIN', 'PLD' }) do
        local want, got, with, carry = 0, 0, 0, 0
        local t = M.ALLIANCE_TEMPLATES[job]
        local function isHate(r) return r.kind == 'ja' and (r.name == 'PROVOKE' or r.name == 'SHIELD_BASH') or (r.kind == 'spell' and r.name == 'FLASH') end
        for _, r in ipairs(t and t.rules or {}) do
            if isHate(r) and r.target == 'TARGET' and (r.tacticsIn == nil or (M.cap('ally1') and M.cap('ally2'))) then
                want = want + 1
                for _, p in ipairs(M.cond_pairs(r)) do carry = carry + (p[1] == M.NOT_MAIN_TANKS and 1 or 0) end
            end
        end
        local okT, dT, whyT = pcall(M.new_from_template, job, t, S.cat, true)
        for _, r in ipairs(okT and dT and dT.rules or {}) do
            if isHate(r) and r.target == 'TARGET' then
                got = got + 1
                for n, p in ipairs(M.cond_pairs(r)) do with = with + (p[1] == M.NOT_MAIN_TANKS and 1 or 0) end
                check(r.cond ~= nil, job .. ': ' .. r.name .. ' keeps a first condition')
            end
        end
        S.draft = nil
        check(want > 0 and got == want, string.format('%s: %d hate rules of %d%s', job, got, want, okT and dT and '' or ': ' .. tostring(dT) .. ' ' .. tostring(whyT)))
        check(with == (knows and carry or 0) and carry > 0, string.format('%s: the condition on %d of them', job, with))
    end
end

section('3. a rule with the alliance fields')
local wideLine = '1,PARTY,HPP_LT,60,,,f,CURE,,,,,,,,t,,,,,,,,,,A,'
local wideRule = M.decode_rule(wideLine)
if wideRule == nil then
    check(not editorAlly, 'only an older editor cannot read the 27 fields')
    note('this editor cannot make a rule with the alliance fields')
else
    local dw = { num = 0, job = 'WHM', name = 'Wide', flags = 'o', rules = { wideRule }, dirty = true }
    local why = M.check_draft(dw, S.cat)
    if CAPS then
        check(why == nil, 'the alliance server: the editor lets it be saved - ' .. tostring(why))
    else
        check(why ~= nil and why:find('server update', 1, true) ~= nil, 'an older server: the editor refuses it with "server update": ' .. tostring(why))
    end
    -- and should a line still reach the server, the server's own answer
    local lines = M.pack(dw, '4242')
    local replies = {}
    for _, l in ipairs(lines or {}) do
        for _, out in ipairs(run(l:match('^/say !gsq (.*)$'))) do replies[#replies + 1] = out end
    end
    local result = replies[#replies] or ''
    if ALLY then
        check(result:find('|ok|', 1, true) ~= nil, 'the alliance server stores it: ' .. result)
    else
        check(result:find('|err|', 1, true) ~= nil, 'an older server refuses it: ' .. result)
        check(#(R.load().list) == #sets, 'and stores nothing')
    end
end
check(G.decodeRule(wideLine, 1) ~= nil == ALLY, 'the server reads the 27 fields only when it is the alliance server')

section('4. rule status lines')
if N ~= nil and M.parse_rule_status ~= nil then
    -- the member runs set 1; the map server's notes for every row (reasons 1 to 17 in turn; 13-17 are the alliance states of
    -- gambits_rule_note.h, only from the alliance map server)
    local rules, rowOf = {}, {}
    local n = #before1
    for i = 1, n do rules[i] = {}; rowOf[rules[i]] = i end
    N.start(mob, { rules = rules, total = n })
    REPORTS = {}
    for i = 1, n do
        N.add(mob, rules[i], 'id' .. i, { 1, 3 }, rowOf)
        REPORTS[#REPORTS + 1] = { id = 'id' .. i, reason = ((i - 1) % (ALLY and 17 or 12)) + 1, detail = 0, wait = 0, checked = 1, used = i, target = 'Mira' }
    end
    local lines = run('rst 77 1')
    check(#lines >= 2 and lines[#lines]:find('^GSQ|77|end|') ~= nil, 'the server answers rst: ' .. tostring(lines[1]))
    local fields = {}
    for _, l in ipairs(lines) do local f = G.splitPlain(l, '|'); if f[3] ~= 'end' then fields[#fields + 1] = f end end
    local ok, a, b = pcall(M.parse_rule_status, fields)
    check(ok and type(a) == 'table', 'the editor reads the answer without an error: ' .. tostring(a) .. ' ' .. tostring(b))
    local states = {}
    for _, l in ipairs(lines) do for entry in (G.splitPlain(l, '|')[4] or ''):gmatch('[^;]+') do local st = tonumber(entry:match('^%d+:(%d+)')); if st then states[st] = true end end end
    note('rule status states sent: ' .. (states[13] and 'with' or 'without') .. ' the alliance states 13-17')
    if ok and M.RULE_STATES ~= nil then
        local unknown = {}
        for st in pairs(states) do if M.RULE_STATES[st] == nil then unknown[#unknown + 1] = st end end
        table.sort(unknown)
        if #unknown > 0 then note('states this editor has no words for (shown blank): ' .. table.concat(unknown, ',')) end
    end
else
    note('no rule status on this side (server notes: ' .. tostring(N ~= nil) .. ', editor: ' .. tostring(M.parse_rule_status ~= nil) .. ')')
    if N == nil and M.rule_status_read ~= nil then
        check(askedLike('^rst ') == nil, 'the editor never asks a server without rule status')
    end
end

section('5. share codes')
local SC = dofile(ADDON_DIR .. '/share_code.lua')
local plain = { M.decode_rule('1,PARTY,HPP_LT,50,,,f,CURE,'), M.decode_rule('1,SELF,NOT_STATUS,PROTECT,,,f,PROTECTRA,') }
local myCode = SC.encode({ job = 'WHM', name = 'Old set', rules = plain })
check(myCode ~= nil, 'this kit makes a code of a plain set')
if NEWEST and NEWEST ~= '-' and NEWEST ~= ADDON_DIR then
    local NSC = dofile(NEWEST .. '/share_code.lua')
    local back, why = NSC.decode(myCode or '')
    check(back ~= nil and #back.rules == 2, 'the newest kit reads this kit\'s code: ' .. tostring(why))
    if back then
        local same = true
        for i, r in ipairs(plain) do
            for k, v in pairs(r) do same = same and back.rules[i][k] == v end
        end
        check(same, 'and every rule comes back with its fields')
    end
    -- a code the newest kit makes for an alliance set (format 12, GSC): this kit asks for an update (or reads it, if it can)
    local newestRows = {
        { on = true, target = 'MAIN_TANK', cond = 'HPP_LT', arg = '50', kind = 'family', name = 'CURE', scope = 'A', tacticsIn = 'alliance' },
        { on = true, target = 'PARTY', cond = 'HPP_LT', arg = '50', kind = 'family', name = 'CURE' },
    }
    local code = NSC.encode({ job = 'WHM', name = 'Raid', rules = newestRows })
    check(code ~= nil and code:sub(1, 3) == 'GSC', 'the newest kit writes it as format 12 (GSC)')
    local okD, got, why2 = pcall(SC.decode, code or '')
    check(okD, 'this kit decodes it without an error: ' .. tostring(got))
    if okD and got == nil then
        -- (v0.4.27: formats past 9 are one letter; a Gambits before upstream's format 10 does not know the letter as a format)
        check(tostring(why2):find('update Gambits', 1, true) ~= nil or tostring(why2):find('not a Gambits share code', 1, true) ~= nil,
              'and refuses it: ' .. tostring(why2))
    elseif okD then
        check(editorAlly and got.rules[1].scope == 'A', 'or reads it whole (an alliance kit)')
    end
end

if STOCK then
    section('6. the Stock starters for this server')
    local mode, file = STOCK:match('^(%a+):(.+)$')
    local jobs = {}
    for job in pairs(M.STOCK_TEMPLATES or {}) do jobs[#jobs + 1] = job end
    table.sort(jobs)
    local mine = {}
    for _, job in ipairs(jobs) do
        local okT, dT, whyT = pcall(M.new_from_template, job, 1, S.cat, true)
        check(okT, job .. ': the starter opens without an error: ' .. tostring(dT))
        local lines = {}
        for i, r in ipairs(okT and dT and dT.rules or {}) do lines[i] = M.encode_rule(r) end
        mine[job] = (okT and dT) and table.concat(lines, '\n') or ('none: ' .. tostring(whyT))
        S.draft = nil
    end
    if mode == 'dump' then
        local f = assert(io.open(file, 'wb'))
        for _, job in ipairs(jobs) do f:write('[', job, ']\n', mine[job], '\n') end
        f:close()
        note(#jobs .. ' Stock starters written to ' .. file)
    elseif mode == 'compare' then
        local text = assert(readAll(file), 'no starters file ' .. file):gsub('\r\n', '\n')
        local theirs = {}
        for job, body in text:gmatch('%[(%u+)%]\n(.-)\n%f[%[%z]') do theirs[job] = body end
        local compared = 0
        for _, job in ipairs(jobs) do
            if theirs[job] ~= nil then
                compared = compared + 1
                if mine[job] ~= theirs[job] then
                    local a, b = {}, {}
                    for l in (mine[job] .. '\n'):gmatch('(.-)\n') do a[l] = (a[l] or 0) + 1 end
                    for l in (theirs[job] .. '\n'):gmatch('(.-)\n') do b[l] = (b[l] or 0) + 1 end
                    local only = {}
                    for l in pairs(a) do if not b[l] then only[#only + 1] = '+ ' .. l end end
                    for l in pairs(b) do if not a[l] then only[#only + 1] = '- ' .. l end end
                    table.sort(only)
                    check(false, job .. ': the starter on this server differs from the release kit\'s (+ this kit, - release kit): ' .. table.concat(only, ' | ')
                        .. ((#only == 0) and ' (the same rows in another order)' or ''))
                else
                    check(true, job)
                end
            end
        end
        check(compared >= 10, 'the starters of ' .. compared .. ' jobs are compared')
    end
end

io.write(string.format('\n%d passed, %d failed\n', passed, failed))
if failed > 0 then os.exit(1) end
