--[[
worldmonitor 1.0.0
kenny-wong's World monitor in game, for XI: Forever Offline: the same tabs as its page (Bots, NMs, Server, Local AI,
Commands) in a window you can move and resize.

The World monitor itself (github.com/kenny-wong/xifo-world-monitor, GNU GPL v3) is a small local program the launcher
runs while your world is up and this add-on is on. This add-on only reads its page's data from this PC
(http://127.0.0.1:8870, never the internet). Off by default: OPTIONS > Addons switches it on.

  /wm                 show or hide the window
  /wm show | hide
  /wm open            open the full page in your browser (maps, charts, NM cards)
  /wm reset           put the window back in its first place and size

Settings: config/addons/worldmonitor/settings.lua
]]

addon.name    = 'worldmonitor';
addon.author  = 'XI: Forever Offline (World monitor by kenny-wong)';
addon.version = '1.0.1';
addon.desc    = 'World monitor in game (/wm): bot players, NMs and timers, server, local AI and commands. Off by default.';
addon.link    = 'https://github.com/kenny-wong/xifo-world-monitor';

require('common');
local imgui    = require('imgui');
local socket   = require('socket');
local json     = require('json');
local settings = require('settings');
local bit      = require('bit');
local esc      = require('xifo_escape'); -- Escape closes the window (the choice is in the Squads menu's Options)

local HOST, PORT = '127.0.0.1', 8870;
local PAGE = ('http://%s:%d/'):fmt(HOST, PORT);
local TABS = { 'Bots', 'NMs', 'Server', 'Local AI', 'Commands' };
local EVERY = { Bots = 5, NMs = 10, Server = 5, ['Local AI'] = 10, Commands = 0 };   -- seconds between asks (0: once)
local TIMEOUT = 10;

local defaults = T{ x = 120, y = 120, w = 620, h = 460, shown = true, tab = 'Bots' };
local S = { cfg = nil, data = {}, asked = {}, err = nil, filter = { '' }, catalogue = nil, nm_names = nil };

local function now() return socket.gettime(); end

local function two(a, b)            -- Ashita's ImGui gives a pair as a table or as two numbers
    if type(a) == 'table' then return tonumber(a[1] or a.x), tonumber(a[2] or a.y); end
    return tonumber(a), tonumber(b);
end

-- ------------------------------------------------------------------ a tiny HTTP client that never blocks the game
-- One request at a time, on a non-blocking socket, moved along a little every frame.
local http = { cur = nil, queue = {} };

local function ask(path, done)
    for _, q in ipairs(http.queue) do if q.path == path then return; end end
    if http.cur and http.cur.path == path then return; end
    table.insert(http.queue, { path = path, done = done });
end

local function finish(body, err)
    local r = http.cur;
    http.cur = nil;
    if r.c then pcall(function () r.c:close(); end); end
    local ok, e = pcall(r.done, body, err);
    if not ok then S.err = 'World monitor: ' .. tostring(e); end
end

local function pump()
    local r = http.cur;
    if r == nil then
        r = table.remove(http.queue, 1);
        if r == nil then return; end
        local c = socket.tcp();
        c:settimeout(0);
        local ok, err = c:connect(HOST, PORT);
        r.c, r.t, r.buf = c, now(), {};
        http.cur = r;
        if not ok and err ~= 'timeout' and err ~= 'Operation already in progress' then
            return finish(nil, err);
        end
        r.state = 'connect';
        return;
    end
    if now() - r.t > TIMEOUT then return finish(nil, 'no answer'); end
    if r.state == 'connect' then
        local _, w = socket.select(nil, { r.c }, 0);
        if w == nil or #w == 0 then return; end
        r.out = ('GET %s HTTP/1.0\r\nHost: %s:%d\r\nAccept: application/json\r\nConnection: close\r\n\r\n'):fmt(r.path, HOST, PORT);
        r.sent, r.state = 0, 'send';
    end
    if r.state == 'send' then
        local last, err, part = r.c:send(r.out, r.sent + 1);
        r.sent = last or part or r.sent;
        if err and err ~= 'timeout' then return finish(nil, err); end
        if r.sent < #r.out then return; end
        r.state = 'recv';
    end
    for _ = 1, 64 do
        local data, err, part = r.c:receive(16384);
        local chunk = data or part;
        if chunk and #chunk > 0 then table.insert(r.buf, chunk); end
        if err == 'closed' then
            local raw = table.concat(r.buf);
            local head, body = raw:match('^(.-)\r\n\r\n(.*)$');
            local code = head and tonumber(head:match('^HTTP/%d%.%d (%d+)'));
            if code ~= 200 then return finish(nil, 'HTTP ' .. tostring(code or '?')); end
            return finish(body, nil);
        end
        if err == 'timeout' then return; end
        if err then return finish(nil, err); end
    end
end

-- what came back: kept per path, decoded
local function fetch(path, key)
    S.asked[key] = now();
    ask(path, function (body, err)
        if err then
            S.err = (err == 'connection refused' or err == 'closed' or err == 'no answer')
                and 'The World monitor is not running. It starts with your world while this add-on is on (give it a few seconds after PLAY).'
                or ('World monitor: ' .. tostring(err));
            return;
        end
        local ok, data = pcall(json.decode, body);
        if not ok then S.err = 'World monitor: could not read its answer.'; return; end
        S.err = nil;
        S.data[key] = data;
        S.data[key .. '_at'] = now();
    end);
end

local function want(key, path, every)
    local last = S.asked[key];
    if last == nil or (every > 0 and now() - last >= every) then fetch(path, key); end
end

-- ------------------------------------------------------------------ helpers for the tabs
local GREY, GOLD, GREEN, RED, BLUE = { 0.62, 0.6, 0.56, 1 }, { 1, 0.84, 0.45, 1 }, { 0.5, 0.9, 0.55, 1 }, { 1, 0.45, 0.4, 1 }, { 0.55, 0.75, 1, 1 };

local function str(v) if v == nil then return ''; end return tostring(v); end

local function clock(s)
    s = tonumber(s);
    if s == nil then return ''; end
    s = math.max(0, math.floor(s));
    if s >= 3600 then return ('%dh %02dm'):fmt(math.floor(s / 3600), math.floor(s % 3600 / 60)); end
    return ('%dm %02ds'):fmt(math.floor(s / 60), s % 60);
end

local function matches(...)
    local f = (S.filter[1] or ''):lower();
    if f == '' then return true; end
    for _, v in ipairs({ ... }) do
        if str(v):lower():find(f, 1, true) then return true; end
    end
    return false;
end

local function filter_box()
    imgui.PushItemWidth(220);
    imgui.InputText('Filter##wm_filter', S.filter, 64);
    imgui.PopItemWidth();
end

local function table_begin(id, cols)
    if imgui.BeginTable == nil then
        imgui.Columns(#cols, id, true);
        for _, c in ipairs(cols) do imgui.TextColored(GOLD, c); imgui.NextColumn(); end
        imgui.Separator();
        return 'columns';
    end
    local flags = bit.bor(ImGuiTableFlags_RowBg or 0, ImGuiTableFlags_BordersInnerH or 0, ImGuiTableFlags_ScrollY or 0,
                          ImGuiTableFlags_Resizable or 0, ImGuiTableFlags_SizingStretchProp or 0);
    if not imgui.BeginTable(id, #cols, flags, { 0, 0 }) then return nil; end
    if imgui.TableSetupScrollFreeze then imgui.TableSetupScrollFreeze(0, 1); end
    for _, c in ipairs(cols) do imgui.TableSetupColumn(c); end
    imgui.TableHeadersRow();
    return 'table';
end

local function cell(kind, text, colour)
    if kind == 'table' then imgui.TableNextColumn(); end
    if colour then imgui.TextColored(colour, text); else imgui.Text(text); end
    if kind == 'columns' then imgui.NextColumn(); end
end

local function row(kind) if kind == 'table' then imgui.TableNextRow(); end end

local function table_end(kind)
    if kind == 'table' then imgui.EndTable(); elseif kind == 'columns' then imgui.Columns(1); end
end

-- ------------------------------------------------------------------ the tabs
local function tab_bots()
    want('world', '/api/world', EVERY.Bots);
    local w = S.data.world;
    if w == nil then imgui.TextColored(GREY, 'Reading...'); return; end
    local t = w.totals or {};
    imgui.TextColored(GOLD, ('Online %s / %s'):fmt(str(t.online), str(t.online_max or t.roster)));
    imgui.SameLine(); imgui.Text(('   Fighting %s   Players %s   Avg level %s   Top level %s'):fmt(str(t.fighting), str(t.players), str(t.avg_lvl), str(t.max_lvl)));
    local live = w.live or {};
    if not live.ok and live.reason then imgui.TextColored(GREY, str(live.reason)); end
    if w.db_ok == false and w.db_error then imgui.TextColored(RED, str(w.db_error)); end
    filter_box();
    local bots = {};
    for _, b in ipairs(w.bots or {}) do
        if b.online and not b.retired and matches(b.name, b.job, b.sub, b.area, b.doing, b.nation) then table.insert(bots, b); end
    end
    table.sort(bots, function (a, b) return (tonumber(a.lvl) or 0) > (tonumber(b.lvl) or 0); end);
    imgui.TextColored(GREY, ('%d shown'):fmt(#bots));
    local k = table_begin('##wm_bots', { 'Name', 'Job', 'Area', 'Doing', 'HP', 'Gil' });
    if k == nil then return; end
    for i = 1, math.min(#bots, 400) do
        local b = bots[i];
        row(k);
        cell(k, str(b.name), b.fight and RED or nil);
        cell(k, ('%s%s %s'):fmt(str(b.job), b.sub ~= nil and b.sub ~= '' and ('/' .. str(b.sub)) or '', str(b.lvl)));
        cell(k, str(b.area));
        cell(k, str(b.doing or b.kind), GREY);
        cell(k, b.hpp and (str(b.hpp) .. '%') or '');
        cell(k, str(b.gil));
    end
    table_end(k);
end

local STATE_COLOUR = { up = GREEN, respawn = GOLD, cooldown = BLUE, ready = GREEN, waiting = GREY, down = GREY };
local STATE_ORDER = { up = 0, ready = 1, respawn = 2, cooldown = 3, waiting = 4, down = 5 };
local nm_show = { 'Up and timers', 'All' };
local nm_mode = { 0 };

local function tab_nms()
    if S.data.nms == nil then
        want('nms', '/api/nms', 0);
        imgui.TextColored(GREY, 'Reading the NM list (once)...');
        return;
    end
    if S.nm_names == nil then
        S.nm_names = {};
        local zones = S.data.nms.zones or {};
        for _, nm in ipairs(S.data.nms.nms or {}) do
            local z = zones[tostring(nm.zone)];
            S.nm_names[nm.i] = { name = str(nm.name):gsub('_', ' '), area = z and str(z.name) or ('Area ' .. str(nm.zone)),
                                 lvl = str(nm.lvl), kind = str(nm.kind), on = nm.on };
        end
    end
    want('nmlive', '/api/nms/live', EVERY.NMs);
    local live = S.data.nmlive;
    if live == nil then imgui.TextColored(GREY, 'Reading...'); return; end
    local c = live.counts or {};
    imgui.TextColored(GREEN, ('Up %s'):fmt(str(c.up))); imgui.SameLine();
    imgui.Text(('   Respawning %s   Cooldown %s   Ready %s'):fmt(str(c.respawn), str(c.cooldown), str(c.ready)));
    if live.server_up == false then imgui.TextColored(GREY, 'The server is stopped.'); end
    if live.db_error then imgui.TextColored(RED, str(live.db_error)); end
    filter_box(); imgui.SameLine();
    imgui.PushItemWidth(150);
    if imgui.BeginCombo('##wm_nm_mode', nm_show[nm_mode[1] + 1]) then
        esc.popup(imgui);
        for i, label in ipairs(nm_show) do
            if imgui.Selectable(label, nm_mode[1] == i - 1) then nm_mode[1] = i - 1; end
        end
        imgui.EndCombo();
    end
    imgui.PopItemWidth();
    local rows, age = {}, now() - (S.data.nmlive_at or now());
    for key, st in pairs(live.states or {}) do
        local nm = S.nm_names[tonumber(key)];
        if nm and (nm_mode[1] == 1 or st.s ~= 'down' and st.s ~= 'waiting') and matches(nm.name, nm.area, st.s) then
            table.insert(rows, { nm = nm, st = st });
        end
    end
    table.sort(rows, function (a, b)
        local x, y = STATE_ORDER[a.st.s] or 9, STATE_ORDER[b.st.s] or 9;
        if x ~= y then return x < y; end
        return (tonumber(a.st.left) or 0) < (tonumber(b.st.left) or 0);
    end);
    imgui.TextColored(GREY, ('%d shown'):fmt(#rows));
    local k = table_begin('##wm_nms', { 'NM', 'Area', 'Level', 'State', 'Time' });
    if k == nil then return; end
    for i = 1, math.min(#rows, 500) do
        local r = rows[i];
        row(k);
        cell(k, r.nm.name);
        cell(k, r.nm.area, GREY);
        cell(k, r.nm.lvl);
        local s = r.st.s;
        if s == 'up' and r.st.hpp then s = ('up %s%%'):fmt(str(r.st.hpp)); end
        cell(k, s, STATE_COLOUR[r.st.s]);
        cell(k, r.st.left and clock(tonumber(r.st.left) - age) or '');
    end
    table_end(k);
end

local function tab_server()
    want('world', '/api/world', EVERY.Server);
    local w = S.data.world;
    if w == nil then imgui.TextColored(GREY, 'Reading...'); return; end
    imgui.TextColored(GOLD, 'World monitor ' .. str(w.version));
    local server = w.server;
    if server == nil then
        imgui.TextColored(GREY, 'The server programs could not be read.');
    else
        imgui.Text(server.up and 'The world is up.' or 'The world is stopped.');
        local names = {};
        for name in pairs(server.programs or {}) do table.insert(names, name); end
        table.sort(names);
        for _, name in ipairs(names) do
            imgui.TextColored(server.programs[name] and GREEN or RED, (server.programs[name] and '  running  ' or '  stopped  ') .. name);
        end
    end
    imgui.Separator();
    imgui.Text(w.db_ok and 'Database: reachable' or ('Database: ' .. str(w.db_error)));
    local a = w.addon or {};
    if a.pending then imgui.TextColored(GOLD, 'Its server add-on changed: restart the server once to load it.'); end
    local f = w.features or {};
    local names = {};
    for name, v in pairs(f) do if type(v) ~= 'table' then table.insert(names, name); end end
    table.sort(names);
    if #names > 0 then
        imgui.Separator();
        imgui.TextColored(GOLD, 'Live feeds');
        for _, name in ipairs(names) do imgui.Text(('  %s: %s'):fmt(name, str(f[name]))); end
    end
    imgui.Separator();
    imgui.TextColored(GREY, 'Start / Stop, the performance charts and the area maps are on the full page.');
    if imgui.Button('Open the full page') then
        if not pcall(function () ashita.misc.open_url(PAGE); end) then print('[worldmonitor] ' .. PAGE); end
    end
end

local function tab_ai()
    want('ai', '/api/ai', EVERY['Local AI']);
    want('party', '/api/party', EVERY['Local AI']);
    local ai = S.data.ai;
    if ai == nil then imgui.TextColored(GREY, 'Reading...'); return; end
    imgui.TextColored(ai.running and GREEN or GREY, ai.running and ('Ollama is running' .. (ai.version and (' (' .. str(ai.version) .. ')') or ''))
        or 'Ollama is not running.');
    if ai.running then
        imgui.Text(('RAM %s MB   VRAM %s MB'):fmt(str(ai.ram_mb), str(ai.vram_mb or 0)));
        for _, m in ipairs(ai.models or {}) do
            imgui.Text(('  loaded: %s  %s MB (%s%% on the graphics card)'):fmt(str(m.name), str(m.size_mb), str(m.gpu_pct)));
        end
        if #(ai.models or {}) == 0 then imgui.TextColored(GREY, '  no model loaded right now'); end
    end
    imgui.Separator();
    imgui.TextColored(GOLD, 'Party chat');
    local p = S.data.party;
    if p == nil or #(p.lines or {}) == 0 then imgui.TextColored(GREY, 'Nothing yet.'); return; end
    if imgui.BeginChild('##wm_party', { 0, 0 }, rawget(_G, 'ImGuiChildFlags_Borders') or 1) then
        for i = 1, math.min(#p.lines, 120) do
            local l = p.lines[i];
            imgui.TextColored(l.kind == 'ai' and BLUE or GREY, ('[%s] %s:'):fmt(os.date('%H:%M', math.floor(tonumber(l.t) or 0)), str(l.name)));
            imgui.SameLine();
            imgui.TextWrapped(str(l.text));
        end
    end
    imgui.EndChild();
end

local function tab_commands()
    want('commands', '/api/commands', 0);
    local c = S.data.commands;
    if c == nil then imgui.TextColored(GREY, 'Reading...'); return; end
    filter_box();
    local list = {};
    for _, cmd in ipairs(c.commands or {}) do
        if matches(cmd.name, cmd.summary, cmd.group) then table.insert(list, cmd); end
    end
    imgui.TextColored(GREY, ('%d commands'):fmt(#list));
    local k = table_begin('##wm_cmds', { 'Command', 'GM level', 'What it does' });
    if k == nil then return; end
    for i = 1, math.min(#list, 600) do
        local cmd = list[i];
        row(k);
        cell(k, '!' .. str(cmd.name), GOLD);
        cell(k, str(cmd.level));
        cell(k, str(cmd.summary));
    end
    table_end(k);
end

local DRAW = { Bots = tab_bots, NMs = tab_nms, Server = tab_server, ['Local AI'] = tab_ai, Commands = tab_commands };

-- ------------------------------------------------------------------ the window
local function draw()
    local cfg = S.cfg;
    imgui.SetNextWindowPos({ cfg.x, cfg.y }, ImGuiCond_FirstUseEver);
    imgui.SetNextWindowSize({ cfg.w, cfg.h }, ImGuiCond_FirstUseEver);
    local open = { true };
    local visible = imgui.Begin('World monitor###worldmonitor', open, ImGuiWindowFlags_NoCollapse);
    esc.window(imgui, 'worldmonitor', open);
    if visible then
        local px, py = two(imgui.GetWindowPos());
        local sw, sh = two(imgui.GetWindowSize());
        if px and sw and (px ~= cfg.x or py ~= cfg.y or sw ~= cfg.w or sh ~= cfg.h) then
            cfg.x, cfg.y, cfg.w, cfg.h = px, py, sw, sh;
            S.moved = now();
        end
        if S.err then imgui.TextColored(RED, S.err); end
        if imgui.BeginTabBar and imgui.BeginTabBar('##wm_tabs') then
            for _, name in ipairs(TABS) do
                if imgui.BeginTabItem(name) then
                    if cfg.tab ~= name then cfg.tab = name; S.filter[1] = ''; S.moved = now(); end
                    DRAW[name]();
                    imgui.EndTabItem();
                end
            end
            imgui.EndTabBar();
        else
            for i, name in ipairs(TABS) do
                if i > 1 then imgui.SameLine(); end
                if imgui.Button(name) then cfg.tab = name; S.filter[1] = ''; end
            end
            imgui.Separator();
            (DRAW[cfg.tab] or tab_bots)();
        end
    end
    imgui.End();
    if not open[1] then cfg.shown = false; settings.save(); end
end

local function say(text) print(('\30\81[worldmonitor]\30\01 %s'):fmt(text)); end

ashita.events.register('load', 'worldmonitor_load', function ()
    S.cfg = settings.load(defaults);
    S.cfg.shown = true;
    settings.register('settings', 'worldmonitor_settings', function (s) if s then S.cfg = s; end end);
end);

ashita.events.register('unload', 'worldmonitor_unload', function ()
    if S.cfg then settings.save(); end
end);

esc.register('worldmonitor');

ashita.events.register('d3d_present', 'worldmonitor_present', function ()
    esc.frame();
    pump();
    if S.cfg and S.cfg.shown then draw(); end
    if S.moved and now() - S.moved > 2 then S.moved = nil; settings.save(); end
end);

ashita.events.register('command', 'worldmonitor_command', function (e)
    local args = e.command:args();
    if #args == 0 or (args[1]:lower() ~= '/wm' and args[1]:lower() ~= '/worldmonitor') then return; end
    e.blocked = true;
    local what = (args[2] or ''):lower();
    if what == '' then
        S.cfg.shown = not S.cfg.shown;
    elseif what == 'show' then
        S.cfg.shown = true;
    elseif what == 'hide' then
        S.cfg.shown = false;
    elseif what == 'open' then
        if not pcall(function () ashita.misc.open_url(PAGE); end) then say('Open ' .. PAGE .. ' in your browser.'); end
        return;
    elseif what == 'reset' then
        S.cfg.x, S.cfg.y, S.cfg.w, S.cfg.h = defaults.x, defaults.y, defaults.w, defaults.h;
        S.cfg.shown = true;
        say('The window is back in its first place (it moves there the next time the add-on loads).');
    else
        say('/wm  show or hide the window;  /wm open  the full page in your browser;  /wm reset');
        return;
    end
    settings.save();
end);
