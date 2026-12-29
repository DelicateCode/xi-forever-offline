-- XITrove addon: crafting out of the trove (0.8.0). The recipe list and the rules shown, the server's answers, a run of
-- crafts with the real client.lua against a scripted server, and the Recipes view (no game, no real server).
-- The real server side is tested in the server repository (scripts/tests/modules/xitrove_synth.lua).
local here = (arg and arg[0] or ''):match('^(.*)[/\\]') or '.'
local ADDON = os.getenv('XITROVE_ADDON_DIR') or (here .. '/../../addons-src/XITrove')
local P = dofile(ADDON .. '/protocol.lua')
local Client = dofile(ADDON .. '/client.lua')
local Xifo = dofile(ADDON .. '/xifo_ui.lua')
local Theme = dofile(ADDON .. '/theme.lua')
local View = dofile(ADDON .. '/view.lua')
local UI = dofile(ADDON .. '/ui.lua')
local Icons = dofile(ADDON .. '/icons.lua')
local RecipeUi = dofile(ADDON .. '/recipes_ui.lua')
local R = dofile(ADDON .. '/recipes.lua')
local LIST = dofile(ADDON .. '/craftlist.lua')
local DATA = dofile(ADDON .. '/recipelist.lua')
R.init(DATA)
Theme.init(Xifo)

local failures, checks = 0, 0
local function check(cond, what)
    checks = checks + 1
    if not cond then
        failures = failures + 1
        print('  FAIL: ' .. tostring(what))
    end
end

local function section(name)
    print('== ' .. name)
end

local function near(a, b)
    return math.abs(a - b) < 0.0001
end

local EXTRA = string.rep('00', 24)
local FIRE, COPPER, INGOT, COPPER_INGOT = 4096, 640, 648, 20004 -- (recipe 20004: four Copper Ore, Goldsmithing 3)

local function lines(...)
    local out = {}
    for _, text in ipairs({ ... }) do
        local f = P.split(text, '|')
        out[#out + 1] = { kind = table.remove(f, 1), fields = f }
    end

    return out
end

---------------------------------------------------------------------------------------------------------------------
section('the recipe list')
do
    local all, byId = R.load()
    local syn, des, n, big = 0, 0, 0, 0
    for _ in string.gmatch(DATA.text, '[^\r\n]+') do
        n = n + 1
    end

    for _, r in ipairs(all) do
        syn, des = syn + (r.desynth and 0 or 1), des + (r.desynth and 1 or 0)
        big = math.max(big, r.id)
        local pieces = 0
        for _, one in ipairs(r.need) do
            pieces = pieces + one[2]
        end

        if not (#r.skills >= 1 and r.level >= 1 and #r.parts >= 1 and #r.parts <= 8 and pieces == #r.parts + 1 and #r.results == 4 and #r.amounts == 4
            and r.crystal >= 4096 and r.crystal <= 4103 and r.need[#r.need].crystal and byId[r.id] == r and r.amounts[1] >= 1) then
            check(false, 'recipe ' .. r.id)
        end
    end

    check(#all == n and syn == 3909 and des == 541, string.format('%d lines, %d syntheses, %d desyntheses', n, syn, des))
    check(big > 65535, 'some numbers do not fit in 16 bits')
    local r = byId[COPPER_INGOT]
    check(r.main == 2 and r.level == 3 and r.need[1][1] == COPPER and r.need[1][2] == 4 and r.need[2][1] == FIRE and r.results[1] == INGOT, 'a Copper Ingot')
    check(R.parse('nonsense') == nil and R.parse('1 0 0 0 1:2 9 1 2 3') == nil, 'not a recipe')
end

section('the rules')
do
    local function skills(v, more)
        local s = { skill = {}, rank = {}, bonus = {}, ring = {}, up = {} }
        for c = 0, 7 do
            s.skill[c], s.rank[c], s.bonus[c], s.ring[c], s.up[c] = v, 2, 0, false, 0
        end

        for k, x in pairs(more or {}) do
            s[k] = x
        end

        return s
    end

    local w = { rate = 1, hq = 1, modern = false, desynth = 0, tags = { [0] = true } }
    local function recipe(level, desynth)
        return { skills = { { 2, level } }, desynth = desynth == true }
    end

    local cases = { { 20, 95, 1.5625 }, { 21, 90, 0 }, { 23, 80, 0 }, { 24, 70, 0 }, { 30, 10, 0 }, { 31, 0, 0 }, { 10, 95, 1.5625 }, { 9, 95, 6.25 } }
    for _, one in ipairs(cases) do
        local success, hq = R.odds(recipe(one[1]), skills(200), w)
        check(near(success, one[2]) and near(hq, one[3]), string.format('level %d at 20.0: %.2f %.4f', one[1], success, hq))
    end

    local success, hq = R.odds(recipe(1), skills(600), w)
    check(near(success, 95) and near(hq, 50), 'far below the skill')
    success, hq = R.odds(recipe(20, true), skills(200), w)
    check(near(success, 40) and near(hq, 60), 'a desynthesis')
    check(R.skill_ok(recipe(35), skills(200)) and not R.skill_ok(recipe(36), skills(200)), 'at most 15 levels above')
    check(R.skill_ups(recipe(21), skills(200), w) and not R.skill_ups(recipe(20), skills(200), w), 'skill-ups')
    check(R.skill_ups(recipe(12), skills(200), { modern = true }) and not R.skill_ups(recipe(9), skills(200), { modern = true }), 'skill-ups, modern system')
    check(not R.skill_ups(recipe(40), skills(300), w), 'at the cap of the rank')

    -- (0.9.0) food, guild support and gear, as synthutils.cpp counts them
    local more = { more = { success = 2, hq = 32, gain = 0, loss = 0 } }
    success, hq = R.odds(recipe(20), skills(200, more), w)
    check(near(success, 97) and near(hq, 1.5625 + 6.25), string.format('success and HQ rate: %.2f %.4f', success, hq))
    success, hq = R.odds(recipe(20), skills(200, { more = { success = 9, hq = 512, gain = 0, loss = 0 } }), w)
    check(near(success, 99) and near(hq, 80), 'at most 99 and 80')
    success, hq = R.odds(recipe(21), skills(200, more), w)
    check(near(success, 92) and hq == 0, 'above the skill: still no high quality')
    success, hq = R.odds(recipe(20, true), skills(200, more), w)
    check(near(success, 40) and near(hq, 66.25), 'a desynthesis: the HQ rate only')
end

---------------------------------------------------------------------------------------------------------------------
section('answers')
do
    P.extend(R.decoders(P), R.MESSAGES)
    local REC = { 'rec|1|1|0|70|0|30|4', 'rsk|84,236,121,527,187,42,215,118|1,2,1,5,1,0,2,1', 'rgr|0,0,0,0,0,0,0,1|00100000|0,0,0,0,0,0,0,0|5' }
    local a = P.decode('rec', lines(REC[1], REC[2], REC[3]))
    check(a and a.ok and a.wait == 4 and a.world.seconds == 30 and a.world.tags[0] and not a.world.tags[1] and a.skills.skill[7] == 118 and a.skills.bonus[7] == 1 and a.skills.ring[2] and a.world.desynth == 5, 'rec')
    check(P.decode('rec', lines(REC[1], REC[2])) == nil and P.decode('rec', lines(REC[1], 'rsk|1,2|1,2', REC[3])) == nil, 'rec: not an answer')
    check(P.decode('rec', lines('err|badreq|-')).code == 'badreq', 'an older server')
    a = P.decode('rec', lines(REC[1], REC[2], REC[3], 'rbo|2|15|3|10|0,0,0,0,0,0,0,0|0,0,0,0,0,0,0,10'))
    check(a and a.skills.more.success == 2 and a.skills.more.hq == 15 and a.skills.more.gain == 3 and a.skills.more.loss == 10, 'the bonuses')
    check(P.decode('rec', lines(REC[1], REC[2], REC[3], 'rbo|2|15|3|10|0|0')) == nil and P.decode('rec', lines(REC[1], REC[2], REC[3], REC[3])) == nil, 'not bonuses')
    a = P.decode('have', lines('hv|hs,36,0|35s,0,1', 'hp|2|9|1'))
    check(a and a.items[640][1] == 114 and a.items[640][2] == 0 and a.items[4096][2] == 1 and a.more and a.last == 4096 and a.rev == 9, 'have')
    check(P.decode('have', lines('hp|0|9|0')).ok and P.decode('have', lines('hv|hs,1,0', 'hp|2|9|0')) == nil and P.decode('have', lines('hv|hs,1,0|hr,1,0', 'hp|2|9|0')) == nil, 'have: empty, short, out of order')
    local ok = { 'syn|x1|75537|nq|648|1|c|12|0|30', 'syu|c640x4,c4096x1', 'syk|2:1', 'rsk|84,236,122,527,187,42,215,118|1,2,1,5,1,0,2,1' }
    a = P.decode('synth', lines(ok[1], ok[2], ok[3], ok[4]))
    check(a and a.recipe == 75537 and a.out == 'nq' and a.used[1].item == 640 and a.used[1].qty == 4 and a.ups[1][1] == 2 and a.skills.skill[2] == 122, 'synth')
    a = P.decode('synth', lines('syn|x1|20004|fail|0|0|-|12|1|30', 'syl|640,640', ok[4]))
    check(a and a.replay and #a.lost == 2 and a.out == 'fail', 'synth: broke, replayed')
    check(P.decode('synth', lines(ok[1])) == nil and P.decode('synth', lines('syn|x1|20004|odd|648|1|c|12|0|30', ok[4])) == nil and P.decode('synth', lines('syn|x1|20004|nq|0|1|c|12|0|30', ok[4])) == nil, 'synth: not an answer')
    for code in pairs(R.MESSAGES) do
        check(P.message(code) ~= P.message('zzz'), 'words for ' .. code)
    end
end

---------------------------------------------------------------------------------------------------------------------
-- a server that crafts
---------------------------------------------------------------------------------------------------------------------
local function b36(n)
    local digits, out = '0123456789abcdefghijklmnopqrstuvwxyz', ''
    repeat
        local d = n % 36
        out = string.sub(digits, d + 1, d + 1) .. out
        n = (n - d) / 36
    until n == 0

    return out
end

local function server()
    local sv = { inv = {}, trove = {}, craft = {}, rev = 1, log = {}, crafts = 0, seen = {}, outs = {}, refuse = {}, page = 40, synthAt = {},
                 skill = { 84, 236, 10, 527, 187, 42, 215, 118 }, scope = '00000000000000a1', canCraft = true, sent = {} }

    local function skills()
        return 'rsk|' .. table.concat(sv.skill, ',') .. '|1,2,1,5,1,0,2,1'
    end

    function sv.answer(body, clock)
        local w = P.split(body, ' ')
        local tag, op = w[2], w[3]
        sv.seen[op] = (sv.seen[op] or 0) + 1
        local out = {}
        local function line(text)
            out[#out + 1] = 'XT1|' .. tag .. '|' .. (#out + 1) .. '|' .. text
        end

        local scope
        if P.SCOPED[op] then
            scope = table.remove(w, 4)
        end

        if op == 'info' then
            line(string.format('info|%d|1000|%d|1|-|-|20|%s|0', 0, sv.rev, sv.scope))
        elseif scope ~= nil and scope ~= sv.scope then
            line('err|epoch|-')
        elseif op == 'craft' then
            line('craft|1|0')
        elseif op == 'rec' and sv.canCraft then
            line('rec|1|1|0|70|0|30|0')
            line(skills())
            line('rgr|0,0,0,0,0,0,0,0|00000000|0,0,0,0,0,0,0,0|0')
        elseif op == 'have' then
            local ids, more = {}, false
            for id in pairs(sv.craft) do
                ids[#ids + 1] = id
            end
            for id in pairs(sv.trove) do
                ids[#ids + 1] = sv.craft[id] == nil and id or nil
            end

            table.sort(ids)
            local rows, n = {}, 0
            for _, id in ipairs(ids) do
                if id > tonumber(w[4]) then
                    if n == sv.page then
                        more = true
                        break
                    end

                    n = n + 1
                    rows[#rows + 1] = b36(id) .. ',' .. b36(sv.craft[id] or 0) .. ',' .. b36(sv.trove[id] or 0)
                end
            end

            if n > 0 then
                for i = 1, #rows, 5 do -- (the server's lines are at most 140 bytes)
                    line('hv|' .. table.concat(rows, '|', i, math.min(#rows, i + 4)))
                end
            end

            line(string.format('hp|%d|%d|%d', n, sv.rev, more and 1 or 0))
        elseif op == 'synth' then
            local reqid, r = w[4], R.byId[tonumber(w[5])]
            sv.sent[#sv.sent + 1] = reqid
            local old, refuse = sv.log[reqid], table.remove(sv.refuse, 1)
            if old then
                line(string.format(old, 1))
                line(skills())
            elseif refuse then
                line('err|' .. refuse .. '|-')
            else
                local used, short = {}, false
                for _, n in ipairs(r.need) do
                    local left = n[2]
                    for _, place in ipairs({ { 'c', sv.craft }, { 't', sv.trove } }) do
                        local take = math.min(left, place[2][n[1]] or 0)
                        if take > 0 then
                            used[#used + 1] = { place[1], place[2], n[1], take }
                            left = left - take
                        end
                    end

                    short = short or left > 0
                end

                if short then
                    line('err|materials|-')
                else
                    local result = table.remove(sv.outs, 1) or 'nq'
                    local words = {}
                    for _, u in ipairs(used) do
                        u[2][u[3]] = u[2][u[3]] > u[4] and u[2][u[3]] - u[4] or nil
                        words[#words + 1] = u[1] .. u[3] .. 'x' .. u[4]
                    end

                    sv.rev, sv.crafts = sv.rev + 1, sv.crafts + 1
                    sv.synthAt[#sv.synthAt + 1] = clock
                    local at, item = '-', 0
                    if result ~= 'fail' then
                        item, at = r.results[1], w[6] == '0' and 'i' or (LIST[r.results[1]] and 'c' or 't')
                        local place = at == 'c' and sv.craft or (at == 't' and sv.trove or {})
                        place[item] = (place[item] or 0) + r.amounts[1]
                        sv.skill[3] = sv.skill[3] + 1
                    end

                    sv.log[reqid] = string.format('syn|%s|%d|%s|%d|%d|%s|%d|%%d|30', reqid, r.id, result, item, item > 0 and r.amounts[1] or 0, at, sv.rev)
                    line(string.format(sv.log[reqid], 0))
                    if result == 'fail' then
                        line('syl|640,640')
                    end

                    line('syu|' .. table.concat(words, ','))
                    if result ~= 'fail' then
                        line('syk|2:1')
                    end

                    line(skills())
                end
            end
        elseif op == 'rows' or op == 'brows' then
            line(string.format('rp|0|0|%d|0|0', sv.rev))
        else
            line('err|badreq|-')
        end

        out[#out + 1] = 'XT1|' .. tag .. '|end|' .. #out
        return out
    end

    return sv
end

local function harness(sv)
    local h = { clock = 100, inbox = {}, files = {}, seed = 3, me = 'Tester' }
    h.client = Client.new({
        protocol = P, recipes = R,
        now = function() return h.clock end,
        time = function() return 1795000000 + math.floor(h.clock) end,
        random = function(n)
            h.seed = (h.seed * 1103515245 + 12345) % 2147483648
            return (h.seed % n) + 1
        end,
        send = function(line)
            local body = string.match(line, '^/say !trove (.*)$')
            h.inbox[#h.inbox + 1] = 'Tester : !trove ' .. body
            local what = h.drop and h.drop(body) or nil
            if what ~= 'request' then
                local answer = sv.answer(body, h.clock)
                for _, l in ipairs(what == 'answer' and {} or answer) do
                    h.inbox[#h.inbox + 1] = l
                end
            end
        end,
        input_open = function() return false end,
        character = function() return h.me end,
        engaged = function() return h.fighting == true end,
        inventory = {
            max = function() return 30 end,
            get = function(slot)
                local s = sv.inv[slot]
                return s and { id = s.id, count = s.count, extra = s.extra or EXTRA, flags = s.flags or 0 } or nil
            end,
        },
        store = { load = function() end, has = function() return false end, save = function() return true end, clear = function() end },
        item_name = function(id) return 'item' .. id end,
        stack_size = function() return 12 end,
        item_flags = function() return 0 end,
        is_material = function(id) return LIST[id] ~= nil end,
        has_key = function() return false end,
        key_name = function(id) return 'Key ' .. id end,
    })

    function h.run(seconds)
        for _ = 1, math.ceil((seconds or 1) / 0.25) do
            h.clock = h.clock + 0.25
            local arrived = h.inbox
            h.inbox = {}
            for _, l in ipairs(arrived) do
                h.client.text_in(l)
            end

            h.client.tick()
        end
    end

    h.client.set_catalog(true)
    h.client.set_open(true)
    h.run(15)
    return h
end

-- what the window counts is what the server has
local function same_stock(h, sv)
    local ids = { [COPPER] = true, [FIRE] = true, [INGOT] = true }
    for id in pairs(ids) do
        local c, t = h.client.recipe_stock(id)
        if c ~= (sv.craft[id] or 0) or t ~= (sv.trove[id] or 0) then
            return false
        end
    end

    return true
end

local function new(more)
    local sv = server()
    sv.craft, sv.trove = { [COPPER] = 20, [FIRE] = 9 }, { [COPPER] = 4 }
    for k, v in pairs(more or {}) do
        sv[k] = v
    end

    local h = harness(sv)
    h.client.recipes_view(true)
    h.run(10)
    return sv, h, h.client, h.client.recipe(COPPER_INGOT)
end

section('client: an older server')
do
    local sv = server()
    sv.canCraft = false
    local h = harness(sv)
    h.run(60)
    check(h.client.recipes_ready() == false and sv.seen.rec == 2 and sv.seen.have == nil, 'asked once in the new words and once in the old, nothing offered')
end

section('client: what can be made')
do
    local sv, h, c, r = new()
    check(c.recipes_ready() == true and sv.seen.rec >= 1 and same_stock(h, sv), 'read')
    local verdict, n = c.recipe_verdict(r)
    check(verdict == 'now' and n == 6, 'Craft and Trove together: ' .. verdict .. ' ' .. n)
    local list = c.recipe_list({ mode = 'now' })
    local found = false
    for _, e in ipairs(list) do
        found = found or e.recipe == r
        check(e.verdict == 'now' and e.count > 0, 'only what can be made now')
    end

    check(found and #list < 20, #list .. ' can be made')
    check(c.recipe_list({ mode = 'now' }) == list, 'the same list while nothing changes')
    check(#c.recipe_list({ mode = 'now', craft = 7 }) == 0 and #c.recipe_list({ mode = 'now', desynth = true }) == 0, 'by craft, by kind')
    check(#c.recipe_list({ mode = 'all', search = 'ITEM648 item640' }) >= 2 and #c.recipe_list({ mode = 'all', search = 'no such thing' }) == 0, 'the search: result and material')
    local all = c.recipe_list({ mode = 'all', sort = 'level_up' })
    local up, tags = true, true
    for i, e in ipairs(all) do
        up = up and (i == 1 or all[i - 1].recipe.level <= e.recipe.level)
        tags = tags and e.recipe.tag == 0
    end

    check(#all > 1000 and up and tags, #all .. ' recipes of this world, in order, none of a closed expansion')
    -- the inventory counts as well, but not what is worn or in the bazaar
    sv.inv = { [1] = { id = COPPER, count = 8 }, [2] = { id = COPPER, count = 12, flags = 5 }, [3] = { id = FIRE + 142, count = 5 } }
    h.run(3)
    check(select(3, c.recipe_stock(COPPER)) == 8 and c.recipe_count(r) == 8, 'the inventory counts too: ' .. c.recipe_count(r))
    for _, one in ipairs(R.all) do
        if one.key ~= 0 and one.tag == 0 and R.skill_ok(one, c.recipe_skills()) then
            check(c.recipe_verdict(one) == 'key' and c.key_name(one.key) == 'Key ' .. one.key, 'a key item')
            break
        end
    end
end

section('client: a long storage comes in parts')
do
    local craft = {}
    for id = 700, 899 do
        craft[id] = id
    end

    local sv, h, c = new({ craft = craft, page = 40 })
    h.run(10)
    local right = true
    for id = 700, 899 do
        right = right and c.recipe_stock(id) == id
    end

    check(right and select(2, c.recipe_stock(COPPER)) == 4 and sv.seen.have == 6, 'all of it, in ' .. sv.seen.have .. ' parts')
end

section('client: a run')
do
    local sv, h, c, r = new({ outs = { 'nq', 'fail', 'hq1' } })
    check(c.craft_blocked(r, 7) ~= nil and c.craft_start(r, 7, true, false) == false, 'not more than there is')
    local from = h.clock
    check(c.craft_start(r, 3, true, false) == true and c.craft_blocked(r, 1) ~= nil, 'started')
    h.run(27)
    check(sv.crafts == 0 and c.craft_run().n == 3, 'a craft takes its time')
    h.run(8)
    check(sv.crafts == 1 and c.craft_run().done == 1 and same_stock(h, sv), 'the first')
    h.run(70)
    check(sv.crafts == 3 and c.craft_run() == nil and same_stock(h, sv) and sv.craft[INGOT] == 2, 'three, and the count is right')
    check(sv.synthAt[1] - from >= 30 and sv.synthAt[2] - sv.synthAt[1] >= 30 and sv.synthAt[3] - sv.synthAt[2] >= 30, 'thirty seconds apart')
    check(c.S.status.text == 'Done: 3 of 3 crafts, made 2 (in Craft), broke 1.', c.S.status.text)
    local log = c.craft_log()
    check(#log == 3 and string.find(log[1].text, 'Goldsmithing +0.1', 1, true) ~= nil and string.find(log[2].text, 'Lost item640 x2', 1, true) ~= nil and string.find(log[3].text, 'High quality', 1, true) == 1, 'the log')
    check(sv.seen.have <= 2, 'the storages are not read again for every craft: ' .. sv.seen.have)
    c.clear_craft_log()
    check(#c.craft_log() == 0, 'cleared')
end

section('client: lost answers are never crafted twice')
do
    for _, what in ipairs({ 'answer', 'request' }) do
        local sv, h, c, r = new()
        local n = 0
        h.drop = function(body)
            if string.find(body, ' synth ', 1, true) then
                n = n + 1
                return n == 1 and what or nil
            end
        end
        c.craft_start(r, 1, true, false)
        h.run(90)
        check(sv.crafts == 1 and c.craft_run() == nil and sv.craft[INGOT] == 1 and same_stock(h, sv), what .. ' lost: made once (' .. sv.crafts .. ')')
        check(c.S.status.text == 'Done: 1 of 1 crafts, made 1 (in Craft), broke 0.', c.S.status.text)
        local first = sv.sent[1]
        for _, id in ipairs(sv.sent) do
            check(id == first, 'the same request id')
        end
    end

    -- none ever comes: it ends, and says so
    local sv, h, c, r = new()
    h.drop = function(body) return string.find(body, ' synth ', 1, true) and 'answer' or nil end
    c.craft_start(r, 5, true, false)
    h.run(400)
    check(sv.crafts == 1 and c.craft_run() == nil and string.find(c.S.status.text, 'did not say what became', 1, true) ~= nil, 'no answer at all: one craft, then it stops')
    h.run(10)
    check(same_stock(h, sv), 'and everything is read again')
end

section('client: refusals')
do
    local sv, h, c, r = new({ refuse = { 'wait', 'combat' } })
    c.craft_start(r, 1, true, false)
    h.run(34)
    check(c.craft_run() ~= nil and sv.crafts == 0, 'it waits')
    h.run(30)
    check(sv.crafts == 1 and c.craft_run() == nil, 'and goes on by itself')

    sv, h, c, r = new({ refuse = { 'rare' } })
    c.craft_start(r, 3, true, false)
    h.run(60)
    check(sv.crafts == 0 and c.craft_run() == nil and string.find(c.S.status.text, P.message('rare'), 1, true) == 1, 'anything else ends it: ' .. c.S.status.text)

    -- another world answers
    sv, h, c, r = new()
    c.craft_start(r, 1, true, false)
    h.run(5)
    sv.scope = '00000000000000b2'
    h.run(60)
    check(sv.crafts <= 1, 'a new world: at most the one')
end

section('client: the end of the materials, the skill, a Stop')
do
    local sv, h, c, r = new({ craft = { [COPPER] = 8, [FIRE] = 9 }, trove = {} })
    c.craft_start(r, 2, true, false)
    sv.craft[COPPER], sv.rev = 4, sv.rev + 1
    h.run(90)
    check(sv.crafts == 1 and c.craft_run() == nil and string.find(c.S.status.text, 'run out', 1, true) ~= nil, 'the materials ran out: ' .. c.S.status.text)

    sv, h, c, r = new({ skill = { 84, 236, 28, 527, 187, 42, 215, 118 } })
    check(c.recipe_info(r).ups == true, 'it can raise the skill')
    c.craft_start(r, 6, true, true)
    h.run(200)
    check(sv.crafts == 2 and string.find(c.S.status.text, 'no more skill-ups', 1, true) ~= nil and c.recipe_info(r).ups == false, 'stopped at level 3: ' .. sv.crafts)

    sv, h, c, r = new()
    c.craft_start(r, 6, true, false)
    h.run(5)
    c.craft_stop()
    h.run(60)
    check(sv.crafts == 0 and c.craft_run() == nil, 'stopped before the first')
end

section('client: window closed, area changed, result to the inventory')
do
    local sv, h, c, r = new()
    c.craft_start(r, 2, false, false)
    c.set_open(false)
    h.run(80)
    check(sv.crafts == 2 and c.craft_run() == nil and sv.craft[INGOT] == nil, 'it goes on with the window closed')
    check(string.find(c.S.status.text, 'in your inventory', 1, true) ~= nil, c.S.status.text)

    sv, h, c, r = new()
    c.craft_start(r, 2, true, false)
    h.run(32)
    c.zone(true)
    h.run(20)
    local before = sv.crafts
    c.zone(false)
    h.run(80)
    check(before <= 1 and sv.crafts == 2 and c.craft_run() == nil and same_stock(h, sv), 'through a change of area: ' .. sv.crafts)
end

---------------------------------------------------------------------------------------------------------------------
section('own pictures')
do
    local asked = {}
    local ffi = { new = function() return { [0] = 'raw' } end, cast = function(kind, v) return kind == 'uint32_t' and 4242 or v end, C = {
        D3DXCreateTextureFromFileInMemoryEx = function(_, bytes, size, ...) asked[#asked + 1] = { bytes, size, (select(9, ...)) } return 0 end } }
    local icons = Icons.new({ item = function() return { Bitmap = 'x', ImageSize = 10 } end, ffi = ffi, d3d8 = { gc_safe_release = function(v) return v end },
                              device = function() return 'device' end, time = function() return 1 end, read = function(name) return name == 'smithing' and 'PNG' or nil end })
    icons.frame()
    check(icons.file('smithing') == 4242 and asked[1][1] == 'PNG' and asked[1][2] == 3, 'made from its file')
    check(icons.file('smithing') == 4242 and #asked == 1, 'once')
    check(icons.file('nothing') == nil and icons.file('../x') == nil and icons.file(5) == nil, 'no such file')
    for _, one in ipairs(UI.CRAFTS) do
        if one.pic then
            local f = io.open(ADDON .. '/icons/' .. one.pic .. '.png', 'rb')
            local head = f and f:read(24) or ''
            if f then
                f:close()
            end

            check(string.sub(head, 2, 4) == 'PNG' and string.byte(head, 20) == 64 and string.byte(head, 24) == 64, one.pic .. '.png')
        end
    end
end

---------------------------------------------------------------------------------------------------------------------
section('the window')
do
    local function mock(scroll, plain)
        local m = { texts = {}, buttons = {}, rows = {}, checks = {}, images = {}, depth = 0, x = 0, y = 0, sx = 0, sy = 0 }
        local g = {}
        local function hit(label)
            return m.click ~= nil and string.sub(label, 1, #m.click) == m.click
        end

        for _, name in ipairs({ 'SameLine', 'SetNextItemWidth', 'TableSetupColumn', 'TableNextRow', 'TableSetColumnIndex', 'Separator', 'SetTooltip' }) do
            g[name] = function() end
        end

        g.PushStyleColor = function() m.depth = m.depth + 1 end
        g.PopStyleColor = function(n) m.depth = m.depth - (n or 1) end
        g.PushStyleVar, g.PopStyleVar = function() end, function() end
        g.BeginChild = function() m.depth = m.depth + 1 return true end
        g.EndChild = function() m.depth = m.depth - 1 end
        g.BeginTable = function() m.depth = m.depth + 1 return true end
        g.EndTable = function() m.depth = m.depth - 1 end
        g.BeginCombo = function() return false end
        g.EndCombo = function() end
        g.Dummy = function() m.endY = m.y end
        g.ProgressBar = function(f, _, text) assert(f >= 0 and f <= 1) m.progress = text end
        g.InputTextWithHint = function(label, _, buf)
            if m.type and m.type[label] then
                buf[1] = m.type[label]
            end

            return false
        end
        g.InputInt = function(label, buf)
            if m.number and m.number[label] then
                buf[1] = m.number[label]
                return true
            end

            return false
        end
        g.BeginDisabled = function() m.off = true m.depth = m.depth + 1 end
        g.EndDisabled = function() m.off = false m.depth = m.depth - 1 end
        g.Button = function(label)
            m.buttons[label] = { on = not m.off }
            m.buttons[#m.buttons + 1] = label
            return hit(label)
        end
        g.Checkbox = function(label, box)
            m.checks[label] = box[1]
            if hit(label) then
                box[1] = not box[1]
                return true
            end

            return false
        end
        g.Selectable = function(label) m.rows[#m.rows + 1] = label return hit(label) end
        -- Ashita shows the text of Text and TextColored as it is; TextWrapped reads it as a format
        g.Text = function(t)
            assert(not string.find(t, '%%%%'), 'a doubled % shows as two: ' .. t)
            m.texts[#m.texts + 1] = t
        end
        g.TextColored = function(color, t) assert(type(color) == 'table' and #color == 4, 'a colour for ' .. t) g.Text(t) end
        g.TextWrapped = function(t)
            assert(not string.find(string.gsub(t, '%%%%', ''), '%%'), 'a format in a wrapped text: ' .. t)
            m.texts[#m.texts + 1] = (string.gsub(t, '%%%%', '%%'))
        end
        g.GetContentRegionAvail = function() return 860, 520 end
        g.CalcTextSize = function(t) return #tostring(t) * 7, 14 end
        m.tips = {}
        g.IsItemHovered = function() return m.hover == true end
        g.BeginTooltip = function() m.depth = m.depth + 1 return true end
        g.EndTooltip = function() m.depth = m.depth - 1 end
        g.TextUnformatted = function(t) m.tips[#m.tips + 1] = t end
        g.Image = function(texture) m.images[texture] = true end
        g.GetCursorScreenPos = function() return m.sx, m.sy end
        g.SetCursorScreenPos = function(p) m.sx, m.sy = p[1], p[2] end
        if not plain then
            g.GetCursorPosX, g.GetCursorPosY = function() return m.x end, function() return m.y end
            g.SetCursorPosX, g.SetCursorPosY = function(v) m.x = v end, function(v) m.y = v end
            g.GetScrollY = function() return scroll or 0 end
        end

        m.g = g
        function m.has(text)
            for _, t in ipairs(m.texts) do
                if string.find(t, text, 1, true) then
                    return true
                end
            end

            return false
        end

        function m.button(prefix)
            for _, label in ipairs(m.buttons) do
                if string.sub(label, 1, #prefix) == prefix then
                    return m.buttons[label]
                end
            end
        end

        return m
    end

    local prefs, inited = {}, {}
    local function frame(h, sv, set, scroll, plain)
        local m = mock(scroll, plain)
        for k, v in pairs(set or {}) do
            m[k] = v
        end

        -- (the window is made once, as in the game: what it remembers stays; the imgui is the frame's own)
        if inited.client ~= h.client then
            inited = { client = h.client, im = setmetatable({}, { __index = function(_, k) return inited.g[k] end }) }
            inited.g = m.g
            UI.init({ imgui = inited.im, theme = Theme, client = h.client, protocol = P, view = View, xifo = Xifo,
                      inventory = { max = function() return 30 end, get = function(slot) return sv.inv[slot] end },
                      item_name = function(id) return 'item' .. id end, item = function(id) return { Type = 1, Description = { 'help' .. id } } end,
                      icon = function(id) return id end, craft_icon = function(name) return name end,
                      prefs = prefs, craft = LIST, recipes = R, recipes_ui = RecipeUi })
        end

        inited.g = m.g
        local ok, err = pcall(UI.draw)
        check(ok, 'draw: ' .. tostring(err))
        check(m.depth == 0, 'Begin and End do not balance: ' .. m.depth)
        return m
    end

    local old = server()
    old.canCraft = false
    UI.recipes = true
    local m = frame(harness(old), old)
    check(m.button('Craft##xt-tab') ~= nil and m.button('Recipes') == nil and m.button('Can craft now') == nil, 'an older server: no Recipes')
    UI.show_lists()

    local sv = server()
    sv.craft, sv.trove = { [COPPER] = 20, [FIRE] = 9 }, { [COPPER] = 4 }
    local h = harness(sv)
    m = frame(h, sv)
    check(m.button('Recipes##') ~= nil and m.button('Can craft now') == nil, 'the button')
    frame(h, sv, { click = 'Recipes##' })
    frame(h, sv)
    h.run(5)
    m = frame(h, sv)
    check(m.button('Can craft now') ~= nil and m.button('Synthesis') ~= nil and m.button('Show all') ~= nil and m.has('Pick a recipe') and m.button('Store') == nil, 'the view')
    check(m.images.smithing and m.images.cooking and not m.images.crystals and m.has('23.6') and m.buttons['##xt-rec-craft-smith'] ~= nil, 'the crafts with their skill')
    check(m.has('item648') and m.has('x 6') and m.has('Goldsmithing 3 - skill-ups'), 'what can be made')
    frame(h, sv, { click = '##xt-rec-' .. COPPER_INGOT })
    m = frame(h, sv)
    check(m.has('4 x item640') and m.has('20 in Craft, 4 in Trove') and m.has('1 x item4096') and m.has('9 in Craft') and m.has('Goldsmithing 3 (you: 1.0)'), 'its materials')
    local over = table.concat(frame(h, sv, { hover = true }).tips, '|')
    check(string.find(over, 'item648|help648', 1, true) ~= nil and string.find(over, 'item640|help640', 1, true) ~= nil and string.find(over, 'item4096|help4096', 1, true) ~= nil,
        '(0.8.6) what it makes and what it takes, on hover: ' .. over)
    check(m.has('Success') and m.has('85%') and m.has('none at this skill') and m.has('possible'), 'its chances')
    check(m.button('Craft 1##xt-rec-go').on and m.checks['Put the result in Craft##xt-rec-put'] == true and m.checks['Stop when it gives no more skill-ups##xt-rec-cap'] == false, 'its button and ticks')
    frame(h, sv, { click = 'Max##xt-rec-max' })
    m = frame(h, sv)
    check(m.button('Craft 6##xt-rec-go').on and m.has('3 min'), 'Max')
    frame(h, sv, { number = { ['##xt-rec-n'] = 2 } })
    frame(h, sv, { click = 'Craft 2##xt-rec-go' })
    m = frame(h, sv)
    check(h.client.craft_run() ~= nil and m.has('Crafting item648: 1 of 2') and m.progress ~= nil and m.button('Stop##xt-rec-stop').on and m.button('Craft 2') == nil, 'under way')
    h.run(35)
    m = frame(h, sv)
    check(m.has('2 of 2') and m.has('Made item648 x1, in Craft.') and m.has('you: 1.1'), 'the first is made')
    frame(h, sv, { click = 'Trove##xt-tab' })
    m = frame(h, sv)
    check(m.button('Can craft now') == nil and UI.recipes == false, 'back to the lists')
    h.run(40)
    check(h.client.craft_run() == nil and sv.crafts == 2 and sv.seen.brows == nil, 'the run went on')
    frame(h, sv, { click = 'Recipes##' })
    frame(h, sv)
    h.run(3)

    -- the list: only the lines in sight, the search, the craft
    frame(h, sv, { click = 'Show all##' })
    m = frame(h, sv)
    local top = m.rows[1]
    check(#m.rows < 40 and m.endY > 34 * 1000, #m.rows .. ' lines drawn')
    m = frame(h, sv, nil, 34 * 800)
    check(#m.rows > 5 and #m.rows < 40 and m.rows[1] ~= top, 'scrolled')
    m = frame(h, sv, nil, 34 * 100000)
    check(#m.rows == 0, 'scrolled past the end')
    m = frame(h, sv, nil, 0, true)
    check(#m.rows > 0 and #m.rows <= 200, 'an ImGui that cannot place: the first 200')
    frame(h, sv, { type = { ['##xt-find-rec'] = 'item648 item640' } })
    m = frame(h, sv)
    check(#m.rows >= 2 and #m.rows < 20 and m.button('x##xt-clear-rec').on, 'the search')
    frame(h, sv, { click = 'x##xt-clear-rec' })
    frame(h, sv, { click = '##xt-rec-craft-cook' })
    frame(h, sv, { click = 'Can craft now##' })
    m = frame(h, sv)
    check(prefs.rec_craft == 'cook' and #m.rows == 0 and m.has('No recipe here'), 'nothing to cook')
    frame(h, sv, { click = 'All##xt-rec-craft-all' })
    frame(h, sv, { click = 'Show all##' })
    frame(h, sv, { click = 'Desynthesis##' })
    m = frame(h, sv)
    local first = tonumber(string.match(m.rows[1], '%d+$'))
    check(h.client.recipe(first).desynth, 'desyntheses')
    for _, one in ipairs(R.all) do -- (one that uses up equipment)
        if one.desynth and one.tag == 0 and DATA.gear[one.parts[1]] then
            frame(h, sv, { click = '##xt-rec-' .. one.id, type = { ['##xt-find-rec'] = 'item' .. one.parts[1] } })
            frame(h, sv, { click = '##xt-rec-' .. one.id })
            m = frame(h, sv)
            check(m.has('Uses up equipment: item' .. one.parts[1]) and m.button('Craft 1##xt-rec-go').on == false, 'uses up equipment')
            break
        end
    end

    -- every recipe's right side can be drawn
    frame(h, sv, { click = 'Synthesis##' })
    local n = 0
    for i = 1, #R.all, 37 do
        local one = R.all[i]
        if one.tag == 0 and not one.desynth then
            frame(h, sv, { type = { ['##xt-find-rec'] = 'item' .. one.results[1] } })
            frame(h, sv, { click = '##xt-rec-' .. one.id })
            n = n + 1
        end
    end

    check(n > 20, n .. ' recipes drawn')
end

print(string.format('recipes: %d checks, %d failures', checks, failures))
os.exit(failures == 0 and 0 or 1)
