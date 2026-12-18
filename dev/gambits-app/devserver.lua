-- A stand-in world for the page's tests: the server's own Rule Set code (gambits_squad.lua and what it needs) with the
-- same stand-ins its own tests use (dev/gambits-v2-squad/test_gambits_uiux.lua), and a squad of six that is not out.
local LUA_DIR, SERVER_ROOT = 'modules/custom/lua', '.'
local loadChunk = loadstring or load
local function readAll(p) local f = io.open(p, 'rb'); if not f then return nil end local s = f:read('*a'); f:close(); return s end
dofile('scripts/globals/gambits.lua')
xi = rawget(_G, 'xi') or {}
dofile(SERVER_ROOT .. '/scripts/enum/effect.codegen.lua')
dofile(SERVER_ROOT .. '/scripts/enum/mod.codegen.lua')
dofile(SERVER_ROOT .. '/scripts/enum/magic.lua')
for _, name in ipairs({ 'spell', 'magic_spell', 'magic_spell_family' }) do
    local chunk = loadfile(SERVER_ROOT .. '/scripts/enum/' .. name .. '.codegen.lua')
    if chunk then chunk() end
end
dofile('scripts/enum/job_ability.codegen.lua')
xi.effectFlag = xi.effectFlag or { DISPELABLE = 1 }
xi.objType = { PC = 1, TRUST = 2 }
xi.settings = { main = { RESTRICT_CONTENT = 1, ENABLE_COP = 1, ENABLE_ROTZ = 1, ENABLE_TOAU = 1, ENABLE_WOTG = 0, ENABLE_ABYSSEA = 0, ENABLE_SOA = 0 } }
SquadOwnerMerit = function() return 0 end
SquadJobExpansionEngine = function() return 1 end
SquadApplyWeaponSkills = function() return true end
GetSquadWeaponSkillIds = function() return {} end
GetAbility = function(id) return { id = id } end
GetSpell = function() return { getSpellFamily = function() return 0 end } end
for _, name in ipairs({ 'squad_rulesets', 'squad_ability_rules', 'squad_ja_jobs_data', 'squad_rulesets_store', 'squad_spell_jobs_data',
    'squad_default_sets', 'squad_gearsets', 'squad_item_rule', 'squad_jobs', 'squad_summoner', 'squad_ws_pref', 'squad_wsset' }) do
    package.preload['modules/custom/lua/' .. name] = function() return dofile(LUA_DIR .. '/' .. name .. '.lua') end
end
package.preload['modules/custom/lua/squad_rulesets_data'] = function() return dofile(LUA_DIR .. '/squad_rulesets_data.lua') end
local R = require('modules/custom/lua/squad_rulesets')
do
    local src = assert(readAll(LUA_DIR .. '/squad.lua'))
    local a = assert(src:find('local function jobLevel%('))
    local b = assert(src:find('\nxi%.squad%.levelsFor = levelsFor', a))
    xi.squad = xi.squad or {}
    xi.squad.levelsFor = assert(loadChunk('local SUB_UNLOCK_LEVEL = ' .. src:match('local SUB_UNLOCK_LEVEL = (%d+)')
        .. '\n' .. src:sub(a, b) .. '\nreturn levelsFor', '=squad.lua levelsFor'))()
end
squadScrollsOn = function() return false end
GetSquadUnlocks = function() return {} end
local srv = { printed = {} }
function srv:getID() return 6 end
function srv:getName() return 'Hurami' end
function srv:getCharVar() return 0 end
function srv:setCharVar() end
function srv:getLocalVar() return 0 end
function srv:setLocalVar() end
function srv:printToPlayer(text) self.printed[#self.printed + 1] = text end
function srv:getPartyWithTrusts() return {} end
function srv:getObjType() return xi.objType.PC end
DEV_PLAYER = srv
local G = dofile(LUA_DIR .. '/gambits_squad.lua')
DEV_G = G
local JOB = { WAR = 1, MNK = 2, WHM = 3, BLM = 4, RDM = 5, THF = 6, PLD = 7, BRD = 10, NIN = 13 }
local SQUAD = {
    { slot = 1, id = 101, name = 'Ayame', mjob = JOB.WHM, sjob = JOB.BLM, jobs = { [JOB.WHM] = { level = 52 }, [JOB.BLM] = { level = 26 } } },
    { slot = 2, id = 102, name = 'Volker', mjob = JOB.PLD, sjob = JOB.WAR, jobs = { [JOB.PLD] = { level = 52 }, [JOB.WAR] = { level = 26 } } },
    { slot = 3, id = 103, name = 'Ulmia', mjob = JOB.BRD, sjob = JOB.WHM, jobs = { [JOB.BRD] = { level = 51 }, [JOB.WHM] = { level = 25 } } },
    { slot = 4, id = 104, name = 'Shantotto', mjob = JOB.BLM, sjob = JOB.RDM, jobs = { [JOB.BLM] = { level = 52 }, [JOB.RDM] = { level = 26 } } },
    { slot = 5, id = 105, name = 'Nanaa', mjob = JOB.THF, sjob = JOB.NIN, jobs = { [JOB.THF] = { level = 50 }, [JOB.NIN] = { level = 25 } } },
}
GetSquad = function() return SQUAD end
function dev_handle(line)
    srv.printed = {}
    G.handle(srv, line)
    return table.concat(srv.printed, '\n')
end
