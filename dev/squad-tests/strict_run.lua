-- Runs a test that has its own ImGui stand-in with the strict watcher of the add-ons (servermenu 1.88,
-- addons-src/servermenu/imstrict.lua) around it: whatever the test puts into package.loaded['imgui'] is watched, and every
-- d3d_present handler an add-on registers is one frame. The test runs unchanged; at its end each fault the watcher
-- found is a FAIL line and the exit code is 1 when there is one. Faults outside a frame are not looked for (a test that
-- calls drawing functions without the add-on's present handler is not checked).
--   luajit strict_run.lua <test.lua> [<its arguments>]
local HERE = (arg and arg[0] and arg[0]:match('^(.*)[/\\][^/\\]*$')) or '.'
local TEST = assert(arg and arg[1], 'usage: strict_run.lua <test.lua> [args]')
local S = dofile(HERE .. '/../../addons-src/servermenu/imstrict.lua')
local st = S.new({ match = 'addons%-src/', onlyInFrame = true })
local frames = 0

-- package.loaded['imgui']: kept beside the table, handed out watched
local shadow = nil
local loaded = package.loaded
local saved = rawget(loaded, 'imgui')
rawset(loaded, 'imgui', nil)
setmetatable(loaded, {
    __index = function(_, k) if k == 'imgui' then return shadow end end,
    __newindex = function(t, k, v)
        if k == 'imgui' then shadow = (type(v) == 'table') and S.proxy(st, v) or v; return end
        rawset(t, k, v)
    end,
})
if saved ~= nil then loaded.imgui = saved end

-- the present handlers: one frame each
local function wrapEvents(a)
    if type(a) ~= 'table' or type(a.events) ~= 'table' or type(a.events.register) ~= 'function' then return a end
    local register = a.events.register
    a.events.register = function(name, key, fn, ...)
        if name == 'd3d_present' and type(fn) == 'function' then
            local inner = fn
            fn = function(...)
                frames = frames + 1
                st:frameBegin()
                local r = { pcall(inner, ...) }
                st:frameEnd()
                if not r[1] then error(r[2], 0) end
                return unpack(r, 2)
            end
        end
        return register(name, key, fn, ...)
    end
    return a
end
local unpack = unpack or table.unpack
local G = getmetatable(_G)
setmetatable(_G, {
    __newindex = function(t, k, v)
        if k == 'ashita' then v = wrapEvents(v) end
        rawset(t, k, v)
    end,
    __index = G and G.__index or nil,
})

local function report()
    local n = 0
    for _, v in ipairs(st:list()) do
        n = n + 1
        io.write('FAIL: strict ', S.describe(v), '\n')
    end
    io.write(string.format('strict watcher: %d frames watched, %d ImGui calls, %d faults\n', frames, st.calls or 0, n))
    return n
end
local exit = os.exit
os.exit = function(code, ...)
    local n = report()
    if n > 0 and (code == nil or code == 0 or code == true) then code = 1 end
    return exit(code, ...)
end
local given = arg
arg = { [0] = TEST }
for i = 2, #given do arg[i - 1] = given[i] end
dofile(TEST)
local n = report()
exit(n > 0 and 1 or 0)
