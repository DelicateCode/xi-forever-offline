-- The REAL server Lua of the plans path (2026-12-16, the kit integration pass, Part B), loaded in a stand-in world so the
-- Squads menu's tests can talk to it live: alliance.lua, custom/v2/words.lua, alliance_calls.lua, alliance_marks.lua,
-- alliance_form.lua, alliance_plans.lua, alliance_members.lua and bots_friends.lua run as they are, on a model of the game's
-- parties (as the server's own test_alliance_lineup_mirror.lua models them). Stand-ins (not the server's code): squad.lua
-- (the release words a member setting goes through: !squad range | autoattack | position | restfight | delay | getup | job
-- | sub | ruleset | call | dismiss, written as the server's test_alliance_members.lua plays them), the Rule Set store, the
-- engine's bindings, and the release's !squad panel lines (two squadmates, the camp, the cap words; the alsum line is the
-- real one). bot_job_request.lua (!botjob) and squad_recruits.lua (!recruit) are not loaded. Not a gameplay test.
--
--   local RS = dofile(HERE .. '/plan_real_server.lua')
--   RS.SCENARIOS                              'party' (you and 4 out), 'lined' (pt2 / pt3 lined up at home), 'formed'
--   local w = RS.world(serverRoot, scenario)  a fresh world (the one before it stops working: the engine's globals are
--                                             shared). w.command(line) -> every line the server said for it (squadpanel: lines
--                                             and chat), line as the menu sends it ('/say !squad ...', '/p ...', '!bots ...')
--   RS.answer(serverRoot, scenario, request)  -> the lines, from a fresh world
--   local srv = RS.attach(W, serverRoot, scenario [, opts])   as plan_standin.lua's SI.attach: srv.frames(n, dt), srv.step(),
--                                             srv.got, srv.panel(), srv.handle(pattern, fn), srv.refuse(what, who, field, why),
--                                             srv.said = { { cmd, lines } }, srv.world (the world)
--   luajit plan_real_server.lua <server root> <out file>   every scenario's read answers (@ask) and every edit the menu
--                                             sends (@edit, its lines, @verdict ok|refused|unknown|usage|error|release ...)
--   luajit plan_real_server.lua <server root> <out file> states | lua   the read answers only (@state, @words, @ask), as
--                                             text (test_alliance_screens.lua) or as the self-check's squadcheck_states.lua
local RS = {}
RS.SCENARIOS = { 'party', 'lined', 'formed' }
RS.LINE_MAX = 140
local PREFIX = 'squadpanel:'

local JOB = { WAR = 1, MNK = 2, WHM = 3, BLM = 4, RDM = 5, THF = 6, PLD = 7, DRK = 8, BST = 9, BRD = 10, RNG = 11, SAM = 12, NIN = 13,
              DRG = 14, SMN = 15, BLU = 16, COR = 17, PUP = 18, DNC = 19, SCH = 20, GEO = 21, RUN = 22 }
local JOBNAME = {}
for name, id in pairs(JOB) do JOBNAME[id] = name end

-- the members (as plan_standin.lua's JOBS_BY_PARTY): name, kind ('m' squadmate, 'b' bot player not yours), main, level, sub, level
local CAST = {
    { { 'Oriel', 'm', 'PLD', 75, 'WAR', 37 }, { 'Mira', 'm', 'WHM', 75, 'BLM', 37 }, { 'Koten', 'm', 'NIN', 75, 'WAR', 37 },
      { 'Wabu', 'm', 'BRD', 74, 'WHM', 37 }, { 'Hana', 'b', 'RDM', 73, 'BLM', 36 } },
    { { 'Paku', 'm', 'WAR', 75, 'SAM', 37 }, { 'Zed', 'm', 'BLM', 75, 'RDM', 37 }, { 'Lyss', 'm', 'WHM', 72, 'SCH', 36 },
      { 'Tarn', 'm', 'DRK', 75, 'SAM', 37 }, { 'Quill', 'b', 'RNG', 75, 'NIN', 37 }, { 'Abigailfortunat', 'm', 'COR', 70, 'NIN', 35 } },
    { { 'Brakk', 'm', 'MNK', 75, 'WAR', 37 }, { 'Sena', 'm', 'SMN', 75, 'WHM', 37 }, { 'Vey', 'b', 'THF', 75, 'NIN', 37 },
      { 'Orrin', 'm', 'DRG', 75, 'SAM', 37 }, { 'Ilse', 'm', 'BLM', 75, 'WHM', 37 }, { 'Maximilianusxxx', 'm', 'PUP', 75, 'WAR', 37 } },
}
-- squadmates at home, for "+ Add a member" (alav)
local SPARE = { { 'Nuri', 'SAM', 70, 'WAR', 35 }, { 'Bel', 'WHM', 68, 'BLM', 34 } }
-- the player's Rule Sets (algs)
local SETS = { { num = 3, job = 'WHM', name = 'My WHM', id = 'u.1.3', rules = {} }, { num = 4, job = 'PLD', name = 'Tank set', id = 'u.1.4', rules = {} },
               { num = 5, job = 'BLM', name = 'Nukes', id = 'u.1.5', rules = {} } }

local function readAll(path)
    local f = io.open(path, 'rb')
    if not f then return nil end
    local s = f:read('*a')
    f:close()
    return (s:gsub('\r\n', '\n'))
end

local function words(line)
    local out = {}
    for word in tostring(line):gmatch('%S+') do out[#out + 1] = word end
    return out
end

-- ================================================================ the world
function RS.world(root, scenario, opts)
    opts = opts or {}
    root = tostring(root):gsub('\\', '/')
    local realPrint = print
    local w = { root = root, scenario = scenario, missing = {}, log = {}, errors = {}, toBots = {}, words = {} }
    local clock = 1765900000
    local chars, roster, recruits, states, timers = {}, {}, {}, {}, {}
    local squad = {}            -- GetSquad rows of the player
    local friendRows = {}       -- BotFriendList
    local world = {}            -- [id] = online character
    local PID = 1

    -- a character; a method no stand-in has answers nil and is written down in w.missing (the report names them)
    local methods = {}
    local function character(id, name, isBot, online)
        local e = { id = id, name = name, vars = {}, charVars = {}, zone = 105, alive = true, told = {}, effects = {}, pool = {},
                    animation = 0, pos = { x = 0, y = 0, z = 0, rot = 0 }, job = 1, sub = 0, level = 75, slevel = 37 }
        setmetatable(e, { __index = function(t, k)
            if methods[k] then return methods[k] end
            if type(k) == 'string' and k:match('^%l+%u') then
                w.missing[k] = (w.missing[k] or 0) + 1
                return function() return nil end
            end
            return nil
        end })
        chars[id] = e
        if isBot then
            roster[id] = { name = name, online = online ~= false, zone = 105 }
            states[id] = { mode = 'follow' }
        end
        if online ~= false then world[id] = e end
        return e
    end

    function methods.getID(self) return self.id end
    function methods.getName(self) return self.name end
    function methods.getPacketName(self) return self.name end
    function methods.getObjType(self) return self.mob and 4 or 1 end
    function methods.getMainJob(self) return self.job end
    function methods.getMainLvl(self) return self.level end
    function methods.getSubJob(self) return self.sub end
    function methods.getSubLvl(self) return self.slevel end
    function methods.getJobLevel(self, job) return (job == self.job and self.level) or (job == self.sub and self.slevel) or 0 end
    function methods.hasSpell() return true end
    function methods.getMP(self) return 500 end
    function methods.getMaxMP() return 500 end
    function methods.getHP(self) return self.alive and 1000 or 0 end
    function methods.getMaxHP() return 1000 end
    function methods.getHPP(self) return self.alive and 100 or 0 end
    function methods.getMPP() return 80 end
    function methods.getTP() return 0 end
    function methods.getSpeed() return 50 end
    function methods.getBaseSpeed() return 50 end
    function methods.hasRecast() return false end
    function methods.checkDistance(self, other)
        local a, b = self.pos or { x = 0, z = 0 }, other and other.pos or { x = 0, z = 0 }
        return math.sqrt((a.x - b.x) ^ 2 + (a.z - b.z) ^ 2)
    end
    function methods.getZoneID(self) return self.zone end
    function methods.getZone(self) return { getID = function() return self.zone end, getMobs = function() return {} end,
                                             getType = function() return 0 end,
                                             findClosestNavPoint = function(_, pos) return { x = pos.x, y = pos.y, z = pos.z } end } end
    function methods.getPos(self) return self.pos end
    function methods.getXPos(self) return self.pos.x end
    function methods.getYPos(self) return self.pos.y end
    function methods.getZPos(self) return self.pos.z end
    function methods.getRotPos(self) return self.pos.rot end
    function methods.setPos(self, x, y, z, rot, zone) self.zone = zone or self.zone end
    function methods.getInstance() return nil end
    function methods.getBattlefield(self) return self.battlefield end
    function methods.isAlive(self) return self.alive end
    function methods.isDead(self) return not self.alive end
    function methods.isSpawned() return true end
    function methods.isEngaged() return false end
    function methods.getTarget() return nil end
    function methods.getCursorTarget(self) return self.target end
    function methods.getNotorietyList() return {} end
    function methods.getAnimation(self) return self.animation end
    function methods.hasStatusEffect(self, effect) return self.effects[effect] == true end
    function methods.getStatusEffect() return nil end
    function methods.getLocalVar(self, key) return self.vars[key] or 0 end
    function methods.setLocalVar(self, key, value) self.vars[key] = value end
    function methods.getCharVar(self, key) return self.charVars[key] or 0 end
    function methods.setCharVar(self, key, value) self.charVars[key] = (value ~= 0) and value or nil end
    function methods.timer(self, ms, fn) timers[#timers + 1] = { at = clock + ms / 1000, fn = fn, e = self } end
    function methods.printToPlayer(self, text) self.told[#self.told + 1] = tostring(text) end
    function methods.getGMLevel() return 0 end
    function methods.getNation() return 0 end
    function methods.getRace() return 1 end
    function methods.getParty(self) return self.party and self.party.members or { self } end
    function methods.getPartyWithTrusts(self) return self:getParty() end
    function methods.getPartySize(self) return self.party and #self.party.members or 1 end
    function methods.getPartyLeader(self) return self.party and self.party.leader or nil end
    function methods.getAlliance(self)
        if self.party == nil then return { self } end
        local out = {}
        for _, p in ipairs(self.party.alliance or { self.party }) do
            for _, member in ipairs(p.members) do out[#out + 1] = member end
        end
        return out
    end
    function methods.checkSoloPartyAlliance(self)
        if self.party == nil then return 0 end
        return self.party.alliance and 2 or 1
    end
    function methods.getTreasurePool(self)
        return { getType = function() return 6 end, getItems = function() return {} end }
    end

    -- ---------------------------------------------------------------- the engine's globals
    local function leaveParty(e)
        local p = e.party
        if p == nil then return false end
        for i, member in ipairs(p.members) do if member == e then table.remove(p.members, i) end end
        e.party = nil
        if p.leader == e then p.leader = p.members[1] end
        if #p.members == 0 and p.alliance then
            for i, other in ipairs(p.alliance) do if other == p then table.remove(p.alliance, i) end end
        end
        return true
    end
    local function joinParty(e, head)
        if head.party == nil then head.party = { leader = head, members = { head } } end
        if e.party == head.party then return true end
        if e.party then leaveParty(e) end
        if #head.party.members >= 6 then return false end
        head.party.members[#head.party.members + 1] = e
        e.party = head.party
        return true
    end

    xi = {
        objType = { PC = 1, NPC = 2, TRUST = 2, MOB = 4, PET = 8 },
        job = {}, msg = { channel = { SYSTEM_3 = 121 }, basic = {} }, effect = { LEVEL_SYNC = 1, WEAKNESS = 2, LEAVEGAME = 3, SLEEP_I = 4, SLEEP_II = 19, LULLABY = 193 },
        animation = { NONE = 0, HEALING = 33 }, recast = { MAGIC = 1, ABILITY = 2 }, immunity = { STUN = 8 },
        treasurePool = { SOLO = 1, PARTY = 6, ALLIANCE = 18, ZONE = 128 },
        element = { FIRE = 1, ICE = 2, WIND = 3, EARTH = 4, THUNDER = 5, WATER = 6, LIGHT = 7, DARK = 8 },
        magic = { spell = { CURE = 1, RAISE = 12, RAISE_II = 13, RAISE_III = 140, REPOSE = 98, STUN = 252, SLEEP = 253, FOE_LULLABY = 463,
                            STONE = 159, HASTE = 57, BURN = 235 } },
        mobSkill = {}, jobAbility = { PROVOKE = 35 }, item = {},
        bots = { GETUP_WORDS = { safe = 'when safe', call = 'on my call', now = 'at once' },
                 state = function(id) return states[id] end, isCasting = function() return false end,
                 -- (bots.lua's party chat handler, which alliance_calls.lua puts itself in front of: what the calls do not
                 -- take goes on to it; not loaded here, so it is written down: w.toBots)
                 partyOrder = function(player, text) w.toBots[#w.toBots + 1] = text end,
                 partyWords = function(player, line) w.words[#w.words + 1] = line end },
        module = { registerCommand = function(name, c) w.commands = w.commands or {}; w.commands[name] = c end },
        v2 = { party = {}, pace = { beside = function(_, leader) local p = leader:getPos(); return p.x + 1, p.y, p.z + 1 end } },
    }
    for name, id in pairs(JOB) do xi.job[name] = id end
    -- (squad.lua's switch: alliances on, this player has plans: New squadmates)
    xi.squad = { alliancesOn = function() return true end, plansOn = function(player) return opts.classic ~= true end,
                 PLANS_CLASSIC = 'Plans need New squadmates (launcher).', MEMBER_ID_ME = 2000000000, MEMBER_SLOT_ME = 99 }

    GetSystemTime = function() return clock end
    os.time = os.time   -- (untouched)
    GetSpell = function(id) return { getLevel = function() return 1 end, getMPCost = function() return 10 end } end
    BotIsBot = function(id) return roster[id] ~= nil end
    BotList = function() return roster end
    BotIsOnline = function(id) return roster[id] ~= nil and roster[id].online == true end
    GetPlayerByID = function(id) return world[id] end
    GetMobByID = function() return nil end
    GetEntityByID = GetPlayerByID
    GetPlayerByName = function(name)
        for _, e in pairs(world) do if e.name == name then return e end end
        return nil
    end
    GetSquad = function(owner) return owner == PID and squad or {} end
    GetItemIDByName = function() return 0 end
    BotChat = function(id, _, text) w.log[#w.log + 1] = string.format('%s> %s', roster[id] and roster[id].name or tostring(id), tostring(text)) end
    BotTell = function(id, to, text) w.log[#w.log + 1] = string.format('%s >> %s: %s', roster[id] and roster[id].name or tostring(id), tostring(to), tostring(text)) end
    BotStop, BotIsMoving, BotAttackOff, BotMoveTo = function() end, function() return false end, function() end, function() end
    BotHeal = function() end
    BotPlace = function(id, zone) if chars[id] then chars[id].zone = zone end end
    BotLogin = function(id) roster[id].online = true; world[id] = chars[id]; return true end
    BotLeaveParty = function(id) return leaveParty(chars[id]) end
    BotJoinParty = function(id, headId)
        local e, head = chars[id], world[headId]
        if e == nil or head == nil or world[id] == nil then return false end
        return joinParty(e, head)
    end
    BotAllianceJoin = function(id, headId)
        local e, head = world[id], world[headId]
        if e == nil or head == nil or head.party == nil or e.party == nil then return false, 'no party' end
        head.party.alliance = head.party.alliance or { head.party }
        head.party.alliance[#head.party.alliance + 1] = e.party
        e.party.alliance = head.party.alliance
        return true, ''
    end
    BotAllianceLeave = function(id)
        local p = chars[id].party
        if p == nil or p.alliance == nil then return false end
        for i, other in ipairs(p.alliance) do if other == p then table.remove(p.alliance, i) end end
        p.alliance = nil
        return true
    end
    BotAllianceBreakup = function(playerId)
        local p = world[playerId] and world[playerId].party or nil
        if p == nil or p.alliance == nil then return false end
        for _, other in ipairs(p.alliance) do other.alliance = nil end
        return true
    end
    BotAnswerInvite = function() return true end
    BotFriendList = function() return friendRows end
    BotFriendRequest = function(id, name) w.log[#w.log + 1] = string.format('friend request %s -> %s', tostring(id), tostring(name)); return true, 'sent' end
    BotFriendRequestsWaiting = nil   -- (F1: the binding is not built yet; frend field 4 is '-')
    SquadBodyCharacter = function() return nil end
    SquadSpellKind = function() return 'party' end
    BotAbilityNeedsEnemy = function() return false end
    Module = { new = function() return { addOverride = function() end } end }
    super = function() return 'super' end
    package.preload['modules/module_utils'] = function() return true end
    package.path = root .. '/?.lua;' .. package.path

    -- the Rule Set store (squad_rulesets.lua's interface as alliance_members.lua and alliance_plans.lua use it)
    local R = { ALLIANCE_NUM = -1, JOB_IDS = JOB }
    R.load = function()
        local byNum = {}
        for _, set in ipairs(SETS) do byNum[set.num] = set end
        return { list = SETS, byNum = byNum, problems = {} }
    end
    R.varName = function(id, job) return string.format('SQUAD_RS_%d_%d', id, job) end
    R.hashVarName = function(id, job) return string.format('SQUAD_RSH_%d_%d', id, job) end
    R.idHash = function(id) return #tostring(id) end
    R.selectedNum = function(player, id, job) return player:getCharVar(R.varName(id, job)) end
    R.select = function(player, id, job, set)
        local n = set == nil and 0 or (type(set) == 'table' and set.num or set)
        player:setCharVar(R.varName(id, job), n)
    end
    R.findChosen = function(n, _, jobId)
        for _, set in ipairs(SETS) do if set.num == n and JOB[set.job] == jobId then return set end end
        return nil
    end
    R.choice = function(master, member, mateId, jobId)
        local plans = xi.alliance.plans
        local ref = member ~= nil and plans.ruleSetOf and plans.ruleSetOf(master, member, jobId) or nil
        if ref == 'alliance' then return { num = R.ALLIANCE_NUM, hash = 0, kind = 'alliance', plan = true }
        elseif type(ref) == 'table' then return { num = ref.num, hash = ref.hash, kind = 'stock', plan = true }
        elseif ref == 'auto' then return { num = 0, hash = 0, kind = 'stock', plan = true } end
        return { num = R.selectedNum(master, mateId, jobId), hash = 0, kind = 'stock' }
    end
    package.loaded['modules/custom/lua/squad_rulesets'] = nil
    package.preload['modules/custom/lua/squad_rulesets'] = function() return R end
    package.loaded['modules/custom/lua/gambits_member'] = nil
    package.preload['modules/custom/lua/gambits_member'] = function() return { memberId = function(member) return member.card or member:getID() end } end
    package.loaded['modules/custom/lua/squad_jobs'] = nil
    package.loaded['modules/custom/v2/words'] = nil

    -- recruits: a squadmate's body is a bot character of its own (V2); its squad row is GetSquad's (mate id = slot)
    xi.recruits = {
        ownerOf = function(id) local e = recruits[id]; return e and e.owner ~= 0 and e.owner or nil end,
        mateOf = function(id) local e = recruits[id]; return e and (e.mate or 0) ~= 0 and e.mate or nil end,
        of = function(ownerId)
            local ids = {}
            for id, e in pairs(recruits) do if e.owner == ownerId and e.off ~= 1 then ids[#ids + 1] = id end end
            table.sort(ids)
            return ids
        end,
        loadState = function() return recruits end,
        comesNew = function() return true end,
        lookNow = function() end,
        mateOut = function(_, mate) for id, e in pairs(recruits) do if e.mate == mate.id then return e.out == 1 end end return false end,
    }
    xi.v2.member = {
        cardOf = function(e)
            local id = type(e) == 'number' and e or e:getID()
            local r = recruits[id]
            return r and r.mate or nil, r and r.owner or nil
        end,
        heldBy = function(id) local r = recruits[id]; return r and r.owner or nil end,
    }

    local me = character(PID, 'Testcharone', false)
    me.job, me.sub = JOB.RDM, JOB.WHM
    me.party = { leader = me, members = { me } }
    w.me = me

    local function bodyOf(mateId)
        for id, e in pairs(recruits) do if e.mate == mateId then return id, chars[id] end end
    end
    local function call(mate)
        local id, e = bodyOf(mate.id)
        recruits[id].out = 1
        roster[id].online = true
        world[id] = e
        e.zone = me.zone
        joinParty(e, me)
        return true
    end
    local function dismiss(mate)
        local id, e = bodyOf(mate.id)
        recruits[id].out = 0
        leaveParty(e)
        roster[id].online = false
        world[id] = nil
        return true
    end
    xi.recruits.call = function(player, word)
        local id = tonumber(word)
        local e = recruits[id]
        for _, mate in ipairs(squad) do if mate.id == e.mate then return call(mate) end end
        return false
    end
    xi.recruits.dismiss = function(player, word)
        local id = tonumber(word)
        local e = recruits[id]
        for _, mate in ipairs(squad) do if mate.id == e.mate then return dismiss(mate) end end
        return false
    end

    -- ---------------------------------------------------------------- squad.lua's release words, as stand-ins (the setters store the
    -- char var, then tell the plan: alliance_members.lua S.changed; test_alliance_members.lua plays them the same way)
    local S
    local function say(player, text)
        if not (xi.squad.panelTake ~= nil and xi.squad.panelTake(player, text)) then player:printToPlayer(text) end
    end
    local function mateBy(word)
        for _, row in ipairs(squad) do
            if tostring(row.slot) == tostring(word) or string.lower(row.name) == string.lower(tostring(word)) then return row end
        end
        local id = tonumber(word)
        local e = id and world[id]
        if e and BotIsBot(id) and recruits[id] == nil then
            return { id = id, slot = id, name = e.name, mjob = e.job, bot = true, entity = e }
        end
        for bid, b in pairs(world) do
            if BotIsBot(bid) and recruits[bid] == nil and string.lower(b.name) == string.lower(tostring(word)) then
                return { id = bid, slot = bid, name = b.name, mjob = b.job, bot = true, entity = b }
            end
        end
        return nil
    end
    local CHOICE = { range = { auto = 0, melee = 1, close = 4, near = 5, mid = 2, long = 6, far = 3 }, autoattack = { auto = 0, on = 1, off = 2 },
                     position = { normal = 0, behind = 1, ta = 2, withyou = 3, tank = 4, front = 5, side = 6 } }
    local VAR = { range = 'SQUAD_RANGE_%d', autoattack = 'SQUAD_AUTOATK_%d', position = 'SQUAD_POS_%d', restfight = 'SQUAD_RESTFIGHT_%d' }
    local FIELD = { range = 'range', autoattack = 'attack', position = 'pos', restfight = 'rest' }
    xi.squad.command = function(player, action, a1, a2)
        if action == 'getup' then
            local rec = S.find(player, a1)
            local own = ({ squad = 0, default = 0, call = 1, now = 2, safe = 3 })[a2]
            if rec == nil or own == nil then say(player, '!squad getup <slot> squad|call|now|safe'); return end
            player:setCharVar(string.format(S.GETUP, rec.id), own)
            say(player, string.format('%s gets up %s.', rec.shown, a2))
            S.changed(player, rec, 'getup')
            return
        end
        if action == 'ruleset' and (a1 == 'me' or a1 == '99') then
            say(player, 'You now follow ' .. tostring(a2) .. '.')
            return
        end
        local mate = mateBy(a1)
        if mate == nil then say(player, 'No squad mate in that slot.'); return end
        -- (1.86, round 4) as squad.lua does with plans: the server's own function takes Attack
        if action == 'autoattack' and type(S.attack) == 'function' then say(player, S.attack(player, mate, string.lower(a2 or ''))); return end
        if action == 'call' then
            if mate.bot then say(player, 'not a squadmate'); return end
            call(mate); say(player, string.format('%s is called.', mate.name))
        elseif action == 'dismiss' then
            if mate.bot then say(player, 'not a squadmate'); return end
            dismiss(mate); say(player, string.format('%s goes home.', mate.name))
        elseif action == 'ruleset' then
            local ref = a2 == 'off' and 'auto' or a2
            local n = tonumber(a2)
            local jobId = mate.bot and mate.entity.job or mate.mjob
            if n ~= nil then
                local set = R.load().byNum[n]
                if set == nil or JOB[set.job] ~= jobId then say(player, 'There is no usable Rule Set with that number.'); return end
                ref = { num = set.num, hash = R.idHash(set.id), job = set.job, name = set.name }
            elseif a2 ~= 'alliance' and a2 ~= 'off' then
                say(player, '!squad ruleset <slot> <number|alliance|off>'); return
            end
            R.select(player, mate.id, jobId, n or (a2 == 'alliance' and -1 or 0))
            xi.alliance.plans.handChoice(player, mate.name, ref, jobId)
            say(player, string.format('%s now follows %s.', mate.name, tostring(a2)))
            S.changed(player, mate, 'gambit')
        elseif CHOICE[action] ~= nil or action == 'restfight' then
            local v = CHOICE[action] and CHOICE[action][a2] or (a2 == 'off' and 0 or tonumber(a2))
            if v == nil then say(player, string.format('!squad %s <slot> ...', action)); return end
            player:setCharVar(string.format(VAR[action], mate.id), v)
            say(player, string.format('%s: %s %s.', mate.name, action, a2))
            S.changed(player, mate, FIELD[action])
        elseif action == 'delay' then
            if a2 == 'job' then
                player:setCharVar(string.format('SQUAD_DELAY_%d', mate.id), 0)
                player:setCharVar(string.format('SQUAD_DELAYSET_%d', mate.id), 0)
            elseif tonumber(a2) then
                player:setCharVar(string.format('SQUAD_DELAY_%d', mate.id), tonumber(a2))
                player:setCharVar(string.format('SQUAD_DELAYSET_%d', mate.id), 1)
            else
                say(player, '!squad delay <slot> <0-10|job>'); return
            end
            S.changed(player, mate, 'wait')
        elseif action == 'job' and not mate.bot then
            local job = JOB[tostring(a2):upper()]
            if job == nil then say(player, '!squad job <slot> <JOB>'); return end
            local J = require('modules/custom/lua/squad_jobs')
            if J.swapJobSettings then J.swapJobSettings(player, mate.id, mate.mjob, job) end
            mate.mjob = job
            mate.jobs[job] = mate.jobs[job] or { level = 50 }
            local _, body = bodyOf(mate.id)
            if body then body.job = job end
            say(player, string.format('Squad: %s changed to %s.', mate.name, a2))
            S.changed(player, mate, 'job')
        elseif action == 'sub' and not mate.bot then
            mate.sjob = (a2 == 'none') and 0 or (JOB[tostring(a2):upper()] or 0)
            local _, body = bodyOf(mate.id)
            if body then body.sub = mate.sjob end
            S.changed(player, mate, 'sub')
        else
            say(player, 'usage: !squad ' .. tostring(action))
        end
    end

    -- bot_job_request.lua's request (a bot player asked to change job): not loaded; this answers as the members test's stand-in
    xi.botJob = {
        parseJob = function(text) return JOB[string.upper(tostring(text))] end,
        request = function(player, bot, main, sub) return true, 'queued', { string.format('%s will change when it is next in a town.', bot:getName()) } end,
        -- (its jobs, as bot_job_request.lua describes a live bot: highest first; Hana has not unlocked sub jobs)
        describe = function(bot)
            local name = bot:getName()
            local own = { { name = JOBNAME[bot:getMainJob()] or 'WAR', level = bot:getMainLvl() }, { name = 'WHM', level = 40 }, { name = 'THF', level = 18 } }
            return own, nil, name ~= 'Hana'
        end,
    }

    -- ---------------------------------------------------------------- the server's files, as they are
    local function load(rel)
        local chunk, err = loadfile(root .. '/modules/custom/' .. rel)
        assert(chunk, err)
        return chunk()
    end
    print = function(...) local t = {}; for i = 1, select('#', ...) do t[#t + 1] = tostring((select(i, ...))) end; w.log[#w.log + 1] = table.concat(t, ' ') end
    local okLoad, errLoad = pcall(function()
        require('modules/custom/v2/words')
        w.A = load('lua/alliance.lua')
        w.A = xi.alliance
        w.C = load('lua/alliance_calls.lua')
        w.M = load('lua/alliance_marks.lua')
        load('lua/alliance_form.lua')
        w.F = xi.alliance.form
        load('lua/alliance_plans.lua')
        w.plans = xi.alliance.plans
        local disk = {}
        w.disk = disk
        w.plans.files = function()
            return {
                exists = function(p) return disk[p] ~= nil end, read = function(p) return disk[p] end,
                write = function(p, text) disk[p] = text; return true end,
                rename = function(a, b) disk[b], disk[a] = disk[a], nil; return true end,
                remove = function(p) disk[p] = nil; return true end,
                replace = function(a, b) disk[b], disk[a] = disk[a], nil; return true end,
            }
        end
        load('lua/alliance_members.lua')
        S = xi.alliance.memberSettings
        w.S = S
        w.friends = load('lua/bots_friends.lua')
        w.friends.setup({ state = states, join = function(bot) return joinParty(bot, me) end })
        xi.bots.friendsPanel = w.friends.panel
    end)
    print = realPrint
    if not okLoad then error('plan_real_server: the server files did not load: ' .. tostring(errLoad), 0) end
    local A, F, plans = w.A, w.F, w.plans

    -- ---------------------------------------------------------------- the cast
    local botId = 21000000
    local function newBot(name, job, lvl, sub, slvl, online)
        botId = botId + 1
        local e = character(botId, name, true, online)
        e.job, e.level, e.sub, e.slevel = JOB[job], lvl, JOB[sub] or 0, slvl
        return e
    end
    local slot = 0
    local function squadmate(def, out)
        slot = slot + 1
        local e = newBot(def[1], def[3], def[4], def[5], def[6], out)
        local row = { id = slot, slot = slot, name = def[1], mjob = JOB[def[3]], sjob = JOB[def[5]] or 0,
                      jobs = { [JOB[def[3]]] = { level = def[4] }, [JOB[def[5]] or 0] = { level = def[6] * 2 } } }
        squad[#squad + 1] = row
        recruits[e.id] = { owner = PID, name = def[1], mn = '', out = out and 1 or 0, off = 0, mate = slot }
        e.card = slot
        return e, row
    end

    local parties = (scenario == 'party') and 1 or 3
    local made = {}
    for p = 1, parties do
        -- (one party: Oriel, Mira, Koten and the bot player Hana; an alliance: every place)
        local picks = (p == 1 and scenario == 'party') and { 1, 2, 3, 5 } or ((p == 1) and { 1, 2, 3, 4, 5 } or { 1, 2, 3, 4, 5, 6 })
        for _, i in ipairs(picks) do
            local def = CAST[p][i]
            local out = (p == 1)
            local e
            if def[2] == 'b' then
                e = newBot(def[1], def[3], def[4], def[5], def[6], out or p == 1)
            else
                e = squadmate(def, out)
            end
            made[#made + 1] = { e = e, party = p, def = def }
        end
    end
    for _, def in ipairs(SPARE) do squadmate({ def[1], 'm', def[2], def[3], def[4], def[5] }, false) end

    -- friends: 25 bot players on the friend list (2 pages), 3 who know you well, Hana and Quill/Vey are bot players in the party
    for i = 1, 25 do
        local e = newBot(string.format('Friend%02d', i), ({ 'WAR', 'WHM', 'BLM', 'THF' })[(i % 4) + 1], 50 + i, 'NIN', 25, i ~= 3)
        e.charVars['[BotF]Testcharone'] = i * 11
        e.vars['[BotF]Testcharone'] = i * 11
        friendRows[#friendRows + 1] = { bot = e.id, acc = 1000, name = 'Testcharone', mutual = true, asked = false, listed = true }
        if i == 4 then e.battlefield = { id = 1 } end
    end
    for i, name in ipairs({ 'Ostrava', 'Yenna', 'Corbin' }) do
        local e = newBot(name, ({ 'PLD', 'BRD', 'SAM' })[i], 60 + i, 'WAR', 30)
        e.charVars['[BotF]Testcharone'] = 9 - i * 2
    end

    -- out: party 1 joins the player's party; formed: parties 2 and 3 led by their first member, allied
    A.ensure(me)
    for _, m in ipairs(made) do
        if m.party == 1 then joinParty(m.e, me) end
    end
    local function tick(n)
        for _ = 1, n or 1 do
            clock = clock + 1
            local due = timers
            timers = {}
            for _, t in ipairs(due) do
                if t.at <= clock then pcall(t.fn, t.e) else timers[#timers + 1] = t end
            end
            if F.tick then pcall(F.tick, clock) end
            if A.tick then pcall(A.tick, clock) end
        end
    end
    w.tick = tick
    print = function(...) local t = {}; for i = 1, select('#', ...) do t[#t + 1] = tostring((select(i, ...))) end; w.log[#w.log + 1] = table.concat(t, ' ') end
    local okSet, errSet = pcall(function()
        tick(2)
        if scenario ~= 'party' then
            F.command(me, { 'parties', '3' })
            for _, m in ipairs(made) do
                if m.party > 1 then F.command(me, { 'add', m.def[1], 'pt' .. m.party }) end
            end
        end
        if scenario == 'formed' then
            -- (formed by the real path: !squad alliance form calls the line-up and alliance_form.lua's tick forms it)
            F.command(me, { 'form' })
            local n = 0
            while not A.formed(me) and n < 120 do tick(1); n = n + 1 end
            if not A.formed(me) then w.errors[#w.errors + 1] = 'set-up: the alliance did not form' end
            tick(2)
        end
        -- the plan's own things: tactics (one pinned, one on), own Defaults rows, a mark camp and ledge, a hand order
        local run = function(line) plans.command(me, words(line)) end
        run('tactic opener')
        run('tactic opener about Open_with_two-hours')
        run('tactic opener add 2hr')
        run('tactic opener pin')
        run('tactic air')
        run('tactic air add hold melee')
        run('default add pt1 hold 2hr')
        if w.M and w.M.command then
            pcall(w.M.command, me, 'mark', 'ledge')
            me.pos = { x = 20, y = 0, z = 0, rot = 0 }
            pcall(w.M.command, me, 'mark', 'wall')
            me.pos = { x = 0, y = 0, z = 0, rot = 0 }
        end
        -- (formed: the camp's spot, kept as the mark camp of this area, as squad.lua's !squad camp here keeps it with plans)
        if scenario == 'formed' then
            local plan = plans.working(me)
            plan.zones[105] = plan.zones[105] or { marks = {}, routes = {}, layouts = {} }
            plan.zones[105].marks = plan.zones[105].marks or {}
            plan.zones[105].marks.camp = { x = 5, y = 0, z = -5 }
        end
        -- a release party preset (squad_presets.lua, the real file: its char vars), "Party presets from before" on the plan list
        local okP, P = pcall(require, 'modules/custom/lua/squad_presets')
        if okP and type(P) == 'table' then
            P.setName(me, 1, 'Morning')
            me:setCharVar(P.MASK, 1)
            for place, row in ipairs({ squad[1], squad[2] }) do
                me:setCharVar(P.mateVar(row.id, 1), place * 10000 + row.mjob * 100 + row.sjob)
            end
        end
        w.C.line(me, 'tactic air')
        w.C.line(me, 'mira hold magic')
        for _, e in pairs(chars) do e.told = {} end
    end)
    print = realPrint
    if not okSet then w.errors[#w.errors + 1] = 'set-up: ' .. tostring(errSet) end

    -- ---------------------------------------------------------------- one command, as the menu sends it
    local SQUAD_WORDS = 10   -- (squad.lua: !squad and at most 9 words after it reach the command)
    local function route(line)
        line = tostring(line):gsub('^/say%s+', '')
        local list = words(line)
        local head = string.lower(list[1] or '')
        if head == '/p' then
            -- (party chat: bots.lua's handler, with alliance_calls.lua's C.front in front of it)
            local text = line:gsub('^%S+%s*', '')
            local n = #w.toBots
            xi.bots.partyOrder(me, text)
            return (#w.toBots > n) and 'passed on to bots.lua (its party order: not loaded here)' or 'ok'
        elseif head == '!p' then
            local args = {}
            for i = 2, #list do args[#args + 1] = list[i] end
            w.commands.p.onTrigger(me, unpack(args))
            return 'ok'
        elseif head == '!squad' then
            local action = string.lower(list[2] or '')
            local args = {}
            for i = 3, math.min(#list, SQUAD_WORDS + 1) do args[#args + 1] = list[i] end
            if w.C.command and w.C.command(me, action, args, say) then return 'calls' end
            if action == 'plan' or action == 'plans' then plans.command(me, args); return 'plans'
            elseif action == 'alliance' then F.command(me, args); return 'form'
            elseif action == 'mark' or action == 'route' or action == 'layout' then w.M.command(me, action, unpack(args)); return 'marks'
            elseif action == 'panel' then return 'panel'
            elseif action == 'ruleset' or action == 'range' or action == 'autoattack' or action == 'position' or action == 'restfight'
                or action == 'delay' or action == 'getup' or action == 'job' or action == 'sub' or action == 'call' or action == 'dismiss' then
                xi.squad.command(me, action, args[1], args[2]); return 'release stand-in'
            end
            return 'release (not run here)'
        elseif head == '!bots' then
            local action, a1, a2 = string.lower(list[2] or ''), list[3], list[4]
            local tell = function(_, text) me:printToPlayer(text) end
            if action == 'friends' and string.lower(a1 or '') == 'panel' then w.friends.panel(me, a2); return 'friends'
            elseif action == 'invite' then
                w.friends.invite(me, a1, tell, function(_, id) roster[id].online = true; world[id] = chars[id]; return true end); return 'friends'
            elseif action == 'befriend' then w.friends.befriend(me, a1, tell); return 'friends' end
            return 'release (not run here)'
        elseif head == '!botjob' or head == '!recruit' then
            return 'not run here (' .. (head == '!botjob' and 'bot_job_request.lua' or 'squad_recruits.lua') .. ' not loaded)'
        elseif head == '!gsq' then
            return 'not run here (gambits_squad.lua not loaded)'
        end
        return 'unknown here'
    end

    function w.command(line)
        me.told = {}
        local before = #w.log
        print = function(...) local t = {}; for i = 1, select('#', ...) do t[#t + 1] = tostring((select(i, ...))) end; w.log[#w.log + 1] = table.concat(t, ' ') end
        local ok, how = pcall(route, line)
        tick(1)
        print = realPrint
        local out = {}
        for _, l in ipairs(me.told) do out[#out + 1] = l end
        me.told = {}
        w.how = ok and how or ('error: ' .. tostring(how))
        if not ok then out[#out + 1] = '@error ' .. tostring(how) end
        return out
    end

    -- the !squad panel answer: the release's lines (stand-ins: two squadmates' main lines, the camp, cap words) with the real alsum
    function w.panel()
        w.how = 'panel (release lines: stand-ins; alsum: real)'
        local caps = 'alliance1,alliance2,alliance3,alliance4,alliance5,alliance6,alliance7' .. (opts.classic and '' or ',plans1,friends1')
        local out = {}
        for i = 1, 2 do
            local row = squad[i]
            out[#out + 1] = string.format('%s%d|%s|%s|%d|%s|%d|auto|balanced|1|15', PREFIX, row.slot, row.name, JOBNAME[row.mjob], 75,
                JOBNAME[row.sjob] or '-', 37)
        end
        out[#out + 1] = PREFIX .. 'camp|0|0|0|0'
        out[#out + 1] = PREFIX .. 'cap|reapply1,campmove'
        out[#out + 1] = PREFIX .. 'cap3|perjob,panelpage,presets1,gearsave1,gearsets1'
        out[#out + 1] = PREFIX .. 'cap4|' .. caps
        me.told = {}
        print = function() end
        pcall(plans.panel, me)
        print = realPrint
        for _, l in ipairs(me.told) do out[#out + 1] = l end
        me.told = {}
        out[#out + 1] = PREFIX .. 'end'
        return out
    end

    w.chars, w.roster, w.squad, w.recruits = chars, roster, squad, recruits
    return w
end

function RS.answer(root, scenario, request)
    local w = RS.world(root, scenario)
    if tostring(request):gsub('^/say ', '') == '!squad panel' then return w.panel() end
    return w.command(request)
end

-- ================================================================ attached to a world of test_squad_menu_ui.lua
function RS.attach(W, root, scenario, opts)
    opts = opts or {}
    local srv = { W = W, got = {}, said = {}, seen = #W.sent, refusals = {}, handlers = {} }
    srv.world = RS.world(root, scenario, opts)
    local function say(lines) for _, l in ipairs(lines or {}) do W.line(l) end end
    function srv.panel() say(srv.world.panel()) end
    function srv.refuse(what, who, field, why) srv.refusals[#srv.refusals + 1] = { what = what, who = who, field = field, why = why } end
    function srv.handle(pattern, fn) srv.handlers[#srv.handlers + 1] = { pattern = pattern, fn = fn } end
    function srv.step()
        while srv.seen < #W.sent do
            srv.seen = srv.seen + 1
            local cmd = tostring((W.sentRaw or W.sent)[srv.seen]):gsub('^/say ', '')   -- (2026-12-18: as it left, "ui same <n>" too)
            srv.got[#srv.got + 1] = cmd
            local done, lines = false, nil
            for _, h in ipairs(srv.handlers) do
                if not done and cmd:find(h.pattern) then lines = h.fn(cmd, srv); done = true end
            end
            if not done then
                for i, r in ipairs(srv.refusals) do
                    if not done and cmd:find('^!squad plan ' .. r.what .. ' ' .. tostring(r.who)) then
                        table.remove(srv.refusals, i)
                        lines = { string.format('%salno|%s|%s|%s|%s', PREFIX, r.what, tostring(r.who), tostring(r.field or '-'), r.why or 'refused') }
                        done = true
                    end
                end
            end
            if not done then
                if cmd == '!squad panel' or cmd:find('^!squad panel ') then lines = srv.world.panel()
                else lines = srv.world.command(cmd) end
            end
            srv.said[#srv.said + 1] = { cmd = cmd, lines = lines or {}, how = srv.world.how }
            say(lines)
        end
    end
    function srv.frames(n, dt)
        for _ = 1, n or 1 do W.frame(dt or 2.5); srv.step() end
    end
    if opts.panel ~= false then srv.panel() end
    return srv
end

-- ================================================================ the command line: every answer and every edit, written down
-- (run as the main file: by its own name, or through luarun.py, whose chunk is called "test"; a dofile from a test has the
-- file's own path as its source)
local function isMain()
    local src = tostring(debug.getinfo(1, 'S').source or '')
    local named = arg ~= nil and arg[0] ~= nil and tostring(arg[0]):find('plan_real_server%.lua$') ~= nil
    return arg ~= nil and arg[1] ~= nil and arg[2] ~= nil and (named or src:find('plan_real_server%.lua$') == nil)
end

if isMain() then
    local ROOT, OUT = arg[1], arg[2]
    local out = {}
    local function emit(l) out[#out + 1] = l end
    local READS = { '/say !squad panel', '/say !squad plan ui', '/say !squad plan ui members', '/say !squad plan ui orders',
                    '/say !squad plan ui plans', '/say !squad plan check ui', '/say !bots friends panel', '/say !bots friends panel 2' }
    local function verdict(lines, how, cmd)
        local text = table.concat(lines, '\n')
        if text:find('@error', 1, true) then return 'error ' .. (text:match('@error ([^\n]*)') or '') end
        if how and (how:find('^release') or how:find('^not run') or how:find('^passed on')) then return how end
        local no = text:match('squadpanel:alno|([^\n]*)')
        if no then return 'refused ' .. no end
        if text:find('squadpanel:alok|', 1, true) then return 'ok' end
        if text:find('squadpanel:', 1, true) then return 'ok (lines, no alok)' end
        local first = lines[1] or ''
        if first:find('^!squad') or first:find('usage', 1, true) or first:find('%[.*|') then return 'usage ' .. first end
        if #lines == 0 and cmd:find('plan code begin', 1, true) or cmd:find('plan code part', 1, true) then return 'ok (silent: the code end answers)' end
        if #lines == 0 then return (how == 'ok' and 'ok (a call; nothing said to the player)') or 'unknown (nothing said)' end
        return 'ok? (chat only) ' .. first
    end
    local function edits(sc, w)
        local mate, mate2, bot = 'Mira', 'Oriel', 'Hana'
        local list = {}
        local function add(l) list[#list + 1] = l end
        for _, fv in ipairs({ { 'range', 'far' }, { 'attack', 'off' }, { 'pos', 'behind' }, { 'rest', '40' }, { 'rest', 'off' }, { 'wait', '3' },
                              { 'wait', 'job' }, { 'getup', 'call' }, { 'getup', 'default' }, { 'gambit', 'alliance' }, { 'gambit', 'auto' } }) do
            add(string.format('/say !squad plan member %s %s %s', mate, fv[1], fv[2]))
            add(string.format('/say !squad plan member %s %s=%s', mate2, fv[1], fv[2]))
        end
        add('/say !squad plan member Mira gambit 3')
        add('/say !squad plan member Oriel gambit=4')
        add('/say !squad plan member Oriel gambit 3')
        add('/say !squad plan member Mira range near attack on pos tank')
        add('/say !squad plan member Mira range mid attack auto pos normal rest 20')
        add('/say !squad plan member Mira range=near attack=on pos=tank rest=20 wait=2 getup=safe gambit=auto')
        add('/say !squad plan member Mira range=far attack=off pos=behind rest=40 wait=3 getup=now gambit=3 sub=SCH')
        add('/say !squad plan ui members')
        add('/say !squad plan member Mira sub SCH')
        add('/say !squad plan member Mira sub=BLM')
        add('/say !squad plan member Mira job RDM')
        add('/say !squad plan member Mira job=WHM')
        add(string.format('/say !squad plan member %s attack off', bot))
        add(string.format('/say !squad plan member %s range far', bot))
        add(string.format('/say !squad plan member %s job WAR', bot))
        add('/say !squad plan member Testcharone range far')
        add('/say !squad plan member Nobody range far')
        add('/say !squad plan role Mira tank,melee')
        add('/say !squad plan role Mira auto')
        add('/say !squad plan role me healer')
        add('/say !squad plan role me auto')
        add('/say !squad plan new farming')
        add('/say !squad plan save farmcopy')
        add('/say !squad plan rename farm2')
        add('/say !squad plan rename farm2 farm3')
        add('/say !squad plan load general keep')
        add('/say !squad plan load farm3 members')
        add('/say !squad plan export general ui')
        add('/say !squad plan delete farm3')
        add('/say !squad plan delete general')
        add('/say !squad plan preset 1')
        add('/say !squad plan preset 2')
        add('@code')
        add('/say !squad plan default add follow_close')
        add('/say !squad plan default add pt2 follow_close')
        add('/say !squad plan default add pt2 to_ledge')
        add('/say !squad plan default add mira hold_magic')
        add('/say !squad plan default set 2 join_first')
        add('/say !squad plan default set 7 pt2 stand_back_15')
        add('/say !squad plan default up 8')
        add('/say !squad plan default down 7')
        add('/say !squad plan default remove 8')
        add('/say !squad plan default add follow_far')
        add('/say !squad plan default reset')
        add('/say !squad plan tactic phase2')
        add('/say !squad plan tactic phase2 about Sleep_the_adds_first')
        add('/say !squad plan tactic phase2 pin')
        add('/say !squad plan tactic phase2 unpin')
        add('/say !squad plan tactic phase2 add stack')   -- (F17: sleep adds is no order any more)
        add('/say !squad plan tactic phase2 add pt2 hold_magic')
        add('/say !squad plan tactic phase2 set 1 pt3 hold_melee')
        add('/say !squad plan tactic phase2 add 2hr')
        add('/say !squad plan tactic phase2 up 2')
        add('/say !squad plan tactic phase2 down 1')
        add('/say !squad plan tactic phase2 remove 2')
        add('/say !squad plan tactic phase2 delete')
        add('/p mira hold magic')
        add('/say !squad plan inforce off mira hold')
        add('/say !squad plan inforce off all tactic air')
        add('/say !squad plan camprow on')
        add('/say !squad plan camprow off')
        for _, o in ipairs({ 'attack', 'stop', 'stay', 'follow', 'to marks', 'hold melee', 'hold magic', 'keep asleep off', 'tank swap', 'tactic opener',
                             'tactic opener off', 'reset all', 'reset' }) do
            add('/p ' .. o)
            if sc ~= 'party' and o ~= 'tank swap' then add('/p pt2 ' .. o) end
        end
        add('/say !p hold magic')
        add('/say !squad mark camp')
        add('/say !squad mark spot1')
        add('/say !squad mark rename spot1 spot2')
        add('/say !squad mark delete spot2')
        add('/say !squad role tanks Oriel Koten')
        add('/say !squad role healers Mira')
        add('/say !squad role sleepers Mira')
        add('/say !squad role stunners Mira')
        add('/say !squad role raisers Mira')
        add('/say !squad role 2hr Oriel')
        add('/say !squad role tanks off')
        if sc == 'party' then
            add('/say !squad alliance parties 3')
            add('/say !squad alliance add Nuri pt2')
            add('/say !squad alliance parties 1')
            add('/say !squad alliance add Nuri pt1')
            add('/say !squad alliance kick Nuri')
            add('/say !squad alliance home')
        elseif sc == 'lined' then
            add('/say !squad alliance kick Tarn')
            add('/say !squad alliance add Nuri pt2')
            add('/say !squad alliance kick Ilse')
            add('/say !squad alliance move Paku pt3')
            add('/say !squad alliance add Hana pt2')
            add('/say !squad alliance home pt2')
            add('/say !squad alliance fill')
            add('/say !squad alliance fill yes')
            add('/say !squad alliance clear pt2')
            add('/say !squad alliance clear pt1')
            add('/say !squad alliance form')
            add('/say !squad alliance parties 1')
        else
            add('/say !squad alliance parties 1')
            add('/say !squad alliance kick Ilse')
            add('/say !squad alliance move Paku pt3')
            add('/say !squad alliance home pt2')
            add('/say !squad alliance breakup')
        end
        add('/say !bots invite Friend05')
        add('/say !bots invite Friend04')
        add('/say !bots befriend Ostrava')
        add('/say !recruit add Friend06')
        add('/say !botjob Hana WAR/NIN')
        add('/say !squad ruleset 2 3')
        add('/say !squad ruleset 2 alliance')
        add('/say !squad ruleset 2 off')
        add('/say !gsq pln 1 3')
        for _, l in ipairs({ '!squad camp here', '!squad camp move', '!squad camp on', '!squad camp off', '!squad camp start', '!squad camp pause',
                             '!squad pull me', '!squad pull 2', '!squad job 2 RDM', '!squad sub 2 none', '!squad call 2', '!squad dismiss 2',
                             '!squad call all', '!squad dismiss', '!squad autoequip on', '!squad idle off', '!squad order 2,1' }) do
            add('/say ' .. l)
        end
        return list
    end
    -- (mode 'states': the read answers only, as the screens test and the self-check draw them; 'lua': the same as a Lua table,
    -- addons-src/servermenu/squadcheck_states.lua)
    local MODE = arg[3]
    if MODE == 'states' or MODE == 'lua' then
        local ABOUT = { party = 'one party: you and four out (a bot player among them)', lined = 'an alliance lined up: parties 2 and 3 at home',
                        formed = 'an alliance formed: 17 members and you' }
        for _, sc in ipairs(RS.SCENARIOS) do
            local w = RS.world(ROOT, sc)
            emit('@state ' .. sc .. '|' .. ABOUT[sc])
            emit('@words alliance1,alliance2,alliance3,alliance4,alliance5,alliance6,alliance7,plans1,friends1')
            for _, r in ipairs(READS) do
                local lines = (r == '/say !squad panel') and w.panel() or w.command(r)
                emit('@ask ' .. r)
                for _, l in ipairs(lines) do if l:find('^squadpanel:') then emit(l) end end
            end
        end
        emit('@state off|alliances and plans switched off (no cap4 line at all)')
        emit('@words off')
        local f = assert(io.open(OUT, 'wb'))
        if MODE == 'lua' then
            f:write('-- squadcheck_states.lua: the plans menu\'s lines in every state the self-check draws (made by\n')
            f:write('-- dev/squad-tests/plan_real_server.lua <server> <file> lua from the server\'s own Lua; do not edit by hand)\n')
            f:write('return {\n')
            for _, l in ipairs(out) do f:write(string.format('%q,\n', l)) end
            f:write('}\n')
        else
            for _, l in ipairs(out) do f:write(l, '\n') end
        end
        f:close()
        io.write(string.format('%d lines\n', #out))
        return RS
    end
    for _, sc in ipairs(RS.SCENARIOS) do
        local w = RS.world(ROOT, sc)
        emit('@state ' .. sc)
        for _, e in ipairs(w.errors) do emit('@seterror ' .. e) end
        for _, r in ipairs(READS) do
            local lines = (r == '/say !squad panel') and w.panel() or w.command(r)
            emit('@ask ' .. r)
            for _, l in ipairs(lines) do emit(l) end
        end
        -- (the catalogue: every entry's call with each value, as a party chat order)
        local cat = {}
        for _, l in ipairs(w.command('/say !squad plan ui orders')) do
            local id, call, values = l:match('^squadpanel:aldw|([^|]*)|[^|]*|[^|]*|[^|]*|([^|]*)|([^|]*)|')
            if id then
                if values == '-' or values == '' then cat[#cat + 1] = call
                else
                    for v in values:gmatch('[^,]+') do
                        local vv = (v == '<marks>') and 'ledge' or v:gsub('_', ' ')
                        cat[#cat + 1] = (call:gsub('{v}', vv))
                    end
                end
            end
        end
        local list = edits(sc, w)
        for _, c in ipairs(cat) do list[#list + 1] = '/p ' .. c end
        -- (@code: the share code of General as export ui gives it, sent back as the plan bar's Import does: 80 characters a part)
        local expanded = {}
        for _, cmd in ipairs(list) do
            if cmd == '@code' then
                local parts = {}
                for _, l in ipairs(w.command('/say !squad plan export general ui')) do
                    local i, text = l:match('^squadpanel:alcode|(%d+)|%d+|(.*)$')
                    if i then parts[tonumber(i)] = text end
                end
                local code = table.concat(parts)
                local chunks = {}
                for at = 1, #code, 80 do chunks[#chunks + 1] = code:sub(at, at + 79) end
                expanded[#expanded + 1] = string.format('/say !squad plan code begin %d', #chunks)
                for i, c in ipairs(chunks) do expanded[#expanded + 1] = string.format('/say !squad plan code part %d %s', i, c) end
                expanded[#expanded + 1] = '/say !squad plan code end imported'
            else
                expanded[#expanded + 1] = cmd
            end
        end
        for _, cmd in ipairs(expanded) do
            local lines = w.command(cmd)
            emit('@edit ' .. cmd)
            for _, l in ipairs(lines) do emit(l) end
            emit('@verdict ' .. verdict(lines, w.how, cmd))
        end
        local miss = {}
        for k, n in pairs(w.missing) do miss[#miss + 1] = string.format('%s:%d', k, n) end
        table.sort(miss)
        emit('@missing ' .. table.concat(miss, ','))
    end
    local f = assert(io.open(OUT, 'wb'))
    for _, l in ipairs(out) do f:write(l, '\n') end
    f:close()
    io.write(string.format('%d lines\n', #out))
end

return RS
