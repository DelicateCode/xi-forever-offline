--[[
squadstyle.lua (servermenu 1.83a): the look of the new Squads menu (plans1 only), taken from the agreed mockup
(proposals/mockups/squads-gambits-mockup.html, its CSS). squadplan.lua loads it at its start and hands it to every file of
the plan path as plan.style; without plans1 nothing here is drawn, and the release's screens keep their own look.

================================================================ THE STYLE API (read this, not the code below)
    local Y = plan.style
    Y.colors()                          the theme's roles as the mockup names them (see the mapping): win panel frame btn
                                        btnh line text gold sel selHi rowsel muted dim go goHi goText title on onHi warn
                                        busy pop white; and Y.rounding() (4 px, 0 for Classic)
    Y.tabs(id, names, current [, opts]) a row of real tabs (ImGui's tab bar): the selected one joins the panel under it with
                                        an accent line, the others sit back. -> the name clicked, or nil. opts = { compact =
                                        true (a row inside a view), labels = { [name] = text }, tips = { [name] = tip },
                                        ids = { [name] = the id's end, when the name is no good as one } }; the tab of name is
                                        '<label>###<id><name or ids[name]>'
    Y.dropdown(id, preview, width, body [, opts])
                                        a dropdown field (the framework's combo, with its arrow) whose list is a pop-out: its
                                        title line, body(), and a Close button. -> open, opened (opened: its first frame).
                                        width nil: as wide as the preview needs. opts = { title, sub (dim words after the
                                        title), popW (the pop-out's width, 300), tip, close ('Close' or 'OK') }
    Y.combo(id, current, items, width [, opts])   plan.combo with the pop-out look on its list (same arguments)
    Y.popup(id, body [, opts])          a pop-out opened with OpenPopup('##' .. id) (a row's click menu, New, Save as ...): a
                                        layer above the window (its own ground, a gold border), at its width from the first
                                        frame (never full height for a frame), a title line when opts.title, and Close.
                                        opts = { title, sub, width (320), close }
    Y.band(id, body)                    one distinct band across the view (the mockup's .bar: panel ground, a line around,
                                        rounded): the Plan header. body() draws its controls on one or more lines
    Y.partyHeader(label, id [, sub, opts])   a party's header line: frame ground, taller than a member line, the label in
                                        gold and sub dim beside it. -> clicked. Draw its buttons after it with
                                        imgui.SameLine(): they sit on the line. In a plan.table call it in the row's first
                                        cell with sub nil: its ground spans the whole row; write the other cells with T.col()
                                        and Y.headerText (a column clips wider words). opts = { selected, tip }
    Y.headerText(text [, color])        words on a party header line, in the middle of its height (dim unless a colour)
    Y.section(text)                     a section title: a line, then the words in gold (the mockup's .grp)
    Y.fixed(text, width [, tip])        a value that cannot be changed, drawn as a quiet framed cell (no arrow, no hover)
    Y.hint(text)                        a hint line: dim, wrapped (the mockup's .help)
    Y.arrow(id, dir, enabled)           a small arrow button ('up' or 'down'); -> clicked (never when not enabled)
    Y.listItem(label, id, selected [, right, rightColor])   one entry of a side list (Tactics): the whole line is the
                                        control; selected = the rowsel tint and a gold line; right = a word at its end. ->
                                        clicked
================================================================

THE MAPPING: mockup CSS -> ImGui (the CSS values are the themes' own: the mockup was drawn from these palettes, so each
role below is the theme's value, Crimson's given as an example)
    --win    #171113  window ground          menu WindowBg (as before)
    --panel  #20171A  .bar / table ground    ChildBg of a band; PopupBg is mixed from it (below)
    --frame  #371C21  select / party h3      FrameBg (as before); the party header's ground (Header)
    --btn    #492128  button / .tab          Button; Tab, TabDimmed (an unselected tab)
    --btnh   #5B2931  button:hover           ButtonHovered; TabHovered
    --sel    #802A34  .tab.on                TabSelected, TabDimmedSelected (the selected tab)
    --gold   #E69E94  accent                 TabSelectedOverline (2 px over the selected tab); a pop-out's Border (1 px)
    --line   #6B3840  borders                Border of a band; the tab bar's line under the row (TabBarBorderSize 1)
    --dim    #B29C9C  .tab text              Text of an unselected tab; a hint line
    #fff              .tab.on text           Text of the selected tab
    --rowsel #5C242D  .item.sel              a selected list entry: rowsel at 55 % and a gold line (as the mockup)
    --title  #571D24  window title           a pop-out's title line ground
    --r      4px (Classic 0)                 TabRounding, a band's ChildRounding, PopupRounding
    .tab padding 4px 12px / .sub .tab 3px 10px   FramePadding of the main tabs / of a row of tabs inside a view
    .bar padding 6px 8px                     a band's WindowPadding {8, 6}
    .pop padding 8px, border 1px gold        a pop-out's WindowPadding {8, 8}, PopupBorderSize 1, Border gold
    pop-out ground                           halfway between --panel and --frame (the owner: "the pop-out looks like the
                                             window under it"; the mockup's own pop-out has the window's ground and a
                                             shadow ImGui cannot draw, so the ground carries the difference here)
    .party h3 padding 4px 6px                the header line is 8 px taller than a member line
All sizes are at 100 %: px() and X.sv() scale them with the menu's Size.
]]

local Y = { VERSION = '1.0' };
local K, P = nil, nil;

Y.POP_W = 320;        -- px: a pop-out's width when the caller names none
Y.DROP_W = 300;       -- px: a dropdown's pop-out width when the caller names none
Y.POP_MAX_H = 640;    -- px: the tallest a pop-out grows (it scrolls beyond)
Y.HEADER_EXTRA = 8;   -- px: a party header line is this much taller than a member line

local function has(name) return K.has(name); end
local function G(name) return rawget(_G, name); end
local function mix(a, b, f) return { a[1] + (b[1] - a[1]) * f, a[2] + (b[2] - a[2]) * f, a[3] + (b[3] - a[3]) * f, 1 }; end
local function solid(c) return c and { c[1], c[2], c[3], 1 } or nil; end

-- p: the plan module (squadplan.lua); its K: servermenu's helpers
function Y.init(p)
    P, K = p, p.K;
end

-- ---------------------------------------------------------------- colours
local cacheKey, cache = nil, nil;
function Y.colors()
    local X, C = K.X, K.C;
    local key = tostring(X.themeName);
    if cacheKey == key and cache then return cache; end
    local m, p = X.menu, X.menu.palette;
    local function win(name)
        for _, item in ipairs(m.window) do if item[1] == name then return item[2]; end end
        return nil;
    end
    local panel = solid(win('ImGuiCol_ChildBg')) or solid(p.panel);
    local frame = win('ImGuiCol_FrameBg') or p.header;
    cache = {
        win = solid(win('ImGuiCol_WindowBg')) or solid(p.window), panel = panel, frame = frame,
        btn = win('ImGuiCol_Button') or p.button, btnh = win('ImGuiCol_ButtonHovered') or p.button,
        line = C.line, text = C.text, gold = C.gold, sel = C.sel, selHi = C.selHi, rowsel = p.rowSel, muted = C.faint,
        dim = C.dim, go = C.go, goHi = C.goHi, goText = C.goText, title = p.titleActive or p.header, on = C.on, onHi = C.onHi,
        warn = C.warn or C.gold, busy = C.busy, pop = mix(panel, frame, 0.5), white = { 1, 1, 1, 1 },
    };
    cacheKey = key;
    return cache;
end

function Y.rounding()
    local p = K.X.menu.palette;
    return (p.rounding and p.rounding.frame) or 0;
end

-- ---------------------------------------------------------------- tabs
-- per tab bar: the name last handed to ImGui as selected, and the frames left while ImGui catches up with it
local bars = {};
Y.TAB_SETTLE = 2;

local function tabFallback(id, names, current, opts)
    local imgui, X = K.imgui, K.X;
    local picked = nil;
    for i, name in ipairs(names) do
        if i > 1 then imgui.SameLine(0, X.sv(4)); end
        if X.tab((opts.labels and opts.labels[name]) or name, id .. ((opts.ids and opts.ids[name]) or name), current == name, opts.compact) then picked = name; end
        if opts.tips and opts.tips[name] then K.tooltip(opts.tips[name]); end
    end
    if picked == current then picked = nil; end
    return picked;
end

function Y.tabs(id, names, current, opts)
    opts = opts or {};
    if not (has('BeginTabBar') and has('BeginTabItem') and has('EndTabItem') and has('EndTabBar')) then
        return tabFallback(id, names, current, opts);
    end
    local imgui, X, U = K.imgui, K.X, K.U;
    local c = Y.colors();
    local st = bars[id];
    if st == nil then st = { pushed = nil, wait = 0 }; bars[id] = st; end
    local force = st.pushed ~= current;
    if force then st.pushed, st.wait = current, Y.TAB_SETTLE; end
    local pad = opts.compact and { K.px(10), X.sv(3) } or { K.px(12), X.sv(4) };
    local token = U.push(imgui, {
        { 'ImGuiCol_Tab', c.btn }, { 'ImGuiCol_TabHovered', c.btnh }, { 'ImGuiCol_TabSelected', c.sel },
        { 'ImGuiCol_TabSelectedOverline', c.gold }, { 'ImGuiCol_TabDimmed', c.btn }, { 'ImGuiCol_TabDimmedSelected', c.sel },
        { 'ImGuiCol_TabDimmedSelectedOverline', c.gold },
    }, {
        { 'ImGuiStyleVar_FramePadding', pad }, { 'ImGuiStyleVar_TabRounding', X.sv(Y.rounding()) },
        { 'ImGuiStyleVar_TabBarBorderSize', 1 }, { 'ImGuiStyleVar_TabBarOverlineSize', X.sv(2) },
    });
    local active = nil;
    local ok, err = pcall(function()
        local flags = (G('ImGuiTabBarFlags_DrawSelectedOverline') or 0) + (G('ImGuiTabBarFlags_NoTooltip') or 0);
        if not imgui.BeginTabBar('##' .. id .. 'tabs', flags) then return; end
        local ok2, err2 = pcall(function()
            for _, name in ipairs(names) do
                local f = (force and name == current) and (G('ImGuiTabItemFlags_SetSelected') or 0) or 0;
                local text = U.push(imgui, { { 'ImGuiCol_Text', name == current and c.white or c.dim } });
                -- ('###': a label with a count in it keeps one id, so ImGui keeps the tab selected when the count changes)
                local key = (opts.ids and opts.ids[name]) or name;
                local okT, open = pcall(imgui.BeginTabItem, tostring((opts.labels and opts.labels[name]) or name) .. '###' .. id .. key, nil, f);
                U.pop(imgui, text);
                if not okT then error(open, 0); end
                if opts.tips and opts.tips[name] then K.tooltip(opts.tips[name]); end
                if open then imgui.EndTabItem(); active = name; end
            end
        end);
        imgui.EndTabBar();
        if not ok2 then error(err2, 0); end
    end);
    U.pop(imgui, token);
    if not ok then error(err, 0); end
    if st.wait > 0 then st.wait = st.wait - 1; return nil; end
    if active ~= nil and active ~= current then
        st.pushed = active;
        return active;
    end
    return nil;
end

-- ---------------------------------------------------------------- pop-outs
local function popLook(borderGold)
    local c = Y.colors();
    local list = { { 'ImGuiCol_PopupBg', c.pop } };
    if borderGold then list[#list + 1] = { 'ImGuiCol_Border', c.gold }; end
    return list, {
        { 'ImGuiStyleVar_PopupBorderSize', 1 }, { 'ImGuiStyleVar_PopupRounding', K.X.sv(Y.rounding()) },
        { 'ImGuiStyleVar_WindowPadding', { K.X.sv(8), K.X.sv(8) } },
    };
end

-- the size of the next pop-out, set before its first frame: at least w wide from that frame on (wrapped text wraps there at once),
-- wider only for a line of controls that needs it, its height what its content needs up to Y.POP_MAX_H. (Without it ImGui sized
-- the first frame from no width at all: every wrapped line broke after each word and the pop-out stood the whole screen high for
-- a frame. The plan's list had no wrapped text, so it did not.)
Y.POP_MAX_W = 900;
local function sizeNext(w)
    K.X.sizeLimits(K.px(w), 0, math.max(K.px(w), K.px(Y.POP_MAX_W)), K.px(Y.POP_MAX_H));   -- (w: at the usual size)
end

-- the title line of a pop-out: the title on the title colour's ground across the pop-out, sub dim beside it
local function titleLine(title, sub)
    if title == nil then return; end
    local imgui = K.imgui;
    local c = Y.colors();
    local p = K.U.cursor(imgui);
    local w = K.U.avail(imgui);
    local h = (has('GetFrameHeight') and K.X.imNumber('GetFrameHeight', 1)) or K.px(20);
    if p and w then K.U.frame(imgui, p[1] - K.X.sv(4), p[2], w + K.X.sv(8), h, c.title, nil, K.X.sv(Y.rounding())); end
    if has('AlignTextToFramePadding') then imgui.AlignTextToFramePadding(); end
    K.colorText(c.gold, tostring(title));
    if sub then imgui.SameLine(0, K.X.sv(8)); K.colorText(c.dim, tostring(sub)); end
end

local function closeRow(label)
    local imgui = K.imgui;
    if has('Separator') then imgui.Separator(); end
    K.X.right(64);
    if K.button(label or 'Close', 'popclose', 64, 0) and has('CloseCurrentPopup') then imgui.CloseCurrentPopup(); end
end

function Y.popup(id, body, opts)
    opts = opts or {};
    local imgui = K.imgui;
    if not (has('BeginPopup') and has('EndPopup')) then return false; end
    sizeNext(opts.width or Y.POP_W);
    local colors, vars = popLook(true);
    local token = K.U.push(imgui, colors, vars);
    -- (the ground, border and padding are read when the pop-out begins: popped at once, the controls in it look as elsewhere)
    local okB, open = pcall(imgui.BeginPopup, '##' .. id);
    K.U.pop(imgui, token);
    if not okB then error(open, 0); end
    if not open then return false; end
    K.U.esc.popup(imgui);   -- (1.94) Escape closes it
    P.within(function()
        titleLine(opts.title, opts.sub);
        body();
        closeRow(opts.close);
    end, function() imgui.EndPopup(); end);
    return true;
end

local dropOpen = {};
function Y.dropdown(id, preview, width, body, opts)
    opts = opts or {};
    local imgui = K.imgui;
    preview = tostring(preview or '');
    local w = width and width > 0 and K.px(width)
        or math.floor(K.X.textW(preview) + K.X.sv(4) * 2 + ((has('GetFrameHeight') and K.X.imNumber('GetFrameHeight', 1)) or K.px(20)) + K.X.sv(6));
    if not (has('BeginCombo') and has('EndCombo')) then
        -- (an ImGui without combos: a plain button opens the pop-out as before)
        if K.button(preview, id, 0, 0) and has('OpenPopup') then imgui.OpenPopup('##' .. id .. 'pop'); end
        if opts.tip then K.tooltip(opts.tip); end
        local shown = Y.popup(id .. 'pop', body, { title = opts.title, sub = opts.sub, width = opts.popW or Y.DROP_W, close = opts.close });
        local first = shown and not dropOpen[id];
        dropOpen[id] = shown or nil;
        return shown, first;
    end
    -- (the field's width for this one control: a width pushed here would be popped inside the open list, another window)
    local pushedW = false;
    if has('SetNextItemWidth') then imgui.SetNextItemWidth(w);
    elseif has('PushItemWidth') then imgui.PushItemWidth(w); pushedW = true; end
    sizeNext(opts.popW or Y.DROP_W);
    local colors, vars = popLook(false);
    local token = K.U.push(imgui, colors, vars);
    local flags = G('ImGuiComboFlags_HeightLargest') or 0;
    local okB, open = pcall(imgui.BeginCombo, '##' .. id, preview, flags);
    K.U.pop(imgui, token);
    if not okB then if pushedW then imgui.PopItemWidth(); end error(open, 0); end
    if pushedW and not open then imgui.PopItemWidth(); end
    if not open then
        if opts.tip then K.tooltip(opts.tip); end
        dropOpen[id] = nil;
        return false, false;
    end
    local first = not dropOpen[id];
    dropOpen[id] = true;
    K.U.esc.popup(imgui);   -- (1.94)
    P.within(function()
        titleLine(opts.title, opts.sub);
        body(first);
        closeRow(opts.close);
    end, function() imgui.EndCombo(); if pushedW then imgui.PopItemWidth(); end end);
    return true, first;
end

-- (1.83g, review) the width a combo needs for its widest choice, at the usual size (as `width`): the label, the arrow, the padding
Y.COMBO_MAX = 260;
function Y.comboNeed(items, labels)
    local X = K.X;
    local widest = 0;
    for _, item in ipairs(items or {}) do
        local w = X.textW(tostring((labels and labels[item]) or item));
        if w > widest then widest = w; end
    end
    local arrow = (has('GetFrameHeight') and X.imNumber('GetFrameHeight', 1)) or K.px(20);
    local scale = K.px(100) / 100;
    return math.ceil((widest + arrow + X.sv(8)) / (scale > 0 and scale or 1));
end

function Y.combo(id, current, items, width, opts)
    local imgui = K.imgui;
    local colors, vars = popLook(false);
    -- (the list's ground and border; the field itself is drawn as before)
    local token = K.U.push(imgui, colors, { vars[1], vars[2] });
    opts = opts or {};
    -- (1.83g, review) never narrower than its widest choice (up to Y.COMBO_MAX): "20 yalms (default)" was cut to "20 yalms (de"
    if width and not opts.exact then width = math.max(width, math.min(Y.COMBO_MAX, Y.comboNeed(items, opts.labels))); end
    local ok, picked = pcall(K.combo, id, current, items, width, opts.help, nil, opts.labels, opts.greyed);
    K.U.pop(imgui, token);
    if not ok then error(picked, 0); end
    return picked;
end

-- ---------------------------------------------------------------- bands, headers, cells
local bandH = {};
function Y.band(id, body)
    local imgui, X = K.imgui, K.X;
    if not has('BeginChild') then body(); return; end
    local c = Y.colors();
    local token = K.U.push(imgui, { { 'ImGuiCol_ChildBg', c.panel }, { 'ImGuiCol_Border', c.line } },
        { { 'ImGuiStyleVar_ChildRounding', X.sv(Y.rounding()) }, { 'ImGuiStyleVar_WindowPadding', { X.sv(8), X.sv(6) } } });
    local flags = (G('ImGuiChildFlags_Borders') or G('ImGuiChildFlags_Border') or 1) + (G('ImGuiChildFlags_AlwaysUseWindowPadding') or 0);
    local wflags = (G('ImGuiWindowFlags_NoScrollbar') or 0) + (G('ImGuiWindowFlags_NoScrollWithMouse') or 0);
    local h = bandH[id] or (K.px(24) + X.sv(12) + 2);
    local okB, open = pcall(imgui.BeginChild, '##' .. id, { 0, h }, flags, wflags);
    K.U.pop(imgui, token);
    if not okB then error(open, 0); end
    P.within(function()
        if open then
            body();
            -- (as high as what it held in the last frame, as the release's cards: two lines when the window is narrow)
            if has('GetCursorPosY') then
                local okY, y = pcall(imgui.GetCursorPosY);
                if okY and type(y) == 'number' and y > 0 then bandH[id] = math.floor(y + X.sv(6) - X.sv(4) + 0.5); end
            end
        end
    end, function() imgui.EndChild(); end);
end

function Y.partyHeader(label, id, sub, opts)
    opts = opts or {};
    local imgui, X = K.imgui, K.X;
    local c = Y.colors();
    local h = ((has('GetFrameHeight') and X.imNumber('GetFrameHeight', 1)) or K.px(20)) + X.sv(Y.HEADER_EXTRA);
    local clicked = false;
    if has('Selectable') then
        local token = K.U.push(imgui, { { 'ImGuiCol_Header', opts.selected and c.sel or c.frame }, { 'ImGuiCol_HeaderHovered', c.btnh },
            { 'ImGuiCol_HeaderActive', c.btnh } });
        local flags = (G('ImGuiSelectableFlags_SpanAllColumns') or 0) + (G('ImGuiSelectableFlags_AllowOverlap') or G('ImGuiSelectableFlags_AllowItemOverlap') or 0);
        local okS, r = pcall(imgui.Selectable, '##' .. id .. 'line', true, flags, { 0, h });
        K.U.pop(imgui, token);
        if not okS then error(r, 0); end
        clicked = r == true;
        if clicked then K.X.clicked(); end
        if opts.tip then K.tooltip(opts.tip); end
        imgui.SameLine(X.sv(6), 0);
    else
        clicked = K.button(label, id, 0, 0, opts.selected and 'selected' or nil);
        if opts.tip then K.tooltip(opts.tip); end
        if sub then imgui.SameLine(0, X.sv(8)); K.colorText(c.dim, sub); end
        return clicked;
    end
    Y.headerText(label, c.gold);
    if sub then imgui.SameLine(0, X.sv(8)); K.colorText(c.dim, sub); end
    return clicked;
end

-- words in a party header line's other cells (a table's columns clip what is wider): in the middle of the line's height
function Y.headerText(text, color)
    local imgui, X = K.imgui, K.X;
    if has('SetCursorPosY') and has('GetCursorPosY') then
        local okY, y = pcall(imgui.GetCursorPosY);
        if okY and type(y) == 'number' then pcall(imgui.SetCursorPosY, y + X.sv(Y.HEADER_EXTRA) / 2); end
    end
    K.colorText(color or Y.colors().dim, tostring(text));
end

function Y.section(text)
    local imgui = K.imgui;
    local c = Y.colors();
    K.X.group();
    local token = K.U.push(imgui, { { 'ImGuiCol_Separator', c.line } });
    if has('Separator') then imgui.Separator(); end
    K.U.pop(imgui, token);
    K.colorText(c.gold, text);
end

function Y.fixed(text, width, tip)
    local imgui, X = K.imgui, K.X;
    local c = Y.colors();
    text = tostring(text);
    local p = K.U.cursor(imgui);
    local h = (has('GetFrameHeight') and X.imNumber('GetFrameHeight', 1)) or K.px(20);
    local w = K.px(width or 100);
    if p then K.U.frame(imgui, p[1], p[2], w, h, nil, c.line, 0); end
    if has('Dummy') then imgui.Dummy({ X.sv(4), h }); imgui.SameLine(0, 0); end
    if has('AlignTextToFramePadding') then imgui.AlignTextToFramePadding(); end
    K.colorText(c.text, text);
    if tip then K.tooltip(tip); end
    -- (the cell keeps its width: what follows on the line starts after it)
    local rest = w - X.sv(4) - X.textW(text);
    if rest > 0 and has('Dummy') then imgui.SameLine(0, 0); imgui.Dummy({ rest, 1 }); end
end

function Y.hint(text)
    K.wrapped(text, Y.colors().dim);
end

function Y.arrow(id, dir, enabled)
    local imgui = K.imgui;
    if not has('ArrowButton') then
        return K.button(dir == 'up' and 'Up' or 'Down', id, 40, 0, (not enabled) and 'busy' or nil) and enabled;
    end
    local c = Y.colors();
    local token = nil;
    if not enabled then token = K.U.push(imgui, { { 'ImGuiCol_Button', c.busy }, { 'ImGuiCol_ButtonHovered', c.busy }, { 'ImGuiCol_ButtonActive', c.busy }, { 'ImGuiCol_Text', c.muted } }); end
    local ok, r = pcall(imgui.ArrowButton, '##' .. id, dir == 'up' and (G('ImGuiDir_Up') or 2) or (G('ImGuiDir_Down') or 3));
    if token then K.U.pop(imgui, token); end
    if not ok then error(r, 0); end
    if r == true and enabled == true then K.X.clicked(); return true; end
    return false;
end

function Y.listItem(label, id, selected, right, rightColor)
    local imgui, X = K.imgui, K.X;
    local c = Y.colors();
    if not has('Selectable') then
        local clicked = K.button(label, id, 110, 0, selected and 'selected' or nil);
        if right then imgui.SameLine(0, 6); K.colorText(rightColor or c.muted, right); end
        return clicked;
    end
    local fill = { c.rowsel[1], c.rowsel[2], c.rowsel[3], 0.55 };
    local token = K.U.push(imgui, { { 'ImGuiCol_Header', fill }, { 'ImGuiCol_HeaderHovered', selected and fill or { 1, 1, 1, 0.06 } },
        { 'ImGuiCol_HeaderActive', fill } });
    local flags = G('ImGuiSelectableFlags_AllowOverlap') or G('ImGuiSelectableFlags_AllowItemOverlap') or 0;
    local okS, clicked = pcall(imgui.Selectable, tostring(label) .. '##' .. id, selected == true, flags);
    K.U.pop(imgui, token);
    if not okS then error(clicked, 0); end
    if clicked == true then K.X.clicked(); end
    if selected then K.U.outline_item(imgui, c.gold); end
    if right then
        imgui.SameLine(0, X.sv(8));
        K.colorText(rightColor or c.muted, right);
    end
    return clicked == true;
end

return Y;
