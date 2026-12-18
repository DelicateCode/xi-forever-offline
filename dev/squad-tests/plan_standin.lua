-- A stand-in server for the new Squads menu (servermenu 1.82b, plans1): it answers the menu's asks with the panel lines of
-- PROTOCOL-plans1.md for a scenario, so the files that draw the menu's screens (squadplan_*.lua) can be tested without a
-- server. The line formats are the protocol's (sections 4 and 5); (servermenu 1.82g) where the real server's lines differ
-- from the protocol's text they are shaped as plan_real_server.lua captures them (the catalogue, the base rows, a
-- happens-once tactic row, a hand order's chip, al field 14, bot flags and almj, frset). Not a gameplay test.
--
--   local SI = dofile(HERE .. '/plan_standin.lua')
--   SI.SCENARIOS                          'party' (you and 4 out), 'lined' (alliance lined up: pt2 / pt3 at home),
--                                         'formed' (alliance formed, 17 members and you); every one has the friends list
--   SI.answer(scenario, request)          -> the lines ('squadpanel:...') the server says to one request, e.g.
--                                         SI.answer('formed', '!squad plan ui members'); nil for a request it does not know
--   local srv = SI.attach(W, scenario [, opts])   W: a world of test_squad_menu_ui.lua (LIB.world()). opts.caps: the cap4
--                                         words (default alliance1-7,plans1,friends1); opts.panel = false: no panel answer yet
--   srv.frames(n [, dt])                  n frames (dt s apart, default 2.5): each frame the menu's new lines are answered
--   srv.panel()                           the !squad panel answer now (two squadmates, the camp, the cap words)
--   srv.refuse(what, who, field, why)     the next edit of that kind for who is refused: alno|what|who|field|why
--   srv.handle(pattern, fn)               fn(command, srv) -> lines, for commands matching the Lua pattern (tried before
--                                         the stand-in's own; the command without "/say ")
--   srv.got                               every command the menu sent, in order (without "/say ")
--   srv.state                             the scenario's live tables (members by name ...), changed by member edits
-- A member edit (!squad plan member <Name> <field> <word> ...) changes the scenario's member and is answered with its almb
-- line and alok|member|1, as P 5.2 says. Other edits are recorded in srv.got and answered only by a srv.handle.
local SI = {}

local PREFIX = 'squadpanel:'
SI.LINE_MAX = 140

-- ---------------------------------------------------------------- the scenarios
local JOBS_BY_PARTY = {
    { { 'Oriel', 'm', 'PLD', 75, 'WAR', 37 }, { 'Mira', 'm', 'WHM', 75, 'BLM', 37 }, { 'Koten', 'm', 'NIN', 75, 'WAR', 37 },
      { 'Wabu', 'm', 'BRD', 74, 'WHM', 37 }, { 'Hana', 'b', 'RDM', 73, 'BLM', 36 } },
    { { 'Paku', 'm', 'WAR', 75, 'SAM', 37 }, { 'Zed', 'm', 'BLM', 75, 'RDM', 37 }, { 'Lyss', 'm', 'WHM', 72, 'SCH', 36 },
      { 'Tarn', 'm', 'DRK', 75, 'SAM', 37 }, { 'Quill', 'b', 'RNG', 75, 'NIN', 37 }, { 'Abigailfortunat', 'm', 'COR', 70, 'NIN', 35 } },
    { { 'Brakk', 'm', 'MNK', 75, 'WAR', 37 }, { 'Sena', 'm', 'SMN', 75, 'WHM', 37 }, { 'Vey', 'b', 'THF', 75, 'NIN', 37 },
      { 'Orrin', 'm', 'DRG', 75, 'SAM', 37 }, { 'Ilse', 'm', 'BLM', 75, 'WHM', 37 }, { 'Maximilianusxxx', 'm', 'PUP', 75, 'WAR', 37 } },
}

-- a member row: the almb fields in order (P 4.2)
local function member(party, place, def, state, gid)
    return { party = party, place = place, name = def[1], kind = def[2], gid = gid, state = state, job = def[3], lvl = def[4],
             sub = def[5], slvl = def[6], gambit = (def[2] == 'b') and 's' or ((place % 3 == 0) and '3' or 's'), range = '0',
             attack = '0', pos = (place == 2) and '1' or '0', rest = '0', wait = 'j', getup = '-',
             proles = (def[3] == 'PLD' or def[3] == 'NIN') and 'A/T' or 'A/M', roles = (def[3] == 'PLD') and 'm' or '-',
             flags = (def[2] == 'b') and 'o' or '-' }
end

local function build(name)
    local st = { name = name, members = {}, order = {} }
    local function add(m) st.members[m.name] = m; st.order[#st.order + 1] = m.name end
    add({ party = 1, place = 1, name = 'Testcharone', kind = 'y', gid = 99, state = 'o', job = 'RDM', lvl = 75, sub = 'WHM', slvl = 37 })
    local parties = (name == 'party') and 1 or 3
    local inPt1 = (name == 'party') and 4 or 5
    local gid = 1
    for p = 1, parties do
        local list = JOBS_BY_PARTY[p]
        local count = (p == 1) and inPt1 or 6
        for i = 1, count do
            local def = list[i]
            local state = 'o'
            if p > 1 and name == 'lined' then state = 'l' end
            local id = (def[2] == 'b') and (21000000 + gid) or gid
            local m = member(p, (p == 1) and (i + 1) or i, def, state, id)
            gid = gid + 1
            add(m)
        end
    end
    if name == 'formed' then
        st.members.Zed.state = 'd'          -- (fallen)
        st.members.Lyss.state = 'z'         -- (out in another area)
        st.members.Tarn.flags = 'f'         -- (its job change waits for the end of the fight: the server's flag f)
        st.members.Orrin.getup = 'call'
        st.members.Sena.rest = '40'
        st.members.Paku.pos = '115'         -- (a stored Away 15: shown as text, D20)
    end
    st.formed = name == 'formed'
    st.state = ({ party = 'o', lined = 'l', formed = 'f' })[name]
    return st
end

SI.SCENARIOS = { 'party', 'lined', 'formed' }

local function count(st, pred)
    local n = 0
    for _, nm in ipairs(st.order) do if pred(st.members[nm]) then n = n + 1 end end
    return n
end

local function almb(m)
    if m.kind == 'y' then
        return string.format('almb|%d|%d|%s|y|99|%s|%s|%d|%s|%d|-|-|-|-|-|-|-|-|-|-|out', m.party, m.place, m.name, m.state, m.job, m.lvl, m.sub, m.slvl)
    end
    -- (the server's last field, where it is: lined up at home, else out)
    return string.format('almb|%d|%d|%s|%s|%d|%s|%s|%d|%s|%d|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s', m.party, m.place, m.name, m.kind, m.gid,
        m.state, m.job, m.lvl, m.sub, m.slvl, m.gambit, m.range, m.attack, m.pos, m.rest, m.wait, m.getup, m.proles, m.roles, m.flags,
        m.where or (m.state == 'l' and 'home' or 'out'))
end

-- P 4.1: al with the plans1 fields at the end
local function al(st)
    local out = count(st, function(m) return m.kind ~= 'y' and (m.state == 'o' or m.state == 'd' or m.state == 'z') end)
    local lined = count(st, function(m) return m.state == 'l' end)
    return string.format('al|%d|%s|0|pt1|%s|%s|105|c|%d|%s|%d|%d|%d|-', st.formed and 1 or 0, st.formed and 'tiamat' or 'general',
        st.name == 'party' and 'pt2' or 'north', st.name == 'party' and 'pt3' or 'south', st.formed and 0 or 1, st.state, out, lined, 2)
end

local ANSWERS = {}

ANSWERS['!squad plan ui'] = function(st)
    local l = { al(st) }
    -- (feedback round 1) the Defaults in read order: two of the player's own rows (n 1, 2), then the base rows (P 4.3; F17: six,
    -- no Sleep adds row)
    l[#l + 1] = 'aldf|1|0|pt2 to ledge|pt2|place|tomark|ledge'
    l[#l + 1] = 'aldf|2|0|hold 2hr|all|hold2hr|hold2hr|on'
    for i, r in ipairs({ { 'follow', 'place', 'normal', 'follow' }, { 'join engage', 'join', 'engage', 'join' },
                         { 'defend on', 'defend', 'on', 'defend' },
                         { 'getup now', 'getup', 'now', 'getup' }, { 'rest 100', 'rest', '100', 'rest' },
                         { 'restfight off', 'restfight', 'off', 'restfight' } }) do
        l[#l + 1] = string.format('aldf|%d|1|%s|all|%s|%s|%s', i + 2, r[1], r[2], r[4], r[3])
    end
    l[#l + 1] = 'alt|burn|0|Burn it down: two-hours and nukes|1'
    l[#l + 1] = 'alts|burn|off|-'
    l[#l + 1] = 'altu|burn|2|0|3'
    l[#l + 1] = 'alto|burn|on|1|2hr|all|-|-|-|0'
    l[#l + 1] = 'altw|burn|1|1'
    l[#l + 1] = 'alt|air|' .. (st.formed and 5 or 0) .. '|Tiamat flies: ranged only|0'
    l[#l + 1] = 'alts|air|' .. (st.formed and 'parties|pt1 pt3' or 'off|-')
    l[#l + 1] = 'altu|air|1|1|2'
    l[#l + 1] = 'alto|air|on|1|hold melee|all|hold|hold|melee|1'
    l[#l + 1] = 'altw|air|1|0'
    if st.formed then l[#l + 1] = 'alin|-|pt2 hold magic|pt2|hold' end
    l[#l + 1] = 'alr|tanks|Oriel,Koten'
    l[#l + 1] = 'alrl|tanks|n|Oriel,Koten'
    l[#l + 1] = 'alrl|healers|j|Mira' .. (st.name == 'party' and '' or ',Lyss')
    for n = 1, (st.name == 'party') and 1 or 3 do
        l[#l + 1] = string.format('alas|%d|%s|%s', n, n == 3 and '0' or '1', n == 2 and 'ledge' or '-')
    end
    if st.name ~= 'party' then l[#l + 1] = 'alpm|2|ledge|1' end
    l[#l + 1] = 'alk|ledge,wall' .. (st.formed and ',camp' or '')
    l[#l + 1] = 'alkd|ledge:12:north,wall:30:here' .. (st.formed and ',camp:5:south' or '')
    l[#l + 1] = 'alx|Nuri,Bel'
    l[#l + 1] = 'alav|Nuri|SAM|70|0|mate'
    l[#l + 1] = 'alav|Bel|WHM|68|2|recruit'
    l[#l + 1] = 'alfill|f'
    l[#l + 1] = 'algu|safe|1'
    if st.formed then l[#l + 1] = 'alge|Orrin:call' end
    for _, nm in ipairs(st.order) do
        local m = st.members[nm]
        if m.kind ~= 'y' then
            l[#l + 1] = string.format('alm|%d|%d|%s|%s|%d|%s|%d|0|0|0|-|1', m.party, m.place, m.name, m.job, m.lvl, m.sub,
                (m.state == 'o' or m.state == 'd') and 1 or ((m.state == 'z') and 2 or 0))
        end
    end
    l[#l + 1] = 'alend|' .. (#st.order - 1)
    return l
end

ANSWERS['!squad plan ui members'] = function(st)
    local l = { 'almbs|' .. #st.order }   -- (fix round 3: a full members answer begins with almbs)
    for _, nm in ipairs(st.order) do
        local m = st.members[nm]
        l[#l + 1] = almb(m)
        if m.kind == 'b' and m.state ~= 'l' then l[#l + 1] = string.format('almj|%s|1|1/1|%s%d,WHM40,THF18', m.name, m.job, m.lvl) end
    end
    l[#l + 1] = 'algs|WHM|3|My WHM'
    l[#l + 1] = 'algs|PLD|4|Tank set'
    l[#l + 1] = 'algs|BLM|5|Nukes'
    l[#l + 1] = 'alav|Nuri|SAM|70|0|mate'
    l[#l + 1] = 'alav|Bel|WHM|68|2|recruit'
    l[#l + 1] = 'alok|members|' .. #st.order
    return l
end

ANSWERS['!squad plan ui orders'] = function()
    -- (the real server's catalogue, as plan_real_server.lua captures it from alliance_calls.lua C.ORDER_LIST: feedback round 1,
    -- with the off, row and who fields, Rest in fights, Position, Range and Attack)
    local l = {
        'aldw|follow|Follow me|place|0|follow {v}|normal,close,far|1|-|1|all', 'aldw|here|Hold here|place|0|stay|-|1|0|1|all',
        'aldw|tomarks|Back to marks|place|0|to marks|-|1|0|1|all', 'aldw|tomark|Go to mark|place|0|to {v}|<marks>|1|-|1|all',
        'aldw|join|Join fights|join|0|join {v}|engage,first,order|1|-|1|all', 'aldw|defend|Defend the party|defend|0|defend {v}|on,off|1|-|1|all',
        'aldw|getup|After a Raise|getup|0|getup {v}|safe,now,call|1|-|1|all',
        'aldw|rest|Rest between fights|rest|0|rest {v}|off,10,20,30,40,50,60,70,80,90,100|1|-|1|all',
        'aldw|restfight|Rest in fights|restfight|0|restfight {v}|off,10,20,30,40,50,60,70,80,90,100|1|-|1|all',
        'aldw|hold|Hold|hold|0|hold {v}|all,melee,magic,off|0|-|1|all',
        'aldw|position|Position|pos|0|position {v}|normal,behind,ta,withyou,tank|0|-|0|all',
        'aldw|range|Range|range|0|range {v}|auto,melee,close,near,mid,long,far|0|-|0|all',
        'aldw|autoattack|Attack|autoattack|0|autoattack {v}|auto,on,off|0|-|0|all',
        'aldw|hold2hr|Hold two-hours|hold2hr|0|hold 2hr|-|0|1|1|all', 'aldw|standback|Stand back|away|0|stand back {v}|10,15,20,off|0|-|1|all',
        'aldw|side|Side of the enemy|side|0|side|-|0|1|1|all', 'aldw|front|Front of the enemy|side|0|front|-|0|1|1|all',
        'aldw|spread|Spread out|spread|0|spread|-|0|1|1|all', 'aldw|stack|Stack up|spread|0|stack|-|0|1|1|all',
        'aldw|bring|Bring the enemy to|bring|0|bring to {v}|<marks>|0|-|0|all', 'aldw|support|Support a party|support|0|support {v}|pt1,pt2,pt3,off|0|-|1|all',
        'aldw|mb|Burst element|mb|0|mb {v}|fire,ice,wind,earth,thunder,water,light,dark,off|0|-|1|all',
        'aldw|attack|Attack my target|-|1|attack|-|0|0|0|all', 'aldw|stop|Stop|-|1|stop|-|0|0|0|all', 'aldw|twohour|Two-hour now|-|1|2hr|-|0|0|0|all',
        'aldw|getupnow|Get up|-|1|get up|-|0|0|0|all', 'aldw|tankswap|Swap tank|-|1|tank swap|-|0|0|0|member', 'aldw|kill|Set primary target|kill|0|kill it|-|0|0|0|none',
        -- (F17) the sleep adds switch is gone; keeping one monster asleep is an order of its own
        'aldw|keepasleep|Keep my target asleep|keepasleep|0|keep asleep it|-|0|0|0|all',
    }
    l[#l + 1] = 'alok|orders|' .. #l
    return l
end

ANSWERS['!squad plan ui plans'] = function(st)
    return { 'alp|general|0|5|0|0|1765843200|1|' .. (st.formed and 0 or 1), 'alp|tiamat|0|6|6|6|1765929600|0|' .. (st.formed and 1 or 0),
             'alp|shared01|1|6|0|0|1765900000|0|0', 'alps|1|Morning|Oriel,Mira,Koten', 'alps|3|Farming|Paku,Zed', 'alpend|3' }
end

ANSWERS['!squad plan check ui'] = function()
    return { 'alck|Tarn: its job change waits for a town|members|Tarn', 'alck|The camp has no puller|camp|-', 'alckend|2' }
end

-- friends: 25 friends (two pages of 20), 2 bot players in the party who are not friends, 3 who know you well, 2 requests
SI.FRIEND_PAGE = 20
local DOING = { { 'hunt', 'Hunting crabs' }, { 'town', 'In town' }, { 'craft', 'Smithing' }, { 'party', 'In a party of 4' },
                { 'rest', 'Resting' }, { 'shop', 'At the auction house' } }
local function friendsPage(page)
    local l = {}
    local total, pages = 25, 2
    local from = (page - 1) * SI.FRIEND_PAGE + 1
    for i = from, math.min(total, from + SI.FRIEND_PAGE - 1) do
        local d = DOING[(i % #DOING) + 1]
        local state = (i == 3) and 'rest' or ((i == 4) and 'bf' or 'on')
        local points = i * 11
        local word = (points < 25 and 'new') or (points < 200 and 'good') or 'best'
        -- (feedback round 1, F3) the last field: the party of yours it stands in (Friend07 is in party 1), 0 none
        l[#l + 1] = string.format('fr|%d|Friend%02d|%s|%d|%s|%d|%d|%s|%s|%d|%s|%s|%d', 21000100 + i, i, ({ 'WAR', 'WHM', 'BLM', 'THF' })[(i % 4) + 1],
            50 + i, 'NIN', 25, 100 + i, d[1], d[2], points, word, state, i == 7 and 1 or 0)
    end
    if page == 1 then
        l[#l + 1] = 'frp|21000001|Hana|RDM|73|BLM|36|1'
        l[#l + 1] = 'frp|21000008|Quill|RNG|75|NIN|37|2'
        l[#l + 1] = 'frk|21000201|Ostrava|PLD|60|8'
        l[#l + 1] = 'frk|21000202|Yenna|BRD|61|5'
        l[#l + 1] = 'frk|21000203|Corbin|SAM|62|2'
    end
    if page == 1 then l[#l + 1] = 'frset|1|default|lot|free' end
    l[#l + 1] = string.format('frend|%d|2|3|2|%d|%d', total, page, pages)
    return l
end

-- (1.83d) !squad plan check call <order>: as the server's plans.checkCall answers, by the order's words (a stand-in's guess of
-- the kind: the first order word found)
SI.CHECK_KINDS = { { 'tank swap', '-', 0 }, { 'get up', '-', 0 }, { 'hold 2hr', 'hold2hr', 1 }, { 'hold', 'hold', 1 }, { 'stand back', 'away', 1 },
                   { 'position', 'side', 1 }, { 'front', 'side', 1 }, { 'side', 'side', 1 }, { 'range', 'range', 1 }, { 'autoattack', 'autoattack', 1 },
                   { 'keep asleep', 'keepasleep', 1 }, { 'support', 'support', 1 }, { 'mb', 'mb', 1 }, { 'stay', 'place', 1 }, { 'to ', 'place', 1 },
                   { 'follow', 'place', 1 }, { 'attack', '-', 0 }, { 'stop', '-', 0 }, { '2hr', '-', 0 }, { 'kill it', 'kill', 0 } }
local function checkCall(text)
    text = text:gsub('_', ' ')
    if text:find('^%s*[!/]') then return { 'alno|call|-|-|not an order' } end
    -- (F17: the server's text, as short as the menu's line limit)
    if text:find('sleep adds') or text:find('^%s*keep asleep%s*$') or text:find('^%s*keep asleep adds') then
        return { 'alno|call|-|-|Sleep adds is no switch now: Gambits rules sleep adds. To stop it, edit or gate those rules.' }
    end
    if text:find('readycheck') then return { 'alno|call|-|-|the ready check is yours to call' } end
    if text:find('nonsense') then return { 'alno|call|-|-|' .. text .. ' is not a call (!help raid lists them)' } end
    for _, k in ipairs(SI.CHECK_KINDS) do
        if (' ' .. text .. ' '):find(' ' .. k[1], 1, true) then return { string.format('alok|call|1|%d|%s', k[3], k[2]) } end
    end
    return { 'alno|call|-|-|' .. text .. ' is not a call (!help raid lists them)' }
end

-- -> the lines for one request (without "/say "), or nil
function SI.answer(scenario, request, st)
    st = st or build(scenario)
    request = tostring(request):gsub('^/say ', '')
    -- (2026-12-18) the plan asked in parts ("ui same <n>"): this stand-in answers as a server without it, with the whole answer
    request = request:gsub('^(!squad plan ui) same %d+$', '%1')
    local page = request:match('^!bots friends panel%s*(%d*)$')
    local checked = request:match('^!squad plan check call (.+)$')
    local lines
    if checked then
        lines = checkCall(checked)
    elseif page then
        lines = friendsPage(tonumber(page) or 1)
    elseif ANSWERS[request] then
        lines = ANSWERS[request](st)
    else
        return nil
    end
    local out = {}
    for _, l in ipairs(lines) do
        local whole = PREFIX .. l
        assert(#whole <= SI.LINE_MAX, 'a stand-in line is longer than the protocol allows: ' .. whole)
        out[#out + 1] = whole
    end
    return out
end

-- the !squad panel answer: two squadmates, the camp, the cap words
local function panelLines(caps)
    return { PREFIX .. '1|Oriel|PLD|75|WAR|37|auto|balanced|1|15', PREFIX .. '2|Mira|WHM|75|BLM|37|auto|balanced|1|15',
             PREFIX .. 'rs|1|set|-|1|Set 1|1|Set 1|0|0|PLD', PREFIX .. 'rs|2|set|-|1|Set 2|1|Set 2|0|0|WHM',
             PREFIX .. 'camp|0|0|0|0', PREFIX .. 'engage|0', PREFIX .. 'cap|reapply1,campmove',
             PREFIX .. 'cap3|perjob,panelpage,presets1,gearsave1,gearsets1', PREFIX .. 'cap4|' .. caps, PREFIX .. 'end' }
end

-- P 5.2 fields: a command word -> the stored value of almb
local STORE = {
    range = { auto = '0', melee = '1', close = '4', near = '5', mid = '2', long = '6', far = '3' },
    attack = { auto = '0', on = '1', off = '2' },
    pos = { normal = '0', behind = '1', ta = '2', withyou = '3', tank = '4', front = '5', side = '6' },
    gambit = { auto = 's', alliance = 'a' },
}

function SI.attach(W, scenario, opts)
    opts = opts or {}
    local srv = { W = W, got = {}, state = build(scenario), seen = #W.sent, refusals = {}, handlers = {},
                  caps = opts.caps or 'alliance1,alliance2,alliance3,alliance4,alliance5,alliance6,alliance7,plans1,friends1' }
    local function say(lines) for _, l in ipairs(lines or {}) do W.line(l) end end
    function srv.panel() say(panelLines(srv.caps)) end
    function srv.refuse(what, who, field, why) srv.refusals[#srv.refusals + 1] = { what = what, who = who, field = field, why = why } end
    function srv.handle(pattern, fn) srv.handlers[#srv.handlers + 1] = { pattern = pattern, fn = fn } end
    local function refused(what, who, field)
        for i, r in ipairs(srv.refusals) do
            if r.what == what and r.who == who and (r.field == nil or r.field == field) then table.remove(srv.refusals, i); return r end
        end
    end
    local function memberEdit(cmd)
        local name, rest = cmd:match('^!squad plan member (%S+)%s*(.*)$')
        local m = srv.state.members[name]
        if m == nil then return { PREFIX .. 'alno|member|' .. tostring(name) .. '|-|No such member in the plan.' } end
        -- (as the server's S.pairsOf: a token field=value, or a field and its value as two words)
        local words = {}
        for w in rest:gmatch('%S+') do
            local f, v = w:match('^(%a+)=(.+)$')
            if f then words[#words + 1] = f; words[#words + 1] = v else words[#words + 1] = w end
        end
        for i = 1, #words - 1, 2 do
            local r = refused('member', name, words[i])
            if r then return { PREFIX .. string.format('alno|member|%s|%s|%s', name, words[i], r.why or 'refused') } end
        end
        for i = 1, #words - 1, 2 do
            local field, word = words[i], words[i + 1]
            if field == 'job' then m.job = word
            elseif field == 'sub' then m.sub = word
            elseif field == 'rest' then m.rest = (word == 'off') and '0' or word
            elseif field == 'wait' then m.wait = (word == 'job') and 'j' or word
            elseif field == 'getup' then m.getup = (word == 'default') and '-' or word
            elseif STORE[field] then m[field] = STORE[field][word] or word end
        end
        return { PREFIX .. almb(m), PREFIX .. 'alok|member|1' }
    end
    function srv.step()
        while srv.seen < #W.sent do
            srv.seen = srv.seen + 1
            local cmd = tostring(W.sent[srv.seen]):gsub('^/say ', '')
            srv.got[#srv.got + 1] = cmd
            local done = false
            for _, h in ipairs(srv.handlers) do
                if not done and cmd:find(h.pattern) then say(h.fn(cmd, srv)); done = true end
            end
            if not done then
                if cmd == '!squad panel' or cmd:find('^!squad panel ') then say(panelLines(srv.caps))
                elseif cmd:find('^!squad plan member ') then say(memberEdit(cmd))
                else say(SI.answer(scenario, cmd, srv.state)) end
            end
        end
    end
    function srv.frames(n, dt)
        for _ = 1, n or 1 do W.frame(dt or 2.5); srv.step() end
    end
    if opts.panel ~= false then srv.panel() end
    return srv
end

return SI
