-- Escape closes the windows (xifo_escape.lua): the rules by themselves, then the ten real add-ons
-- with a stand-in Ashita and ImGui. SIMULATION, not a gameplay test: whether the game itself
-- stays quiet when the key is stopped can only be seen in the game.
--   luajit dev/escape-tests/test_escape.lua       (LuaJIT: Port and the key_state part need its bit and ffi)
local HERE = (arg and arg[0] and arg[0]:match('^(.*)[/\\][^/\\]*$')) or '.'
local SRC = HERE .. '/../../addons-src/'
io.stdout:setvbuf('no')
local passed, failed = 0, 0
local function check(c, label) if c then passed = passed + 1 else failed = failed + 1 io.write('FAIL: ', label, '\n') end end
local function section(n) io.write('\n== ', n, '\n') end
local function slurp(p) local f = io.open(p, 'rb') if not f then return nil end local s = f:read('*a') f:close() return (s:gsub('\r\n', '\n')) end
local say = print
local haveFfi, ffi = pcall(require, 'ffi')

section('one file, ten identical copies')
local first = slurp(SRC .. 'servermenu/xifo_escape.lua')
for _, p in ipairs({ 'Gambits/', 'XITrove/', 'Port/port/', 'craftzilla/', 'venture/', 'chocobo/', 'weather/', 'squadtrade/', 'worldmonitor/' }) do
    check(first ~= nil and first == slurp(SRC .. p .. 'xifo_escape.lua'), p .. 'xifo_escape.lua is the same text')
end

-- ---------------------------------------------------------------- a stand-in world
local W = { handlers = {}, begun = {}, focus = nil, active = false, chatOpen = 0, install = 'no-such-folder/' }
local closedPopups = 0
local gui = setmetatable({
    Begin = function(name, open)
        W.now = name
        W.begun[name] = open or true
        return false -- (collapsed: the add-on draws no content; its End still comes)
    end,
    IsWindowFocused = function() return W.focus ~= nil and tostring(W.now):find(W.focus, 1, true) ~= nil end,
    IsAnyItemActive = function() return W.active end,
    CloseCurrentPopup = function() closedPopups = closedPopups + 1 end,
    GetIO = function() return { DisplaySize = { x = 1920, y = 1080 }, KeyCtrl = false, KeyShift = false } end,
    GetFrameHeight = function() return 20 end, GetFontSize = function() return 13 end, GetTextLineHeight = function() return 13 end,
    CalcTextSize = function(t) return #tostring(t) * 7, 13 end, GetWindowSize = function() return 800, 600 end,
    GetWindowPos = function() return 100, 100 end, GetItemRectMin = function() return 0, 0 end, GetMouseDragDelta = function() return 0, 0 end,
}, { __index = function(_, k) return function() return false end end })

local chatManager = setmetatable({ IsInputOpen = function() return W.chatOpen end }, { __index = function() return function() end end })
local quiet = setmetatable({}, { __index = function() return function() return 0 end end })
AshitaCore = {
    GetInstallPath = function() return W.install end,
    GetChatManager = function() return chatManager end,
    GetMemoryManager = function() return {
        GetParty = function() return setmetatable({ GetMemberName = function() return 'Tester' end, GetMemberServerId = function() return 7 end }, getmetatable(quiet)) end,
        GetPlayer = function() return setmetatable({ GetLoginStatus = function() return 2 end }, getmetatable(quiet)) end,
        GetEntity = function() return quiet end, GetInventory = function() return quiet end, GetTarget = function() return quiet end,
    } end,
    GetResourceManager = function() return setmetatable({}, { __index = function() return function() return nil end end }) end,
}
local clock = 1000
ashita = {
    events = { register = function(name, _, fn)
        -- (an add-on may listen twice, as Ashita allows: the Squads menu does for commands)
        local before = W.handlers[name]
        W.handlers[name] = before and function(e) before(e) fn(e) end or fn
    end, unregister = function() end },
    fs = { create_directory = function() end, exists = function() return false end },
    time = { get_tick64 = function() return clock * 1000 end },
    misc = {}, memory = setmetatable({}, { __index = function() return function() return 0 end end }),
}
-- (what Ashita's own 'common' library adds)
function T(t) return t end
function string.args(s) local out = {} for word in s:gmatch('%S+') do out[#out + 1] = word end return out end
string.fmt = string.format
function string.any(s, ...) for _, v in ipairs({ ... }) do if s == v then return true end end return false end
setmetatable(_G, { __index = function(_, k) if type(k) == 'string' and k:match('^ImGui') then return 0 end return nil end })
FLT_MAX = 3.4e38

local DOWN, HELD, UP = 0x00010001, 0x40010001, 0xC0010001
local function fire(name, e) if W.handlers[name] then W.handlers[name](e) end return e end
local function key(lparam) return fire('key', { wparam = 0x1B, lparam = lparam, blocked = false }).blocked end
local function data(down) return fire('key_data', { key = 1, down = down, blocked = false }).blocked end

section('the rules')
local E = dofile(SRC .. 'servermenu/xifo_escape.lua')
E.register('test')
local win = { true }
local other = { true }
local pop = false
local function frame()
    E.frame()
    W.now = 'A'; if win[1] then E.window(gui, 'a', win) end
    if pop and win[1] then E.popup(gui) end
    W.now = 'B'; if other[1] then E.window(gui, 'b', other) end
end
local function reset() key(UP) frame() frame() frame() frame() win[1], other[1], pop = true, true, false W.focus, W.active, W.chatOpen = nil, false, 0 frame() end

reset()
check(key(DOWN) == false and data(true) == false, 'no window has the focus: the press is the game\'s'); frame()
check(win[1] and other[1], '... and both windows stay')

reset() W.focus = 'A' frame()
check(key(DOWN) == true, 'the focused window: the press is used'); frame()
check(win[1] == false and other[1] == true, 'only the focused window closes')
W.focus = 'B' frame()
check(key(HELD) == true and data(true) == true, 'still held: kept from the game'); frame()
check(other[1] == true, 'holding the key closes nothing more')
key(UP)
check(data(true) == true, 'a reading of the game that comes just after the release is still stopped')
frame() frame() frame()
check(key(DOWN) == true, 'the next press') frame()
check(other[1] == false, '... closes the next window')

reset() W.focus = 'A' frame()
check(data(true) == true, 'the game\'s own reading comes first: stopped too')
check(win[1] == true, '... and closes nothing by itself')
check(fire('key_data', { key = 2, down = true, blocked = false }).blocked == false, 'another key is never touched')
check(fire('key', { wparam = 0x41, lparam = DOWN, blocked = false }).blocked == false, '... in the messages either')
fire('key', { wparam = 0x1B, lparam = DOWN, blocked = true }) frame()
check(win[1] == true, 'a press another add-on used already closes nothing')

reset() W.focus, W.active = 'A', true frame()
check(key(DOWN) == false, 'typing in a field: ImGui gets the message')
check(data(true) == true, '... the game does not'); frame()
check(win[1] == true, '... and the window stays')
key(UP) W.active = false frame() frame() frame()
check(key(DOWN) == true, 'typing ended: the next press') frame()
check(win[1] == false, '... closes it')

reset() W.focus, pop = 'A', true frame() closedPopups = 0
check(key(DOWN) == true, 'a list is open: used') frame()
check(closedPopups == 1 and win[1] == true, 'the list closes, the window stays') frame()
check(closedPopups == 1, '... once')

reset() W.focus = 'A' frame()
local steps = 0
E.step = function(id) steps = steps + 1 return id == 'a' and steps == 1 end
check(key(DOWN) == true, 'the add-on\'s own step first') frame()
check(win[1] == true, '... the window stays')
key(UP) frame() frame() frame() key(DOWN) frame()
check(win[1] == false, 'nothing of its own left: the window closes')
E.step = nil

for _, state in ipairs({ true, 1, 0x11 }) do
    reset() W.focus, W.chatOpen = 'A', state frame()
    check(key(DOWN) == false and data(true) == false, 'the chat line is open (' .. tostring(state) .. '): Escape is the game\'s') frame()
    check(win[1] == true, '... the window stays')
end

reset() W.focus = 'A' frame() E.enabled = function() return false end
check(key(DOWN) == false and data(true) == false, 'switched off: the press is the game\'s') frame()
check(win[1] == true, '... the window stays')
E.enabled = nil

if haveFfi then
    local buf = ffi.new('uint8_t[256]')
    reset() W.focus = 'A' frame() buf[1], buf[2] = 0x80, 0x80
    fire('key_state', { data_raw = buf })
    check(buf[1] == 0 and buf[2] == 0x80, 'the keys-down table: Escape taken out, the others left')
    reset() buf[1] = 0x80 fire('key_state', { data_raw = buf })
    check(buf[1] == 0x80, '... and left in when no window has the focus')
end

section('the choice in the Squads menu\'s settings')
local tmp = os.tmpname()
if not tmp:match('[/\\].*[/\\]') and os.getenv('TEMP') then tmp = os.getenv('TEMP') .. '/' .. tmp:gsub('^[/\\]+', '') end
local function choice(text) local f = assert(io.open(tmp, 'w')) f:write(text) f:close() return E.read_choice(tmp) end
check(choice('theme=squad\nescape_closes=false\nscale=1\n') == false, 'escape_closes=false: off')
check(choice('escape_closes=true\n') == true, 'escape_closes=true: on')
check(choice('theme=squad\n') == true and choice('') == true, 'no such line: on')
os.remove(tmp)
check(E.read_choice(tmp) == true, 'no file: on')

-- ---------------------------------------------------------------- the ten add-ons
local base = {}
for k in pairs(package.loaded) do base[k] = true end
local basePath = package.path
local function load_addon(dir, file)
    for k in pairs(package.loaded) do if not base[k] then package.loaded[k] = nil end end
    W.handlers, W.begun, W.focus, W.active, W.chatOpen = {}, {}, nil, false, 0
    package.path = SRC .. dir .. '/?.lua;' .. basePath
    package.preload.common = function() return {} end
    package.preload.imgui = function() return gui end
    package.preload.settings = function() return { load = function(d) return d end, save = function() end, register = function() end } end
    package.preload.d3d8 = function() return { get_device = function() return nil end } end
    package.preload.socket = function() return { tcp = function() return nil end, gettime = os.clock } end
    package.preload.json = function() return { decode = function() return {} end, encode = function() return '{}' end } end
    package.preload.chat = function()
        local m = {} m.append = function() return m end
        return setmetatable({}, { __index = function() return function() return m end end })
    end
    addon = { name = '', path = SRC .. dir .. '/' }
    print = function() end
    local ok, err = pcall(dofile, SRC .. dir .. '/' .. file)
    print = say
    if not ok then io.write('  ', tostring(err), '\n') end
    return ok
end
local said = {}
local function quietly(fn, ...)
    print = function(...) said[#said + 1] = tostring((...)) end
    local ok, err = pcall(fn, ...)
    print = say
    if not ok then said[#said + 1] = tostring(err) end
    return ok, err
end
-- the Gambits editor's own state (a local of its file)
local function editor_state()
    for i = 1, 60 do
        local name, value = debug.getupvalue(GambitsV2.Ed.keep_unsaved, i)
        if name == 'S' then return value end
        if name == nil then return nil end
    end
end
local function present() clock = clock + 0.02 W.begun = {} return quietly(W.handlers.d3d_present) end
local function opened(part) for name, open in pairs(W.begun) do if tostring(name):find(part, 1, true) then return open end end return nil end

for _, a in ipairs({
    { 'servermenu', 'servermenu.lua', '/menu', 'sm_menu' },
    { 'Gambits', 'Gambits.lua', '/gambits show', 'GambitsV2' },
    { 'XITrove', 'XITrove.lua', '/trove', '##XITrove' },
    { 'Port', 'Port.lua', '/port open', 'Port' },
    { 'craftzilla', 'craftzilla.lua', '/craftzilla', 'xifo_craftzilla' },
    { 'venture', 'venture.lua', '/venture', 'xifo_venture' },
    { 'chocobo', 'chocobo.lua', '/chocobo', 'xifo_chocobo' },
    { 'weather', 'weather.lua', '/weather', 'xifo_weather' },
    { 'squadtrade', 'squadtrade.lua', '/squadtrade', 'squadtrade' },
    { 'worldmonitor', 'worldmonitor.lua', '/wm', 'worldmonitor' },
}) do
    local dir, file, command, part = a[1], a[2], a[3], a[4]
    section(dir)
    said = {}
    local ok = load_addon(dir, file)
    check(ok, dir .. ' loads')
    if ok then
        check(W.handlers.key and W.handlers.key_data and W.handlers.key_state, dir .. ' listens to the keyboard')
        if W.handlers.load then quietly(W.handlers.load) end
        present()
        if not opened(part) then
            quietly(W.handlers.command, { command = command, blocked = false })
            present()
        end
        check(type(opened(part)) == 'table', dir .. ': the window is open')
        if not opened(part) then io.write('  ', table.concat(said, '\n  '), '\n') end
        check(key(DOWN) == false, dir .. ': without the focus the press is the game\'s') key(UP) present()
        check(opened(part) ~= nil, dir .. ': ... and the window stays') present() present()

        W.focus = part present()
        local open = opened(part)
        local draft
        if dir == 'Gambits' then
            draft = { num = 3, name = 'Mine', rules = { 'a rule' }, dirty = true }
            local S = editor_state()
            check(type(S) == 'table', 'Gambits: the editor\'s state can be seen')
            if S then S.draft = draft end
        end

        check(key(DOWN) == true, dir .. ': with the focus the press is used')
        check(data(true) == true, dir .. ': ... and kept from the game') present()
        open = opened(part) -- (World monitor makes a new one every frame)
        check(type(open) == 'table' and open[1] == false, dir .. ': the window closes') present()
        check(opened(part) == nil, dir .. ': ... and is not drawn any more')
        if draft then
            local S = editor_state()
            check(S and S.draft == draft and draft.dirty == true and draft.rules[1] == 'a rule', 'Gambits: unsaved changes are still there')
        end
        key(UP)
    end
end

section('what never closes')
local menu = slurp(SRC .. 'servermenu/servermenu.lua')
local _, windows = menu:gsub('U%.esc%.window%(', '')
check(windows == 3, 'the Squads menu: the menu, the Profile and Spells only (not the button, the Camp bar or the Orders bar)')
check(menu:find("'Close windows with Escape##smescape'", 1, true) and menu:find("escape_closes = 'true'", 1, true), 'the tick is in Options, on from the start')

io.write(string.format('\nescape: %d passed, %d failed\n', passed, failed))
os.exit(failed == 0 and 0 or 1)
