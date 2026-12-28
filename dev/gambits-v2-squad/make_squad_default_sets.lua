-- Gambits-only plan, phase 2 (D6): the server's default Rule Sets, made from the editor's Stock starters.
--
-- The Gambits editor's "Stock <job>" starters (addons-src/Gambits/squad_editor.lua M.STOCK_TEMPLATES) are the one place
-- the squad's standard rules are written. This script turns them into the file the server reads for a member with no Rule
-- Set of its own (modules/custom/lua/squad_default_sets.lua): every starter row goes through the editor's own encoder and
-- the server's own decoder (M.encode_rule -> G.decodeRule), so the file holds exactly the rules a player gets from the
-- Starter button.
--
--   luajit make_squad_default_sets.lua <server>/modules/custom/lua <server>/scripts/globals/gambits.lua
--          <server>/scripts/enum/job_ability.lua <kit>/addons-src/Gambits <server root> [--check]
-- Without --check the file is written; with it the file is only compared (exit 1 when it differs or is missing).
--
-- (0.4.46) `alliance` holds the Stock Alliance sets: each job's Stock starter with the difference in M.ALLIANCE_DELTA applied
-- (M.stock_alliance, the same function the editor uses). A step of it that no longer applies to the Stock starters (after an
-- upstream change) stops the script, in both modes, with the job, the step and the Stock row named. Both modes also make
-- the `sets` part a second time from the editor's Stock starters alone (squad_editor.lua cut off where the Stock starters
-- end: no alliance code loaded) and stop when the two differ: the party Stock sets are upstream's, whatever the alliance
-- part does. At a rebase run check_stock_untouched.py too (the Stock starters block equals the upstream commit's).
local LUA_DIR, GAMBITS, JA_ENUM, ADDON_DIR, SERVER_ROOT, MODE = arg[1], arg[2], arg[3], arg[4], arg[5], arg[6]
assert(LUA_DIR and GAMBITS and JA_ENUM and ADDON_DIR and SERVER_ROOT,
       'usage: make_squad_default_sets.lua lua-dir gambits.lua job_ability.lua addon-dir server-root [--check]')
package.path = ADDON_DIR .. '/?.lua;' .. package.path

-- ---------------------------------------------------------------- the server's own names
dofile(GAMBITS)
xi = rawget(_G, 'xi') or {}
dofile(SERVER_ROOT .. '/scripts/enum/effect.codegen.lua')
dofile(SERVER_ROOT .. '/scripts/enum/mod.codegen.lua')
dofile(SERVER_ROOT .. '/scripts/enum/magic.lua')
dofile(JA_ENUM)
xi.msg = { channel = { SYSTEM_3 = 121 } }
-- (optional jobs, 2026-12-26) and the Stock sets of Dancer, Scholar, Geomancer and Rune Fencer: both switches on
xi.settings = { main = { SQUAD_ALLIANCES = 1, ENABLE_SCH_DNC = 1, ENABLE_GEO_RUN = 1 } } -- (the generator writes and checks both built-in sets: alliances on)
-- (2026-12-15) the server's rule code asks the switch: with it off the alliance fields are refused, as in the release
xi.squad = xi.squad or {}
xi.squad.alliancesOn = function()
    return true
end

package.preload['modules/custom/lua/squad_optional_jobs'] = function() return dofile(LUA_DIR .. '/squad_optional_jobs.lua') end
package.preload['modules/custom/lua/squad_rulesets'] = function() return dofile(LUA_DIR .. '/squad_rulesets.lua') end
package.preload['modules/custom/lua/squad_ability_rules'] = function() return dofile(LUA_DIR .. '/squad_ability_rules.lua') end
package.preload['modules/custom/lua/squad_ja_jobs_data'] = function() return dofile(LUA_DIR .. '/squad_ja_jobs_data.lua') end
package.preload['modules/custom/lua/squad_rulesets_store'] = function() return dofile(LUA_DIR .. '/squad_rulesets_store.lua') end
package.preload['modules/custom/lua/squad_rulesets_data'] = function() return { format = 'xifo-ruleset-store', version = 1, sets = {} } end
-- (2026-12-14) the Stock sets are written for the map server built from the same source: it reads the alliance fields and
-- conditions (the server leaves a row out by itself where they are missing, R.stockSet)
SquadAllianceEngine = function() return 1 end
SquadAllianceStockEngine = function() return 1 end
local G = dofile(LUA_DIR .. '/gambits_squad.lua')
local M = dofile(ADDON_DIR .. '/squad_editor.lua')
M.init({ now = function() return 0 end, queue_command = function() end })
M._S.server = { version = 99, maxRules = 32, maxLine = 120, maxChunks = 64 }

-- ---------------------------------------------------------------- a rule table as Lua text, always in the same order
-- (2026-12-14, alliances) the alliance fields of a rule (scope, turn, tactics, notTactics, free2hr) right after its flags
local KEY_ORDER = { 'id', 'on', 'target', 'include', 'exclude', 'cond', 'cond2', 'conds', 'wake', 'ooc', 'early', 'scope', 'turn', 'tactics',
                    'notTactics', 'free2hr', 'action', 'retry', 'level' }
local function lit(v)
    if type(v) == 'string' then
        return string.format('%q', v):gsub('^"', "'"):gsub('"$', "'")
    elseif type(v) ~= 'table' then
        return tostring(v)
    end

    local parts, seen = {}, {}
    for i = 1, #v do
        parts[#parts + 1] = lit(v[i])
        seen[i] = true
    end

    local keys = {}
    for k in pairs(v) do
        if not seen[k] then
            keys[#keys + 1] = k
        end
    end

    local rank = {}
    for i, k in ipairs(KEY_ORDER) do rank[k] = i end
    table.sort(keys, function(a, b)
        local ra, rb = rank[a] or 99, rank[b] or 99
        if ra ~= rb then return ra < rb end
        return tostring(a) < tostring(b)
    end)
    for _, k in ipairs(keys) do
        assert(type(k) == 'string' and k:match('^[%a_][%w_]*$'), 'unexpected key ' .. tostring(k))
        parts[#parts + 1] = k .. ' = ' .. lit(v[k])
    end

    return '{ ' .. table.concat(parts, ', ') .. ' }'
end

local JOBS = { 'WAR', 'MNK', 'WHM', 'BLM', 'RDM', 'THF', 'PLD', 'DRK', 'BST', 'BRD', 'RNG', 'SAM', 'NIN', 'DRG', 'SMN', 'BLU', 'COR', 'PUP',
               'DNC', 'SCH', 'GEO', 'RUN' } -- (optional jobs, 2026-12-26)
local out = {
    '-- GENERATED from the Gambits editor\'s Stock starters (kit: addons-src/Gambits/squad_editor.lua M.STOCK_TEMPLATES) by',
    '-- kit dev/gambits-v2-squad/make_squad_default_sets.lua. Do not edit by hand: change the starter and run the script.',
    '--',
    '-- The default Rule Set of each main job: what a squad mate, a bot of your party or you yourself (!gambits on) runs when no',
    '-- Rule Set is chosen for it (squad_rulesets.lua R.stockSet / R.forMob). Rows for a sub job come last; a row the member',
    '-- cannot use (another sub job, its level, an older map server) is left out when the rules are put in.',
    '-- `alliance` holds the Stock Alliance sets (M.ALLIANCE_TEMPLATES: the Stock starters with M.ALLIANCE_DELTA applied): what',
    '-- such a member runs in a formed alliance.',
    'return {',
    "    format = 'xifo-default-sets', version = 1,",
    '    sets = {',
}
local function emit(templates, what)
    local lines = {}
    for _, job in ipairs(JOBS) do
        local t = assert(templates[job], string.format('no %s starter for %s', what, job))
        lines[#lines + 1] = string.format('        %s = { name = %s,%s', job, lit(t.name),
            t.smnSettings and string.format(' smnSettings = %s,', lit(t.smnSettings)) or '')
        lines[#lines + 1] = '            rules = {'
        for i, row in ipairs(t.rules) do
            local wire = M.encode_rule(row)
            local rule, why = G.decodeRule(wire, i)
            assert(rule, string.format('%s %s rule %d (%s): %s', what, job, i, wire, tostring(why)))
            lines[#lines + 1] = string.format('                %s,', lit(rule))
        end

        lines[#lines + 1] = '            } },'
    end

    return lines
end

-- (0.4.46) a Stock Alliance step that no longer applies to the Stock starters: every one of them, then stop
if #M.ALLIANCE_PROBLEMS > 0 then
    io.write(string.format('The Stock Alliance sets cannot be made from the Stock starters (%d):\n', #M.ALLIANCE_PROBLEMS))
    for _, why in ipairs(M.ALLIANCE_PROBLEMS) do
        io.write(string.format('  %s\n', why))
    end

    os.exit(1)
end

-- (0.4.46) the editor's Stock starters alone: squad_editor.lua up to the line that ends them, nothing of the alliance code
local stockEndLine = 'for _, t in pairs(M.STOCK_TEMPLATES) do t.stock = true end\n'
local source = assert(io.open(string.format('%s/squad_editor.lua', ADDON_DIR), 'rb')):read('*a'):gsub('\r\n', '\n')
local stockEnd = select(2, source:find(stockEndLine, 1, true))
assert(stockEnd, string.format('squad_editor.lua: the line that ends the Stock starters is gone (%s)', stockEndLine))
local stockOnly = assert(load(string.format('%sreturn M\n', source:sub(1, stockEnd)), '=squad_editor.lua (the Stock starters alone)'))()
stockOnly._S.server = M._S.server
local party = emit(M.STOCK_TEMPLATES, 'Stock')
if table.concat(emit(stockOnly.STOCK_TEMPLATES, 'Stock'), '\n') ~= table.concat(party, '\n') then
    io.write('the party Stock sets differ from the ones the Stock starters alone give: something after the Stock starters changes them\n')
    os.exit(1)
end

for _, line in ipairs(party) do
    out[#out + 1] = line
end

out[#out + 1] = '    },'
-- (0.4.43, alliances) the Stock Alliance sets (M.ALLIANCE_TEMPLATES): what a member with no Rule Set of its own runs in a
-- formed alliance (squad_rulesets.lua R.stockSet(job, 'alliance')). An older server reads only `sets`.
out[#out + 1] = '    alliance = {'
for _, line in ipairs(emit(M.ALLIANCE_TEMPLATES, 'Stock Alliance')) do
    out[#out + 1] = line
end

out[#out + 1] = '    },'
out[#out + 1] = '}'
local text = table.concat(out, '\n') .. '\n'
local path = LUA_DIR .. '/squad_default_sets.lua'
local function readAll(p) local f = io.open(p, 'rb'); if not f then return nil end local s = f:read('*a'); f:close(); return (s:gsub('\r\n', '\n')) end
if MODE == '--check' then
    if readAll(path) ~= text then
        io.write('squad_default_sets.lua is not up to date with the Stock starters: run make_squad_default_sets.lua\n')
        os.exit(1)
    end

    io.write('squad_default_sets.lua is up to date\n')
else
    local f = assert(io.open(path, 'wb'))
    f:write(text)
    f:close()
    io.write('wrote ' .. path .. '\n')
end
