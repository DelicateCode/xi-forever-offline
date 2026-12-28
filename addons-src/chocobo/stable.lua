-- A snapshot is complete only after the footer and all food and trainer rows arrive.
-- Drawing, timeouts and retries never repeat a care command or change a stat.
local M = {}
local fields = {
    'now', 'enabled', 'created', 'stage', 'day', 'dayLength', 'location', 'firstName', 'lastName', 'color',
    'sex', 'strength', 'endurance', 'discernment', 'receptivity', 'affection', 'energy', 'hunger',
    'conditions', 'ability1', 'ability2', 'carePlan', 'lockedPlan', 'personality',
}
local function uint(s)
    return s and #s <= 10 and s:match('^%d+$') and tonumber(s) or nil
end

local basic = { watch=true, walk=true, report=true, plan=true, feed=true }
local replayable = { walk=true, feed=true, special=true, force=true, meal=true, forcemeal=true, buy=true }
local query = { show=true, shop=true }
local function header(row, id)
    if #row ~= #fields + 4 or not uint(row[3]) or row[#row] ~= id then return nil end
    local b = { token = row[3], foods = {}, extra = {}, count = 0 }
    for i, name in ipairs(fields) do
        local s = row[i + 3]
        if name == 'firstName' or name == 'lastName' then
            b[name] = s
        else
            b[name] = uint(s)
            if not b[name] then return nil end
        end
    end
    if b.enabled > 1 or b.stage > 7 or b.color > 4 or (b.stage > 0 and b.dayLength == 0) then return nil end
    return b
end

local function prefix(line)
    -- Read the original message even if a chat replacement has already hidden it.
    -- Also accept the timestamp add-on's decorated version, never player chat.
    local s = tostring(line or ''):gsub('[\30\31].', ''):gsub('%z', ''):gsub('^%s+', ''):gsub('%s+$', '')
    return (s:gsub('^%[[%d:%.%s]+[AaPp]?[Mm]?%]%s*', ''))
end

function M.new(send, supplies)
    local s = { open = {false}, ready = 0, now = 0, retry = 0, recent = {}, tab = 'Care', supplies = supplies }
    local seq = os.time() % 999999999

    function s.reset(who, delay)
        s.page, s.choose = 'Stable', nil
        s.shopping, s.group = false, 1
        s.who, s.bird, s.pending, s.message, s.motion = who, nil, nil, nil, nil
        s.tab, s.edit, s.confirm, s.recent, s.unconfirmed = 'Care', nil, nil, {}, false
        s.ready, s.active, s.retry, s.fresh = s.now + (delay or 0), false, 0, false
    end

    function s.refresh()
        s.choose = nil
        s.fresh, s.active, s.retry, s.edit, s.confirm = false, false, 0, nil, nil
    end

    function s.available()
        return s.who and s.open[1] and not s.pending and s.now >= s.ready and s.now >= (s.zoneUntil or 0)
    end

    local function notice(message, success, visit)
        s.message, s.success = message, success
        local entry = { text = message, ok = success }
        if success and visit and replayable[visit.kind] and s.motion then
            -- A successful handkerchief search gets the quest clip, even
            -- though the request was a walk. Keep the exact acknowledged pose.
            entry.action, entry.stage = s.motion.kind, s.bird.stage
            entry.clip = s.motion
        end
        table.insert(s.recent, 1, entry)
        if #s.recent > 6 then table.remove(s.recent) end
    end

    -- Replay only the art of a confirmed visit, without sending another command.
    function s.replay(entry)
        if s.pending or not s.open[1] or not s.bird or not entry.clip or entry.stage ~= s.bird.stage then return end
        local clip = entry.clip
        s.motion = { kind=clip.kind, at=s.now, arg=clip.arg, oldColor=clip.oldColor,
            partnerColor=clip.partnerColor, oldStage=clip.oldStage, oldTraits=clip.oldTraits }
        s.scrollTop = true
    end

    local function start(kind, arg, slot, days)
        seq = seq % 999999999 + 1
        local id = tostring(seq)
        local command
        if query[kind] then
            command = kind .. ' ' .. id
        else
            command = string.format('%s %s %d %d %d %s', kind, s.bird.token, arg, slot, days, id)
        end
        local choice = s.choose
        local old = s.bird and s.bird.extra
        local oldQuest = old and old.quest and old.quest[1]
        local oldChick = old and old.chick and old.chick[1]
        s.pending = {
            id = id, kind = kind, arg = arg, at = s.now,
            oldColor = choice and choice.sire and choice.sire.b or (s.bird and s.bird.color),
            partnerColor = choice and choice.dam and choice.dam.b,
            oldStage = s.bird and s.bird.stage,
            oldTraits = old and old.progress and old.progress[1].a,
            searching = oldQuest and oldQuest.a == 2,
            reunited = oldChick and oldChick.c == 1,
        }
        s.choose = nil
        s.active, s.fresh, s.ready, s.edit, s.confirm = true, false, s.now + 1.1, nil, nil
        if not pcall(send, '/say !xistable ' .. command) then
            s.pending = nil
            notice('Could not contact your stable. Refresh before trying again.', false)
        end
    end

    function s.visit(kind, arg, slot, days)
        if not s.available() or not s.fresh or not s.bird or s.bird.enabled ~= 1 then return end
        if basic[kind] then
            if s.bird.stage == 0 then return end
        else
            local guard = s.bird.extra.guard and s.bird.extra.guard[1]
            if not guard or guard.a == 0 then return end
            if kind == 'buy' and not supplies.confirmed(s, arg, slot) then
                s.refresh()
                return
            end
            -- Three exact item keys identify a date. All other trainer actions
            -- send the server's snapshot guard in the last field.
            if kind ~= 'date' then days = guard.a end
        end
        start(kind, arg or 0, slot or 0, days or 0)
    end

    function s.tick(t, who)
        s.now = t
        if s.who ~= who then s.reset(who) end
        if s.pending and t - s.pending.at > 5 then
            local show = query[s.pending.kind]
            s.pending = nil
            if not show then
                s.unconfirmed = true
                notice('The visit was not confirmed. Check the refreshed stable and inventory before trying again.', false)
                s.active = false
            elseif s.retry == 0 then
                s.active, s.retry = false, 1
            else
                notice('The stable has not answered. Check that the server has the Chocobo Raising update.', false)
            end
        end
        if not s.open[1] then
            s.active, s.confirm, s.edit = false, nil, nil
            return
        end
        if not s.available() then return end
        -- Sync care from the trainer or paired phone while the window is open.
        -- Never replace the selection during a confirmation or schedule edit.
        local age = s.bird and (t - s.bird.at) or 0
        if not s.active or (s.fresh and (age >= 240 or (age >= 45 and not (s.confirm or s.edit or s.choose)))) then
            start(s.shopping and 'shop' or 'show')
        end
    end

    function s.receive(line)
        local text = prefix(line)
        if text:sub(1, 5) ~= 'xist|' then return false end
        local row = {}
        for cell in (text .. '|'):gmatch('(.-)|') do row[#row + 1] = cell end
        local verb, p = row[2], s.pending
        if verb ~= 's' and verb ~= 'f' and verb ~= 'x' and verb ~= 'e' and verb ~= 'err' then return false end
        if not p then return true end
        if verb == 'err' then
            if row[3] == p.id and row[4] then
                s.pending = nil
                notice(row[4], false)
            end
        elseif verb == 's' then
            if row[#row] == p.id then p.bird = header(row, p.id) end
        elseif p.bird and row[3] == p.bird.token then
            local b = p.bird
            if verb == 'f' then
                local id, n = uint(row[4]), uint(row[5])
                if #row ~= 6 or not id or id <= 0 or id > 65535 or not n or n == 0 or #b.foods >= 80 then
                    p.bird = nil
                    return true
                end
                for _, f in ipairs(b.foods) do
                    if f.id == id then p.bird = nil return true end
                end
                b.foods[#b.foods + 1] = { id = id, count = n, name = row[6] }
            elseif verb == 'x' then
                local key, a, second, c = row[4], uint(row[5]), uint(row[6]), uint(row[7])
                if #row ~= 8 or not key:match('^[a-z]+$') or not a or not second or not c or
                    math.max(a, second, c) > 2147483647 or b.count >= 256 or
                    (key == 'guard' and b.extra.guard) then
                    p.bird = nil
                    return true
                end
                b.extra[key] = b.extra[key] or {}
                table.insert(b.extra[key], { a = a, b = second, c = c, label = row[8] })
                b.count = b.count + 1
            else
                local status = uint(row[5])
                if #row ~= 6 or uint(row[4]) ~= #b.foods + b.count or not status or status > 2 then return true end
                if (query[p.kind] and status == 1) or (not query[p.kind] and status == 2) then return true end
                if s.bird and b.created ~= s.bird.created then
                    s.tab, s.motion, s.recent, s.message = 'Care', nil, {}, nil
                    s.page = 'Stable'
                    s.shopping, s.group = false, 1
                end
                if s.bird and b.stage ~= s.bird.stage then s.motion = nil end
                table.sort(b.foods, function(a, z) return a.name < z.name end)
                -- General stable requests never authorize a purchase. Only a
                -- complete shop or buy reply carries the next set of prices.
                if (p.kind == 'shop' and status == 2) or p.kind == 'buy' then
                    b.stock = supplies.catalog(b)
                end
                b.at = s.now
                s.pending, s.bird, s.retry, s.fresh = nil, b, 0, true
                if status ~= 2 then
                    s.unconfirmed = false
                    if status == 1 then
                        local quest = b.extra.quest and b.extra.quest[1]
                        local found = p.kind == 'walk' and p.searching and quest and quest.a == 3
                        s.motion = { kind = found and 'quest' or p.kind, at = s.now,
                            arg = p.kind == 'finish' and p.reunited and 1 or p.arg, oldColor = p.oldColor,
                            partnerColor = p.partnerColor, oldStage = p.oldStage, oldTraits = p.oldTraits }
                        s.scrollTop = true
                    end
                    notice(row[6], status == 1, p)
                elseif not s.success and not s.unconfirmed then
                    s.message = nil
                end
            end
        end
        return true
    end
    return s
end

return M
