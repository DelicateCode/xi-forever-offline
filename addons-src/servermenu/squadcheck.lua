--[[
squadcheck.lua (servermenu 1.88; 1.82g the plans menu): the Squads menu's self-check, run inside the game with
/menu selfcheck.

In about two seconds it draws every screen of the plans menu (the Plan tab's six parts, the Squad and Friends tabs, the
orders bar, every member's, party's and job pop-up) in every recorded state (one party, an alliance lined up, formed, and
switched off), one screen per frame, in a window of its own far off the screen. The states are recorded server lines
(squadcheck_states.lua, made from the server's own Lua by dev/squad-tests/plan_real_server.lua). Every ImGui call goes through imstrict.lua, which notes what the real ImGui
rejects or draws wrongly; a Lua error is caught with its message and place. The result goes to selfcheck.txt in this
add-on's folder, and one chat line says the count.

It changes nothing and sends nothing: a separate copy of squadplan.lua and its part files is loaded for it (the menu's own
plan state is not touched), its command queue and settings writes go nowhere, real pop-ups are never opened (a pop-up's contents are
drawn in a window of its own off the screen instead), and every ImGui function it watched is put back after each frame, also after an
error (1.96: also one in the patching or in the watcher itself). Safe to run while playing; the menu itself is drawn as usual meanwhile.

What it can see: Lua errors in the alliance screens (a nil value, a bad format, a missing function in this client's
binding), and what imstrict.lua checks: two controls with one id in a window or pop-up, a Begin without End, pushes left
open, a pop-up opened and never drawn, a tooltip or click with no control before it, a nil text, a % read as a format, a
SameLine with nothing before it; and, when this client's binding has GetItemID, ImGui's own id of each control seen
twice in a frame. What it cannot see: ImGui's own error messages and its "conflicting ID" marker (they show only under
the mouse, and the binding does not report them to an add-on), colours and overlap (the window is off the screen), and the
live server (recorded lines).

(1.83p) The layout, measured with the game's own font at the Size in use, in a window as narrow as the menu may be: every control
of a table against its cell (celledge), every other control against the window's edge (pastedge), a button against its label
(labelcut); and, as figures, the widest content of every table column beside the column's width and the width of every row of the
orders bar. One file per Size: selfcheck-<Size>.txt, so a run at another Size does not replace this one.
]]

local C = {};
C.FRAMES_PER_STEP = 1;
C.CHECK_WINDOW = 'Squads self-check###sm_selfcheck';

-- the states: { name, about, words = { alliance1 = true, ... }, lines = { 'al|...', ... } } (without "squadpanel:")
local function loadStates(dir)
    local ok, list = pcall(dofile, dir .. 'squadcheck_states.lua');
    if not ok or type(list) ~= 'table' then return nil, tostring(list); end
    local states, st = {}, nil;
    for _, l in ipairs(list) do
        local name, about = l:match('^@state ([^|]+)|(.*)$');
        if name then
            st = { name = name, about = about, words = {}, lines = {}, off = false };
            states[#states + 1] = st;
        elseif st and l:find('^@words ') then
            local w = l:sub(8);
            st.off = w == 'off';
            for word in w:gmatch('[^,]+') do st.words[word] = true; end
        elseif st and l:find('^squadpanel:') then
            st.lines[#st.lines + 1] = l:sub(12);
        end
    end
    return states;
end

-- the screens of one state, each drawn in a frame of its own: the Plan tab's parts, the tabs, the orders bar and the pop-ups
C.PARTS = { 'Members', 'Defaults', 'Tactics', 'Marks', 'Roles', 'Camp' };
C.SCREENS = { 'Members', 'Defaults', 'Tactics', 'Marks', 'Roles', 'Camp', 'squad', 'friends', 'bar', 'menus', 'menus2' };

function C.new(ctx)
    -- ctx: { imgui, S, X, K (the plans menu's helpers, squadplan.lua's plan.K), dir (this add-on's folder), now, say, version, flags }
    local self = { ctx = ctx, step = 0, done = false, faults = {}, errors = {}, drawn = 0, steps = {} };
    local S = ctx.strict;
    self.st = S.new({ match = 'servermenu', itemId = (type(ctx.imgui.GetItemID) == 'function') and ctx.imgui.GetItemID or nil,
        measure = function(...) C.measure(self, ...); end });
    self.columns, self.columnOrder, self.rows, self.rowOrder = {}, {}, {}, {};
    local states, why = loadStates(ctx.dir);
    if not states then self.fail = 'squadcheck_states.lua could not be read: ' .. tostring(why); return self; end
    self.states = states;
    for _, st in ipairs(states) do
        if st.off or not st.words.plans1 then
            self.steps[#self.steps + 1] = { st = st, screen = 'none' };
        else
            for _, screen in ipairs(C.SCREENS) do self.steps[#self.steps + 1] = { st = st, screen = screen }; end
        end
    end
    return self;
end

-- a separate copy of squadplan.lua (and the part files it loads) fed the state's lines; nothing it does reaches the menu, the
-- settings or the server
local function instance(self, st, part)
    local ctx = self.ctx;
    -- (read from the disk once per run; each screen runs the chunk again for a fresh copy)
    self.chunk = self.chunk or loadfile(ctx.dir .. 'squadplan.lua');
    if self.chunk == nil then error('squadplan.lua could not be read', 0); end
    local okLoad, mod = pcall(self.chunk);
    if not okLoad or type(mod) ~= 'table' then error('squadplan.lua: ' .. tostring(mod), 0); end
    local cfg = {};
    for k, v in pairs(ctx.S.cfg or {}) do cfg[k] = v; end
    cfg.plan_part, cfg.orders_bar = part or 'Members', 'true';
    local S2 = setmetatable({ cfg = cfg, open = { true }, tab = 'Plan', queue = {}, mates = ctx.S.mates or {}, presets = {} }, { __index = ctx.S });
    local caps = {};
    for k, v in pairs(ctx.X.caps or {}) do caps[k] = v; end
    for word in pairs(st.words) do caps[word] = true; end
    local X2 = setmetatable({ caps = caps, inWorld = function() return true; end }, { __index = ctx.X });
    local K2 = {};
    for k, v in pairs(ctx.K) do K2[k] = v; end
    K2.S, K2.X = S2, X2;
    K2.enqueue = function() self.wouldSend = (self.wouldSend or 0) + 1; end   -- (nothing is sent)
    K2.ask = function() end
    K2.setCfg = function() end                                                 -- (nothing is written)
    K2.scaleWindow = function() end
    -- (a separate copy of squadally.lua too: the member and party menus as this add-on's folder has them)
    self.allyChunk = self.allyChunk or loadfile(ctx.dir .. 'squadally.lua');
    if self.allyChunk then
        local okA, ally = pcall(self.allyChunk);
        if okA and type(ally) == 'table' then ally.init(K2); K2.ally = ally; end
    end
    mod.init(K2);
    for _, l in ipairs(st.lines) do pcall(mod.line, l); end
    if #mod.loadErrors > 0 then error('a part file did not load: ' .. table.concat(mod.loadErrors, '; '), 0); end
    return mod, S2;
end

-- ---------------------------------------------------------------- (1.83p) the layout
-- two numbers of a call that returns a vector (a table, or two numbers), or nil
local function two(fn)
    if type(fn) ~= 'function' then return nil; end
    local ok, a, b = pcall(fn);
    if not ok then return nil; end
    if type(a) == 'table' then return tonumber(a[1] or a.x), tonumber(a[2] or a.y); end
    return tonumber(a), tonumber(b);
end
local OPENS = { Begin = true, BeginChild = true, BeginPopup = true, BeginCombo = true };
local CLOSES = { End = true, EndChild = true, EndPopup = true, EndCombo = true };
local TEXTS = { Text = 1, TextUnformatted = 1, TextColored = 2 };
-- after each watched call: where its control ends, against its cell or its window. The functions used are the real ones
function C.measure(self, name, result, a, b)
    local r, S = self.real, self.ctx.strict;
    if r == nil or r.GetItemRectMax == nil or r.GetItemRectMin == nil then return; end
    local lay = self.lay;
    if name == 'End' or name == 'EndChild' or (CLOSES[name] and #lay > 1) then lay[#lay] = nil; return; end
    if OPENS[name] then
        -- (a child that says false, a closed pop-up or combo: End and EndChild still follow, EndPopup and EndCombo do not)
        if name == 'Begin' or name == 'BeginChild' or result == true then
            local x = two(r.GetCursorScreenPos);
            local w = two(r.GetContentRegionAvail);
            local title = tostring(a);
            lay[#lay + 1] = { main = title == C.CHECK_WIN_NAME, bar = title:find('sm_ordersbar', 1, true) ~= nil, x = x, right = (x and w) and x + w or nil, shown = result ~= false };
            return;
        end
    end
    local top = lay[#lay];
    if top == nil or not top.shown then return; end
    if name == 'BeginTable' then if result then top.table = tostring(a); end return; end
    if name == 'EndTable' then top.table, top.cell = nil, nil; return; end
    if name == 'TableNextRow' or name == 'TableHeadersRow' then top.cell, top.col = nil, 0; return; end
    if name == 'TableNextColumn' or name == 'TableSetColumnIndex' then
        top.col = name == 'TableNextColumn' and (top.col or 0) + 1 or (tonumber(a) or 0) + 1;
        local x, w = two(r.GetCursorScreenPos), two(r.GetContentRegionAvail);
        top.cell = (x and w) and { x = x, right = x + w } or nil;
        return;
    end
    local text = TEXTS[name] and tostring(select(TEXTS[name], a, b)) or nil;
    if not (text or S.ITEMS[name]) or name == 'BeginTabBar' or name == 'Selectable' or self.st.itemSkipped and not text then return; end
    local x0, y0 = two(r.GetItemRectMin);
    local x1 = two(r.GetItemRectMax);
    if not (x0 and x1) then return; end
    local label = text or S.shown(a);
    if label == '' then label = tostring(a); end
    local where = self.where and self.where() or '?';
    if name == 'Button' and r.CalcTextSize then
        local need = two(function() return r.CalcTextSize(S.shown(a)); end);
        if need and need > x1 - x0 - 2 * self.pad + 1 then
            self.st:note('labelcut', a, nil, string.format('"%s" needs %d, the button has %d', label, need + 2 * self.pad, x1 - x0), where);
        end
    end
    if top.table and top.cell then
        local key = string.format('%s %d', top.table, top.col);
        local c = self.columns[key];
        if c == nil then c = { table = top.table, col = top.col, over = -1e9 }; self.columns[key] = c; self.columnOrder[#self.columnOrder + 1] = c; end
        local over = x1 - top.cell.right;
        if over > c.over then c.over, c.content, c.width, c.what, c.text = over, x1 - top.cell.x, top.cell.right - top.cell.x, label, text ~= nil; end
        if over > 1 and not text then
            self.st:note('celledge', a, nil, string.format('"%s" ends %d past its cell (%s column %d, %d wide)', label, over, top.table, top.col, top.cell.right - top.cell.x), where);
        end
    elseif top.bar and top.x and y0 then
        top.rows = top.rows or {};
        local row = nil;
        for _, one in ipairs(top.rows) do if math.abs(one.y - y0) < 8 then row = one; end end
        if row == nil then row = { y = y0, name = label, w = 0 }; top.rows[#top.rows + 1] = row; end
        row.w = math.max(row.w, x1 - top.x);
        local kept = self.rows[row.name];
        if kept == nil then kept = { name = row.name, w = 0 }; self.rows[row.name] = kept; self.rowOrder[#self.rowOrder + 1] = kept; end
        kept.w = math.max(kept.w, row.w);
    elseif top.main and top.right and x1 - top.right > 1 then
        self.st:note('pastedge', a, nil, string.format('"%s" ends %d past the window\'s edge (%d wide inside)', label, x1 - top.right, top.right - (top.x or 0)), where);
    end
end

-- the watched ImGui for one frame: other windows renamed and put off the screen, each pop-up drawn in a window of its own off
-- the screen, nothing opened for real; every call through imstrict
local function patchAll(self)
    local ctx, im = self.ctx, self.ctx.imgui;
    local S = ctx.strict;
    local real = {};
    for _, n in ipairs({ 'Begin', 'End', 'BeginChild', 'EndChild', 'BeginPopup', 'EndPopup', 'OpenPopup', 'CloseCurrentPopup', 'BeginCombo', 'EndCombo',
                         'SetNextWindowPos', 'SetNextWindowSize', 'SetNextWindowFocus', 'SetNextWindowBgAlpha', 'SetClipboardText',
                         'SetNextWindowSizeConstraints', 'SetWindowFocus', 'GetItemRectMin', 'GetItemRectMax', 'GetCursorScreenPos',
                         'GetContentRegionAvail', 'CalcTextSize', 'GetFontSize' }) do
        local ok, f = pcall(function() return im[n]; end);
        real[n] = ok and type(f) == 'function' and f or nil;
    end
    local hidden = ctx.flags or 0;
    local inner = {};
    local away = { -20000, -20000 };
    inner.Begin = function(name, open, flags)
        if name ~= C.CHECK_WIN_NAME then
            name = tostring(name):gsub('###(.*)$', '###%1_selfcheck');
            if not tostring(name):find('###', 1, true) then name = tostring(name) .. '###selfcheck_' .. tostring(name); end
            if real.SetNextWindowPos then pcall(real.SetNextWindowPos, away, 1); end
            flags = hidden;
        end
        return real.Begin(name, open, flags);
    end
    -- a pop-up's contents, in a window of their own off the screen. (1.83p: until then in a child of the window that opens it;
    -- where that child lay outside what the window shows, BeginChild said false, its EndChild was never called and ImGui skipped
    -- everything drawn after it: the 11 "imguiid" faults of the orders bar and Squad options in the owner's run were that)
    local function popWindow(id)
        if real.SetNextWindowPos then pcall(real.SetNextWindowPos, away, 1); end
        if real.SetNextWindowSize then pcall(real.SetNextWindowSize, { 600, 900 }, 1); end
        if real.Begin(tostring(id) .. '###selfcheck_pop_' .. tostring(id):gsub('#', ''), nil, hidden) ~= false then return true; end
        real.End();
        return false;
    end
    inner.BeginPopup = function(id)
        if self.force and self.force[id] then return popWindow(id); end
        return false;
    end
    inner.EndPopup = function() real.End(); end
    -- (servermenu 1.83a) a dropdown whose list is a pop-out (squadstyle.lua Y.dropdown: the plan's name, a job, Orders, Supplies,
    -- Squad options): forced open as a child too; any other combo is drawn as it is (closed)
    local combos = {};
    inner.BeginCombo = function(id, preview, flags)
        if self.force and self.force[id] then
            if real.BeginCombo and real.BeginCombo(id, preview, flags) and real.EndCombo then real.EndCombo(); end   -- (the field itself, closed)
            local drawn = popWindow(id);
            if drawn then combos[#combos + 1] = true; end
            return drawn;
        end
        local open = real.BeginCombo(id, preview, flags);
        if open then combos[#combos + 1] = false; end
        return open;
    end
    inner.EndCombo = function()
        local forced = table.remove(combos);
        if forced then real.End(); elseif real.EndCombo then real.EndCombo(); end
    end
    local nothing = function() end;
    inner.OpenPopup, inner.CloseCurrentPopup, inner.SetClipboardText = nothing, nothing, nothing;
    inner.SetNextWindowPos, inner.SetNextWindowFocus, inner.SetWindowFocus = nothing, nothing, nothing;
    inner.SetNextWindowSizeConstraints = nothing;   -- (1.83a: a pop-out's size, set before a pop-out that is not opened here)
    local before = {};
    for name in pairs(inner) do before[name] = rawget(im, name); end
    local p = S.patch(self.st, im);
    p.before = before;
    p.inner = inner;
    for name in pairs(inner) do
        local seen = false;
        for _, e in ipairs(p.saved) do if e[1] == name then seen = true; end end
        if not seen then p.saved[#p.saved + 1] = { name, p.before[name] }; end
    end
    -- the redirected ones, still watched: imstrict's wrapper calls the inner function
    for name, fn in pairs(inner) do
        rawset(im, name, function(...) return self.st:call(name, fn, ...); end);
    end
    return p, real;
end

-- (1.96, review U2) the patching itself: a failure half way (in imstrict's patch or here) puts back every function of the
-- menu's ImGui table as it was before, so the menu's pop-ups and Copy are never left patched
local function patch(self)
    local im = self.ctx.imgui;
    local kept = {};
    for k, v in pairs(im) do kept[k] = v; end
    local ok, p, real = pcall(patchAll, self);
    if not ok then
        for k in pairs(im) do if kept[k] == nil then rawset(im, k, nil); end end
        for k, v in pairs(kept) do if rawget(im, k) ~= v then rawset(im, k, v); end end
        error(p, 0);
    end
    return p, real;
end

-- after an error: every window, child and push the frame left open is closed for real, so ImGui stays sound
local function recover(self, real)
    local st, im = self.st, self.ctx.imgui;
    for i = #st.stack, 1, -1 do
        local e = st.stack[i];
        local fn = (e.kind == 'window' and real.End) or (e.kind == 'child' and real.EndChild)
            or (e.kind == 'popup' and real.End) or nil;
        if e.kind == 'combo' then fn = im.EndCombo; elseif e.kind == 'tooltip' then fn = im.EndTooltip; elseif e.kind == 'group' then fn = im.EndGroup; end
        if fn then pcall(fn); end
        for _ = 1, #e.ids do pcall(im.PopID); end
    end
    if (st.global.color or 0) > 0 then pcall(im.PopStyleColor, st.global.color); end
    if (st.global.var or 0) > 0 then pcall(im.PopStyleVar, st.global.var); end
    for _ = 1, (st.global.font or 0) do pcall(im.PopFont); end
end

-- one frame: the next screen of the next state
function C.frame(self)
    if self.done then return; end
    if self.fail then self.done = true; return; end
    self.step = self.step + 1;
    local step = self.steps[self.step];
    if step == nil then self.done = true; return; end
    local ctx, S = self.ctx, self.ctx.strict;
    local st = self.st;
    local sm = ctx.S;
    local keptScaled, keptFont = sm.scaledNow, sm.fontPushed;
    self.font = self.font or { usual = two(ctx.imgui.GetFontSize) };
    self.size = math.floor((tonumber(sm.cfg and sm.cfg.scale) or 1) * 100 + 0.5);
    -- (1.96, review U2) patch, the watcher's frame and recover run inside the protection too: whatever fails, the patched
    -- ImGui functions are put back below (before, an error in them left the menu's pop-ups and Copy dead until a reload)
    local p, real = nil, nil;
    local ok, err = xpcall(function()
        p, real = patch(self);
        self.real, self.lay = real, {};
        self.where = function() return st:where(); end
        self.pad = ctx.X.sv and ctx.X.sv(4) or 4;
        st:frameBegin(step.st.name .. ' / ' .. step.screen);
        local isPart = false;
        for _, p in ipairs(C.PARTS) do if p == step.screen then isPart = true; end end
        local mod, S2 = instance(self, step.st, isPart and step.screen or 'Members');
        if real.SetNextWindowPos then real.SetNextWindowPos({ -20000, -20000 }, 1); end
        -- (1.83p) as the menu draws itself: its style and its font at the Size in use, as narrow as it may be
        if real.SetNextWindowSize then pcall(real.SetNextWindowSize, { ctx.K.px(mod.MIN_W or 800), ctx.K.px(700) }, 1); end
        local token = ctx.K.U.push(ctx.imgui, ctx.X.menu.window, ctx.X.vars());
        local font = ctx.X.pushFont();
        self.font = { usual = self.font and self.font.usual, pushed = two(real.GetFontSize) };
        ctx.imgui.Begin(C.CHECK_WIN_NAME, nil, ctx.flags or 0);
        local okDraw, why = xpcall(function()
            if step.screen == 'none' then
                -- (no plans1: the plans menu draws nothing and has no orders bar)
                mod.render();
            elseif isPart then
                mod.drawer('Plan')();
            elseif step.screen == 'squad' or step.screen == 'friends' then
                local draw = mod.drawer(step.screen == 'squad' and 'Squad' or 'Friends');
                if draw then draw(); end
            elseif step.screen == 'bar' then
                mod.render();
            elseif step.screen == 'menus' then
                -- every pop-up of Plan > Members (a member's menu and job pop-up, a party's menu, Add a member) and the plan
                -- bar's (the list, Check, New, Save as, Rename, Share) drawn open
                self.force = {};
                for _, m in ipairs(mod.data.members.list or {}) do
                    self.force['##k3mem' .. m.name], self.force['##k3job' .. m.name] = true, true;   -- (1.83a: the job field is a dropdown)
                end
                for n = 1, 3 do self.force['##k3pty' .. n], self.force['##k3addpop' .. n] = true, true; end
                for _, id in ipairs({ '##k2plan', '##k2checkpop', '##k2newpop', '##k2saveaspop', '##k2renamepop', '##k2sharepop', '##k2orders' }) do
                    self.force[id] = true;
                end
                mod.drawer('Plan')();
                mod.render();
                self.force = nil;
            elseif step.screen == 'menus2' then
                -- the turn orders' pop-ups (Plan > Roles), Squad options and a card's job pop-up, the friend's Supplies
                self.force = {};
                for _, role in ipairs({ 'tanks', 'sleepers', 'stunners', 'raisers', '2hr' }) do self.force['##k3turnpop' .. role] = true; end
                self.force['##sqoptions'], self.force['##frsupplies'], self.force['##frjobs'] = true, true, true;
                for _, mate in ipairs(S2.mates or {}) do self.force['##sqjobs' .. tostring(mate.slot)] = true; end
                S2.cfg.plan_part = 'Roles';
                mod.drawer('Plan')();
                local squad, friends = mod.drawer('Squad'), mod.drawer('Friends');
                if squad then squad(); end
                if friends then friends(); end
                self.force = nil;
            end
        end, debug.traceback);
        ctx.imgui.End();
        ctx.X.popFont(font);
        ctx.K.U.pop(ctx.imgui, token);
        if not okDraw then error(why, 0); end
    end, debug.traceback);
    self.force = nil;
    if not ok then
        local first = tostring(err):match('^[^\n]*') or tostring(err);
        local place = tostring(err):match('(%w+%.lua:%d+)') or '?';
        self.errors[#self.errors + 1] = { state = step.st.name, screen = step.screen, text = first, place = place };
        pcall(st.note, st, 'error', step.screen, nil, first, place);
    end
    pcall(st.frameEnd, st);
    if real and (#(st.stack or {}) > 0 or not ok) then pcall(recover, self, real); end
    if p then pcall(S.unpatch, p); end
    sm.scaledNow, sm.fontPushed = keptScaled, keptFont;
    self.drawn = self.drawn + 1;
    if self.step >= #self.steps then self.done = true; end
end

-- the result file and the chat line
function C.finish(self)
    local ctx, S = self.ctx, self.ctx.strict;
    local out = {};
    local function w(l) out[#out + 1] = l; end
    local faults = self.st:list();
    w('Squads menu self-check (servermenu ' .. tostring(ctx.version) .. ', imstrict ' .. tostring(S.VERSION) .. ')');
    w('Run: ' .. os.date('%Y-%m-%d %H:%M:%S'));
    if self.fail then
        w('Not run: ' .. self.fail);
    else
        w(string.format('States: %d, screens drawn: %d (one frame each), faults: %d, Lua errors: %d, commands it would have sent (not sent): %d',
            #self.states, self.drawn, #faults - #self.errors, #self.errors, self.wouldSend or 0));
        w(string.format('ImGui calls watched: %d; ImGui\'s own item ids compared: %s', self.st.calls or 0,
            type(ctx.imgui.GetItemID) == 'function' and 'yes (GetItemID)' or 'no (this binding has no GetItemID)'));
        local sw, sh = nil, nil;
        if ctx.X.display then sw, sh = ctx.X.display(); end
        local fontNow = self.font or {};
        w(string.format('Size: %d %%, font: %s px (%s px at this Size), screen: %s, the menu\'s narrowest: %d px', self.size or 100, tostring(fontNow.usual), tostring(fontNow.pushed),
            sw and string.format('%d x %d', sw, sh) or 'not known', ctx.K.px(ctx.minW or 640)));
        if (self.st.skipped or 0) > 0 then w(string.format('Controls ImGui skipped (in a window it did not draw; not compared): %d', self.st.skipped)); end
        w('');
        w('States:');
        for _, st in ipairs(self.states) do w('  ' .. st.name .. ': ' .. st.about); end
        w('');
        if #faults == 0 then w('No fault found.'); end
        for _, v in ipairs(faults) do
            w(string.format('%s  [%s]  %s', v.kind, tostring(v.state), S.describe(v)));
        end
        w('');
        if #self.columnOrder == 0 and #self.rowOrder == 0 then w('Layout: not measured (this binding has no GetItemRectMin / GetItemRectMax).');
        else
            w('Layout, in pixels: the widest content of each table column, the column\'s width, and what it is (a * : a text that is cut there)');
            for _, c in ipairs(self.columnOrder) do
                w(string.format('  %-14s column %d: %4d of %4d%s  %s', c.table:gsub('#', ''), c.col, c.content, c.width, (c.over > 1 and c.text) and ' *' or '  ', c.what));
            end
            w('The orders bar\'s rows (their widest in any state):');
            for _, r in ipairs(self.rowOrder) do w(string.format('  %4d  %s', r.w, r.name)); end
        end
    end
    w('');
    w('Not seen by this check: colours and overlap (the screens are drawn off the screen), ImGui\'s own error messages and its');
    w('conflicting-id marker (shown only under the mouse), the Squad and Bots tabs, and the live server (recorded lines).');
    local path = ctx.dir .. string.format('selfcheck-%d.txt', self.size or 100);   -- (one per Size)
    local f = io.open(path, 'w');
    if f then f:write(table.concat(out, '\n'), '\n'); f:close(); end
    local summary = self.fail and ('self-check not run: ' .. self.fail)
        or string.format('self-check at Size %d %%: %d states, %d screens, %d fault(s), %d Lua error(s).', self.size or 100, #self.states, self.drawn,
            #faults - #self.errors, #self.errors);
    ctx.say(summary);
    ctx.say(f and ('self-check: the file is ' .. path) or ('self-check: the file could not be written: ' .. path));
    return summary;
end

C.CHECK_WIN_NAME = C.CHECK_WINDOW;
return C;
