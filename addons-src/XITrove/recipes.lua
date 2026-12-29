--[[
XITrove recipes (0.8.0, owner 2026-12-19): crafting straight out of the trove. Pure Lua: no game, no ImGui.

  local Recipes = load_local('recipes')
  Recipes.init(load_local('recipelist'))      the game's recipes (made by dev/make_xitrove_recipes.py)
  client.new({ ..., recipes = Recipes })      client.lua attaches it: the functions M.recipe_* / M.craft_* below

What it does: knows every recipe, asks the server for the character's craft skills ("rec") and for what lies in the craft
storage and the trove ("have"), counts the inventory itself, and works out which recipes can be made. A run of crafts is
one request after the other ("synth"), thirty seconds apart, as a craft by hand takes.

What it does not do: decide anything. The server looks the recipe up again, checks skill, key item, materials and room,
rolls the outcome and moves the things in one transaction. The numbers shown here are the same rules, worked out again.

A craft is never made twice: each has its own request id, and an answer that was lost is asked for again under the SAME
id - the server then only says what it did the first time.
]]

local R = {}

R.CRAFT_SECONDS = 30
R.CRAFTS = { [0] = 'Woodworking', 'Smithing', 'Goldsmithing', 'Clothcraft', 'Leathercraft', 'Bonecraft', 'Alchemy', 'Cooking' }
R.CRYSTAL0, R.HQ_STEP = 4096, 142
R.MAX_RUN  = 999 -- crafts in one run
R.LOG_MAX  = 60
R.TRIES    = 6   -- times one craft is asked for again without a clear answer before the run stops
R.OUTCOMES = { fail = 0, nq = 1, hq1 = 2, hq2 = 3, hq3 = 4 }

local floor, min, max = math.floor, math.min, math.max

-- ------------------------------------------------------------------ the recipes
local function numbers(text)
    local out = {}
    for n in string.gmatch(text, '%d+') do
        out[#out + 1] = tonumber(n)
    end

    return out
end

-- one line of recipelist.lua -> { id, desynth, tag, key, skills = { { craft, level } }, main, level, crystal, parts = { id },
-- need = { { id, count } } (the crystal last), results, amounts }
function R.parse(line)
    local id, desynth, tag, key, skills, crystal, parts, results, amounts = string.match(line, '^(%d+) ([01]) (%d) (%d+) (%S+) ([0-7]) (%S+) (%S+) (%S+)$')
    if id == nil then
        return nil
    end

    local r = { id = tonumber(id), desynth = desynth == '1', tag = tonumber(tag), key = tonumber(key), skills = {}, main = 0, level = 0,
                crystal = R.CRYSTAL0 + tonumber(crystal), parts = numbers(parts), results = numbers(results), amounts = numbers(amounts), need = {} }
    for c, level in string.gmatch(skills, '(%d):(%d+)') do
        c, level = tonumber(c), tonumber(level)
        r.skills[#r.skills + 1] = { c, level }
        if level > r.level then
            r.main, r.level = c, level
        end
    end

    for i = 2, 4 do
        r.results[i], r.amounts[i] = r.results[i] or r.results[1], r.amounts[i] or r.amounts[1]
    end

    local at = {}
    for _, item in ipairs(r.parts) do
        if at[item] == nil then
            at[item] = #r.need + 1
            r.need[at[item]] = { item, 0 }
        end

        r.need[at[item]][2] = r.need[at[item]][2] + 1
    end

    r.need[#r.need + 1] = { r.crystal, 1, crystal = true }
    return r
end

-- (read when the recipes are first looked at: four thousand lines, a few milliseconds)
function R.init(data)
    R.data, R.all, R.byId = data, nil, nil
    R.gear = type(data) == 'table' and data.gear or {}
end

function R.load()
    if R.all == nil then
        R.all, R.byId = {}, {}
        for line in string.gmatch(R.data and R.data.text or '', '[^\r\n]+') do
            local r = R.parse(line)
            if r ~= nil then
                R.all[#R.all + 1], R.byId[r.id] = r, r
            end
        end
    end

    return R.all, R.byId
end

-- ------------------------------------------------------------------ the rules, for showing (the server has the say)
-- (s.more, 0.9.0: { success, hq, gain } from food, guild support and gear; nil from an older server)
-- s = { skill = { [0..7] tenths }, rank, bonus, ring, up }, w = { rate, hq, modern, cap, tags, desynth }
function R.difficulty(level, s, c)
    return level - floor((s.skill[c] + 10 * (s.bonus[c] or 0)) / 10)
end

function R.skill_ok(r, s)
    for _, e in ipairs(r.skills) do
        if s.skill[e[1]] + 10 * (s.bonus[e[1]] or 0) < e[2] * 10 - 150 then
            return false
        end
    end

    return true
end

local function part_rate(r, d, s, c, w)
    local ring = s.ring[c] and 1 or 0
    if r.desynth then
        local rate = 40
        if d >= 8 then
            rate = 10 - 10 * (d - 7) / 3
        elseif d >= 1 then
            rate = 40 - 5 * (d - 1)
        end

        return rate + (w.desynth or 0) + ring
    end

    local rate = 95
    if d >= 4 then
        rate = 80 - 10 * (d - 3)
    elseif d >= 1 then
        rate = 95 - 5 * d
    end

    return min(99, rate + (s.more and s.more.success or 0) + ring)
end

-- percent chance that the craft succeeds, and that a success is of high quality
local HQ = { [0] = 0, 1.5625, 6.25, 25, 50 }
function R.odds(r, s, w)
    local success, tier, ring = 100, 4, false
    for _, e in ipairs(r.skills) do
        local d = R.difficulty(e[2], s, e[1])
        success = success * max(0, min(100, part_rate(r, d, s, e[1], w))) / 100
        tier = min(tier, d >= 1 and 0 or (d >= -10 and 1 or (d >= -30 and 2 or (d >= -50 and 3 or 4))))
        ring = ring or s.ring[e[1]] == true
    end

    if ring then
        return success, 0
    end

    if tier == 0 and not r.desynth then
        return success, 0
    end

    return success, min(80, ((r.desynth and 60 or HQ[tier]) + 100 * (s.more and s.more.hq or 0) / 512) * w.hq)
end

-- can it still raise a skill of the character?
function R.skill_ups(r, s, w)
    for _, e in ipairs(r.skills) do
        local have = s.skill[e[1]]
        if have < (s.rank[e[1]] + 1) * 100 and e[2] - floor(have / 10) > (w.modern and -11 or 0) then
            return true
        end
    end

    return false
end

-- ------------------------------------------------------------------ the answers
local function list_of(text, count, lo)
    local out, n = {}, 0
    for word in string.gmatch(text or '', '[^,]+') do
        local v = string.match(word, '^%-?%d+$') and tonumber(word) or nil
        if v == nil or v < (lo or 0) then
            return nil
        end

        out[n], n = v, n + 1
    end

    return n == count and out or nil
end

local function skills_line(line)
    if line == nil or line.kind ~= 'rsk' or #line.fields ~= 2 then
        return nil
    end

    local skill, rank = list_of(line.fields[1], 8), list_of(line.fields[2], 8)
    return skill ~= nil and rank ~= nil and { skill = skill, rank = rank } or nil
end

function R.decoders(P)
    local out = {}

    out.rec = function(lines)
        local f, g = lines[1] and lines[1].fields, lines[3] and lines[3].fields
        local s = skills_line(lines[2])
        if (#lines ~= 3 and #lines ~= 4) or lines[1].kind ~= 'rec' or #f ~= 7 or s == nil or lines[3].kind ~= 'rgr' or #g ~= 4 then
            return nil
        end

        local w = { rate = tonumber(f[1]), hq = tonumber(f[2]), modern = f[3] == '1', cap = P.num(f[4], 0), tags = {}, seconds = P.num(f[6], 1, 600), desynth = tonumber(g[4]) }
        for d in string.gmatch(f[5], '%d') do
            w.tags[tonumber(d)] = true
        end

        s.bonus, s.up, s.ring = list_of(g[1], 8, -99), list_of(g[3], 8, -999), {}
        local wait = P.num(f[7], 0, 600)
        if w.rate == nil or w.hq == nil or w.cap == nil or w.seconds == nil or w.desynth == nil or wait == nil or s.bonus == nil or s.up == nil or not string.match(g[2], '^[01][01][01][01][01][01][01][01]$') then
            return nil
        end

        for c = 0, 7 do
            s.ring[c] = string.sub(g[2], c + 1, c + 1) == '1'
        end

        -- (0.9.0, asked for with "rec 2") rbo|success|HQ rate|skill-up chance|less loss: all|8 elements|8 crafts
        if lines[4] ~= nil then
            local b = lines[4].fields
            if lines[4].kind ~= 'rbo' or #b ~= 6 or list_of(b[5], 8, -999) == nil or list_of(b[6], 8, -999) == nil then
                return nil
            end

            s.more = { success = tonumber(b[1]), hq = tonumber(b[2]), gain = tonumber(b[3]), loss = tonumber(b[4]) }
            if s.more.success == nil or s.more.hq == nil or s.more.gain == nil or s.more.loss == nil then
                return nil
            end
        end

        return { ok = true, world = w, skills = s, wait = wait }
    end

    out.have = function(lines)
        local last = lines[#lines]
        if last == nil or last.kind ~= 'hp' or #last.fields ~= 3 then
            return nil
        end

        local r, n = { ok = true, items = {}, rev = P.num(last.fields[2]), more = last.fields[3] == '1', last = 0 }, 0
        for i = 1, #lines - 1 do
            if lines[i].kind ~= 'hv' then
                return nil
            end

            for _, text in ipairs(lines[i].fields) do
                local f = P.split(text, ',')
                local id, craft, trove = P.num36(f[1], 1, 65535), P.num36(f[2], 0), P.num36(f[3], 0)
                if #f ~= 3 or id == nil or craft == nil or trove == nil or id <= r.last then
                    return nil
                end

                r.items[id], r.last, n = { craft, trove }, id, n + 1
            end
        end

        return r.rev ~= nil and n == P.num(last.fields[1], 0) and not (r.more and n == 0) and r or nil
    end

    out.synth = function(lines)
        local f = lines[1] and lines[1].fields
        if f == nil or lines[1].kind ~= 'syn' or #f ~= 9 then
            return nil
        end

        local r = { ok = true, reqid = f[1], recipe = P.num(f[2], 1, 16777215), out = f[3], item = P.num(f[4], 0, 65535), qty = P.num(f[5], 0), at = f[6], rev = P.num(f[7]),
                    replay = f[8] == '1', wait = P.num(f[9], 0, 600), lost = {}, used = {}, ups = {} }
        if not P.valid_reqid(r.reqid) or r.recipe == nil or R.OUTCOMES[r.out] == nil or r.item == nil or r.qty == nil or not string.match(r.at, '^[cti%-]$') or r.rev == nil or r.wait == nil
            or (r.out == 'fail') ~= (r.item == 0) then
            return nil
        end

        for i = 2, #lines do
            local line = lines[i]
            if line.kind == 'rsk' and i == #lines then
                r.skills = skills_line(line)
            elseif #line.fields ~= 1 then
                return nil
            elseif line.kind == 'syl' then
                r.lost = numbers(line.fields[1])
            elseif line.kind == 'syu' then
                for from, item, qty in string.gmatch(line.fields[1], '([cti])(%d+)x(%d+)') do
                    r.used[#r.used + 1] = { from = from, item = tonumber(item), qty = tonumber(qty) }
                end
            elseif line.kind == 'syk' then
                for c, amount in string.gmatch(line.fields[1], '([0-7]):(%-?%d+)') do
                    r.ups[#r.ups + 1] = { tonumber(c), tonumber(amount) }
                end
            else
                return nil
            end
        end

        return r.skills ~= nil and r or nil
    end

    return out
end

-- ------------------------------------------------------------------ in the client
-- refusals after which the same run goes on by itself in a moment (`hold`: what the window says meanwhile)
local WAITS = { wait = 2, combat = 3, state = 3, busy = 3, dead = 5, epoch = 3 }
-- no clear outcome: the same request id is asked again (the server answers with what it did, if it did)
local AGAIN = { internal = true, server = true, toolong = true, db = true, sync = true }

R.MESSAGES = {
    norecipe  = 'The server does not know that recipe. Update the Trove addon.',
    content   = 'That recipe belongs to an expansion that is not open in this world.',
    key       = 'You need a key item for that recipe.',
    skill     = 'Your skill is too low: a recipe may be at most 15 levels above it.',
    dead      = 'You are knocked out.',
    wait      = 'You have just crafted something. One moment.',
    materials = 'The materials have run out.',
}

-- ctx: what client.lua lends: state() -> S, deps, P, now, enqueue, say, name_of, new_reqid, refresh_info, scope_lost, is_material
R.SKILLS_EVERY = 10 -- s between two readings of the skills and bonuses while the recipes are shown

function R.attach(M, ctx)
    local P, now = ctx.P, ctx.now
    P.extend(R.decoders(P), R.MESSAGES)

    -- everything about recipes belongs to the world and the character shown now: it goes when client.lua starts a new state
    local function st()
        local S = ctx.state()
        if S.rec == nil then
            S.rec = { asked = false, off = nil, world = nil, skills = nil, have = nil, haveRev = nil, inv = {}, invAt = -1000, ver = 0, log = {}, run = nil,
                      viewing = false, dirty = false, retryAt = -1000 }
        end

        return S.rec, S
    end

    local function changed()
        local r = st()
        r.ver = r.ver + 1
    end

    local function ask_rec()
        local r, S = st()
        r.asked = true
        ctx.enqueue('rec', r.plain and {} or { 2 }, 'read', function(a)
            local cur = st()
            if cur ~= r then
                return
            end

            if a.ok then
                r.world, r.skills, r.nextAt, r.readAt = a.world, a.skills, now() + a.wait, now()
                changed()
            elseif a.code == 'badreq' and not r.plain then
                r.plain, r.asked = true, false -- (a server from before 0.9.0 knows the short question only)
            elseif a.code == 'badreq' or a.code == 'nocraft' then
                r.off = a.code -- (a server from before this: no Recipes)
            else
                r.asked, r.retryAt = false, now() + 10
            end
        end, function()
            r.asked, r.retryAt = false, now() + 10
        end)
        return S
    end

    -- what lies in storage comes in parts; when it changed in between, it is read from the start (a moment later)
    local ask_have
    ask_have = function(part)
        local r = st()
        r.asking = true
        ctx.enqueue('have', { part and part.last or 0 }, 'read', function(a)
            local cur, S = st()
            if cur ~= r then
                return
            end

            r.asking = false
            if a.ok and part ~= nil and a.rev ~= part.rev then
                r.retryAt = now() + 1
            elseif a.ok and a.more then
                part = part or { items = {}, rev = a.rev }
                for id, h in pairs(a.items) do
                    part.items[id] = h
                end

                part.last = a.last
                ask_have(part)
            elseif a.ok then
                for id, h in pairs(part and part.items or {}) do
                    a.items[id] = h
                end

                r.have, r.haveRev = a.items, a.rev
                if S.info ~= nil then
                    S.info.rev = max(S.info.rev or 0, a.rev)
                end

                changed()
            elseif a.code == 'epoch' then
                ctx.scope_lost()
                r.retryAt = now() + 3
            else
                r.retryAt = now() + 5
            end
        end, function()
            r.asking, r.retryAt = false, now() + 5
        end)
    end

    -- what the inventory holds that a craft may use: nothing worn, linked or in the bazaar; equipment only when plain
    local function count_inventory()
        local r = st()
        local inv, ctxInv = {}, ctx.deps.inventory
        local ok, most = pcall(ctxInv.max, 0)
        for slot = 1, (ok and tonumber(most)) or 0 do
            local got, item = pcall(ctxInv.get, slot, 0)
            if got and type(item) == 'table' and (item.id or 0) ~= 0 and (item.flags or 0) == 0
                and (R.gear[item.id] == nil or (item.extra ~= nil and not string.find(item.extra, '[^0]'))) then
                inv[item.id] = (inv[item.id] or 0) + (item.count or 0)
            end
        end

        r.invAt = now()
        local same = true
        for id, n in pairs(inv) do
            same = same and r.inv[id] == n
        end
        for id in pairs(r.inv) do
            same = same and inv[id] ~= nil
        end

        if not same then
            r.inv = inv
            changed()
        end
    end

    -- does this server craft out of storage? nil while it has not said
    function M.recipes_ready()
        local S = ctx.state()
        return S.rec ~= nil and S.rec.world ~= nil and S.rec.off == nil
    end

    -- the window shows the recipes (true) or something else: the lists are read again after crafting when they come back
    function M.recipes_view(on)
        local r = st()
        on = on == true
        if r.viewing == on then
            return
        end

        r.viewing = on
        if on then
            R.load()
            count_inventory()
        elseif r.dirty then
            r.dirty = false
            ctx.refresh_info()
        end
    end

    -- (client.lua note_rev) the lists need not be read again while the recipes are shown: remembered instead
    function M.recipes_hold()
        local S = ctx.state()
        if S.rec ~= nil and S.rec.viewing and S.open then
            S.rec.dirty = true
            return true
        end

        return false
    end

    function M.recipes_refresh()
        local S = ctx.state()
        if S.rec ~= nil and S.rec.off == nil then
            S.rec.haveRev, S.rec.retryAt = nil, -1000
            ask_rec()
        end
    end

    -- how many of an item lie in Craft, in the trove and in the inventory
    function M.recipe_stock(id)
        local r = st()
        local h = r.have and r.have[id]
        return h and h[1] or 0, h and h[2] or 0, r.inv[id] or 0
    end

    local function total(id)
        local a, b, i = M.recipe_stock(id)
        return a + b + i
    end

    -- how many of the crystal a craft may use: the normal ones, and the HQ ones when those are gone
    function M.recipe_count(recipe)
        local most = math.huge
        for _, n in ipairs(recipe.need) do
            local have = total(n[1])
            if n.crystal then
                have = have + total(n[1] + R.HQ_STEP)
            end

            most = min(most, floor(have / n[2]))
        end

        return most
    end

    local function has_key(id)
        if id == 0 or ctx.deps.has_key == nil then
            return true
        end

        local ok, yes = pcall(ctx.deps.has_key, id)
        return not ok or yes ~= false
    end

    -- 'now' | 'missing' | 'skill' | 'key' | 'content', and how many can be made
    function M.recipe_verdict(recipe)
        local r = st()
        if r.world == nil then
            return 'missing', 0
        elseif not r.world.tags[recipe.tag] then
            return 'content', 0
        elseif not R.skill_ok(recipe, r.skills) then
            return 'skill', 0
        elseif not has_key(recipe.key) then
            return 'key', 0
        end

        local n = M.recipe_count(recipe)
        return n > 0 and 'now' or 'missing', n
    end

    function M.recipe_info(recipe)
        local r = st()
        local success, hq = R.odds(recipe, r.skills, r.world)
        return { success = success, hq = hq, ups = R.skill_ups(recipe, r.skills, r.world), skills = r.skills, world = r.world }
    end

    function M.recipe_skills()
        return st().skills
    end

    function M.recipes_reading()
        return st().have == nil
    end

    function M.key_name(id)
        local ok, text = pcall(function() return ctx.deps.key_name and ctx.deps.key_name(id) end)
        return ok and type(text) == 'string' and text ~= '' and text or nil
    end

    function M.recipe(id)
        local _, byId = R.load()
        return byId[id]
    end

    -- The list the window shows. o = { craft = 0-7 or nil, desynth, mode = 'now' | 'missing' | 'all', search, sort }
    -- -> { { recipe, verdict, count, name, ups } }, kept until something it was made from changes
    local kept = {}
    function M.recipe_list(o)
        local r = st()
        local key = table.concat({ tostring(r), r.ver, tostring(o.craft), tostring(o.desynth), o.mode, o.sort or 'level', o.search or '' }, '\1')
        if kept.key == key then
            return kept.list
        end

        local all = R.load()
        local words = {}
        for word in string.gmatch(string.lower(o.search or ''), '%S+') do
            words[#words + 1] = word
        end

        local function matches(recipe)
            if #words == 0 then
                return true
            end

            if recipe.text == nil then
                local names = { ctx.name_of(recipe.results[1]), ctx.name_of(recipe.results[2]), ctx.name_of(recipe.results[3]), ctx.name_of(recipe.results[4]) }
                for _, n in ipairs(recipe.need) do
                    names[#names + 1] = ctx.name_of(n[1])
                end

                recipe.text = string.lower(table.concat(names, '\1'))
            end

            for _, word in ipairs(words) do
                if not string.find(recipe.text, word, 1, true) then
                    return false
                end
            end

            return true
        end

        local list = {}
        for _, recipe in ipairs(all) do
            local mine = recipe.desynth == (o.desynth == true)
            if mine and o.craft ~= nil then
                mine = false
                for _, e in ipairs(recipe.skills) do
                    mine = mine or e[1] == o.craft
                end
            end

            if mine then
                local verdict, count = M.recipe_verdict(recipe)
                if verdict ~= 'content' and (o.mode == 'all' or o.mode == verdict) and matches(recipe) then
                    list[#list + 1] = { recipe = recipe, verdict = verdict, count = count, name = ctx.name_of(recipe.results[1]), ups = R.skill_ups(recipe, r.skills, r.world) }
                end
            end
        end

        table.sort(list, function(a, b)
            if o.sort ~= 'name' and a.recipe.level ~= b.recipe.level then
                if o.sort == 'level_up' then
                    return a.recipe.level < b.recipe.level
                end

                return a.recipe.level > b.recipe.level
            elseif a.name ~= b.name then
                return a.name < b.name
            end

            return a.recipe.id < b.recipe.id
        end)
        kept = { key = key, list = list }
        return list
    end

    -- ------------------------------------------------------------ a run of crafts
    local function log(text, level)
        local r = st()
        r.log[#r.log + 1] = { text = text, level = level or 'muted' }
        if #r.log > R.LOG_MAX then
            table.remove(r.log, 1)
        end
    end

    function M.craft_log()
        return st().log
    end

    function M.clear_craft_log()
        local r = st()
        if r.run == nil then
            r.log = {}
        end
    end

    local function finish(why, level)
        local r = st()
        local run = r.run
        if run == nil then
            return
        end

        r.run = nil
        local text = string.format('Done: %d of %d crafts, made %d%s, broke %d.', run.done, run.n, run.pieces, run.place and ' (in ' .. run.place .. ')' or '', run.broke)
        if why then
            log(why, level or 'warn')
            text = why .. ' ' .. text
        end

        ctx.say(text, why and (level or 'warn') or 'ok')
    end

    -- nil = a run may start, else why not
    function M.craft_blocked(recipe, n)
        local r, S = st()
        if S.char == nil or S.avail ~= nil then
            return 'Your trove cannot be used now.'
        elseif r.world == nil or r.have == nil or S.info == nil then
            return 'Waiting for the server...'
        elseif P.LOCKS[S.info.locked] then
            return P.message(S.info.locked)
        elseif r.run ~= nil then
            return 'A craft is under way.'
        end

        local verdict, count = M.recipe_verdict(recipe)
        if verdict == 'now' then
            return (n or 1) > count and string.format('Your materials are enough for %d.', count) or nil
        end

        return verdict == 'missing' and 'Materials are missing.' or P.message(verdict)
    end

    -- put: the result goes into storage; stopCap: stop when the recipe can raise no skill any more
    function M.craft_start(recipe, n, put, stopCap)
        n = min(R.MAX_RUN, floor(tonumber(n) or 0))
        if n < 1 then
            return false
        end

        count_inventory()
        local why = M.craft_blocked(recipe, n)
        if why ~= nil then
            ctx.say(why, 'bad')
            return false
        end

        local r, t = st(), now()
        r.log = {}
        r.run = { recipe = recipe, n = n, done = 0, made = 0, broke = 0, pieces = 0, hq = 0, put = put == true, stopCap = stopCap == true, tries = 0, reqid = nil,
                  from = t, nextAt = max(t + r.world.seconds, r.nextAt or t) }
        ctx.say('', 'muted')
        return true
    end

    function M.craft_run()
        local r = st()
        local run = r.run
        if run == nil then
            return nil
        end

        local span = max(1, run.nextAt - run.from)
        return run, max(0, min(1, (now() - run.from) / span)), max(0, run.nextAt - now())
    end

    -- nothing more is sent; a craft that has been asked for is still waited for
    function M.craft_stop()
        local run = st().run
        if run == nil then
            return
        end

        if run.asked or run.reqid ~= nil then
            run.stop = true
        else
            finish('Stopped.', 'warn')
        end
    end

    local function names_of(ids)
        local out, at = {}, {}
        for _, id in ipairs(ids) do
            if at[id] == nil then
                at[id] = #out + 1
                out[at[id]] = { id, 0 }
            end

            out[at[id]][2] = out[at[id]][2] + 1
        end

        for i, one in ipairs(out) do
            out[i] = ctx.name_of(one[1]) .. (one[2] > 1 and ' x' .. one[2] or '')
        end

        return table.concat(out, ', ')
    end

    local PLACE = { c = 'Craft', t = 'Trove', i = 'your inventory' }
    local function made(a)
        local r, S = st()
        local run = r.run
        r.skills.skill, r.skills.rank = a.skills.skill, a.skills.rank
        -- what the server said it used and made, when nothing else happened in between; else everything is read again
        if r.have ~= nil and not a.replay and not r.asking and r.haveRev ~= nil and a.rev == r.haveRev + 1 then
            local function add(id, place, qty)
                local h = r.have[id] or { 0, 0 }
                h[place] = max(0, h[place] + qty)
                r.have[id] = h
            end

            for _, u in ipairs(a.used) do
                if u.from ~= 'i' then
                    add(u.item, u.from == 'c' and 1 or 2, -u.qty)
                end
            end

            if a.at == 'c' or a.at == 't' then
                add(a.item, a.at == 'c' and 1 or 2, a.qty)
            end

            r.haveRev = a.rev
        end

        if S.info ~= nil then
            S.info.rev = max(S.info.rev or 0, a.rev)
        end

        if S.open and not r.viewing then
            ctx.refresh_info() -- (a list is shown: it follows)
        else
            r.dirty = true -- (read again when a list is shown; a closed window asks by itself when it opens)
        end

        local ups = {}
        for _, up in ipairs(a.ups) do
            ups[#ups + 1] = string.format('%s %s%.1f', R.CRAFTS[up[1]], up[2] < 0 and '-' or '+', math.abs(up[2]) / 10)
        end

        local tail = #ups > 0 and '  ' .. table.concat(ups, ', ') or ''
        run.done, run.tries, run.reqid, run.hold = run.done + 1, 0, nil, nil
        if a.out == 'fail' then
            run.broke = run.broke + 1
            log('Broke. ' .. (#a.lost > 0 and 'Lost ' .. names_of(a.lost) .. '.' or 'Only the crystal was lost.') .. tail, 'bad')
        else
            run.made, run.pieces, run.place = run.made + 1, run.pieces + a.qty, PLACE[a.at]
            if a.out ~= 'nq' then
                run.hq = run.hq + 1
            end

            log(string.format('%s%s x%d, in %s.%s', a.out ~= 'nq' and 'High quality: ' or 'Made ', ctx.name_of(a.item), a.qty, PLACE[a.at] or 'storage', tail), a.out ~= 'nq' and 'warn' or 'ok')
        end

        run.from, run.nextAt = now(), now() + max(r.world.seconds, a.wait)
        r.nextAt = now() + a.wait
        r.invAt = -1000 -- (the game shows the inventory's change in a moment)
        changed()
        if run.stop then
            finish('Stopped.', 'warn')
        elseif run.done >= run.n then
            finish(nil)
        end
    end

    local function again(seconds, hold)
        local run = st().run
        run.from, run.nextAt, run.hold = now(), now() + seconds, hold
    end

    local function lost_answer()
        local run = st().run
        run.tries = run.tries + 1
        if run.tries > R.TRIES then
            st().haveRev = nil
            finish('The server did not say what became of the last craft. The lists show what you have.', 'bad')
            return
        end

        again(5, 'No clear answer from the server. Asking again...')
    end

    local function step()
        local r = st()
        local run = r.run
        if run.reqid == nil then
            -- (a craft whose answer is missing is asked for again before anything is decided)
            count_inventory()
            if run.stopCap and not R.skill_ups(run.recipe, r.skills, r.world) then
                finish('It gives no more skill-ups.', 'warn')
                return
            elseif r.have ~= nil and r.haveRev ~= nil and M.recipe_count(run.recipe) < 1 then
                finish(R.MESSAGES.materials, 'warn')
                return
            end

            run.reqid = ctx.new_reqid()
        end

        run.asked = true
        ctx.enqueue('synth', { run.reqid, run.recipe.id, run.put and 1 or 0 }, 'craft', function(a)
            local cur = st()
            if cur ~= r or r.run ~= run then
                return
            end

            run.asked = false
            if a.ok and (a.reqid ~= run.reqid or a.recipe ~= run.recipe.id) then
                lost_answer()
            elseif a.ok then
                made(a)
            elseif a.code == 'epoch' then
                ctx.scope_lost()
                again(WAITS.epoch, 'Waiting for the server...')
            elseif WAITS[a.code] then
                run.reqid = nil -- (refused: nothing happened, and the next one is a new request)
                if run.stop then
                    finish('Stopped.', 'warn')
                else
                    again(WAITS[a.code], a.code ~= 'wait' and P.message(a.code) .. ' It goes on by itself.' or nil)
                end
            elseif AGAIN[a.code] then
                lost_answer()
            else
                r.haveRev = nil
                finish(P.message(a.code), 'bad')
            end
        end, function()
            if st() == r and r.run == run then
                run.asked = false
                lost_answer()
            end
        end)
    end

    function M.recipes_tick()
        local S = ctx.state()
        if S.char == nil or S.avail ~= nil or S.info == nil or not S.scopeFresh or S.paused then
            return
        end

        local t = now()
        if S.rec == nil or S.rec.world == nil then
            -- asked once the server has said that it has a craft storage, when nothing else waits
            if S.open and S.craft ~= nil and S.pending == nil and S.cur == nil and #S.queue == 0 then
                local r = st()
                if not r.asked and r.off == nil and t >= r.retryAt then
                    ask_rec()
                end
            end

            return
        end

        local r = S.rec
        if (r.viewing and S.open) or r.run ~= nil then
            if t - r.invAt >= 1 then
                count_inventory()
            end

            -- (0.9.0) food, guild support and gear change the odds shown: read again now and then while recipes are shown
            if t - (r.readAt or t) >= R.SKILLS_EVERY and r.off == nil and t >= r.retryAt and S.pending == nil and S.cur == nil and #S.queue == 0 and (r.run == nil or not r.run.asked) then
                r.readAt = t
                ask_rec()
            end

            if not r.asking and t >= r.retryAt and (r.have == nil or r.haveRev == nil or (S.info.rev or 0) > r.haveRev) then
                ask_have()
            end
        end

        if r.run ~= nil and not r.run.asked and t >= r.run.nextAt then
            step()
        end
    end
end

return R
