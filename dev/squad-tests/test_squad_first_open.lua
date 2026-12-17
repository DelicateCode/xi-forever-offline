-- The Squads menu's first open (servermenu 1.83a+, the owner: "the first open of the squad tab takes a while to populate"):
-- from the character entering the game to the Squad tab drawing its rows, with a stand-in server that answers like the real
-- one (squad.lua's panel answer for 17 squadmates, squad_panel_diff.lua's full| / dlt| answers, the page of slots, chan|1,
-- the cap words) and a stand-in line that delivers what the server says a few lines per client sync, as the map server does
-- (map_networking.cpp send_parse: at most 32 packets and about 1250 encoded bytes each time the client sends). It measures
-- the commands sent before the first paint (typed or as the addon packet), the wait, and what the tab draws meanwhile.
-- SIMULATION: the real servermenu.lua and squadplan*.lua with the stand-ins of test_squad_menu_ui.lua. Not a gameplay test.
--   luajit test_squad_first_open.lua        (from this folder)   TRACE=1: print the sequence
local HERE = (arg and arg[0] and arg[0]:match('^(.*)[/\\][^/\\]*$')) or '.'
rawset(_G, 'SQUAD_MENU_UI_LIB', true)
local args = arg; arg = { [0] = HERE .. '/test_squad_menu_ui.lua' }
local LIB = assert(loadfile(HERE .. '/test_squad_menu_ui.lua'))()
arg = args
local SI = dofile(HERE .. '/plan_standin.lua')
local passed, failed = 0, 0
local function check(c, label) if c then passed = passed + 1 else failed = failed + 1 io.write('FAIL: ', label, '\n') end end
local function section(n) io.write('\n== ', n, '\n') end
local function has(text, needle) return tostring(text):find(needle, 1, true) ~= nil end
local TRACE = os.getenv('TRACE') ~= nil

local MATES = 17
local SYNC = 0.25          -- s between two client syncs (the stand-in's frame)
local PER_SYNC = 24        -- lines the server sends at one sync (32 packets / ~1250 encoded bytes; a panel line ~50 bytes encoded)
local JOBS = { 'PLD', 'WHM', 'NIN', 'BLM', 'RDM', 'THF', 'WAR', 'MNK', 'BRD', 'RNG', 'SAM', 'DRG', 'SMN', 'BLU', 'COR', 'PUP', 'DRK' }
local CAPS4 = 'alliance1,alliance2,alliance3,alliance4,alliance5,alliance6,alliance7,plans1,friends1'

-- the stand-in server: the panel answer as squad.lua builds it (every mate's main line; the nine lines about one mate only for
-- the page's slots, or for all without a page), wrapped as squad_panel_diff.lua sends it
-- opts.plansOff: the server's alliance switch is off (no plans1; "p1" changes nothing); opts.noPackets: a server without the
-- addon packet's handler (it never reads one)
local function server(W, opts)
    opts = opts or {}
    local srv = { out = {}, got = {}, held = nil, id = 0, packets = 0, typed = 0 }
    local function body(page, slim)
        local want = {}
        for s in tostring(page or ''):gmatch('%d+') do want[tonumber(s)] = true end
        if next(want) and not want[1] and not want[2] then want = {} end   -- (no such slots: the whole answer)
        local l = {}
        if next(want) then
            local names = {}
            for s = 1, MATES do if want[s] then names[#names + 1] = tostring(s) end end
            l[#l + 1] = 'page|' .. table.concat(names, ',')
        end
        for s = 1, MATES do
            local whole = next(want) == nil or want[s]
            l[#l + 1] = string.format('%d|Mate%s|%s|75|WAR|37|auto|balanced|%d|15', s, string.char(64 + s), JOBS[s], s <= 5 and 1 or 0)
            if slim then
                l[#l + 1] = string.format('jl|%d|%s:75,WAR:37', s, JOBS[s])
            elseif whole then
                l[#l + 1] = string.format('jl|%d|%s:75,WAR:37', s, JOBS[s])
                l[#l + 1] = string.format('opt|%d|0|0|-|0|-', s)
                l[#l + 1] = string.format('pos|%d|0', s)
                l[#l + 1] = string.format('atk|%d|0', s)
                l[#l + 1] = string.format('rf|%d|0|0', s)
                l[#l + 1] = string.format('delay|%d|0', s)
            end
            if not slim and (whole or s <= 5) then l[#l + 1] = string.format('rs|%d|off|-|0|-|0|-|0|0|-', s) end
        end
        for _, x in ipairs({ 'camp|0|0|0|0', 'engage|0', 'auto|1', 'fighton|1', 'adv|0|0|-', 'plvl|1|99|0', opts.noPackets and 'idle|1' or 'chan|1',
                             'cap|reapply1,campmove,restpose', 'cap2|campwait,avoidlinks,idlerest',
                             'cap3|perjob,panelpage,presets1,paneldiff,bags3,food1', 'cap4|' .. (opts.plansOff and 'alliance1' or CAPS4),
                             'idle|1', 'idlerest|1', 'town|2', 'mount|0', 'chat|1' }) do l[#l + 1] = x end
        if slim and not opts.noPackets then table.insert(l, 1, 'chan|1') end   -- (a server without the handler never says chan)   -- (squad.lua: with p1 the channel is said first)
        return l
    end
    local function panel(words)
        local page = words[3]
        local k = nil
        for _, w in ipairs(words) do if w:match('^k%d+$') then k = tonumber(w:sub(2)) end end
        if page and page:match('^k%d+$') then page = nil end
        if page == 'all' or page == 'p1' then page = nil end
        local slim = false
        for _, w in ipairs(words) do slim = slim or w == 'p1' end
        slim = slim and not opts.plansOff and page == nil
        local lines = body(page, slim)
        local key = tostring(page or 'all')
        srv.id = srv.id + 1
        if k == nil then   -- (a menu without the short answers: the lines as they are)
            for _, x in ipairs(lines) do srv.out[#srv.out + 1] = x end
            srv.out[#srv.out + 1] = 'end'
            return
        end
        if srv.held and srv.held.id == k and srv.held.page == key and k ~= 0 then
            srv.out[#srv.out + 1] = string.format('dlt|%d|%d|1-%d', k, srv.id, #lines)
            srv.out[#srv.out + 1] = string.format('dend|%d|0', srv.id)
        else
            srv.out[#srv.out + 1] = string.format('full|%d|%d', srv.id, #lines)
            for _, x in ipairs(lines) do srv.out[#srv.out + 1] = x end
            srv.out[#srv.out + 1] = 'end'
        end
        srv.held = { id = srv.id, page = key }
    end
    local function take(command, how)
        srv.got[#srv.got + 1] = { at = W.clock, command = command, how = how }
        if how == 'packet' then srv.packets = srv.packets + 1 else srv.typed = srv.typed + 1 end
        local words = {}
        for w in command:gsub('^/say ', ''):gmatch('%S+') do words[#words + 1] = w end
        if words[1] == '!squad' and words[2] == 'panel' then panel(words); return end
        local lines = SI.answer('formed', command)
        for _, x in ipairs(lines or {}) do srv.out[#srv.out + 1] = (x:gsub('^squadpanel:', '')) end
    end
    local seen = 0
    AshitaCore.GetPacketManager = function()
        return { AddOutgoingPacket = function(_, id, bytes)
            if opts.noPackets then srv.lost = (srv.lost or 0) + 1; return true end
            local text = {}
            for i = 9, #bytes do if bytes[i] == 0 then break end text[#text + 1] = string.char(bytes[i]) end
            take('/say ' .. table.concat(text), 'packet')
            return true
        end }
    end
    -- one client sync: what the menu typed since the last one goes in, a share of what the server said comes out
    function srv.sync()
        for i = seen + 1, #W.sent do take(W.sent[i], 'typed') end
        seen = #W.sent
        -- (opts.perSync: a slow line; opts.stall: the first answer stops after that many lines, the rest never comes)
        for _ = 1, opts.perSync or PER_SYNC do
            local x = table.remove(srv.out, 1)
            if x == nil then break end
            srv.delivered = (srv.delivered or 0) + 1
            if opts.stall and srv.delivered == opts.stall then srv.out = {} end
            W.line('squadpanel:' .. x)
        end
    end
    return srv
end

local function rows(W)
    local t = W.tables['##sqmates']
    return t and t.rows or 0
end

-- a session: the menu loaded at the title screen, the character in the game at t0
-- words: the last session's server words for this character (the file the menu keeps), or nil
local WORDS = '/config/addons/servermenu/serverwords_Testcharone_1.txt'
local function slurp(path) local f = io.open(path, 'r'); if not f then return nil end local t = f:read('*a'); f:close(); return t end
local function session(words, opts)
    local W = LIB.world()
    if words then
        local f = assert(io.open(W.dir .. '/config/addons/servermenu/' .. WORDS:match('[^/]+$'), 'w')); f:write(words, '\n'); f:close()
    end
    -- (the game's entity list, which the menu's rest poses read each frame: nobody sits here)
    local mm = AshitaCore.GetMemoryManager
    AshitaCore.GetMemoryManager = function(self)
        local m = mm(self)
        m.GetEntity = function() return setmetatable({}, { __index = function() return function() return 0 end end }) end
        -- (the area: the menu asks for the rest poses once in each)
        local party = m.GetParty()
        if party.GetMemberZone == nil then party.GetMemberZone = function() return 100 end end
        return m
    end
    W.login = 0
    W.frame()
    local srv = server(W, opts)
    W.login = 2
    return W, srv
end

local function frames(W, srv, seconds, each)
    local n = math.floor(seconds / SYNC + 0.5)
    for _ = 1, n do
        W.frame(SYNC); srv.sync()
        if each then each() end
    end
end

-- open the menu at once and count until the Squad tab shows every squadmate
local function openAndWait(W, srv, limit)
    local from, at = #srv.got, W.clock
    W.command('/menu squad')
    local painted, firstRows = nil, nil
    for i = 0, math.floor((limit or 60) / SYNC) do
        if i > 0 then W.frame(SYNC) else W.frame() end
        srv.sync()
        if firstRows == nil then firstRows = rows(W) end
        if rows(W) == MATES then painted = W.clock - at; break end
    end
    local sent = {}
    for i = from + 1, #srv.got do sent[#sent + 1] = srv.got[i] end
    return painted, sent, firstRows
end

local function show(label, painted, sent)
    if not TRACE then return end
    io.write(string.format('  %s: rows after %s s\n', label, tostring(painted)))
    for _, g in ipairs(sent) do io.write(string.format('    %7.2f  %-6s %s\n', g.at, g.how, g.command)) end
end

local function count(sent, how, needle)
    local n = 0
    for _, g in ipairs(sent) do if (how == nil or g.how == how) and (needle == nil or has(g.command, needle)) then n = n + 1 end end
    return n
end

section('the first open right after entering the game (nothing held yet)')
do
    local W, srv = session()
    frames(W, srv, 1)
    local painted, sent = openAndWait(W, srv, 60)
    show('open at 1 s', painted, sent)
    check(painted ~= nil, 'the Squad tab shows every squadmate: after ' .. tostring(painted) .. ' s')
    check(painted ~= nil and painted <= 3.0, 'within 3 s of the click with a line that sends 24 lines a sync: ' .. tostring(painted))
    check(count(sent, nil, '!squad panel') <= 2, 'at most two squad asks before the first paint: ' .. count(sent, nil, '!squad panel'))
    -- (the first session knows nothing of this server: the release's ask, typed, for the whole answer)
    check(count(sent, 'typed', nil) == 1 and sent[1].command == '/say !squad panel', 'the first session: one typed ask, as the release')
    W.close()
end

section('the first open when the character has been in the game a while (the answer is held)')
do
    local W, srv = session()
    frames(W, srv, 20)
    check(srv.typed + srv.packets >= 1, 'the menu asked in the background before any open')
    show('in the game, menu closed, 20 s', nil, srv.got)
    local painted, sent, firstRows = openAndWait(W, srv, 20)
    show('open at 20 s', painted, sent)
    check(firstRows == MATES, 'the first frame after the click draws every squadmate: ' .. tostring(firstRows))
    -- a refresh arrives over several syncs: the table never empties meanwhile, and says it is updating
    local least, updating = MATES, false
    frames(W, srv, 20, function()
        least = math.min(least, rows(W))
        if W.text('Updating') then updating = true end
    end)
    check(least == MATES, 'a refresh coming in over several syncs never empties the table: ' .. least)
    check(updating, 'meanwhile the tab says "Updating..."')
    -- closed and opened again: drawn at once, refreshed behind
    W.command('/menu'); W.frame()
    local painted2, sent2, first2 = openAndWait(W, srv, 10)
    check(first2 == MATES, 'opened again: every squadmate in the first frame')
    W.close()
end

section('kept words, a server with plans: the probe (the whole list, slim, as the addon packet) at once')
do
    local W, srv = session()
    frames(W, srv, 20)
    local words = slurp(W.dir .. WORDS)
    check(words and has(words, 'plans1,paneldiff,panelpage,chan'), 'the words kept per character and server: ' .. tostring(words))
    check(not has(W.cfg(), 'server_words'), 'the settings file is the release\'s (the words are not in it)')
    W.close()
    W, srv = session(words)
    local painted, sent = openAndWait(W, srv, 60)
    show('kept words, open at once', painted, sent)
    check(sent[1] and sent[1].how == 'packet' and sent[1].command == '/say !squad panel all k0 p1', 'the probe: ' .. tostring(sent[1] and sent[1].command))
    check(count(sent, 'typed', '!squad') == 0, 'no "!" line typed')
    check(painted ~= nil and painted <= 1.0, 'every squadmate within 1 s: ' .. tostring(painted))
    frames(W, srv, 4)
    check(count(srv.got, nil, '!squad panel') == 1, 'one squad ask: no second answer needed')
    W.close()
    -- left in the game 2 s: the menu holds the squad before it is opened
    W, srv = session(words)
    frames(W, srv, 2)
    local _, _, firstRows = openAndWait(W, srv, 10)
    check(firstRows == MATES, 'opened 2 s in: every squadmate in the first frame: ' .. tostring(firstRows))
    W.close()
end

section('kept words, the alliance switch turned off since: the release\'s state, every squadmate, the words forgotten')
do
    local W, srv = session('plans1,paneldiff,panelpage,chan', { plansOff = true })
    frames(W, srv, 1)
    local painted, sent = openAndWait(W, srv, 60)
    show('plans off', painted, sent)
    local plan = package.loaded['squadplan']
    check(not plan.on(), 'no plans1: the release\'s menu')
    check(#plan.K.S.mates == MATES, 'every squadmate held (the probe asked the whole list): ' .. #plan.K.S.mates)
    check(slurp(W.dir .. WORDS) == nil, 'the kept words are forgotten')
    frames(W, srv, 20)
    local after = {}
    for _, g in ipairs(srv.got) do after[#after + 1] = g.command end
    check(count(srv.got, nil, ' p1') == 1 and count(srv.got, nil, '!squad plan') == 0, 'nothing of plans asked after the probe: ' .. table.concat(after, ' | '))
    check(count(srv.got, nil, '!squad panel') >= 2 and not has(srv.got[#srv.got].command, ' p1'), 'the next asks are the release\'s')
    W.close()
end

section('kept words, a server without the addon packet: the probe times out, the release\'s ask is typed, nothing is lost')
do
    local W, srv = session('plans1,paneldiff,panelpage,chan', { noPackets = true })
    frames(W, srv, 1)
    local plan = package.loaded['squadplan']
    plan.K.enqueue('/say !squad camp start', 0)    -- (a click at 1 s, while the probe waits)
    plan.K.enqueue('/say !squad camp pause', 0)    -- (and a second one)
    frames(W, srv, 2)
    check(srv.lost == 1 and count(srv.got, nil, 'camp start') == 0, 'one packet only (the probe); the click waits in the queue')
    frames(W, srv, 20)
    show('no packets', nil, srv.got)
    check(srv.lost == 1, 'still only the probe went as a packet: ' .. tostring(srv.lost))
    local first = srv.got[1]
    check(first and first.how == 'typed' and first.command == '/say !squad panel', 'after the wait: the release\'s first ask, typed: ' .. tostring(first and first.command))
    check(count(srv.got, 'typed', '!squad camp start') == 1, 'the click is sent, typed, once')
    local order = {}
    for _, g in ipairs(srv.got) do if has(g.command, '!squad panel') or has(g.command, 'camp ') then order[#order + 1] = g.command end end
    check(order[1] == '/say !squad panel' and order[2] == '/say !squad camp start' and order[3] == '/say !squad camp pause',
          'the typed ask first, then what waited, in its order: ' .. table.concat(order, ' | '))
    check(count(srv.got, 'typed', '!squad restpose on') == 1, 'the rest-pose line is sent, typed')
    check(#plan.K.S.mates == MATES, 'every squadmate held')
    W.close()
end

section('kept words, a slow line: the probe\'s answer takes over 6 s and is waited for whole')
do
    local W, srv = session('plans1,paneldiff,panelpage,chan', { perSync = 1 })
    frames(W, srv, 1)
    local plan = package.loaded['squadplan']
    plan.K.enqueue('/say !squad camp start', 0)    -- (a click at 1 s, while the answer comes)
    local started, ended = nil, nil
    frames(W, srv, 25, function()
        if started == nil and srv.delivered then started = W.clock end
        if ended == nil and plan.on() then ended = W.clock end
    end)
    show('slow line', nil, srv.got)
    check(started and ended and ended - started > 6, 'the answer took more than 6 s: ' .. tostring(started and ended and (ended - started)))
    check(count(srv.got, 'typed', nil) == 0 and not plan.K.S.trustOff, 'no reset, nothing typed: the probe\'s answer was not cut')
    check(plan.on() and #plan.K.S.mates == MATES, 'the plans path on, every squadmate held')
    check(slurp(W.dir .. WORDS) ~= nil, 'the words file is kept')
    local click = nil
    for _, g in ipairs(srv.got) do if has(g.command, 'camp start') then click = g end end
    check(click and click.how == 'packet' and click.at >= ended - 0.01, 'the held click goes as a packet after the answer: ' .. tostring(click and click.how))
    W.close()
end

section('kept words, an answer that starts and stalls: lost after 15 s without a line, the release\'s ask is typed')
do
    local W, srv = session('plans1,paneldiff,panelpage,chan', { stall = 10 })
    frames(W, srv, 1)
    local plan = package.loaded['squadplan']
    frames(W, srv, 10)
    check(count(srv.got, 'typed', nil) == 0, 'not given up 10 s in (lines came 4 s ago)')
    frames(W, srv, 20)
    show('stalled', nil, srv.got)
    local typed = nil
    for _, g in ipairs(srv.got) do if g.how == 'typed' then typed = typed or g end end
    check(typed and typed.command == '/say !squad panel', 'after the stall: the release\'s ask, typed: ' .. tostring(typed and typed.command))
    check(#plan.K.S.mates == MATES, 'every squadmate held from its answer')
    W.close()
end

section('no kept words, or words without the channel: exactly the release\'s first ask and timing')
for _, words in ipairs({ false, 'plans1,paneldiff,panelpage' }) do
    local W, srv = session(words or nil)
    frames(W, srv, 8)
    local first = srv.got[1]
    check(first and first.how == 'typed' and first.command == '/say !squad panel' and first.at >= W.clock - 8 + 5 - 0.01 and srv.packets == 0,
          'the first ask: "!squad panel", typed, 5 s in: ' .. tostring(first and first.command) .. ' at ' .. tostring(first and first.at))
    W.close()
end

io.write(string.format('\npassed %d, failed %d\n', passed, failed + STRICT_DONE()))
os.exit((failed + STRICT_DONE()) == 0 and 0 or 1)
