-- Gambits 0.4.45: the condition "My hate below N% of the tank's" (HATE_LT_TANK, server cap allyhate1). No game, no Ashita.
--   luajit test_gambits_hate_tank.lua <server>/modules/custom/lua <server>/scripts/globals/gambits.lua
--                                <server>/scripts/enum/job_ability.lua <kit>/addons-src/Gambits <work folder> <server root>
-- The stand-ins (server, editor, window) are the first section of test_gambits_rule_status.lua beside this file.
local here = (arg[0] or ''):match('^(.*)[/\\][^/\\]*$') or '.'
local f = assert(io.open(here .. '/test_gambits_rule_status.lua', 'rb'))
local base = f:read('*a'):gsub('\r\n', '\n')
f:close()
local cut = assert(base:find('\n%-%- =+ the member out'), 'test_gambits_rule_status.lua: the first section was not found')
local body = [==[
local function catalog(flags) n = n + 1; return parsed(run('catm ' .. n .. ' 1 ' .. flags)) end
SquadHateNameEngine = function() return 1 end
SquadAllianceEngine = function() return 1 end
SquadAllianceStockEngine = function() return 1 end

section('the catalog and the cap word')
SquadAllianceHateTankEngine = nil
check(not catalog('jmfsohgwabt').conds.HATE_LT_TANK, 'a map server without it does not offer it')
local hello = table.concat(run('hello 1'), ' ') .. ' ' .. table.concat(run('caps 2'), ' ')
check(hello:find('allyhate1', 1, true) == nil, '... nor says allyhate1')
SquadAllianceHateTankEngine = function() return 1 end
hello = table.concat(run('hello 3'), ' ') .. ' ' .. table.concat(run('caps 4'), ' ')
check(hello:find('allyhate1', 1, true) ~= nil, 'with it, the server says allyhate1')
local cat, why = catalog('jmfsohgwabt')
check(cat ~= nil, 'the catalog parses: ' .. tostring(why))
check(cat.conds.HATE_LT_TANK and cat.conds.HATE_LT_TANK.kind == 'r' and cat.conds.HATE_LT_TANK.lo == 1 and cat.conds.HATE_LT_TANK.hi == 100,
    'listed as a percent 1-100, as My hate below')
check(cat.conds.HATE_LT ~= nil and cat.conds.NOT_FOUGHT ~= nil and cat.conds.ENEMY_WATCH ~= nil, 'with everything "...wab" brings')
local noT = catalog('jmfsohgabt')
check(noT ~= nil and noT.conds.HATE_LT_TANK ~= nil and noT.conds.HATE_LT == nil, '"...abt" without the names: still offered')
for _, older in ipairs({ 'jmfsohgwab', 'jmfsohgab', 'jmfsohgwa', 'jmfsohgw' }) do
    local c = catalog(older)
    check(c ~= nil and c.conds.HATE_LT_TANK == nil, 'an older editor (' .. older .. ') is never sent it')
end

section('the editor: next to My hate, the same percent')
local info = M.SUBJECT_OF.HATE_LT_TANK
check(info ~= nil and info.subj.key == 'HATE' and info.subj.ops[info.op][2] == 'HATE_LT_TANK' and info.subj.ops[info.op].late == true,
    'a third choice of "My hate", offered only when the catalog has it')
check(M.SUBJECT_OF.HATE_LT.subj == info.subj and M.SUBJECTLESS.HATE_LT_TANK == true, 'the same subject as My hate below, no "who"')
check(M.cond_text('HATE_LT_TANK', '60', cat) == 'My hate below 60% of the tank\'s', M.cond_text('HATE_LT_TANK', '60', cat))
check(M.cond_short('HATE_LT_TANK', '60', cat) == 'My hate < 60% of tank', M.cond_short('HATE_LT_TANK', '60', cat))
local r = { on = true, target = 'TARGET', cond = 'NOT_SC_AVAILABLE', kind = 'nuke', retry = '12' }
M.set_condition(r, 2, 'HATE_LT_TANK', cat)
check(r.cond2 == 'HATE_LT_TANK' and r.arg2 == '80', 'chosen: it starts at 80%, as My hate does - ' .. tostring(r.arg2))
r.arg2 = '60'
local draft = { name = 'Mine', job = 'BLM', rules = { r } }
check(M.check_draft(draft, cat) == nil, 'the editor\'s check takes it - ' .. tostring(M.check_draft(draft, cat)))
for _, bad in ipairs({ '0', '101', 'x' }) do
    local b = { on = true, target = 'TARGET', cond = 'HATE_LT_TANK', arg = bad, kind = 'nuke' }
    check(M.check_draft({ name = 'Mine', job = 'BLM', rules = { b } }, cat) ~= nil, 'refused: ' .. bad)
end

section('round trip: the editor\'s line through the server and back')
local wire = M.encode_rule(r)
local rule_, e = G.decodeRule(wire, 1)
local problems = rule_ and R.setProblems({ format = R.SET_FORMAT, version = R.VERSION, id = 'x', name = 'X', job = 'BLM', num = 1, rules = { rule_ } }) or {}
check(rule_ ~= nil and #problems == 0, 'the server reads and takes it - ' .. tostring(e or problems[1]) .. ' ' .. tostring(wire))
local back = rule_ and M.decode_rule(G.encodeRule(rule_, 1))
check(back and back.cond2 == 'HATE_LT_TANK' and back.arg2 == '60' and back.cond == 'NOT_SC_AVAILABLE', 'and comes back as it was - ' .. tostring(back and back.cond2))
SquadAllianceHateTankEngine = nil
local p2 = rule_ and R.setProblems({ format = R.SET_FORMAT, version = R.VERSION, id = 'x', name = 'X', job = 'BLM', num = 1, rules = { rule_ } }) or {}
check(#p2 > 0 and table.concat(p2, ' '):find('updated map server', 1, true) ~= nil, 'a map server without it refuses the rule plainly: ' .. tostring(p2[1]))
SquadAllianceHateTankEngine = function() return 1 end

section('share codes: format 13 (GSD), so an older Gambits says "update"')
local SC = dofile(ADDON_DIR .. '/share_code.lua')
local code = SC.encode({ job = 'BLM', name = 'Mine', rules = { r } })
check(type(code) == 'string' and code:sub(1, 3) == 'GSD', 'written as format 13 - ' .. tostring(code))
local set = code and SC.decode(code)
check(set and set.rules[1].cond2 == 'HATE_LT_TANK' and tostring(set.rules[1].arg2) == '60', 'and read back')
for place = 1, 8 do
    local row = { on = true, target = 'TARGET', kind = 'nuke' }
    for i = 1, place do
        row[i == 1 and 'cond' or 'cond' .. i], row[i == 1 and 'arg' or 'arg' .. i] = 'HPP_GTE', '1'
    end
    row[place == 1 and 'cond' or 'cond' .. place], row[place == 1 and 'arg' or 'arg' .. place] = 'HATE_LT_TANK', '70'
    local made = SC.encode({ job = 'BLM', name = 'Mine', rules = { row } })
    local again = made and SC.decode(made)
    local key = place == 1 and 'cond' or 'cond' .. place
    check(made and made:sub(1, 3) == 'GSD' and again and again.rules[1][key] == 'HATE_LT_TANK', 'in condition ' .. place .. ': format 13')
end
local plainHate = SC.encode({ job = 'BLM', name = 'Mine', rules = { { on = true, target = 'TARGET', cond = 'HATE_LT', arg = '80', kind = 'nuke' } } })
check(plainHate and plainHate:sub(1, 3) == 'GS8', 'a set with My hate below only keeps format 8')
local older = SC.decode('GSF' .. string.rep('1', 10))
check(older == nil, 'a format after 14 is refused')
-- an editor of format 12 (0.4.49) reading a format 13 code: "update Gambits"
local scText = readAll(ADDON_DIR .. '/share_code.lua'):gsub('C%.VERSION = 14', 'C.VERSION = 12', 1)
local SC10 = assert((loadstring or load)(scText, '@share_code_v12'))()
local _, why10 = SC10.decode(code)
check(why10 ~= nil and tostring(why10):find('update Gambits', 1, true) ~= nil, 'Gambits 0.4.49 says update: ' .. tostring(why10))

-- (0.4.61) format 14: The main tank is not on this monster
do
    local row = { on = true, target = 'TARGET', cond = 'MAIN_TANK_NOT_ON', kind = 'ja', name = 'PROVOKE' }
    local made = SC.encode({ job = 'WAR', name = 'Mine', rules = { row } })
    local again = made and SC.decode(made)
    check(made and made:sub(1, 3) == 'GSE' and again and again.rules[1].cond == 'MAIN_TANK_NOT_ON', 'format 14 and back: ' .. tostring(made))
    local both = SC.encode({ job = 'WAR', name = 'Mine', rules = { row, { on = true, target = 'TARGET', cond = 'HATE_LT_TANK', arg = '70', kind = 'nuke' } } })
    check(both and both:sub(1, 3) == 'GSE', 'with a format 13 condition after it: still 14')
end

section('what it asks the server for')
local function asked(caps)
    sent = {}
    setup(fakeGui(), 1, { num = 3, rev = '1', job = 'BLM', name = 'X', flags = 'o', rules = { r } })
    S.server = { version = 12, maxRules = 32, maxLine = 120, maxChunks = 64, caps = caps }
    S.cat, S.catJob, S.catCache = nil, nil, nil
    require('transport').reset()
    M.load_catalog_for(MATES[1])
    for _ = 1, 30 do clock = clock + 1; M.tick() end
    for _, l in ipairs(sent) do local w = l:match('catm %d+ %d+ (%w+)') if w then return w end end
    return table.concat(sent, ' / ')
end
local all = { ecosys = true, healer1 = true, pet1 = true, hatename1 = true, ally1 = true, ally2 = true }
local before = asked(all)
check(before == 'jmfsohgwab', 'a server without allyhate1: "...wab" as before - ' .. tostring(before))
all.allyhate1 = true
check(asked(all) == 'jmfsohgwabt', 'a server with it: "...wabt"')
all.maintank1 = true
check(asked(all) == 'jmfsohgwabtk', 'a server with maintank1: "...wabtk"')
all.maintank1 = nil

print(string.format('\n%d checks passed, %d failed', passed, failed))
os.exit(failed == 0 and 0 or 1)
]==]
local chunk = assert((loadstring or load)(base:sub(1, cut) .. '\n' .. body, '@test_gambits_hate_tank.lua'))
chunk(...)
