-----------------------------------
-- xgui.lua: the window drawing the Gambits add-on asks for, outside the game (XI: Forever Offline, XIFO app).
--
-- In game the add-on draws its window with Ashita's ImGui. Here the same add-on files run unchanged in a Lua 5.1
-- engine inside a web page, and this file stands in for require('imgui'): it lays the window out the way ImGui does
-- (cursor, lines, same-line, frames, children that scroll, a drop-down, tooltips) and writes what to draw as a list of
-- plain lines. The page (gambits.js) draws that list on a canvas and sends back the pointer and the typed text.
-- Only what the add-on calls is here. A call the add-on makes that is missing shows in the page's own log.
--
-- One frame:  X._begin(input)  ->  the add-on draws (Begin ... End)  ->  X._finish() returns the drawing list.
-----------------------------------
local X = {}

local floor, max, min = math.floor, math.max, math.min
local fmt = string.format

-- ---------------------------------------------------------------- names the add-on reads with rawget(_G, ...)
local COLS = { 'Text', 'TextDisabled', 'WindowBg', 'ChildBg', 'PopupBg', 'Border', 'BorderShadow', 'FrameBg', 'FrameBgHovered',
    'FrameBgActive', 'TitleBg', 'TitleBgActive', 'TitleBgCollapsed', 'MenuBarBg', 'ScrollbarBg', 'ScrollbarGrab',
    'ScrollbarGrabHovered', 'ScrollbarGrabActive', 'CheckMark', 'SliderGrab', 'SliderGrabActive', 'Button', 'ButtonHovered',
    'ButtonActive', 'Header', 'HeaderHovered', 'HeaderActive', 'Separator', 'SeparatorHovered', 'SeparatorActive',
    'ResizeGrip', 'ResizeGripHovered', 'ResizeGripActive', 'Tab', 'TabHovered', 'TabActive', 'TabUnfocused',
    'TabUnfocusedActive', 'PlotLines', 'PlotLinesHovered', 'PlotHistogram', 'PlotHistogramHovered', 'TableHeaderBg',
    'TableBorderStrong', 'TableBorderLight', 'TableRowBg', 'TableRowBgAlt', 'TextSelectedBg', 'DragDropTarget',
    'NavHighlight', 'NavWindowingHighlight', 'NavWindowingDimBg', 'ModalWindowDimBg' }
local VARS = { 'Alpha', 'DisabledAlpha', 'WindowPadding', 'WindowRounding', 'WindowBorderSize', 'WindowMinSize',
    'WindowTitleAlign', 'ChildRounding', 'ChildBorderSize', 'PopupRounding', 'PopupBorderSize', 'FramePadding',
    'FrameRounding', 'FrameBorderSize', 'ItemSpacing', 'ItemInnerSpacing', 'IndentSpacing', 'CellPadding',
    'ScrollbarSize', 'ScrollbarRounding', 'GrabMinSize', 'GrabRounding', 'TabRounding' }
local C, V = {}, {}
for i, name in ipairs(COLS) do
    C[name] = i - 1
    _G['ImGuiCol_' .. name] = i - 1
end

for i, name in ipairs(VARS) do
    V[name] = i - 1
    _G['ImGuiStyleVar_' .. name] = i - 1
end

_G.ImGuiCond_Always, _G.ImGuiCond_Once, _G.ImGuiCond_FirstUseEver = 1, 2, 4
_G.ImGuiDir_Left, _G.ImGuiDir_Right, _G.ImGuiDir_Up, _G.ImGuiDir_Down = 0, 1, 2, 3
_G.ImGuiChildFlags_None, _G.ImGuiChildFlags_Borders = 0, 1
_G.ImGuiWindowFlags_None, _G.ImGuiWindowFlags_NoMove, _G.ImGuiWindowFlags_NoCollapse = 0, 4, 32
_G.ImGuiInputTextFlags_ReadOnly = 16384
_G.ImGuiMouseCursor_Arrow, _G.ImGuiMouseCursor_ResizeNS, _G.ImGuiMouseCursor_ResizeEW = 0, 3, 4
_G.FLT_MAX = 3.0e38

-- ---------------------------------------------------------------- state kept between frames
local S = {
    display = { w = 1080, h = 640 },
    baseFont = 14,                 -- px at the add-on's Size 100 %
    adv = {}, advOther = 0.56,     -- the width of a character, as a part of the font size (the page measures them)
    mouse = { x = -1, y = -1, down = false, clicked = false, released = false, dbl = false, wheel = 0 },
    active = nil, dragFrom = nil,
    scroll = {}, content = {}, open = {}, combo = nil, popupRect = nil,
    edits = {}, blurred = {}, edited = {},
    tipSize = { w = 0, h = 0 },
    touch = false,
}
X._S = S

local F -- this frame

local function defaultColors()
    local c = {}
    c[C.Text] = { 1, 1, 1, 1 }
    c[C.TextDisabled] = { 0.5, 0.5, 0.5, 1 }
    c[C.WindowBg] = { 0.06, 0.06, 0.06, 1 }
    c[C.ChildBg] = { 0, 0, 0, 0 }
    c[C.PopupBg] = { 0.08, 0.08, 0.08, 0.98 }
    c[C.Border] = { 0.43, 0.43, 0.5, 0.5 }
    c[C.FrameBg] = { 0.16, 0.29, 0.48, 0.54 }
    c[C.FrameBgHovered] = { 0.26, 0.59, 0.98, 0.4 }
    c[C.FrameBgActive] = { 0.26, 0.59, 0.98, 0.67 }
    c[C.TitleBg] = { 0.04, 0.04, 0.04, 1 }
    c[C.TitleBgActive] = { 0.16, 0.29, 0.48, 1 }
    c[C.TitleBgCollapsed] = { 0, 0, 0, 0.51 }
    c[C.ScrollbarBg] = { 0.02, 0.02, 0.02, 0.53 }
    c[C.ScrollbarGrab] = { 0.31, 0.31, 0.31, 1 }
    c[C.ScrollbarGrabHovered] = { 0.41, 0.41, 0.41, 1 }
    c[C.ScrollbarGrabActive] = { 0.51, 0.51, 0.51, 1 }
    c[C.CheckMark] = { 0.26, 0.59, 0.98, 1 }
    c[C.SliderGrab] = { 0.24, 0.52, 0.88, 1 }
    c[C.Button] = { 0.26, 0.59, 0.98, 0.4 }
    c[C.ButtonHovered] = { 0.26, 0.59, 0.98, 1 }
    c[C.ButtonActive] = { 0.06, 0.53, 0.98, 1 }
    c[C.Header] = { 0.26, 0.59, 0.98, 0.31 }
    c[C.HeaderHovered] = { 0.26, 0.59, 0.98, 0.8 }
    c[C.HeaderActive] = { 0.26, 0.59, 0.98, 1 }
    c[C.Separator] = { 0.43, 0.43, 0.5, 0.5 }
    return c
end

local function defaultVars()
    local v = {}
    v[V.WindowPadding] = { 8, 8 }
    v[V.FramePadding] = { 4, 3 }
    v[V.ItemSpacing] = { 8, 4 }
    v[V.ItemInnerSpacing] = { 4, 4 }
    v[V.WindowRounding], v[V.ChildRounding], v[V.FrameRounding], v[V.PopupRounding] = 0, 0, 0, 0
    v[V.FrameBorderSize] = 0
    v[V.ScrollbarSize] = 14
    return v
end

-- ---------------------------------------------------------------- small helpers
local function num2(a, b)
    if type(a) == 'table' then
        return tonumber(a[1] or a.x) or 0, tonumber(a[2] or a.y) or 0
    end

    return tonumber(a) or 0, tonumber(b) or 0
end

local function css(col, alpha)
    if type(col) ~= 'table' then
        return '255,255,255,1'
    end

    local a = (tonumber(col[4] or col.w) or 1) * (alpha or 1)
    return fmt('%d,%d,%d,%.3f', floor((tonumber(col[1] or col.x) or 0) * 255 + 0.5), floor((tonumber(col[2] or col.y) or 0) * 255 + 0.5),
        floor((tonumber(col[3] or col.z) or 0) * 255 + 0.5), a)
end

local ESC = { ['\\'] = '\\\\', ['\n'] = '\\n', ['\t'] = '\\t', ['\r'] = '' }
local function esc(text)
    return (string.gsub(tostring(text or ''), '[\\\n\t\r]', ESC))
end

local function col(id)
    return css(F.colors[id], F.disabled > 0 and 0.5 or 1)
end

local function var(id)
    return F.vars[id]
end

local function fontSize()
    return F and F.font or S.baseFont
end

-- the width of one line of text at the size in use
local widths = setmetatable({}, { __mode = 'k' })
local function lineWidth(text, size)
    local w = 0
    local adv, other = S.adv, S.advOther
    for i = 1, #text do
        local b = string.byte(text, i)
        if b < 128 then
            w = w + (adv[b] or other)
        elseif b >= 192 then
            w = w + other -- (the first byte of a character outside ASCII; its other bytes add nothing)
        end
    end

    return w * size
end

-- cuts a text into lines no wider than wrap (nil = only at its own line ends) -> lines, width, height
local function layoutText(text, wrap)
    text = tostring(text or '')
    local size = fontSize()
    local lines, widest = {}, 0
    for raw in string.gmatch(text .. '\n', '(.-)\n') do
        if wrap and wrap > 0 and lineWidth(raw, size) > wrap then
            local line, lineW = '', 0
            for word, gap in string.gmatch(raw, '(%S*)(%s*)') do
                if word ~= '' or gap ~= '' then
                    local ww = lineWidth(word, size)
                    if line ~= '' and lineW + ww > wrap then
                        lines[#lines + 1] = (string.gsub(line, '%s+$', ''))
                        widest = max(widest, lineWidth(lines[#lines], size))
                        line, lineW = '', 0
                    end

                    -- a word wider than the line is cut where it must be
                    while ww > wrap and #word > 1 do
                        local cut = #word
                        while cut > 1 and lineWidth(string.sub(word, 1, cut), size) > wrap do
                            cut = cut - 1
                        end

                        lines[#lines + 1] = string.sub(word, 1, cut)
                        widest = max(widest, lineWidth(lines[#lines], size))
                        word = string.sub(word, cut + 1)
                        ww = lineWidth(word, size)
                    end

                    line = line .. word .. gap
                    lineW = lineW + ww + lineWidth(gap, size)
                end
            end

            lines[#lines + 1] = (string.gsub(line, '%s+$', ''))
            widest = max(widest, lineWidth(lines[#lines], size))
        else
            lines[#lines + 1] = raw
            widest = max(widest, lineWidth(raw, size))
        end
    end

    return lines, widest, #lines * size
end

local function visible(label)
    label = tostring(label or '')
    local at = string.find(label, '##', 1, true)
    return at and string.sub(label, 1, at - 1) or label
end

local function idOf(label)
    label = tostring(label or '')
    local at = string.find(label, '###', 1, true)
    if at then
        label = string.sub(label, at)
    end

    return table.concat(F.ids, '/') .. '/' .. label
end

-- ---------------------------------------------------------------- the drawing list
local function emit(...)
    local buf = F.bufs[F.layer]
    buf[#buf + 1] = table.concat({ ... }, '\t')
end

local function rect(x, y, w, h, color, rounding)
    emit('R', fmt('%.1f', x), fmt('%.1f', y), fmt('%.1f', w), fmt('%.1f', h), color, rounding or 0)
end

local function border(x, y, w, h, color, rounding)
    emit('B', fmt('%.1f', x), fmt('%.1f', y), fmt('%.1f', w), fmt('%.1f', h), color, rounding or 0)
end

local function textAt(x, y, color, text)
    if text ~= '' then
        emit('T', fmt('%.1f', x), fmt('%.1f', y), color, fmt('%.2f', fontSize()), esc(text))
    end
end

-- ---------------------------------------------------------------- regions (the window, a child, a drop-down, a tooltip)
local function region()
    return F.regions[#F.regions]
end

local function pushRegion(r)
    r.cx, r.cy = r.x + r.pad, r.y + r.pad - r.scroll
    r.startX = r.cx
    r.lineH, r.prevLineH, r.baseOff, r.prevBaseOff = 0, 0, 0, 0
    r.prevX, r.prevY = r.cx, r.cy
    r.maxX, r.maxY = r.cx, r.cy
    r.right = r.x + r.w - r.pad - (r.bar and var(V.ScrollbarSize) or 0)
    r.bottom = r.y + r.h - r.pad
    r.layer = F.layer
    F.regions[#F.regions + 1] = r
    emit('[', fmt('%.1f', r.x), fmt('%.1f', r.y), fmt('%.1f', r.w), fmt('%.1f', r.h))
end

local function inRect(px, py, x, y, w, h)
    return px >= x and px < x + w and py >= y and py < y + h
end

-- the scroll bar of a region, and the wheel
local function finishScroll(r)
    local contentH = r.maxY - (r.y + r.pad - r.scroll) + r.pad
    S.content[r.id] = contentH
    local most = max(0, contentH - r.h)
    local sc = S.scroll[r.id] or 0
    local m = S.mouse
    if most > 0 then
        local bw = var(V.ScrollbarSize)
        local bx = r.x + r.w - bw
        local grabH = max(24, r.h * r.h / contentH)
        local grabY = r.y + (r.h - grabH) * (sc / most)
        local id = r.id .. '#bar'
        local over = inRect(m.x, m.y, bx, r.y, bw, r.h) and F.layer >= F.topLayer
        if over and m.clicked then
            S.active = id
            S.barFrom = { y = m.y, sc = sc }
            if not inRect(m.x, m.y, bx, grabY, bw, grabH) then
                sc = (m.y - r.y - grabH / 2) / max(1, r.h - grabH) * most
                S.barFrom.sc = sc
            end
        end

        if S.active == id and m.down and S.barFrom then
            sc = S.barFrom.sc + (m.y - S.barFrom.y) / max(1, r.h - grabH) * most
        end

        rect(bx, r.y, bw, r.h, col(C.ScrollbarBg), 0)
        rect(bx + 2, grabY, bw - 4, grabH, col(S.active == id and C.ScrollbarGrabActive or (over and C.ScrollbarGrabHovered or C.ScrollbarGrab)), 3)
    end

    if m.wheel ~= 0 and not F.wheelUsed and most > 0 and inRect(m.x, m.y, r.x, r.y, r.w, r.h) and F.layer >= F.topLayer then
        sc = sc + m.wheel
        F.wheelUsed = true
    end

    sc = max(0, min(most, sc))
    S.scroll[r.id] = sc
    r.barNext = most > 0
    S.content[r.id .. '#bar'] = most > 0
end

local function popRegion()
    local r = table.remove(F.regions)
    finishScroll(r)
    emit(']')
    return r
end

-- ---------------------------------------------------------------- layout (ImGui's ItemSize / SameLine)
local function itemSize(w, h, base)
    local r = region()
    local sp = var(V.ItemSpacing)
    local off = (base and base >= 0) and max(0, r.baseOff - base) or 0
    local lineY = r.same and r.prevY or r.cy
    local lineH = max(r.lineH, r.cy - lineY + h + off)
    r.prevX, r.prevY = r.cx + w, lineY
    r.maxX = max(r.maxX, r.prevX)
    r.cx = r.startX
    r.cy = floor(lineY + lineH + sp[2])
    r.maxY = max(r.maxY, r.cy - sp[2])
    r.prevLineH, r.lineH = lineH, 0
    r.prevBaseOff, r.baseOff = max(r.baseOff, base or 0), 0
    r.same = false
end

local function setLast(id, x, y, w, h, hovered)
    local L = F.last
    L.id, L.x, L.y, L.w, L.h, L.hovered = id, x, y, w, h, hovered
end

local function clipped(r, px, py)
    for i = #F.regions, 1, -1 do
        local q = F.regions[i]
        if not inRect(px, py, q.x, q.y, q.w, q.h) then
            return false
        end

        if q.root then
            break
        end
    end

    return true
end

local function hoverable(x, y, w, h)
    local m = S.mouse
    if F.disabled > 0 or F.layer < F.topLayer then
        return false
    end

    return inRect(m.x, m.y, x, y, w, h) and clipped(region(), m.x, m.y)
end

-- a control that can be pressed -> pressed, hovered, held
local function behave(id, x, y, w, h)
    local m = S.mouse
    local hovered = hoverable(x, y, w, h)
    if hovered and m.clicked and S.active == nil then
        S.active = id
        S.dragFrom = { x = m.x, y = m.y }
    end

    local held = S.active == id and m.down
    local pressed = false
    if S.active == id and m.released then
        pressed = hovered
    end

    setLast(id, x, y, w, h, hovered)
    return pressed, hovered, held
end

local function avail()
    local r = region()
    return max(0, r.right - r.cx), max(0, r.bottom - r.cy)
end

local function itemWidth()
    local w = F.nextWidth
    F.nextWidth = nil
    local r = region()
    if w == nil then
        w = floor((r.right - r.startX) * 0.65)
    elseif w < 0 then
        w = max(1, (r.right - r.cx) + w)
    end

    return max(1, min(w, max(8, r.right - r.cx)))
end

local function frameH()
    return fontSize() + var(V.FramePadding)[2] * 2
end

local function drawFrame(x, y, w, h, colorId, rounding)
    rect(x, y, w, h, col(colorId), rounding or var(V.FrameRounding))
    if (var(V.FrameBorderSize) or 0) > 0 then
        border(x, y, w, h, col(C.Border), rounding or var(V.FrameRounding))
    end
end

-- ---------------------------------------------------------------- the frame
function X._setup(cfg)
    S.display.w, S.display.h = cfg.w or S.display.w, cfg.h or S.display.h
    S.baseFont = cfg.font or S.baseFont
    S.touch = cfg.touch == true
    if cfg.adv then
        S.adv = {}
        local i = 32
        for part in string.gmatch(cfg.adv, '[^,]+') do
            S.adv[i] = tonumber(part)
            i = i + 1
        end

        S.advOther = tonumber(cfg.advOther) or S.advOther
    end
end

function X._begin(inp)
    local m = S.mouse
    m.x, m.y = inp.x or m.x, inp.y or m.y
    m.clicked = inp.clicked == true
    m.released = inp.released == true
    m.down = inp.down == true
    m.dbl = inp.dbl == true
    m.wheel = inp.wheel or 0
    S.display.w, S.display.h = inp.w or S.display.w, inp.h or S.display.h
    F = {
        bufs = { {}, {}, {} }, layer = 1, topLayer = 1,
        regions = {}, ids = { 'w' }, colors = defaultColors(), vars = defaultVars(),
        colorStack = {}, varStack = {}, fontStack = {}, wrapStack = {},
        font = S.baseFont, disabled = 0, last = {}, cursor = nil, out = {},
    }
    -- a drop-down that is open takes every press: one outside it closes it
    if S.combo and S.popupRect then
        F.topLayer = 2
        local p = S.popupRect
        if m.clicked and not inRect(m.x, m.y, p.x, p.y, p.w, p.h) and not inRect(m.x, m.y, p.fx, p.fy, p.fw, p.fh) then
            S.combo, S.popupRect = nil, nil
            F.topLayer = 1
            m.clicked = false
        end
    end

    for id, text in pairs(inp.edits or {}) do
        S.edits[id] = text
        S.edited[id] = true
    end

    for _, id in ipairs(inp.blurs or {}) do
        S.blurred[id] = true
    end
end

function X._finish()
    while #F.regions > 0 do
        popRegion() -- (an error in the add-on's drawing left a region open)
    end

    if S.mouse.released or not S.mouse.down then
        S.active = nil
    end

    S.edits = {}
    for id in pairs(S.blurred) do
        S.edited[id] = nil
    end

    S.blurred = {}
    local parts = {}
    for layer = 1, 3 do
        for _, line in ipairs(F.bufs[layer]) do
            parts[#parts + 1] = line
        end
    end

    if F.cursor then
        parts[#parts + 1] = 'M\t' .. F.cursor
    end

    for _, line in ipairs(F.out) do
        parts[#parts + 1] = line
    end

    local text = table.concat(parts, '\n')
    F = nil
    return text
end

-- ---------------------------------------------------------------- windows
function X.SetNextWindowSize() end
function X.SetNextWindowSizeConstraints() end
function X.SetNextWindowPos() end

function X.Begin(title, open, flags)
    local r = { id = 'win:' .. tostring(title), x = 0, y = 0, w = S.display.w, h = S.display.h, root = true }
    r.pad = var(V.WindowPadding)[1]
    r.scroll = S.scroll[r.id] or 0
    r.bar = S.content[r.id .. '#bar'] == true
    rect(0, 0, r.w, r.h, col(C.WindowBg), 0)
    F.ids[#F.ids + 1] = tostring(title)
    pushRegion(r)
    return true
end

function X.End()
    if #F.regions > 0 then
        popRegion()
        table.remove(F.ids)
    end
end

function X.BeginChild(id, size, flags)
    local p = region()
    local sw, sh = num2(size)
    local aw, ah = avail()
    local w = sw > 0 and sw or max(4, aw + sw)
    local h = sh > 0 and sh or max(4, ah + sh)
    local bordered = flags == true or (type(flags) == 'number' and flags % 2 == 1)
    local r = { id = idOf(id), x = p.cx, y = p.cy, w = w, h = h }
    r.pad = bordered and var(V.WindowPadding)[1] or 0
    r.scroll = S.scroll[r.id] or 0
    r.bar = S.content[r.id .. '#bar'] == true
    local bg = F.colors[C.ChildBg]
    if bg and (bg[4] or 0) > 0 then
        rect(r.x, r.y, w, h, col(C.ChildBg), var(V.ChildRounding))
    end

    if bordered then
        border(r.x, r.y, w, h, col(C.Border), var(V.ChildRounding))
    end

    F.ids[#F.ids + 1] = tostring(id)
    pushRegion(r)
    return true
end

function X.EndChild()
    local r = popRegion()
    table.remove(F.ids)
    itemSize(r.w, r.h)
    setLast(r.id, r.x, r.y, r.w, r.h, hoverable(r.x, r.y, r.w, r.h))
end

-- ---------------------------------------------------------------- stacks
function X.PushStyleColor(id, color)
    F.colorStack[#F.colorStack + 1] = { id, F.colors[id] }
    if type(color) == 'number' then
        local n = color
        local r, g, b = n % 256, floor(n / 256) % 256, floor(n / 65536) % 256
        color = { r / 255, g / 255, b / 255, (floor(n / 16777216) % 256) / 255 }
    end

    F.colors[id] = color
end

function X.PopStyleColor(count)
    for _ = 1, count or 1 do
        local top = table.remove(F.colorStack)
        if top then
            F.colors[top[1]] = top[2]
        end
    end
end

function X.PushStyleVar(id, value, y)
    F.varStack[#F.varStack + 1] = { id, F.vars[id] }
    if type(value) == 'number' and type(y) == 'number' then
        value = { value, y }
    end

    F.vars[id] = value
end

function X.PopStyleVar(count)
    for _ = 1, count or 1 do
        local top = table.remove(F.varStack)
        if top then
            F.vars[top[1]] = top[2]
        end
    end
end

function X.GetFont()
    return { name = 'page' }
end

function X.GetFontSize()
    return fontSize()
end

function X.PushFont(font, size)
    F.fontStack[#F.fontStack + 1] = F.font
    if type(size) == 'number' and size > 0 then
        F.font = size
    end
end

function X.PopFont()
    F.font = table.remove(F.fontStack) or S.baseFont
end

function X.SetWindowFontScale(scale)
    F.font = S.baseFont * (tonumber(scale) or 1)
end

function X.PushID(id)
    F.ids[#F.ids + 1] = tostring(id)
end

function X.PopID()
    if #F.ids > 1 then
        table.remove(F.ids)
    end
end

function X.BeginDisabled(on)
    F.disabledStack = F.disabledStack or {}
    local add = (on == nil or on == true) and 1 or 0
    F.disabledStack[#F.disabledStack + 1] = add
    F.disabled = F.disabled + add
end

function X.EndDisabled()
    local add = table.remove(F.disabledStack or {}) or 0
    F.disabled = max(0, F.disabled - add)
end

function X.PushTextWrapPos(x)
    F.wrapStack[#F.wrapStack + 1] = tonumber(x) or 0
end

function X.PopTextWrapPos()
    table.remove(F.wrapStack)
end

function X.SetNextItemWidth(w)
    F.nextWidth = tonumber(w)
end

function X.SetNextItemOpen(open)
    F.nextOpen = open == true
end

-- ---------------------------------------------------------------- layout calls
function X.SameLine(offset, spacing)
    local r = region()
    offset, spacing = tonumber(offset) or 0, tonumber(spacing) or -1
    if offset ~= 0 then
        r.cx = r.x + offset + max(0, spacing)
    else
        r.cx = r.prevX + (spacing < 0 and var(V.ItemSpacing)[1] or spacing)
    end

    r.cy = r.prevY
    r.lineH, r.baseOff = r.prevLineH, r.prevBaseOff
    r.same = true
end

function X.NewLine()
    local r = region()
    local was = r.same
    r.same = false
    if r.lineH > 0 or was then
        itemSize(0, max(0, r.lineH))
    else
        itemSize(0, fontSize())
    end
end

function X.Spacing()
    itemSize(0, 0)
end

function X.Dummy(size)
    local w, h = num2(size)
    itemSize(w, h)
end

function X.Separator()
    local r = region()
    emit('R', fmt('%.1f', r.x + (r.root and 0 or 0)), fmt('%.1f', r.cy), fmt('%.1f', r.w - (r.bar and var(V.ScrollbarSize) or 0)), '1', col(C.Separator), 0)
    itemSize(0, 1)
end

function X.AlignTextToFramePadding()
    local r = region()
    local pad = var(V.FramePadding)[2]
    r.lineH = max(r.lineH, fontSize() + pad * 2)
    r.baseOff = max(r.baseOff, pad)
end

function X.SetCursorPosX(x)
    local r = region()
    r.cx = r.x + (tonumber(x) or 0)
    r.maxX = max(r.maxX, r.cx)
end

function X.GetCursorPosX()
    local r = region()
    return r.cx - r.x
end

function X.GetCursorPosY()
    local r = region()
    return r.cy - r.y + r.scroll
end

function X.SetCursorPosY(y)
    local r = region()
    r.cy = r.y - r.scroll + (tonumber(y) or 0)
    r.maxY = max(r.maxY, r.cy)
end

function X.GetCursorScreenPos()
    local r = region()
    return r.cx, r.cy
end

function X.GetContentRegionAvail()
    return avail()
end

function X.GetWindowSize()
    local r = region()
    return r.w, r.h
end

function X.GetWindowWidth()
    return region().w
end

function X.GetFrameHeight()
    return frameH()
end

function X.GetFrameHeightWithSpacing()
    return frameH() + var(V.ItemSpacing)[2]
end

function X.GetTextLineHeight()
    return fontSize()
end

function X.GetTextLineHeightWithSpacing()
    return fontSize() + var(V.ItemSpacing)[2]
end

function X.CalcTextSize(text)
    local _, w, h = layoutText(visible(text))
    return w, h
end

function X.GetIO()
    return { DisplaySize = { x = S.display.w, y = S.display.h } }
end

-- ---------------------------------------------------------------- text
local function wrapWidth()
    local wrapAt = F.wrapStack[#F.wrapStack]
    if wrapAt == nil then
        return nil
    end

    local r = region()
    if wrapAt == 0 then
        return max(40, r.right - r.cx)
    end

    return max(40, r.x + wrapAt - r.cx)
end

local function drawText(text, color, wrap)
    local r = region()
    local lines, w, h = layoutText(text, wrap)
    local x, y = r.cx, r.cy + r.baseOff
    local size = fontSize()
    for i, line in ipairs(lines) do
        textAt(x, y + (i - 1) * size, color, line)
    end

    setLast(nil, x, y, w, h, hoverable(x, y, w, h))
    itemSize(w, h, 0)
end

function X.TextUnformatted(text)
    drawText(text, col(C.Text), wrapWidth())
end

function X.Text(text)
    drawText(text, col(C.Text), wrapWidth())
end

function X.TextColored(color, text)
    drawText(text, css(color, F.disabled > 0 and 0.5 or 1), wrapWidth())
end

function X.TextDisabled(text)
    drawText(text, col(C.TextDisabled), wrapWidth())
end

function X.TextWrapped(text)
    local r = region()
    drawText(text, col(C.Text), max(40, r.right - r.cx))
end

-- ---------------------------------------------------------------- controls
function X.Button(label, size)
    local r = region()
    local pad = var(V.FramePadding)
    local text = visible(label)
    local _, tw, th = layoutText(text)
    local sw, sh = num2(size)
    local aw = avail()
    local w = sw > 0 and sw or (sw < 0 and max(4, aw + sw) or tw + pad[1] * 2)
    local h = sh > 0 and sh or th + pad[2] * 2
    local x, y = r.cx, r.cy
    local pressed, hovered, held = behave(idOf(label), x, y, w, h)
    drawFrame(x, y, w, h, (held and hovered) and C.ButtonActive or (hovered and C.ButtonHovered or C.Button))
    textAt(x + max(pad[1], (w - tw) / 2), y + (h - th) / 2, col(C.Text), text)
    itemSize(w, h, pad[2])
    return pressed
end

function X.SmallButton(label)
    return X.Button(label)
end

function X.InvisibleButton(label, size)
    local r = region()
    local w, h = num2(size)
    local x, y = r.cx, r.cy
    local pressed = behave(idOf(label), x, y, w, h)
    itemSize(w, h)
    return pressed
end

local function triangle(x, y, size, dir, color)
    emit('A', fmt('%.1f', x), fmt('%.1f', y), fmt('%.1f', size), tostring(dir), color)
end

function X.ArrowButton(id, dir)
    local r = region()
    local h = frameH()
    local x, y = r.cx, r.cy
    local pressed, hovered, held = behave(idOf(id), x, y, h, h)
    drawFrame(x, y, h, h, (held and hovered) and C.ButtonActive or (hovered and C.ButtonHovered or C.Button))
    triangle(x + h / 2, y + h / 2, h * 0.3, dir or 3, col(C.Text))
    itemSize(h, h, var(V.FramePadding)[2])
    return pressed
end

function X.Checkbox(label, ref)
    local r = region()
    local pad = var(V.FramePadding)
    local text = visible(label)
    local _, tw, th = layoutText(text)
    local box = frameH()
    local inner = var(V.ItemInnerSpacing)[1]
    local w = box + (tw > 0 and (inner + tw) or 0)
    local x, y = r.cx, r.cy
    local pressed, hovered, held = behave(idOf(label), x, y, w, box)
    if pressed and type(ref) == 'table' then
        ref[1] = not (ref[1] == true)
    end

    drawFrame(x, y, box, box, (held and hovered) and C.FrameBgActive or (hovered and C.FrameBgHovered or C.FrameBg))
    if type(ref) == 'table' and ref[1] == true then
        emit('K', fmt('%.1f', x), fmt('%.1f', y), fmt('%.1f', box), col(C.CheckMark))
    end

    textAt(x + box + inner, y + pad[2], col(C.Text), text)
    itemSize(w, box, pad[2])
    return pressed
end

function X.Selectable(label, selected, flags, size)
    local r = region()
    local text = visible(label)
    local _, tw, th = layoutText(text)
    local sw, sh = num2(size)
    local sp = var(V.ItemSpacing)
    local w = sw > 0 and sw or max(tw, r.right - r.cx)
    local h = sh > 0 and sh or th
    local x, y = r.cx, r.cy + r.baseOff
    local pressed, hovered, held = behave(idOf(label), x, y - floor(sp[2] / 2), w, h + sp[2])
    setLast(F.last.id, x, y, w, h, hovered)
    if selected == true or hovered then
        rect(x - 2, y - floor(sp[2] / 2), w + 4, h + sp[2], col((held and hovered) and C.HeaderActive or (hovered and C.HeaderHovered or C.Header)), 0)
    end

    textAt(x, y, col(C.Text), text)
    itemSize(w, h, 0)
    if pressed and r.popup then
        S.combo, S.popupRect = nil, nil
        F.closedPopup = true
    end

    return pressed
end

function X.CollapsingHeader(label)
    local r = region()
    local id = idOf(label)
    local pad = var(V.FramePadding)
    local h = frameH()
    local x, y, w = r.cx, r.cy, max(4, r.right - r.cx)
    if F.nextOpen ~= nil then
        S.open[id] = F.nextOpen
        F.nextOpen = nil
    end

    local pressed, hovered, held = behave(id, x, y, w, h)
    if pressed then
        S.open[id] = not (S.open[id] == true)
    end

    local open = S.open[id] == true
    drawFrame(x, y, w, h, (held and hovered) and C.HeaderActive or (hovered and C.HeaderHovered or C.Header))
    triangle(x + h / 2, y + h / 2, h * 0.28, open and 3 or 1, col(C.Text))
    textAt(x + h + pad[1], y + pad[2], col(C.Text), visible(label))
    itemSize(w, h, pad[2])
    return open
end

-- ---------------------------------------------------------------- the drop-down
function X.BeginCombo(label, preview, flags)
    local r = region()
    local id = idOf(label)
    local pad = var(V.FramePadding)
    local h = frameH()
    local text = visible(label)
    local _, lw = layoutText(text)
    local inner = var(V.ItemInnerSpacing)[1]
    local w = itemWidth()
    local x, y = r.cx, r.cy
    -- a press on the closed list opens it; one on the open list's own frame closes it
    local wasOpen = S.combo == id
    local saveTop = F.topLayer
    if wasOpen then
        F.topLayer = F.layer -- (its own frame stays pressable while its list is open)
    end

    local pressed, hovered, held = behave(id, x, y, w, h)
    F.topLayer = saveTop
    if pressed then
        if wasOpen then
            S.combo, S.popupRect = nil, nil
        else
            S.combo = id
            S.popupRect = nil
            S.scroll['pop:' .. id] = nil
        end
    end

    drawFrame(x, y, w - h, h, hovered and C.FrameBgHovered or C.FrameBg)
    drawFrame(x + w - h, y, h, h, hovered and C.ButtonHovered or C.Button)
    triangle(x + w - h / 2, y + h / 2, h * 0.28, 3, col(C.Text))
    emit('[', fmt('%.1f', x), fmt('%.1f', y), fmt('%.1f', w - h - 2), fmt('%.1f', h))
    textAt(x + pad[1], y + pad[2], col(C.Text), tostring(preview or ''))
    emit(']')
    if lw > 0 then
        textAt(x + w + inner, y + pad[2], col(C.Text), text)
    end

    itemSize(w + (lw > 0 and (inner + lw) or 0), h, pad[2])
    setLast(id, x, y, w, h, hovered)
    if S.combo ~= id then
        return false
    end

    -- the list: under its frame, or over it when there is more room there; as tall as its rows, up to the room
    local pid = 'pop:' .. id
    local rowH = fontSize() + var(V.ItemSpacing)[2]
    local wantH = (S.content[pid] or rowH * 8) + 2
    local below, above = S.display.h - (y + h) - 4, y - 4
    local roomH = max(below, above)
    local ph = min(wantH, max(rowH * 3, min(roomH, rowH * (S.touch and 14 or 20))))
    local py = (below >= ph or below >= above) and (y + h) or (y - ph)
    ph = min(ph, (py == y + h) and max(below, rowH * 3) or max(above, rowH * 3))
    local pw = max(w, min(S.display.w - 8, (S.content[pid .. '#w'] or w) + 24))
    local px = max(4, min(x, S.display.w - pw - 4))
    local p = { id = pid, x = px, y = py, w = pw, h = ph, popup = true, comboId = id, root = true }
    p.pad = 4
    p.scroll = S.scroll[pid] or 0
    p.bar = S.content[pid .. '#bar'] == true
    F.savedLayer = F.layer
    F.layer = 2
    F.topLayer = 2
    rect(px, py, pw, ph, col(C.PopupBg), var(V.PopupRounding))
    border(px, py, pw, ph, col(C.Border), var(V.PopupRounding))
    S.popupRect = { x = px, y = py, w = pw, h = ph, fx = x, fy = y, fw = w, fh = h }
    F.ids[#F.ids + 1] = pid
    pushRegion(p)
    return true
end

function X.EndCombo()
    local r = region()
    if not (r and r.popup) then
        return
    end

    S.content[r.id .. '#w'] = r.maxX - (r.x + r.pad)
    popRegion()
    table.remove(F.ids)
    F.layer = F.savedLayer or 1
    if F.closedPopup then
        F.closedPopup = nil
        F.topLayer = 1
    end
end

-- ---------------------------------------------------------------- typing (the page puts a real text field over each)
local function inputField(label, buf, kind, w, h, readOnly)
    local r = region()
    local id = idOf(label)
    local pad = var(V.FramePadding)
    local text = visible(label)
    local _, lw = layoutText(text)
    local inner = var(V.ItemInnerSpacing)[1]
    local x, y = r.cx, r.cy
    local changed = false
    if S.edits[id] ~= nil and not readOnly and F.disabled == 0 then
        local new = S.edits[id]
        if kind == 'n' then
            new = tonumber(new)
            if new ~= nil then
                new = new >= 0 and floor(new) or -floor(-new)
            end
        end

        if new ~= nil and new ~= buf[1] then
            buf[1] = new
            changed = true
        end
    end

    local hovered = hoverable(x, y, w, h)
    drawFrame(x, y, w, h, hovered and C.FrameBgHovered or C.FrameBg)
    emit('I', esc(id), fmt('%.1f', x), fmt('%.1f', y), fmt('%.1f', w), fmt('%.1f', h),
        kind .. ((readOnly or F.disabled > 0) and 'r' or '') .. (F.layer < F.topLayer and 'h' or ''), col(C.Text), fmt('%.2f', fontSize()),
        fmt('%.1f', pad[1]), esc(buf[1] == nil and '' or tostring(buf[1])))
    setLast(id, x, y, w, h, hovered)
    F.last.deactivated = S.blurred[id] == true and S.edited[id] == true
    return changed, lw, inner, text
end

function X.InputText(label, buf, size, flags)
    local w, h = itemWidth(), frameH()
    local r = region()
    local x, y = r.cx, r.cy
    local readOnly = type(flags) == 'number' and flags >= _G.ImGuiInputTextFlags_ReadOnly
    local changed, lw, inner, text = inputField(label, buf, 't', w, h, readOnly)
    if lw > 0 then
        textAt(x + w + inner, y + var(V.FramePadding)[2], col(C.Text), text)
    end

    local last = { F.last.id, F.last.x, F.last.y, F.last.w, F.last.h, F.last.hovered, F.last.deactivated }
    itemSize(w + (lw > 0 and (inner + lw) or 0), h, var(V.FramePadding)[2])
    F.last.id, F.last.x, F.last.y, F.last.w, F.last.h, F.last.hovered, F.last.deactivated = last[1], last[2], last[3], last[4], last[5], last[6], last[7]
    return changed
end

function X.InputTextMultiline(label, buf, size, box, flags)
    local bw, bh = num2(box)
    local aw = avail()
    local w = bw > 0 and bw or max(8, aw + bw)
    local h = bh > 0 and bh or fontSize() * 4 + var(V.FramePadding)[2] * 2
    local readOnly = type(flags) == 'number' and flags >= _G.ImGuiInputTextFlags_ReadOnly
    local changed = inputField(label, buf, 'm', w, h, readOnly)
    local d = F.last.deactivated
    itemSize(w, h, var(V.FramePadding)[2])
    F.last.deactivated = d
    return changed
end

function X.InputInt(label, buf)
    local r = region()
    local total, h = itemWidth(), frameH()
    local inner = var(V.ItemInnerSpacing)[1]
    local w = max(24, total - (h + inner) * 2)
    local x, y = r.cx, r.cy
    local changed, lw, _, text = inputField(label, buf, 'n', w, h, false)
    local deact = F.last.deactivated
    local id = idOf(label)
    local bx = x + w + inner
    local keepLast = { F.last.id, F.last.x, F.last.y, F.last.w, F.last.h, F.last.hovered }
    for i, sign in ipairs({ '-', '+' }) do
        local pressed, hovered, held = behave(id .. '#' .. sign, bx, y, h, h)
        drawFrame(bx, y, h, h, (held and hovered) and C.ButtonActive or (hovered and C.ButtonHovered or C.Button))
        local _, sw = layoutText(sign)
        textAt(bx + (h - sw) / 2, y + var(V.FramePadding)[2], col(C.Text), sign)
        if pressed then
            buf[1] = (tonumber(buf[1]) or 0) + (i == 1 and -1 or 1)
            changed = true
            deact = true
        end

        bx = bx + h + inner
    end

    if lw > 0 then
        textAt(bx, y + var(V.FramePadding)[2], col(C.Text), text)
    end

    itemSize(total + (lw > 0 and (inner + lw) or 0), h, var(V.FramePadding)[2])
    F.last.id, F.last.x, F.last.y, F.last.w, F.last.h, F.last.hovered = keepLast[1], keepLast[2], keepLast[3], total, keepLast[5], keepLast[6]
    F.last.deactivated = deact
    return changed
end

-- ---------------------------------------------------------------- what the last control says
function X.IsItemHovered()
    return F.last.hovered == true
end

function X.IsItemActive()
    return F.last.id ~= nil and S.active == F.last.id and S.mouse.down
end

function X.IsItemClicked()
    return F.last.hovered == true and S.mouse.clicked
end

function X.IsItemDeactivatedAfterEdit()
    return F.last.deactivated == true
end

function X.GetItemRectMin()
    return F.last.x or 0, F.last.y or 0
end

function X.GetItemRectMax()
    return (F.last.x or 0) + (F.last.w or 0), (F.last.y or 0) + (F.last.h or 0)
end

function X.GetItemRectSize()
    return F.last.w or 0, F.last.h or 0
end

function X.IsMouseDoubleClicked()
    return S.mouse.dbl == true
end

function X.IsMouseDown()
    return S.mouse.down == true
end

function X.GetMousePos()
    return S.mouse.x, S.mouse.y
end

function X.GetMouseDragDelta()
    if S.dragFrom and S.mouse.down then
        return S.mouse.x - S.dragFrom.x, S.mouse.y - S.dragFrom.y
    end

    return 0, 0
end

function X.ResetMouseDragDelta()
    if S.dragFrom then
        S.dragFrom.x, S.dragFrom.y = S.mouse.x, S.mouse.y
    end
end

function X.SetMouseCursor(cursor)
    F.cursor = cursor == _G.ImGuiMouseCursor_ResizeNS and 'ns-resize' or (cursor == _G.ImGuiMouseCursor_ResizeEW and 'ew-resize' or 'default')
end

function X.SetClipboardText(text)
    F.out[#F.out + 1] = 'C\t' .. esc(text)
end

-- ---------------------------------------------------------------- tooltips
function X.BeginTooltip()
    local m = S.mouse
    local w, h = S.tipSize.w, S.tipSize.h
    local x = max(4, min(m.x + 14, S.display.w - w - 4))
    local y = m.y + 18
    if y + h > S.display.h - 4 then
        y = max(4, m.y - h - 10)
    end

    local t = { id = 'tip', x = x, y = y, w = max(w, 8), h = max(h, 8), tip = true, root = true, pad = 6, scroll = 0 }
    F.tipLayer = F.layer
    F.layer = 3
    F.tipAt = #F.bufs[3] + 1
    F.bufs[3][F.tipAt] = '' -- (its background, once its size is known)
    F.bufs[3][F.tipAt + 1] = ''
    F.tipDisabled, F.disabled = F.disabled, 0
    t.w = S.display.w -- (room to lay the text out; the drawn box is as wide as its content)
    F.regions[#F.regions + 1] = t
    t.cx, t.cy = t.x + t.pad, t.y + t.pad
    t.startX, t.lineH, t.prevLineH, t.baseOff, t.prevBaseOff = t.cx, 0, 0, 0, 0
    t.prevX, t.prevY, t.maxX, t.maxY = t.cx, t.cy, t.cx, t.cy
    t.right, t.bottom, t.layer = S.display.w, S.display.h, 3
    return true
end

function X.EndTooltip()
    local t = table.remove(F.regions)
    if not (t and t.tip) then
        return
    end

    local w, h = t.maxX - t.x + t.pad, t.maxY - t.y + t.pad
    S.tipSize.w, S.tipSize.h = w, h
    F.bufs[3][F.tipAt] = table.concat({ 'R', fmt('%.1f', t.x), fmt('%.1f', t.y), fmt('%.1f', w), fmt('%.1f', h), css(F.colors[C.PopupBg]), var(V.PopupRounding) }, '\t')
    F.bufs[3][F.tipAt + 1] = table.concat({ 'B', fmt('%.1f', t.x), fmt('%.1f', t.y), fmt('%.1f', w), fmt('%.1f', h), css(F.colors[C.Border]), var(V.PopupRounding) }, '\t')
    F.layer = F.tipLayer or 1
    F.disabled = F.tipDisabled or 0
end

function X.SetTooltip(text)
    if X.BeginTooltip() then
        X.PushTextWrapPos(fontSize() * 27)
        local t = region()
        drawText((string.gsub(tostring(text or ''), '%%%%', '%%')), css(F.colors[C.Text]), fontSize() * 27)
        X.PopTextWrapPos()
        X.EndTooltip()
    end
end

function X.ShowHelp(text)
    X.TextDisabled('(?)')
    if X.IsItemHovered() then
        X.SetTooltip(text)
    end
end

-- ---------------------------------------------------------------- the draw list (xifo_ui: tinted rows, outlines)
function X.ColorConvertFloat4ToU32(c)
    local r, g, b, a = floor((c[1] or 0) * 255 + 0.5), floor((c[2] or 0) * 255 + 0.5), floor((c[3] or 0) * 255 + 0.5), floor((c[4] or 1) * 255 + 0.5)
    return r + g * 256 + b * 65536 + a * 16777216
end

local function u32(n)
    n = tonumber(n) or 0
    return fmt('%d,%d,%d,%.3f', n % 256, floor(n / 256) % 256, floor(n / 65536) % 256, (floor(n / 16777216) % 256) / 255)
end

local DrawList = {}
DrawList.__index = DrawList
function DrawList:AddRectFilled(a, b, color, rounding)
    local x1, y1 = num2(a)
    local x2, y2 = num2(b)
    rect(x1, y1, x2 - x1, y2 - y1, u32(color), rounding or 0)
end

function DrawList:AddRect(a, b, color, rounding)
    local x1, y1 = num2(a)
    local x2, y2 = num2(b)
    border(x1, y1, x2 - x1, y2 - y1, u32(color), rounding or 0)
end

function DrawList:AddLine(a, b, color)
    local x1, y1 = num2(a)
    local x2, y2 = num2(b)
    emit('L', fmt('%.1f', x1), fmt('%.1f', y1), fmt('%.1f', x2), fmt('%.1f', y2), u32(color))
end

function X.GetWindowDrawList()
    return setmetatable({}, DrawList)
end

return X
