-- compiles every XITrove addon file without running it
local dir = arg[1]
local bad = 0
for _, name in ipairs({ 'XITrove.lua', 'client.lua', 'protocol.lua', 'ui.lua', 'theme.lua', 'view.lua', 'icons.lua', 'craftlist.lua', 'recipelist.lua', 'recipes.lua', 'recipes_ui.lua', 'xifo_ui.lua' }) do
    local fn, err = loadfile(dir .. '/' .. name)
    if fn == nil then
        bad = bad + 1
        print('  FAIL: ' .. tostring(err))
    else
        print('  ok ' .. name)
    end
end

os.exit(bad == 0 and 0 or 1)
