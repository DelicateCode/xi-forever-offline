-- Every Lua file of the kit's add-ons compiles (2026-12-14, alliances fix round 6). A file that does not compile is not
-- loaded in the game at all: squadally.lua once lost the whole Alliance tab to one apostrophe in a quoted string. Compile
-- only (loadfile through the LuaJIT the other tests use); nothing is run.
--   luajit test_kit_lua_compiles.lua <kit root> [<file with one path per line>]
-- Without the list it asks the shell for every .lua file under <kit root>/addons-src.
local root = assert(arg and arg[1], 'usage: test_kit_lua_compiles.lua <kit root> [<list file>]')
local files = {}
if arg[2] ~= nil then
    for line in io.lines(arg[2]) do
        if line:match('%S') then
            files[#files + 1] = line
        end
    end
else
    local windows = package.config:sub(1, 1) == '\\'
    local cmd = windows and string.format('dir /s /b "%s\\addons-src\\*.lua"', root:gsub('/', '\\'))
        or string.format('find "%s/addons-src" -name "*.lua"', root)
    local pipe = assert(io.popen(cmd))
    for line in pipe:lines() do
        files[#files + 1] = line
    end

    pipe:close()
end

local failed = 0
for _, path in ipairs(files) do
    local fn, err = loadfile(path)
    if fn == nil then
        failed = failed + 1
        io.write(string.format('FAIL: %s\n', tostring(err)))
    end
end

io.write(string.format('%d passed, %d failed\n', #files - failed, failed))
if #files == 0 then
    io.write('FAIL: no Lua file found under addons-src\n')
    os.exit(1)
end

os.exit(failed == 0 and 0 or 1)
