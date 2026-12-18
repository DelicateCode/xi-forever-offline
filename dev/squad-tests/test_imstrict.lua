-- imstrict.lua (servermenu 1.88), the strict ImGui watcher, on small hand-made frames: each fault it is meant to find is
-- found, and what the real ImGui allows is not called a fault. No add-on, no game.
--   luajit test_imstrict.lua
local HERE = (arg and arg[0] and arg[0]:match('^(.*)[/\\][^/\\]*$')) or '.'
local S = dofile(HERE .. '/../../addons-src/servermenu/imstrict.lua')
local passed, failed = 0, 0
local function check(c, label) if c then passed = passed + 1 else failed = failed + 1 io.write('FAIL: ', label, '\n') end end

-- a do-nothing ImGui: Begin* say true, buttons say false
local under = setmetatable({}, { __index = function(t, k)
    local f = function() return k:find('^Begin') ~= nil end
    rawset(t, k, f)
    return f
end })
local function run(draw)
    local st = S.new({ match = 'test_imstrict' })
    local im = S.proxy(st, under)
    st:frameBegin('t')
    local ok, err = pcall(draw, im)
    st:frameEnd()
    if not ok then st:note('error', 'draw', nil, tostring(err)) end
    local kinds = {}
    for _, v in ipairs(st:list()) do kinds[#kinds + 1] = v.kind end
    return table.concat(kinds, ','), st
end
local function finds(kind, label, draw)
    local got, st = run(draw)
    check(got == kind, label .. ': ' .. kind .. ' expected, got "' .. got .. '"')
    return st
end

finds('', 'a plain window', function(im) im.Begin('W'); im.Text('a'); im.Button('A##1'); im.SameLine(); im.Button('B##2'); im.End() end)
local st = finds('dupid', 'two buttons with one id', function(im) im.Begin('W'); im.Button('Kick##k'); im.Button('Kick##k'); im.End() end)
check(st:list()[1] and st:list()[1].where:find(':%d+') ~= nil, 'the fault says where it was drawn: ' .. tostring(st:list()[1] and st:list()[1].where))
finds('', 'one text, two ids (the whole label is the id)', function(im) im.Begin('W'); im.Button('Sure?##k'); im.Button('Kick##k2'); im.End() end)
finds('dupid', '### makes the id: two labels, one id', function(im) im.Begin('W'); im.Button('One###x'); im.Button('Two###x'); im.End() end)
finds('', 'PushID keeps two equal labels apart', function(im)
    im.Begin('W'); for i = 1, 2 do im.PushID(i); im.Button('x'); im.PopID() end; im.End() end)
finds('', 'the same label in two children', function(im)
    im.Begin('W'); im.BeginChild('a'); im.Button('x'); im.EndChild(); im.BeginChild('b'); im.Button('x'); im.EndChild(); im.End() end)
finds('', 'the same label in two windows', function(im) im.Begin('A'); im.Button('x'); im.End(); im.Begin('B'); im.Button('x'); im.End() end)
finds('dupid', 'a window begun twice in a frame appends: its ids still count once', function(im)
    im.Begin('A'); im.Button('x'); im.End(); im.Begin('A'); im.Button('x'); im.End() end)
finds('emptyid', 'an empty label at the root of a window', function(im) im.Begin('W'); im.Button(''); im.End() end)
finds('nilarg', 'a text given nil', function(im) im.Begin('W'); im.Text(nil); im.End() end)
finds('nilarg', 'a button given nil', function(im) im.Begin('W'); im.Button(nil); im.End() end)
finds('nilarg', 'a coloured text without a colour', function(im) im.Begin('W'); im.TextColored(nil, 'a'); im.End() end)
finds('format', 'a % in SetTooltip', function(im) im.Begin('W'); im.Text('a'); im.SetTooltip('50% HP'); im.End() end)
finds('', 'a %% in SetTooltip is one %', function(im) im.Begin('W'); im.Text('a'); im.SetTooltip('50%% HP'); im.End() end)
finds('', 'a % in Text and TextUnformatted is drawn as it is', function(im) im.Begin('W'); im.Text('50% HP'); im.TextUnformatted('5%'); im.End() end)
finds('format', 'a % in TextWrapped', function(im) im.Begin('W'); im.TextWrapped('5% left'); im.End() end)
finds('sameline', 'SameLine first in a window', function(im) im.Begin('W'); im.SameLine(); im.Text('a'); im.End() end)
finds('sameline', 'SameLine first in a popup', function(im) im.Begin('W'); im.Text('a'); im.OpenPopup('p'); if im.BeginPopup('p') then im.SameLine(); im.Text('b'); im.EndPopup() end im.End() end)
finds('noitem', 'IsItemHovered first in a child', function(im) im.Begin('W'); im.Text('a'); im.BeginChild('c'); im.IsItemHovered(); im.EndChild(); im.End() end)
finds('', 'IsItemHovered after a text', function(im) im.Begin('W'); im.Text('a'); im.IsItemHovered(); im.End() end)
finds('noitem', 'BeginPopupContextItem() after a text (no id)', function(im) im.Begin('W'); im.Text('a'); if im.BeginPopupContextItem() then im.EndPopup() end im.End() end)
finds('unbalanced', 'Begin without End', function(im) im.Begin('W'); im.Text('a') end)
finds('unbalanced', 'EndChild for a window', function(im) im.Begin('W'); im.EndChild(); im.End() end)
finds('unbalanced', 'a colour pushed inside a window and left there', function(im) im.Begin('W'); im.PushStyleColor(1, { 1, 1, 1, 1 }); im.End(); im.PopStyleColor() end)
finds('', 'a colour pushed before a child, popped inside it (ImGui allows it)', function(im)
    im.Begin('W'); im.PushStyleColor(1, { 1, 1, 1, 1 }); im.BeginChild('c'); im.PopStyleColor(); im.Text('a'); im.EndChild(); im.End() end)
finds('unbalanced', 'PopStyleColor with nothing pushed', function(im) im.Begin('W'); im.PopStyleColor(); im.End() end)
finds('unbalanced', 'PushID left open at End', function(im) im.Begin('W'); im.PushID('a'); im.End() end)
finds('unbalanced', 'EndPopup after a BeginPopup that said false', function(im)
    local real = rawget(under, 'BeginPopup'); rawset(under, 'BeginPopup', function() return false end)
    im.Begin('W'); im.Text('a'); im.BeginPopup('p'); im.EndPopup(); im.End()
    rawset(under, 'BeginPopup', real) end)
finds('outside', 'a button with no window', function(im) im.Button('x') end)
-- a popup opened under another id stack than its BeginPopup: never drawn (seen at the end of the next frame)
do
    local st2 = S.new({ match = 'test_imstrict' })
    local im = S.proxy(st2, under)
    for f = 1, 2 do
        st2:frameBegin('t'); im.Begin('W'); im.Text('a')
        if f == 1 then im.PushID('row'); im.OpenPopup('menu'); im.PopID() end
        if im.BeginPopup('menu') then im.EndPopup() end
        im.End(); st2:frameEnd()
    end
    check(#st2:list() == 1 and st2:list()[1].kind == 'popup', 'a popup opened inside PushID and begun outside it is never drawn')
end
-- the calls go on unchanged, and their results come back
do
    local st3 = S.new()
    local got = {}
    local im = S.proxy(st3, { Button = function(l) got[#got + 1] = l; return true, 7 end, GetCursorScreenPos = function() return 40, 60 end })
    st3:frameBegin(); st3:enter('W')
    local a, b = im.Button('x')
    local x, y = im.GetCursorScreenPos()
    st3:leave(); st3:frameEnd()
    check(got[1] == 'x' and a == true and b == 7 and x == 40 and y == 60, 'every call reaches the ImGui under it with its results')
end
-- (1.1) a call after which ImGui still names the control before it was skipped: not a doubled id; a real doubled id still is
do
    local id = 0
    local next = { A = 1, B = 2, C = 1 }
    local skip = false
    local st5 = S.new({ match = 'test_imstrict', itemId = function() return id end })
    local im = S.proxy(st5, { Begin = function() id = 99; return true end, End = function() end, Button = function(l) if not skip then id = next[l] end end })
    st5:frameBegin(); im.Begin('W'); im.Button('A'); skip = true; im.Button('B'); skip = false; im.End(); st5:frameEnd()
    check(#st5:list() == 0 and st5.skipped == 1, 'a skipped control: no fault, counted')
    st5:frameBegin(); im.Begin('W'); im.Button('A'); im.Button('B'); im.Button('C'); im.End(); st5:frameEnd()
    check(#st5:list() == 1 and st5:list()[1].kind == 'imguiid', 'ImGui\'s own id seen twice in a frame is still a fault')
end
-- patch / unpatch: the real table of the game gets its own functions back
do
    local base = { Button = function() return 'real' end }
    local t = setmetatable({}, { __index = base })
    local st4 = S.new()
    local p = S.patch(st4, t, { 'Button', 'Text' })
    check(rawget(t, 'Button') ~= nil and t.Button('a') == 'real', 'patched: the call is watched and still reaches the real one')
    S.unpatch(p)
    check(rawget(t, 'Button') == nil and t.Button == base.Button, 'unpatched: exactly as it was')
end

io.write(string.format('\npassed %d, failed %d\n', passed, failed))
os.exit(failed == 0 and 0 or 1)
