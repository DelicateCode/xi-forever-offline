--[[
imstrict.lua (servermenu 1.88): a strict watcher of ImGui calls. It sits between an add-on and an ImGui (the real one in
the game, or a test's stand-in), passes every call on unchanged, and notes what the real ImGui of Ashita (Dear ImGui
1.92.3, Ashita/addons/libs/imgui.lua) rejects or draws wrongly. It changes nothing that is drawn and sends nothing.

Used by the Squads menu's self-check (squadcheck.lua, /menu selfcheck) inside the game, and by the menu tests
(dev/squad-tests/test_squad_menu_ui.lua) around their stand-in ImGui, so both find the same faults.

What it notes, per frame (each with the control's label, its id and the add-on file and line that drew it):
  dupid      two controls with one id in one window, popup or child (ImGui: the id is the whole label, or the part
             from "###" on, under the window's id stack; 1.92 marks such controls "conflicting ID" and only one of them
             works). Also the second of two controls drawn twice by mistake.
  emptyid    a control whose id is empty at the root of a window (ImGui asserts: "Cannot have an empty ID at the root
             of a window").
  unbalanced a Begin without its End, an End of another kind (End for a child, EndPopup for a window ...), EndPopup /
             EndCombo / EndTooltip after a Begin that said false, a window that ends with colours, style vars, fonts or
             ids still pushed inside it (ImGui's "Missing PopStyleColor()" and the like), a Pop with nothing pushed
             (ImGui asserts "Calling PopStyleColor() too many times").
  popup      a popup opened (OpenPopup) whose BeginPopup with the same id under the same id stack is not called in
             that frame or the next: it can never be drawn, and stays open in ImGui.
  noitem     IsItemHovered, IsItemClicked, a tooltip or a context popup with no control before it in its window (it
             attaches to the title bar or to nothing); BeginPopupContextItem / OpenPopupOnItemClick without an id after
             a control that has none (a Text: ImGui asserts "id != 0").
  nilarg     a label, a text, an id or a colour given nil (or a table, a boolean): Ashita's binding raises an error
             there, the add-on's frame stops halfway and its window is left without End.
  format     a '%' in the text of SetTooltip or TextWrapped: Ashita hands that text to ImGui as a printf format; a '%'
             prints garbage or ends the game (kit hotfix 2026-11-21, 0xC0000409).
  sameline   SameLine with nothing before it in its window, child or popup: the next control is pushed right by the
             item spacing (ImGui keeps the previous line's start there), and it is a sign that a control was dropped.
  outside    a control drawn with no window begun: ImGui puts it into a stray "Debug" window.
  imguiid    (only where the binding has GetItemID) ImGui's own id of a control seen twice in one frame. (1.1) Not a call after
             which ImGui still names the control before it: ImGui skipped that one (a window or child it does not draw), so it
             has no id to compare; st.skipped counts them. Two controls side by side with one label are still found (dupid).
  error      a Lua error raised by an ImGui call (kept by the caller with note()).

  local S = require('imstrict');
  local st = S.new({ match = 'servermenu' });           -- match: which source files count as the add-on's
  local proxy = S.proxy(st, imgui);                     -- a table that passes every call to imgui, watched
  st:frameBegin(); ... draw with proxy ...; st:frameEnd();
  for _, v in ipairs(st:list()) do print(v.kind, v.label, v.id, v.where, v.text); end
]]

local S = {};
S.VERSION = '1.1';
local unpack = unpack or table.unpack;

-- the calls that make a control with an id (the first argument is its label or id)
S.ITEMS = {
    Button = true, SmallButton = true, InvisibleButton = true, ArrowButton = true, Checkbox = true, CheckboxFlags = true,
    RadioButton = true, Selectable = true, MenuItem = true, BeginMenu = true, BeginCombo = true, Combo = true, ListBox = true,
    BeginListBox = true, InputText = true, InputTextMultiline = true, InputTextWithHint = true, InputInt = true, InputFloat = true,
    InputDouble = true, SliderInt = true, SliderFloat = true, DragInt = true, DragFloat = true, CollapsingHeader = true,
    TreeNode = true, TreeNodeEx = true, BeginTabItem = true, ColorEdit3 = true, ColorEdit4 = true, ColorButton = true,
    ImageButton = true, BeginTabBar = true, BeginTable = true,
};
-- the calls that draw something without an id (they are a control for IsItemHovered, and a line for SameLine)
S.PLAIN = {
    Text = 1, TextDisabled = 1, TextWrapped = 1, TextUnformatted = 1, BulletText = 1, TextColored = 2, LabelText = 1,
    Image = 0, ProgressBar = 0, Dummy = 0, Separator = 0, SeparatorText = 1, Bullet = 0,
};
-- (not a control, but the next SameLine has a line to stand on)
S.LINES = { NewLine = true, Spacing = true };
-- the calls whose text Ashita hands to ImGui as a printf format (servermenu.lua / squad_editor.lua, hotfix 2026-11-21)
S.FORMAT = { SetTooltip = 1, TextWrapped = 1, SetItemTooltip = 1 };
-- the calls that need the control drawn just before them
S.ON_ITEM = {
    IsItemHovered = true, IsItemClicked = true, IsItemActive = true, IsItemFocused = true, IsItemEdited = true,
    IsItemActivated = true, IsItemDeactivated = true, IsItemDeactivatedAfterEdit = true, IsItemToggledOpen = true,
    SetItemTooltip = true, GetItemRectMin = true, GetItemRectMax = true, GetItemRectSize = true,
};
-- what a call pushes and pops: { stack, push or pop }
S.STACKS = {
    PushStyleColor = { 'color', 1 }, PopStyleColor = { 'color', -1 }, PushStyleVar = { 'var', 1 }, PopStyleVar = { 'var', -1 },
    PushFont = { 'font', 1 }, PopFont = { 'font', -1 }, PushItemWidth = { 'width', 1 }, PopItemWidth = { 'width', -1 },
    PushTextWrapPos = { 'wrap', 1 }, PopTextWrapPos = { 'wrap', -1 }, BeginDisabled = { 'disabled', 1 }, EndDisabled = { 'disabled', -1 },
    PushItemFlag = { 'flag', 1 }, PopItemFlag = { 'flag', -1 }, PushAllowKeyboardFocus = { 'flag', 1 }, PopAllowKeyboardFocus = { 'flag', -1 },
    PushButtonRepeat = { 'flag', 1 }, PopButtonRepeat = { 'flag', -1 },
};
-- the stacks ImGui keeps for the whole frame (checked at a window's End and at the frame's end); the others are a
-- window's own (ImGui: window->DC.ItemWidthStack, TextWrapPosStack, IDStack)
S.GLOBAL = { color = true, var = true, font = true, disabled = true, flag = true };
-- the stacks ImGui compares at a window's End (ImGuiStackSizes::CompareWithContextState): disabled must be as it was at the
-- Begin; colours, style vars, fonts and item flags may be fewer (ImGui allows Push / Begin / Pop / ... / End), not more
S.COMPARED = { color = 'PopStyleColor', var = 'PopStyleVar', font = 'PopFont', disabled = 'EndDisabled', flag = 'PopItemFlag' };
S.RELAXED = { color = true, var = true, font = true, flag = true };

-- the part of a label ImGui makes the id from: the whole label, or from "###" on
function S.idOf(label)
    label = tostring(label);
    local at = label:find('###', 1, true);
    if at then return label:sub(at); end
    return label;
end

-- what the player sees of a label (before "##")
function S.shown(label)
    label = tostring(label);
    local at = label:find('##', 1, true);
    if at then return label:sub(1, at - 1); end
    return label;
end

-- a '%' that a printf format would read (a '%%' is one '%')
function S.formatProblem(text)
    text = tostring(text);
    local i = 1;
    while true do
        local at = text:find('%', i, true);
        if at == nil then return nil; end
        if text:sub(at + 1, at + 1) == '%' then i = at + 2; else return text:sub(math.max(1, at - 12), at + 12); end
    end
end

local W = {};
W.__index = W;

-- opts.match: a Lua pattern of the source files that are the add-on (default: anything under addons-src or an addons folder)
-- opts.itemId: a function that gives ImGui's own id of the last control (the binding's GetItemID), or nil
function S.new(opts)
    opts = opts or {};
    local st = setmetatable({ opts = opts, frame = 0, found = {}, order = {}, depth = 0, opens = {}, stack = {}, global = {},
        prints = {} }, W);
    for name in pairs(S.GLOBAL) do st.global[name] = 0; end
    return st;
end

-- where in the add-on a call came from: the first callers in the add-on's own files, innermost first ("a.lua:10 < b.lua:20"),
-- so a shared helper (the menu's button()) is followed by the place that used it
function W:where()
    local pattern = self.opts.match;
    local first, chain = nil, {};
    for level = 3, 40 do
        local info = debug.getinfo(level, 'Sl');
        if info == nil then break; end
        local src = tostring(info.source or '');
        if src:sub(1, 1) == '@' and info.currentline and info.currentline > 0 then
            local file = src:sub(2):gsub('\\', '/');
            local short = file:match('addons%-src/(.*)$') or file:match('[Aa]ddons/(.*)$') or file:match('([^/]+/[^/]+)$') or file;
            local mine = file:find('imstrict%.lua$') ~= nil;
            local ours = (pattern and file:find(pattern)) or (pattern == nil and (file:find('addons%-src/') or file:find('[Aa]ddons/')));
            if ours and not mine then
                chain[#chain + 1] = short .. ':' .. info.currentline;
                if #chain >= (self.opts.depth or 3) then break; end
            elseif #chain > 0 then
                break;
            end
            if first == nil and not mine then first = short .. ':' .. info.currentline; end
        end
    end
    if #chain > 0 then return table.concat(chain, ' < '); end
    return first or '?';
end

-- a fault: kept once per kind, id and place (a count says how often it happened)
function W:note(kind, label, id, text, where)
    where = where or self:where();
    local key = kind .. '\0' .. tostring(id) .. '\0' .. where;
    local v = self.found[key];
    if v then v.count = v.count + 1; return v; end
    v = { kind = kind, label = label ~= nil and tostring(label) or nil, id = id ~= nil and tostring(id) or nil, text = text, where = where,
          frame = self.frame, count = 1, state = self.state };
    self.found[key] = v;
    self.order[#self.order + 1] = v;
    if self.opts.onNote then pcall(self.opts.onNote, v); end
    return v;
end

function W:list() return self.order; end
function W:count() return #self.order; end
function W:clear() self.found, self.order = {}, {}; end

-- the window, popup or child being drawn into
function W:top() return self.stack[#self.stack]; end

-- the id stack in force: the scope a control's id lives in
function W:scope()
    local top = self:top();
    if top == nil then return 'none'; end
    return top.scope .. (#top.ids > 0 and ('/' .. table.concat(top.ids, '/')) or '');
end

local function snapshot(st)
    local s = {};
    for name in pairs(S.GLOBAL) do s[name] = st.global[name]; end
    return s;
end

function W:push(kind, scope, label, where)
    local parent = self:top();
    local entry = { kind = kind, scope = scope, label = label, ids = {}, any = false, last = nil, where = where or self:where(),
        own = { width = 0, wrap = 0 }, at = snapshot(self), parentLast = parent and parent.last, parentAny = parent and parent.any };
    self.stack[#self.stack + 1] = entry;
    return entry;
end

-- End / EndChild / EndPopup ...: the entry of that kind on top; anything else is a fault (and is closed with it)
function W:pop(kind, call)
    local top = self:top();
    if top == nil then
        self:note('unbalanced', call, nil, call .. '() with nothing begun');
        return;
    end
    if top.kind ~= kind then
        local found = nil;
        for i = #self.stack, 1, -1 do if self.stack[i].kind == kind then found = i; break; end end
        self:note('unbalanced', call, top.label, string.format('%s() closes a %s ("%s", begun at %s)', call, top.kind, tostring(top.label), top.where));
        if found == nil then return; end
        while #self.stack > found do
            local lost = table.remove(self.stack);
            self:note('unbalanced', lost.label, lost.label, string.format('the %s "%s" (begun at %s) is never ended', lost.kind, tostring(lost.label), lost.where), lost.where);
        end
        top = self:top();
    end
    for name, popper in pairs(kind ~= 'group' and S.COMPARED or {}) do
        if self.global[name] > top.at[name] or (self.global[name] < top.at[name] and not S.RELAXED[name]) then
            self:note('unbalanced', top.label, top.label, string.format('the %s "%s" ends with %d %s push(es) open inside it (ImGui: Missing %s())',
                top.kind, tostring(top.label), self.global[name] - top.at[name], name, popper));
        end
    end
    if #top.ids > 0 and kind ~= 'group' then
        self:note('unbalanced', top.label, top.label, string.format('the %s "%s" ends with %d PushID open (ImGui: Missing PopID())', top.kind, tostring(top.label), #top.ids));
    end
    table.remove(self.stack);
    local parent = self:top();
    if parent then
        -- (ImGui 1.88+: End restores the parent's last control; a child is a control of its parent)
        parent.last = (kind == 'child') and { id = true, label = top.label } or top.parentLast;
        parent.any = (kind == 'child') and true or top.parentAny;
    end
end

-- a control with an id
function W:item(call, label)
    local where = self:where();
    if type(label) ~= 'string' and type(label) ~= 'number' then
        self:note('nilarg', tostring(label), nil, call .. '() given ' .. type(label) .. ' as its label', where);
        return;
    end
    local top = self:top();
    if top == nil then
        self:note('outside', label, S.idOf(label), call .. '() drawn with no window begun', where);
        return;
    end
    local id = S.idOf(label);
    if id == '' and #top.ids == 0 then
        self:note('emptyid', label, id, call .. '() with an empty id at the root of ' .. top.kind .. ' "' .. tostring(top.label) .. '"', where);
    end
    local key = self:scope() .. '\0' .. id;
    local seen = self.seen[key];
    if seen then
        self:note('dupid', label, id, string.format('%s() "%s" has the id of a control drawn at %s (in %s "%s")', call, S.shown(label), seen, top.kind, tostring(top.label)), where);
    else
        self.seen[key] = where;
    end
    top.last, top.any = { id = true, label = label }, true;
end

function W:plain(call, text)
    local top = self:top();
    if top == nil then
        self:note('outside', text, nil, call .. '() drawn with no window begun');
        return;
    end
    top.last, top.any = { id = false, label = text }, true;
end

function W:frameBegin(state)
    self.frame = self.frame + 1;
    self.state = state;
    self.inFrame = true;
    self.seen, self.imguiSeen, self.begun = {}, {}, {};
    self.stack = {};
    for name in pairs(S.GLOBAL) do self.global[name] = 0; end
end

function W:frameEnd()
    self.inFrame = false;
    while #self.stack > 0 do
        local lost = table.remove(self.stack);
        self:note('unbalanced', lost.label, lost.label, string.format('the %s "%s" (begun at %s) is never ended in the frame', lost.kind, tostring(lost.label), lost.where), lost.where);
    end
    for name, popper in pairs(S.COMPARED) do
        if self.global[name] > 0 then
            self:note('unbalanced', name, nil, string.format('the frame ends with %d %s push(es) open (ImGui: Missing %s())', self.global[name], name, popper), '(frame end)');
        end
    end
    for id, o in pairs(self.opens) do
        if self.begun[id] then
            self.opens[id] = nil;
        elseif o.frame < self.frame then
            self:note('popup', o.label, id, 'OpenPopup("' .. tostring(o.label) .. '"): no BeginPopup with that id under the same id stack in this frame or the next', o.where);
            self.opens[id] = nil;
        end
    end
end

-- a frame's start without a window (the Gambits editor is drawn inside its add-on's window): a virtual one
function W:enter(name) self:push('window', 'W:' .. S.idOf(name), name, '(test)'); end
function W:leave() self:pop('window', 'End'); end

-- the checks before a call; returns a function to run after it with its results (or nil)
function W:before(name, a, b, c)
    if S.ITEMS[name] then
        self:item(name, a);
    end
    local plainAt = S.PLAIN[name];
    if plainAt ~= nil then
        if plainAt > 0 then
            local text = plainAt == 1 and a or b;
            if text == nil or type(text) == 'table' or type(text) == 'boolean' then
                self:note('nilarg', tostring(text), nil, name .. '() given ' .. type(text) .. ' as its text');
            end
            if name == 'TextColored' and type(a) ~= 'table' then
                self:note('nilarg', tostring(b), nil, 'TextColored() given ' .. type(a) .. ' as its colour');
            end
        end
        if name == 'ProgressBar' and type(a) ~= 'number' then
            self:note('nilarg', tostring(c), nil, 'ProgressBar() given ' .. type(a) .. ' as its fraction');
        end
        self:plain(name, plainAt == 1 and a or plainAt == 2 and b or name);
    end
    if S.LINES[name] then
        local top = self:top();
        if top then top.any = true; end
    end
    local fmt = S.FORMAT[name];
    if fmt then
        local text = fmt == 1 and a or b;
        if text == nil or type(text) == 'table' or type(text) == 'boolean' then
            self:note('nilarg', tostring(text), nil, name .. '() given ' .. type(text) .. ' as its text');
        else
            local bad = S.formatProblem(text);
            if bad then self:note('format', text, nil, name .. '() text with a % that ImGui reads as a format: "' .. bad .. '"'); end
        end
    end
    if S.ON_ITEM[name] or name == 'SetTooltip' then
        local top = self:top();
        if name ~= 'SetTooltip' and (top == nil or top.last == nil) then
            self:note('noitem', name, nil, name .. '() with no control before it in ' .. (top and (top.kind .. ' "' .. tostring(top.label) .. '"') or 'no window'));
        end
    end
    if name == 'SameLine' then
        local top = self:top();
        if top == nil then
            self:note('outside', 'SameLine', nil, 'SameLine() with no window begun');
        elseif not top.any then
            self:note('sameline', 'SameLine', nil, 'SameLine() with nothing before it in ' .. top.kind .. ' "' .. tostring(top.label) .. '"');
        end
    end
    local stack = S.STACKS[name];
    if stack then
        local which, d = stack[1], stack[2];
        if d < 0 then
            local n = (name == 'PopStyleColor' or name == 'PopStyleVar') and (tonumber(a) or 1) or 1;
            if S.GLOBAL[which] then
                if self.global[which] < n then
                    self:note('unbalanced', name, nil, string.format('%s(%d) with %d pushed (ImGui: "Calling %s() too many times")', name, n, self.global[which], name));
                    n = self.global[which];
                end
                self.global[which] = self.global[which] - n;
            else
                local top = self:top();
                if top == nil or top.own[which] < 1 then
                    self:note('unbalanced', name, nil, name .. '() with nothing pushed in this window');
                else
                    top.own[which] = top.own[which] - 1;
                end
            end
        else
            if (name == 'PushStyleColor' or name == 'PushStyleVar') and (a == nil or b == nil) then
                self:note('nilarg', name, nil, name .. '() given nil');
            end
            if S.GLOBAL[which] then self.global[which] = self.global[which] + 1;
            else
                local top = self:top();
                if top then top.own[which] = top.own[which] + 1; end
            end
        end
    end
    if name == 'PushID' then
        local top = self:top();
        if a == nil then self:note('nilarg', 'PushID', nil, 'PushID() given nil'); end
        if top then top.ids[#top.ids + 1] = type(a) .. ':' .. tostring(a); end
    elseif name == 'PopID' then
        local top = self:top();
        if top == nil or #top.ids == 0 then self:note('unbalanced', 'PopID', nil, 'PopID() with no PushID in this window (ImGui: "Calling PopID() too many times")');
        else table.remove(top.ids); end
    end

    -- windows and the like
    if name == 'Begin' or name == 'BeginPopupModal' then
        if type(a) ~= 'string' then self:note('nilarg', tostring(a), nil, name .. '() given ' .. type(a) .. ' as its name'); end
        local where, scopeNow = self:where(), self:scope();
        return function(ok)
            if name == 'Begin' or ok then
                self:push(name == 'Begin' and 'window' or 'popup', 'W:' .. S.idOf(a), a, where);
                if name == 'BeginPopupModal' then self.begun[scopeNow .. '/' .. S.idOf(a)] = true; end
            end
        end;
    elseif name == 'End' then self:pop('window', 'End');
    elseif name == 'BeginChild' then
        if type(a) ~= 'string' and type(a) ~= 'number' then self:note('nilarg', tostring(a), nil, 'BeginChild() given ' .. type(a) .. ' as its id'); end
        local scope = self:scope() .. '>C:' .. S.idOf(a);
        local where = self:where();
        return function() self:push('child', scope, a, where); end;
    elseif name == 'EndChild' then self:pop('child', 'EndChild');
    elseif name == 'OpenPopup' then
        if type(a) ~= 'string' and type(a) ~= 'number' then self:note('nilarg', tostring(a), nil, 'OpenPopup() given ' .. type(a) .. ' as its id'); return; end
        local id = self:scope() .. '/' .. S.idOf(a);
        self.opens[id] = self.opens[id] or { frame = self.frame, label = a, where = self:where() };
        self.begun[id] = nil;
    elseif name == 'BeginPopup' or name == 'BeginPopupContextItem' or name == 'BeginPopupContextWindow' or name == 'BeginPopupContextVoid' then
        if name == 'BeginPopup' and type(a) ~= 'string' and type(a) ~= 'number' then
            self:note('nilarg', tostring(a), nil, 'BeginPopup() given ' .. type(a) .. ' as its id');
        end
        local top = self:top();
        if name == 'BeginPopupContextItem' and a == nil then
            if top == nil or top.last == nil then self:note('noitem', name, nil, name .. '() with no control before it');
            elseif not top.last.id then
                self:note('noitem', name, top.last.label, name .. '() without an id after "' .. tostring(top.last.label) .. '", a control that has none (ImGui asserts id != 0)');
            end
        end
        local idPart = a ~= nil and S.idOf(a) or ('ctx:' .. tostring(top and top.last and top.last.label));
        local id = self:scope() .. '/' .. idPart;
        self.begun[id] = true;
        local where = self:where();
        return function(ok) if ok then self:push('popup', 'P:' .. id, a or idPart, where); end end;
    elseif name == 'OpenPopupOnItemClick' and a == nil then
        local top = self:top();
        if top == nil or top.last == nil or not top.last.id then self:note('noitem', name, nil, name .. '() without an id after a control that has none (ImGui asserts id != 0)'); end
    elseif name == 'EndPopup' then self:pop('popup', 'EndPopup');
    elseif name == 'BeginCombo' then
        local scope = 'O:' .. self:scope() .. '/' .. S.idOf(a);
        local where = self:where();
        return function(ok) if ok then self:push('combo', scope, a, where); end end;
    elseif name == 'EndCombo' then self:pop('combo', 'EndCombo');
    elseif name == 'BeginListBox' then
        local scope = self:scope() .. '>L:' .. S.idOf(a);
        local where = self:where();
        return function(ok) if ok then self:push('listbox', scope, a, where); end end;
    elseif name == 'EndListBox' then self:pop('listbox', 'EndListBox');
    elseif name == 'BeginTooltip' then
        local where = self:where();
        return function(ok) if ok ~= false then self:push('tooltip', 'T:##Tooltip_00', 'tooltip', where); end end;
    elseif name == 'EndTooltip' then self:pop('tooltip', 'EndTooltip');
    elseif name == 'BeginMenu' then
        local scope = 'M:' .. self:scope() .. '/' .. S.idOf(a);
        local where = self:where();
        return function(ok) if ok then self:push('menu', scope, a, where); end end;
    elseif name == 'EndMenu' then self:pop('menu', 'EndMenu');
    elseif name == 'BeginGroup' then
        local top = self:top();
        if top then self:push('group', self:scope(), 'group'); self:top().ids = {}; self:top().scope = self:scope(); end
    elseif name == 'EndGroup' then
        self:pop('group', 'EndGroup');
        local top = self:top();
        if top then top.last, top.any = { id = false, label = 'group' }, true; end
    elseif name == 'TreeNode' or name == 'TreeNodeEx' or name == 'BeginTabBar' or name == 'BeginTabItem' or name == 'BeginTable' then
        return function(ok)
            local top = self:top();
            if ok and top then top.ids[#top.ids + 1] = name .. ':' .. tostring(a); end
        end;
    elseif name == 'TreePop' or name == 'EndTabBar' or name == 'EndTabItem' or name == 'EndTable' then
        local top = self:top();
        if top == nil or #top.ids == 0 then self:note('unbalanced', name, nil, name .. '() with nothing to close');
        else table.remove(top.ids); end
    end
    if S.ITEMS[name] and self.opts.itemId then
        local where = self:where();
        local okB, idBefore = pcall(self.opts.itemId);
        self.itemSkipped = false;
        return function()
            local ok, id = pcall(self.opts.itemId);
            if ok and okB and id ~= nil and id == idBefore then
                self.itemSkipped, self.skipped = true, (self.skipped or 0) + 1;
            elseif ok and id ~= nil and id ~= 0 then
                if self.imguiSeen[id] then self:note('imguiid', a, tostring(id), 'ImGui gave "' .. S.shown(a) .. '" the id of the control at ' .. self.imguiSeen[id], where);
                else self.imguiSeen[id] = where; end
            end
        end;
    end
    return nil;
end

-- a watched call: the checks, then the call itself, unchanged. A check never raises an error, and a call inside a call
-- (a test's stand-in that calls another stand-in) is not checked twice.
function W:call(name, fn, ...)
    if self.depth > 0 or (self.opts.onlyInFrame and not self.inFrame) then return fn(...); end
    self.calls = (self.calls or 0) + 1;
    self.depth = 1;
    local okC, after = pcall(self.before, self, name, ...);
    if not okC then self:note('internal', name, nil, tostring(after), '?'); after = nil; end
    local res = { n = 0 };
    local function keep(...) res = { n = select('#', ...), ... }; end
    keep(pcall(fn, ...));
    self.depth = 0;
    if type(after) == 'function' then
        local okA, why = pcall(after, res[1] and res[2]);
        if not okA then self:note('internal', name, nil, tostring(why), '?'); end
    end
    if not res[1] then
        self:note('error', name, nil, name .. '(): ' .. tostring(res[2]));
        error(res[2], 0);
    end
    -- (1.1) opts.measure(name, what the call returned, ...): the caller's own look at what was just drawn (squadcheck.lua)
    if self.opts.measure then
        self.depth = 1;
        local okM, why = pcall(self.opts.measure, name, res[2], ...);
        self.depth = 0;
        if not okM then self:note('internal', name, nil, 'measure: ' .. tostring(why), '?'); end
    end
    return unpack(res, 2, res.n);
end

-- a table that passes every call to `under` and watches it; what is written to it goes to `under`. A name that is not a
-- function there (false: a binding without it) is handed back as it is.
function S.proxy(st, under)
    -- (a wrapper is made for the function `under` has now: a test that keeps it and puts its own in front of it calls
    -- the one it kept, not itself)
    local wrapped = {};
    return setmetatable({}, {
        __index = function(_, name)
            local v = under[name];
            if type(v) ~= 'function' then return v; end
            local w = wrapped[name];
            if w == nil or w.fn ~= v then
                w = { fn = v, call = function(...) return st:call(name, v, ...); end };
                wrapped[name] = w;
            end
            return w.call;
        end,
        __newindex = function(_, name, v) under[name] = v; end,
    });
end

-- the watched calls put into a module table itself for a while (the real imgui table of the game, shared by the add-on's
-- files); S.unpatch puts back exactly what was there. names: the calls to watch (default: every call this file knows).
function S.patch(st, t, names)
    local saved, real = {}, {};
    names = names or S.names();
    for _, name in ipairs(names) do
        local ok, v = pcall(function() return t[name]; end);
        if ok and type(v) == 'function' then
            saved[#saved + 1] = { name, rawget(t, name) };
            real[name] = v;
            rawset(t, name, function(...) return st:call(name, real[name], ...); end);
        end
    end
    return { t = t, saved = saved, real = real };
end

function S.unpatch(p)
    if p == nil then return; end
    for i = #p.saved, 1, -1 do rawset(p.t, p.saved[i][1], p.saved[i][2]); end
    p.saved = {};
end

function S.names()
    local out, seen = {}, {};
    local function add(name) if not seen[name] then seen[name] = true; out[#out + 1] = name; end end
    for _, list in ipairs({ S.ITEMS, S.PLAIN, S.LINES, S.FORMAT, S.ON_ITEM, S.STACKS }) do
        for name in pairs(list) do add(name); end
    end
    for _, name in ipairs({ 'SameLine', 'PushID', 'PopID', 'Begin', 'End', 'BeginPopupModal', 'BeginChild', 'EndChild', 'OpenPopup',
        'BeginPopup', 'BeginPopupContextItem', 'BeginPopupContextWindow', 'BeginPopupContextVoid', 'OpenPopupOnItemClick', 'EndPopup',
        'EndCombo', 'EndListBox', 'BeginTooltip', 'EndTooltip', 'EndMenu', 'BeginGroup', 'EndGroup', 'TreePop', 'EndTabBar',
        'EndTabItem', 'EndTable', 'SetTooltip', 'TableNextColumn', 'TableNextRow', 'TableSetColumnIndex', 'TableHeadersRow' }) do add(name); end
    table.sort(out);
    return out;
end

-- one line per fault, for a log or a test's FAIL line
function S.describe(v)
    return string.format('%s at %s: %s%s%s', v.kind, v.where, tostring(v.text),
        v.id and (' [id ' .. v.id .. ']') or '', v.count > 1 and (' (x' .. v.count .. ')') or '');
end

return S;
