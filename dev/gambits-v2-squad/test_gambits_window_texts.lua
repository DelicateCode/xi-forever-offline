-- The immunity list of the Gambits window names each Sleep by the element the server gives it: a monster immune to light Sleep
-- is immune to the spells of the element light (status_effect_tables.lua getAssociatedImmunity).
--   luajit test_gambits_window_texts.lua <kit addons-src/Gambits> <server repo>
local ADDON, SERVER = arg[1], arg[2]
assert(ADDON and SERVER, 'usage: test_gambits_window_texts.lua <addon folder> <server repo>')
local passed, failed = 0, 0
local function check(ok, label)
    if ok then
        passed = passed + 1
    else
        failed = failed + 1
        print(string.format('FAIL: %s', label))
    end
end

local function read(path)
    local f = assert(io.open(path, 'rb'))
    local text = f:read('*a'):gsub('\r\n', '\n')
    f:close()
    return text
end

local editor = read(string.format('%s/squad_editor.lua', ADDON))
local spells = string.format('\n%s', read(string.format('%s/data/spells.yaml', SERVER)))
local labels = { light = editor:match("LIGHT_SLEEP = '([^']+)'"), dark = editor:match("DARK_SLEEP = '([^']+)'") }
check(labels.light ~= nil and labels.dark ~= nil, 'the window names both')

for _, spell in ipairs({ { 'sleep', 'Sleep' }, { 'sleep_ii', 'Sleep II' }, { 'repose', 'Repose' }, { 'foe_lullaby', 'Lullaby' } }) do
    local element = spells:match(string.format('\n  %s:\n.-element:%%s+(%%a+)', spell[1]))
    local named = {}
    for name in (labels[element] or ''):gsub('^.-: ', ''):gsub('%)$', ''):gmatch('[^,]+') do
        named[name:gsub('^ ', '')] = true
    end

    check(named[spell[2]] == true, string.format('%s is %s: named there (%s)', spell[2], tostring(element), tostring(labels[element])))
end

print(string.format('passed %d, failed %d', passed, failed))
os.exit(failed == 0 and 0 or 1)
