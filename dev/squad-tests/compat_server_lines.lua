-- The Squads menu's server lines of one server version, made by that server's own Lua (for test_squad_compat.lua, run by
-- run_compat.py). No server, no database; only <out file> is written.
--   luajit compat_server_lines.lua <server root> panel <out file> [<plan lines file>]
--       the answer to "!squad panel" from the real squad.lua (loaded as the server's test_squad_item_commands.lua loads it).
--       When the server has alliance_plans.lua, the alliance module is there as on a running server (its presence gives the
--       cap words alliance1 / alliance2; its alsum line is taken from the plan lines file, made by the real module)
--   luajit compat_server_lines.lua <server root> panel-off <out file>
--       (2026-12-14) the same answer from a server with alliances switched off (the world rule SQUAD_ALLIANCES 0): alliance.lua
--       sets nothing up there, so there is no xi.alliance and no alsum line, as on a server before alliances
--   luajit compat_server_lines.lua <server root> panel-words <out file> <plan lines file> <words>;<words>;...
--       (servermenu 1.88) the panel answer once per set of alliance words, each after a line "@words <words>": the stand-in
--       alliance module has only the parts that make squad.lua say those words (alliance1: plans.command, alliance2:
--       plans.panelState, alliance3: form.fillByJob); "off" is a server with alliances switched off. squad.lua itself
--       decides the cap4 line, as on a running server.
--   luajit compat_server_lines.lua <server root> plan <out file>
--       every squadpanel: line the real alliance_plans.lua says in the server's own test_alliance_plans_commands.lua
--       (!squad plan ui, ui plans, export ... ui, code ..., check ui: al ... alend, alst, alpt, alrl, alin, alkd, alp,
--       alcode, alimp, alck, alsum), in the order said, each once; plus the Bots tab's botpt line in bots.lua's own format
--       (an empty file for a server without alliance_plans.lua)
local ROOT, MODE, OUT, PLANFILE = arg[1], arg[2], arg[3], arg[4]
local arg_words = arg[5]
assert(ROOT and (MODE == 'panel' or MODE == 'panel-off' or MODE == 'panel-words' or MODE == 'plan') and OUT,
    'usage: compat_server_lines.lua <server root> panel|panel-off|panel-words|plan <out file> [<plan lines file>] [<words>;...]')
local function readAll(p) local f = io.open(p, 'rb'); if not f then return nil end local s = f:read('*a'); f:close(); return (s:gsub('\r\n', '\n')) end
local function write(lines)
    local f = assert(io.open(OUT, 'wb'))
    for _, l in ipairs(lines) do f:write(l, '\n') end
    f:close()
end
local TESTS = ROOT .. '/modules/custom/tests'
local LUA = ROOT .. '/modules/custom/lua'
local hasPlans = readAll(LUA .. '/alliance_plans.lua') ~= nil

if MODE == 'plan' then
    if not hasPlans then write({}) return end
    local said, seen = {}, {}
    local function keep(text)
        text = tostring(text)
        if text:sub(1, 11) == 'squadpanel:' and not seen[text] then seen[text] = true; said[#said + 1] = text end
    end
    -- the test loads its prelude with dofile: every entity it makes keeps what it is told (and so do we)
    local realDofile = dofile
    dofile = function(path, ...)
        local r = realDofile(path, ...)
        if tostring(path):find('alliance_plans_prelude%.lua$') and type(r) == 'function' then
            local make = r
            return function(...)
                local T = make(...)
                local entity = T.entity
                T.entity = function(...)
                    local e = entity(...)
                    local print2 = e.printToPlayer
                    e.printToPlayer = function(self, text, ...) keep(text); return print2(self, text, ...) end
                    return e
                end
                local done = T.done
                T.done = function() end -- (its checks are the server's business; the lines are ours)
                return T
            end
        end
        return r
    end
    local realExit = os.exit
    os.exit = function() error('__exit__', 0) end
    local realWrite = io.write
    io.write = function() end
    arg = { ROOT }
    local ok, err = pcall(realDofile, TESTS .. '/test_alliance_plans_commands.lua')
    io.write, os.exit, dofile = realWrite, realExit, realDofile
    assert(ok or err == '__exit__', 'test_alliance_plans_commands.lua: ' .. tostring(err))
    -- the Bots tab: a bot in party 2, in the format bots.lua writes it
    local fmt = assert((readAll(LUA .. '/bots.lua') or ''):match("'(squadpanel:botpt|[^']*)'"), 'bots.lua: no botpt line')
    said[#said + 1] = string.format(fmt, 'Paku', 2)
    write(said)
    io.write(string.format('%d plan lines\n', #said))
    return
end

-- panel: the real squad.lua with the stand-ins of the server's own test_squad_item_commands.lua
local base = assert(readAll(TESTS .. '/test_squad_item_commands.lua'), 'no test_squad_item_commands.lua')
local cut = assert(base:find('\n%-%- =+ give\n'), 'test_squad_item_commands.lua: the first section was not found')
local prefix = base:sub(1, cut)
local alsum = nil
for l in (readAll(PLANFILE or '') or ''):gmatch('[^\n]+') do if l:find('^squadpanel:alsum|') then alsum = l end end
local body = [==[
local ALSUM, HASPLANS, SQUAD_SRC, WORDS = ...
-- (as the server's test_squad_panel_diff.lua: modules this answer looks for, not loaded here)
rawset(xi, 'hardcore', {})
rawset(xi, 'recruits', {})
rawset(_G, 'SQUAD_CIPHERS', nil)
-- the newest map server of that release: every engine squad.lua asks for is there (the cap words that hang on them)
for engine in SQUAD_SRC:gmatch("rawget%(_G, '(Squad%w+)'%)") do
    if rawget(_G, engine) == nil then rawset(_G, engine, function() return 1 end) end
end
local p = reset({})
W.squad = {
    { id = 7, slot = 1, name = 'Mira', mjob = 3, sjob = 4, jobs = { [3] = { level = 75, exp = 0 }, [4] = { level = 37, exp = 0 } }, equip = {}, race = 1, face = 0 },
    { id = 8, slot = 2, name = 'Koten', mjob = 13, sjob = 1, jobs = { [13] = { level = 75, exp = 0 }, [1] = { level = 37, exp = 0 } }, equip = {}, race = 2, face = 0 },
}
if HASPLANS then
    -- alliance_plans.lua loaded (xi.alliance.plans with its command, panel and panelState), as on a running alliance server
    rawset(xi, 'alliance', { plans = { command = function() end, panelState = function() end,
        panel = function(player) if ALSUM then player:printToPlayer(ALSUM) end end } })
    -- (panel-words) only the parts of the module that give these words
    if WORDS ~= nil then
        local has = {}
        for w in WORDS:gmatch('[^,]+') do has[w] = true end
        if not has.alliance1 then xi.alliance.plans.command = nil end
        if not has.alliance2 then xi.alliance.plans.panelState = nil end
        if has.alliance3 then xi.alliance.form = { fillByJob = function() end, roster = function() return {} end } end
    end
end
if HASPLANS then
    -- the alliance's own positions, as a party call or layout leaves them (alliance_marks.lua POS_FRONT 5, POS_AWAY 100 + n)
    p:setCharVar('SQUAD_POS_7', 5)
    p:setCharVar('SQUAD_POS_8', 112)
end
p.printed = {}
local ok, err = pcall(cmd.onTrigger, p, 'panel')
assert(ok, 'squad.lua !squad panel: ' .. tostring(err))
local out = {}
for _, l in ipairs(p.printed) do if tostring(l):sub(1, 11) == 'squadpanel:' then out[#out + 1] = l end end
return out
]==]
arg = { [0] = TESTS .. '/test_squad_item_commands.lua', LUA, ROOT .. '/scripts/globals/gambits.lua',
    -- (2026-12-17) from v0.4.30 on the ability ids are generated
    ROOT .. (readAll(ROOT .. '/scripts/enum/job_ability.codegen.lua') and '/scripts/enum/job_ability.codegen.lua' or '/scripts/enum/job_ability.lua'), ROOT .. '/sql' }
local chunk = assert((loadstring or load)(prefix .. '\nreturn (function(...)\n' .. body .. '\nend)(...)', '=compat panel'))
local realPrint = print
if MODE == 'panel-words' then
    local out = {}
    for words in tostring(arg_words or ''):gmatch('[^;]+') do
        local lines = chunk(alsum, hasPlans and words ~= 'off', readAll(LUA .. '/squad.lua'), words ~= 'off' and words or nil)
        print = realPrint
        out[#out + 1] = '@words ' .. words
        for _, l in ipairs(lines) do out[#out + 1] = l end
    end
    write(out)
    io.write(string.format('%d lines\n', #out))
    return
end
local lines = chunk(alsum, hasPlans and MODE == 'panel', readAll(LUA .. '/squad.lua'))
print = realPrint
write(lines)
io.write(string.format('%d panel lines\n', #lines))
