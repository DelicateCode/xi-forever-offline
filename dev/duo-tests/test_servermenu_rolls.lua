-- The actual profile parser and actions window with a stand-in for ImGui.
-- luajit dev/duo-tests/test_servermenu_rolls.lua [servermenu.lua]
local here = arg[0]:match('^(.*)[/\\][^/\\]*$') or '.'
local f = assert(io.open(arg[1] or here .. '/../../addons-src/servermenu/servermenu.lua', 'rb'))
local src = f:read('*a'):gsub('\r\n', '\n')
f:close()
local function grab(name)
    local a = assert(src:find('local function ' .. name .. '(', 1, true))
    local b = assert(src:find('\nend\n', a, true))
    return src:sub(a, b + 4)
end
local shown = {}
local function record(_, text) shown[#shown + 1] = text end
local function noop() end
S = { actionsOpen = { true }, sheetOpen = { true }, sheetSlot = 1 }
X = { sheetIsFor = function(d, slot) return d.slot == slot end, sheetShown = function() return S.profile end,
      windowColors = noop, pushFont = noop, popFont = noop, vars = noop }
U, C = { push = noop, pop = noop, esc = { window = noop, popup = noop } }, {}
imgui = { Begin = function() return true end, End = noop, SameLine = noop }
has, G, scaleWindow, newLine, gap = noop, noop, noop, noop, noop
px, contentWidth, now = function(n) return n end, function() return 330 end, function() return 10 end
colorText, tint, wrappedColored = record, record, record
local roman = assert(src:match('local ROMAN = %b{}'))
local loadChunk = loadstring or load
local line, draw = assert(loadChunk(roman .. '\n' .. grab('prettyName') .. grab('onSheetLine') .. grab('renderActions')
    .. 'return onSheetLine, renderActions'))()
local function sheet(fields)
    shown = {}
    line('slot|1')
    line('hdr|Mira|COR|20|WHM|10|auto|auto|Hume|15')
    line('vital|HP|290|300')
    for _, field in ipairs(fields) do line(field) end
    line('end')
    draw()
    return table.concat(shown, '\n')
end
local text = sheet({ 'ability|ninja_roll|8', 'lockedroll|chaos_roll|14|dark_knight_die', 'lockedspell|cure|1|WHM' })
assert(#S.profile.abilities == 1 and text:find('Ninja Roll', 1, true))
assert(text:find('Needs a die\nLv 14  Chaos Roll - Dark Knight Die', 1, true))
assert(#S.profile.locked == 1 and text:find('Needs a scroll\nCure', 1, true))
text = sheet({ 'ability|chaos_roll|14', 'lockedroll|invalid' })
assert(text:find('Chaos Roll', 1, true) and not text:find('Needs a die', 1, true))
assert(not text:find('Needs a scroll', 1, true))
-- On a legacy stream, the terminal count may arrive without the lockedspell rows.
-- Do not interpret a missing list as proof of mastery.
text = sheet({ 'lockedlater|0' })
assert(not text:find('every spell', 1, true), text)
text = sheet({ 'spell|dia_ii|30', 'spell|gravity|24', 'lockedlater|4|0|2|dia_ii,gravity' })
assert(text:find('Dia II, Gravity', 1, true) and text:find('shared scroll', 1, true))
assert(text:find('4 more at higher levels.', 1, true) and not text:find('every spell', 1, true))
text = sheet({ 'lockedlater|0|0|1|kurayami_ichi' })
assert(text:find('1 spell (Kurayami Ichi)', 1, true))
text = sheet({ 'lockedlater|0|0|7|dia_ii,gravity,kurayami_ichi' })
assert(text:find('7 spells (Dia II, Gravity, Kurayami Ichi, ...)', 1, true))
text = sheet({ 'lockedlater|0|1|0|' })
assert(text:find('incomplete', 1, true) and not text:find('No scrolls', 1, true))
text = sheet({ 'lockedspell|kurayami_ichi|19|NIN', 'lockedlater|0|1|0|' })
assert(text:find('Kurayami Ichi', 1, true) and not text:find('incomplete', 1, true))
assert(not text:find('Dia II', 1, true))
text = sheet({ 'lockedlater|1' })
assert(text:find('No scrolls listed', 1, true) and text:find('1 more at higher levels.', 1, true))
io.write('Profile rolls, dice, scrolls and refresh passed\n')
