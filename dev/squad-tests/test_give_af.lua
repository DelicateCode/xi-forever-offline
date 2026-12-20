-- luajit test_give_af.lua <kit root>
-- Drive the Gear window's AF controls without Ashita, a live character or a trade.
local source = assert(io.open(arg[1] .. '/addons-src/servermenu/servermenu.lua', 'rb'))
local body = source:read('*a')
source:close()
local start = assert(body:find('function X.afLine(payload)', 1, true))
local stop = assert(body:find('function X.gearView(slot, d)', start, true))

local S, X, C = {}, { caps = { af1 = true }, ANSWER_WAIT = 20, lab = { on = true } }, { good = 'ok' }
local sent, clicked, shown, drops = {}, nil, {}, 0
local function noop() end
local function button(_, id)
    shown[#shown + 1] = id
    if id == clicked then
        clicked = nil
        return true
    end
end
X.dropGear = function()
    drops = drops + 1
end
X.fit = noop
local t = 0
local env =
{
    now = function() return t end,
    enqueue = function(line) sent[#sent + 1] = line end,
    itemDisplayName = function(_, name) return name end,
    button = button,
    tooltip = noop,
    dimText = noop,
    wrapped = noop,
    imgui = { SameLine = noop },
    X = X, S = S, C = C,
}
setfenv(assert(loadstring(body:sub(start, stop - 1))), setmetatable(env, { __index = _G }))()
local n = 0
local function check(ok, label)
    assert(ok, label)
    n = n + 1
end
S.gear = { slot = 2, eq = 8 }
X.caps.bags3 = true
X.afPicker(S.gear)
X.caps = {}
X.afPicker(S.gear)
check(#shown == 0, 'no AF button in bag mode or against an older server')
X.caps = { af1 = true }
for i = 1, 100 do
    X.afPicker(S.gear)
end
check(#sent == 0, 'no list requests on idle frames')
clicked = 'giveaf2'
X.afPicker(S.gear)
check(#sent == 1 and sent[1] == '/say !squad giveaf 2 8', 'ask only for this slot')
X.afLine('af|1|8|14091|52|healers_duckbills')
X.afLine('af|2|5|12640|58|healers_bliaut')
check(#S.gear.af.rows == 0, 'ignore rows for a different slot or mate')
X.afLine('af|2|8|14091|52|healers_duckbills')
X.afLine('af|2|8|14091|52|healers_duckbills')
X.afLine('afend|2|8|0')
X.afPicker(S.gear)
check(#sent == 1 and #S.gear.af.rows == 1 and shown[#shown] == 'afpiece14091', 'duplicate rows are harmless')
clicked = 'afpiece14091'
X.afPicker(S.gear)
check(#sent == 2 and sent[2] == '/say !squad giveaf 2 8 14091', 'explicit Give requests one copy')
clicked = 'afpiece14091'
X.afPicker(S.gear)
check(#sent == 2, 'no second request while waiting')
X.afLine('afend|2|8|14090')
X.afLine('afend|1|8|14091')
check(drops == 0 and X.afPending, 'ignore other replies')
X.afLine('afend|2|8|14091')
check(drops == 1 and S.gear == nil and X.afPending == nil and sent[3] == '/say !squadown stamp', 'refresh the shared collection on success')
X.afLine('afend|2|8|14091')
check(drops == 1 and #sent == 3, 'no double refresh')
S.gear = { slot = 2, eq = 8, af = { done = true, rows = { { id = 14091, level = 52 } } } }
clicked = 'afpiece14091'
X.afPicker(S.gear)
X.afLine('afend|2|8|-1')
check(X.afPending == nil and not S.gear.af and drops == 1 and not X.gearNote.color, 'no success claim for a stale offer')
X.afPending = { slot = 2, eq = 8, id = 14091, at = t }
t = 25
X.afPicker(S.gear)
check(not X.afPending and #sent == 4, 'no automatic retry after a dropped answer')
print(string.format('Squads Give AF: %d checks passed', n))
