-- Run with LuaJIT from the kit root. Use the add-on parser and drawing code.
local file = assert(io.open('addons-src/servermenu/servermenu.lua', 'rb'))
local source = file:read('*a')
file:close()
local first = assert(source:find('function X.skillsMateKey(slot)', 1, true))
local last = assert(source:find('function X.foodView(slot, d)', first, true))
local X = {
    SKILL_NAMES = { [3] = 'Sword' }, SKILL_GROUPS = { { 'c', 'Combat' } },
    SKILLS_RETRY = 10, SKILLS_REFRESH = 20, fit = function() end,
    textW = function() return 20 end, hovered = function() return true end,
}
local function ignore() end
local labels, tips, bars, header
local asks = 0
local env = setmetatable({
    enqueue = function() asks = asks + 1 end, dimText = ignore,
    X = X, S = { queue = { 1 } }, C = {}, U = { push = ignore, pop = ignore },
    now = function() return 5 end, button = ignore, gap = ignore, colorText = ignore,
    contentWidth = function() return 480 end, px = function(n) return n end,
    has = function(name) return name == 'ProgressBar' end,
    imgui = { SameLine = ignore, ProgressBar = function(n) bars[#bars + 1] = n end },
    tint = function(_, label) labels[#labels + 1] = label end,
    tooltip = function(text) tips[#tips + 1] = text end,
    wrapped = function(text) header = text end,
}, { __index = _G })
setfenv(assert(loadstring(source:sub(first, last - 1))), env)()

local function draw(...)
    labels, tips, bars = {}, {}, {}
    for _, line in ipairs({ ... }) do X.skillsLine(line) end
    X.skillsLine('1|end')
    X.skillsView(1, {})
end

draw('1|1|75|60|c|3.292.292.16,4.200.240', '1|1|75|60|c|2.90.100.2')
assert(labels[2] == '292 / 292' and bars[1] == 1)
assert(labels[4] == '200 / 240' and labels[6] == '90 / 100')
assert(header:find('include skill merits', 1, true))
assert(tips[1]:find('276 from job and level + 16 from merits', 1, true))
assert(not tips[2]:find('merits', 1, true))
draw('1|1|75|60|c|3.281.292.16')
assert(bars[1] == 281 / 292 and tips[1]:find('11 below', 1, true))
draw('1|1|75|60|c|3.297.292.16')
assert(bars[1] == 1 and tips[1]:find('5 above', 1, true))
draw('1|1|75|60|c|3.292.276')
assert(labels[2] == '292 / 276' and not header:find('merits', 1, true))
draw('1|0|75|60|c|3.276.276')
assert(labels[2] == 'cap 276' and #bars == 0)
draw('1|1|75|60|c|3.16.0')
assert(labels[2] == '16' and #bars == 0)
local mate = {slot=1, name='Adele', main='PLD', mainLevel=75, sub='WAR', subLevel=37, out=true}
env.S.mates, env.S.queue = {mate}, {}
X.skillsAsk(1)
draw('1|1|75|37|c|3.292.292.16')
assert(labels[2] == '292 / 292' and asks == 1)
X.skillsLine('1|1|75|37|c|3.292.292.16') -- missing end, then a retry after refund
X.skillsAsk(1)
draw('1|1|75|37|c|3.290.290.14')
assert(#labels == 2 and labels[2] == '290 / 290', 'a retry cannot show both the old and refunded merit caps')
assert(tips[1]:find('14 from merits', 1, true))
mate.name = 'Celia' -- same job, same level, different recruit in this slot
labels = {}
X.skillsView(1, {})
assert(#labels == 0 and asks == 3, 'a slot replacement needs a new sheet')
X.skillsView(1, {})
assert(asks == 3, 'a pending request is not duplicated every frame')
draw('1|1|75|37|c|3.276.276')
assert(labels[2] == '276 / 276' and not header:find('merits', 1, true))
mate.out = false
labels = {}
X.skillsView(1, {})
assert(#labels == 0 and asks == 4, 'dismissal hides the previous called value')
draw('1|0|75|37|c|3.276.276')
assert(labels[2] == 'cap 276' and #bars == 0)
print('18 profile checks passed')
