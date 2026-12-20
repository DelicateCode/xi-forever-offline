-- XITrove addon: the craft storage and the drop choice (0.7.0). protocol.lua's requests and answers, then client.lua and
-- ui.lua together against a scripted stand-in for a server that has a trove and a craft storage (no game, no real server).
-- The real server side is tested in the server repository (scripts/tests/modules/xitrove_craft.lua).
local here = (arg and arg[0] or ''):match('^(.*)[/\\]') or '.'
local ADDON = os.getenv('XITROVE_ADDON_DIR') or (here .. '/../../addons-src/XITrove')
local P = dofile(ADDON .. '/protocol.lua')
local Client = dofile(ADDON .. '/client.lua')
local Xifo = dofile(ADDON .. '/xifo_ui.lua')
local Theme = dofile(ADDON .. '/theme.lua')
local View = dofile(ADDON .. '/view.lua')
local UI = dofile(ADDON .. '/ui.lua')
local LIST = dofile(ADDON .. '/craftlist.lua')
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

local EXTRA = string.rep('00', 24)
local FIRE, COPPER, POTION, THREAD = 4096, 640, 4116, 816 -- (Fire Crystal, Copper Ore, Hi-Potion, Silk Thread)

local function lines(...)
    local out = {}
    for _, text in ipairs({ ... }) do
        local f = P.split(text, '|')
        out[#out + 1] = { kind = table.remove(f, 1), fields = f }
    end

    return out
end

---------------------------------------------------------------------------------------------------------------------
section('protocol')
do
    local function wire(op, args, bag)
        local o, a = P.wire(op, args, bag)
        return o .. ' ' .. table.concat(a or {}, ' ')
    end

    check(wire('rows', { 0, 200 }, 200) == 'brows 200 0 200', 'rows: ' .. wire('rows', { 0, 200 }, 200))
    check(wire('putm', { 'mA', 0, '1x640x12' }, 200) == 'cputm mA 0 1x640x12' and wire('putm', { 'mA', 0, '1x640x12' }, 0) == 'putm mA 0 1x640x12', 'putm')
    check(wire('takem', { 'mA', 640, '640x12' }, 200) == 'ctakem mA 640 640x12', 'takem')
    check(wire('list', { 'x1', 640, 640, 5, 1, 0 }, 200) == 'list x1 640 640 5 1 0 200' and wire('list', { 'x1', 7, 640, 5, 1, 0 }, 0) == 'list x1 7 640 5 1 0'
        and P.place_of('list', 200) == 200 and P.place_of('list', 0) == 0 and P.place_of('list', 3) == 0, 'list')
    check(wire('fill', { 'x1' }, 0) == 'cfill x1' and wire('fill', { 'x1' }, 200) == 'cfill x1', 'fill')
    check(P.place_of('putm', 200) == 200 and P.place_of('putm', 3) == 0 and P.place_of('put', 3) == 3 and P.place_of('info', 200) == 0, 'place_of')
    check(P.isPlace(200) and not P.isBag(200) and P.isPlace(0) and not P.isPlace(50), 'isPlace')
    check(Client.isPlace(200) and not Client.isPlace(199), 'client isPlace')
    for _, op in ipairs({ 'cputm', 'ctakem', 'cfill' }) do
        check(P.body('abcd1', op, { 'x1' }, nil) == nil, op .. ' is never sent without a scope')
    end

    local r = P.decode('craft', lines('craft|12|5'))
    check(r and r.rows == 12 and r.drops == 5 and P.decode('drops', lines('craft|12|5')).drops == 5, 'craft')
    check(P.decode('craft', lines('craft|12|8')) == nil and P.decode('craft', lines('craft|12')) == nil, 'craft: not an answer')
    check(P.decode('craft', lines('err|badreq|-')).code == 'badreq', 'an older server')
    r = P.decode('fill', lines('cfill|x1|3|2|40|7|9|0'))
    check(r and r.freed == 3 and r.items == 2 and r.qty == 40 and r.left == 7 and r.rev == 9 and r.replay == false, 'fill')
    check(P.decode('fill', lines('cfill|x1|3|4|40|7|9|0')) == nil and P.decode('fill', lines('cfill|x1|0|0|0|7|9|0')) == nil, 'fill: not an answer')
    check(P.message('notcraft') ~= P.message('zzz') and P.message('nocraft') ~= P.message('zzz'), 'the refusals have their own words')
    local words = 0
    for i = 1, 12 do
        words = words + #string.format(' %dx65534x99', 80)
    end
    check(words > 0, 'words')
end

section('the craft list')
do
    local n, worst = 0, 0
    for id, mask in pairs(LIST) do
        n = n + 1
        worst = math.max(worst, mask)
        check(type(id) == 'number' and id > 0 and id < 65535 and mask >= 0, 'entry ' .. tostring(id))
    end

    check(n > 1000 and worst < 512, 'materials ' .. n .. ', highest mask ' .. worst)
    check(LIST[FIRE] % 2 == 1 and LIST[COPPER] ~= nil and LIST[COPPER] % 2 == 0 and LIST[THREAD] ~= nil and LIST[POTION] == nil, 'a crystal, an ore, a thread, a potion')
    check(LIST[3505] and math.floor(LIST[3505] / 2) % 2 == 1, 'Gargouille Arrowheads under Woodworking')
    local seen = {}
    for _, one in ipairs(UI.CRAFTS) do
        check(not seen[one.key] and (one.key == 'all' or one.bit ~= nil), 'craft tab ' .. one.key)
        seen[one.key] = true
        local some = one.bit == nil
        for _, mask in pairs(LIST) do
            some = some or math.floor(mask / one.bit) % 2 == 1
        end

        check(some, 'no material under ' .. one.name)
    end
end

---------------------------------------------------------------------------------------------------------------------
-- a server with a trove (rows) and a craft storage (item id -> total)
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
    local sv = { inv = {}, trove = {}, craft = {}, nextRow = 1, rev = 1, log = {}, applied = 0, drops = 0, hasCraft = true, bagsField = 0,
                 scope = '00000000000000a1', seen = {} }

    function sv.store(itemId, qty)
        sv.trove[sv.nextRow] = { itemId = itemId, qty = qty }
        sv.nextRow = sv.nextRow + 1
        return sv.nextRow - 1
    end

    local function count(t)
        local n = 0
        for _ in pairs(t) do
            n = n + 1
        end

        return n
    end

    -- one stack; -> the answer's fields, or nil and a code
    local function one(op, craft, reqid, a, itemId, qty)
        local old = sv.log[reqid]
        if old then
            return old, nil, 1
        end

        local row, slot, left
        if op == 'put' then
            local s = sv.inv[a]
            if s == nil or s.id ~= itemId or s.count < qty then
                return nil, 'stale'
            elseif craft and LIST[itemId] == nil then
                return nil, 'notcraft'
            end

            slot, left = a, s.count - qty
            s.count = left
            if left == 0 then
                sv.inv[a] = nil
            end

            if craft then
                sv.craft[itemId], row = (sv.craft[itemId] or 0) + qty, itemId
            else
                row = sv.store(itemId, qty)
            end
        else
            local have = craft and sv.craft[a] or (sv.trove[a] and sv.trove[a].qty)
            if have == nil then
                return nil, 'gone'
            elseif qty > have then
                return nil, 'qty'
            elseif qty > 12 then
                return nil, 'stack'
            end

            for i = 1, 30 do
                slot = slot or (sv.inv[i] == nil and i or nil)
            end
            if slot == nil then
                return nil, 'invfull'
            end

            row, left = a, have - qty
            sv.inv[slot] = { id = itemId, count = qty }
            if craft then
                sv.craft[a] = left > 0 and left or nil
            elseif left > 0 then
                sv.trove[a].qty = left
            else
                sv.trove[a] = nil
            end
        end

        sv.rev, sv.applied = sv.rev + 1, sv.applied + 1
        sv.log[reqid] = { op = (craft and 'b' or '') .. op, row = row, slot = slot, qty = qty, left = left, rev = sv.rev }
        return sv.log[reqid], nil, 0
    end

    function sv.answer(body)
        local w = P.split(body, ' ')
        local tag, op = w[2], w[3]
        sv.seen[op] = (sv.seen[op] or 0) + 1
        local out = {}
        local function line(text)
            out[#out + 1] = 'XT1|' .. tag .. '|' .. (#out + 1) .. '|' .. text
        end

        local function finish()
            out[#out + 1] = 'XT1|' .. tag .. '|end|' .. #out
            return out
        end

        local function okLine(r, reqid, replay)
            return string.format('ok|%s|%s|%d|%d|%d|%d|%d|%d', r.op, reqid, r.row, r.slot, r.qty, r.left, r.rev, replay)
        end

        if P.SCOPED[op] then
            table.remove(w, 4)
        end

        local craftOp = op == 'craft' or op == 'drops' or op == 'cfill' or op == 'cputm' or op == 'ctakem'
        if (craftOp and not sv.hasCraft) or ((op == 'brows' or op == 'bitem' or op == 'bput' or op == 'btake') and w[(op == 'brows' or op == 'bitem') and 4 or 5] ~= '200') then
            line('err|badreq|-')
            return finish()
        end

        if op == 'info' then
            line(string.format('info|%d|1000|%d|1|-|-|20|%s|%d', count(sv.trove), sv.rev, sv.scope, sv.bagsField))
        elseif op == 'craft' or op == 'drops' then
            if op == 'drops' then
                sv.drops = tonumber(w[4])
            end

            line(string.format('craft|%d|%d', count(sv.craft), sv.drops))
        elseif op == 'rows' or op == 'brows' then
            local t, at = {}, op == 'rows' and 4 or 5
            for id, r in pairs(op == 'rows' and sv.trove or sv.craft) do
                if id > tonumber(w[at]) then
                    t[#t + 1] = { id, op == 'rows' and r.itemId or id, op == 'rows' and r.qty or r }
                end
            end

            table.sort(t, function(a, b) return a[1] < b[1] end)
            local previous = tonumber(w[at])
            for _, r in ipairs(t) do
                line('rs|' .. b36(r[1] - previous) .. ',' .. b36(r[2]) .. ',' .. b36(r[3]))
                previous = r[1]
            end

            line(string.format('rp|%d|0|%d|%d|%d', #t, sv.rev, tonumber(w[at]), previous))
        elseif op == 'put' or op == 'take' or op == 'bput' or op == 'btake' then
            local craft = op == 'bput' or op == 'btake'
            local at = craft and 6 or 5
            local r, code, replay = one((op == 'put' or op == 'bput') and 'put' or 'take', craft, w[4], tonumber(w[at]), tonumber(w[at + 1]), tonumber(w[at + 2]))
            line(r and okLine(r, w[4], replay) or ('err|' .. code .. '|-'))
        elseif op == 'putm' or op == 'cputm' or op == 'takem' or op == 'ctakem' then
            local craft, put, done = op == 'cputm' or op == 'ctakem', op == 'putm' or op == 'cputm', 0
            for i = 6, #w do
                local f = P.split(w[i], 'x')
                local id = w[4] .. '-' .. (i - 5)
                local r, code, replay = one(put and 'put' or 'take', craft, id, tonumber(f[1]), put and tonumber(f[2]) or tonumber(w[5]), tonumber(f[#f]))
                if r == nil then
                    line(string.format('mstop|%d|%s|-', i - 5, code))
                    break
                end

                line(okLine(r, id, replay))
                done = done + 1
            end

            line(string.format('mdone|%d|%d', done, #w - 5))
        elseif op == 'cfill' then
            local stacks, kinds, qty = 0, {}, 0
            for id, r in pairs(sv.trove) do
                if LIST[r.itemId] ~= nil then
                    stacks, qty, kinds[r.itemId] = stacks + 1, qty + r.qty, true
                    sv.craft[r.itemId] = (sv.craft[r.itemId] or 0) + r.qty
                    sv.trove[id] = nil
                end
            end

            if stacks == 0 then
                line('err|nothing|-')
            else
                sv.rev, sv.applied = sv.rev + 1, sv.applied + 1
                sv.log[w[4]] = { op = 'bmove', row = 0, slot = 0, qty = qty, left = count(sv.trove), rev = sv.rev }
                line(string.format('cfill|%s|%d|%d|%d|%d|%d|0', w[4], stacks, count(kinds), qty, count(sv.trove), sv.rev))
            end
        elseif op == 'aprice' then
            local p = (sv.prices or {})[tonumber(w[4])] or { 0, 0 }
            line(string.format('aprice|%s|%d|%d|%d|%d', w[4], p[1], p[2], p.size or 12, p.no and 0 or 1))
        elseif op == 'list' then
            -- (reqid row item qty p1 ps [200], the scope taken off)
            local craft, a, itemId, qty, p1, ps = w[10] == '200', tonumber(w[5]), tonumber(w[6]), tonumber(w[7]), tonumber(w[8]), tonumber(w[9])
            local old = sv.log[w[4]]
            local have = craft and sv.craft[a] or (not craft and sv.trove[a] and sv.trove[a].qty) or nil
            local size = ((sv.prices or {})[itemId] or {}).size or 12
            local stacks = (size > 1 and ps > 0) and math.floor(qty / size) or 0
            local singles = qty - stacks * size
            if old then
                line(okLine(old, w[4], 1))
                line('listed|' .. old.stacks .. '|' .. old.singles)
            elseif have == nil then
                line('err|gone|-')
            elseif qty > have or (not craft and qty ~= have) then
                line('err|qty|-')
            elseif not craft and sv.trove[a].own then
                line('err|noauction|-')
            elseif singles > 0 and p1 == 0 then
                line('err|price|-')
            elseif stacks + singles > 99 then
                line('err|toomany|-')
            else
                if craft then
                    sv.craft[a] = have > qty and have - qty or nil
                else
                    sv.trove[a] = nil
                end

                sv.rev, sv.applied, sv.gil = sv.rev + 1, sv.applied + 1, (sv.gil or 0) + stacks * ps + singles * p1
                sv.up = sv.up or {}
                sv.up[itemId] = (sv.up[itemId] or 0) + qty
                sv.log[w[4]] = { op = 'list', row = a, slot = 0, qty = qty, left = have - qty, rev = sv.rev, stacks = stacks, singles = singles }
                line(okLine(sv.log[w[4]], w[4], 0))
                line('listed|' .. stacks .. '|' .. singles)
            end
        elseif op == 'stat' then
            local old = sv.log[w[4]]
            line(old and string.format('stat|%s|1|%s|%d|%d|%d|%d|%d', w[4], old.op, old.row, old.slot, old.qty, old.left, old.rev)
                or string.format('stat|%s|0|-|0|0|0|0|0', w[4]))
        elseif op == 'statm' then
            for i = 1, tonumber(w[5]) do
                local id = w[4] .. '-' .. i
                local old = sv.log[id]
                line(old and string.format('stat|%s|1|%s|%d|%d|%d|%d|%d', id, old.op, old.row, old.slot, old.qty, old.left, old.rev)
                    or string.format('stat|%s|0|-|0|0|0|0|0', id))
            end
        else
            line('err|badreq|-')
        end

        return finish()
    end

    return sv
end

local function harness(sv, files)
    local h = { clock = 100, inbox = {}, files = files or {}, seed = 3, wire = {} }
    h.client = Client.new({
        protocol = P,
        now = function() return h.clock end,
        time = function() return 1795000000 + math.floor(h.clock) end,
        random = function(n)
            h.seed = (h.seed * 1103515245 + 12345) % 2147483648
            return (h.seed % n) + 1
        end,
        send = function(line)
            local body = string.match(line, '^/say !trove (.*)$')
            h.wire[#h.wire + 1] = body
            h.inbox[#h.inbox + 1] = 'Tester : !trove ' .. body
            local what = h.drop and h.drop(body) or nil
            if what == 'request' then
                return
            end

            local answer = sv.answer(body)
            for _, l in ipairs(what == 'answer' and {} or answer) do
                h.inbox[#h.inbox + 1] = l
            end
        end,
        input_open = function() return false end,
        character = function() return 'Tester' end,
        engaged = function() return false end,
        inventory = {
            max = function() return 30 end,
            get = function(slot)
                local s = sv.inv[slot]
                return s and { id = s.id, count = s.count, extra = s.extra or EXTRA, flags = s.flags or 0 } or nil
            end,
        },
        store = {
            load = function(char, scope) return h.files[char .. ':' .. tostring(scope)] end,
            has = function() return next(h.files) ~= nil end,
            save = function(char, rec)
                local copy = {}
                for k, v in pairs(rec) do
                    copy[k] = v
                end

                h.files[char .. ':' .. tostring(rec.scope)] = copy
                return true
            end,
            clear = function(char, scope) h.files[char .. ':' .. tostring(scope)] = nil end,
        },
        item_name = function(id) return 'item' .. id end,
        stack_size = function() return 12 end,
        item_flags = function() return 0 end,
        is_material = function(id) return LIST[id] ~= nil end,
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

    function h.settle(limit)
        h.run(1)
        local spent = 0
        while spent < (limit or 60) and (h.client.S.pending ~= nil or h.client.S.batch ~= nil or h.client.busy()) do
            h.run(0.5)
            spent = spent + 0.5
        end
    end

    h.client.set_catalog(true)
    h.client.set_open(true)
    h.settle()
    return h
end

local function total(sv, id)
    local n = sv.craft[id] or 0
    for _, s in pairs(sv.inv) do
        n = n + (s.id == id and s.count or 0)
    end

    for _, r in pairs(sv.trove) do
        n = n + (r.itemId == id and r.qty or 0)
    end

    return n
end

-- what the list shows, as "item=qty" (it must always be what the server has)
local function same_as_server(h, sv)
    local shown, n = h.client.S.cat.rows, 0
    for _, row in ipairs(shown) do
        n = n + 1
        if sv.craft[row.itemId] ~= row.qty or row.id ~= row.itemId then
            return false
        end
    end

    for _ in pairs(sv.craft) do
        n = n - 1
    end

    return n == 0
end

section('client: an older server')
do
    local sv = server()
    sv.hasCraft = false
    local h = harness(sv)
    check(h.client.S.craft == nil and h.client.S.craftOff == 'badreq' and h.client.drops() == nil, 'no craft storage is offered')
    check(h.client.set_bag(200) == false and h.client.S.bag == 0, 'and it cannot be shown')
    h.client.refresh()
    h.settle()
    check(sv.seen.craft == 1, 'asked once: ' .. tostring(sv.seen.craft))
end

section('client: store, take out, several stacks')
do
    local sv = server()
    sv.inv = { [1] = { id = COPPER, count = 12 }, [2] = { id = COPPER, count = 5 }, [3] = { id = POTION, count = 4 }, [4] = { id = FIRE, count = 12 },
               [5] = { id = THREAD, count = 7, extra = string.rep('01', 24) }, [6] = { id = THREAD, count = 3, flags = 25 } }
    local h = harness(sv)
    local c = h.client
    check(c.S.craft ~= nil and c.S.craft.rows == 0 and c.S.bagsOff == 'nobags', 'the craft storage is there, also in a world without squad bags')
    check(c.S.bag == 0, 'the window opens on the ordinary trove')
    check(c.set_bag(200) == true, 'the Craft tab')
    h.settle()
    check(c.S.bag == 200 and c.S.cat.loaded and #c.S.cat.rows == 0, 'read, empty')
    local place, name, used, cap = c.where()
    check(place == 200 and name == 'Craft' and used == 0 and cap == nil, 'where')

    c.select_inventory(3)
    h.settle()
    c.deposit()
    h.settle()
    check(sv.inv[3] ~= nil and c.S.status.text == P.message('notcraft'), 'a potion is refused: ' .. c.S.status.text)
    check(c.S.refused[POTION] == nil, '...and may still go to the trove')

    local verdict, _, plan = c.check_store_everything()
    check(verdict == 'ok' and #plan.slots == 3 and plan.skipped == 2 and plan.total == 29, 'all materials: the plan (' .. tostring(plan and #plan.slots) .. ')')
    c.store_everything()
    c.confirm_store_all()
    h.settle()
    check(sv.craft[COPPER] == 17 and sv.craft[FIRE] == 12 and sv.inv[1] == nil and sv.inv[3].count == 4 and sv.inv[5] ~= nil and sv.inv[6] ~= nil, 'the plain materials went')
    check(sv.seen.cputm == 1 and sv.seen.putm == nil and sv.seen.merge == nil, 'in one request, and nothing is merged')
    check(same_as_server(h, sv) and #c.S.cat.rows == 2 and c.S.craft.rows == 2, 'two stacks of one material are one line')
    check(c.S.info.used == 0, 'the trove uses no slot for them')

    -- one stack, a part of it, more than a stack
    c.select_row(c.S.cat.rows[1])
    check(c.S.sel.itemId == COPPER and c.S.sel.qty == 12 and c.S.sel.count == 17, 'one stack to begin with')
    c.set_quantity(5)
    c.withdraw()
    h.settle()
    check(sv.craft[COPPER] == 12 and total(sv, COPPER) == 17 and same_as_server(h, sv), 'five out')
    sv.craft[COPPER], sv.rev = 100, sv.rev + 1
    c.refresh()
    h.settle()
    local before = total(sv, COPPER)
    c.select_row(c.S.cat.rows[1])
    c.set_quantity(40)
    check(c.S.sel.qty == 40, 'more than one stack can be chosen')
    c.withdraw()
    h.settle()
    check(sv.craft[COPPER] == 60 and total(sv, COPPER) == before and same_as_server(h, sv), 'forty out as four stacks: ' .. tostring(sv.craft[COPPER]))
    c.select_row(c.S.cat.rows[1])
    check(c.check_merge() == 'off' and c.check_sell() == 'ok' and c.check_move(0) == 'off', 'no merging, no move here; the auction house is offered')

    -- all of it, then only as much as there is room for
    c.select_row(c.S.cat.rows[1])
    verdict, _, plan = c.check_withdraw_all()
    check(verdict == 'ok' and #plan.slots == 5 and plan.total == 60, 'all: five stacks')
    c.withdraw_all()
    c.confirm_withdraw_all()
    h.settle()
    check(sv.craft[COPPER] == nil and total(sv, COPPER) == before and same_as_server(h, sv), 'all out')
    sv.craft[FIRE], sv.rev = 5000, sv.rev + 1
    c.refresh()
    h.settle()
    local free = 0
    for i = 1, 30 do
        free = free + (sv.inv[i] == nil and 1 or 0)
    end
    c.select_row(c.S.cat.rows[1])
    c.withdraw_all()
    check(c.S.takeAsk ~= nil and #c.S.takeAsk.slots == free, 'no more stacks than free slots')
    c.confirm_withdraw_all()
    h.settle()
    check(sv.craft[FIRE] == 5000 - free * 12 and same_as_server(h, sv), 'the rest stays')
    c.select_row(c.S.cat.rows[1])
    c.set_quantity(30)
    check(c.withdraw() == false and c.S.status.text == P.message('invfull'), 'a full inventory says so')

    check(c.set_bag(0) == true, 'back to the trove')
    h.settle()
    check(c.S.bag == 0 and #c.S.cat.rows == 0, 'which is unchanged')
end

section('client: picked rows and double deposits')
do
    local sv = server()
    sv.craft = { [COPPER] = 30, [FIRE] = 5 }
    sv.inv = { [1] = { id = COPPER, count = 12 }, [2] = { id = POTION, count = 1 } }
    local h = harness(sv)
    local c = h.client
    c.set_bag(200)
    h.settle()
    c.store_picked({ 1, 2 })
    h.settle()
    check(sv.craft[COPPER] == 42 and sv.inv[2] ~= nil and same_as_server(h, sv), 'picked: the material goes, the potion stays')
    c.withdraw_picked({ COPPER, FIRE })
    h.settle()
    check(next(sv.craft) == nil and total(sv, COPPER) == 42 and total(sv, FIRE) == 5 and same_as_server(h, sv), 'picked rows come out in stacks')
end

section('client: lost answers')
do
    local sv = server()
    sv.craft = { [COPPER] = 40 }
    sv.inv = { [1] = { id = COPPER, count = 12 }, [2] = { id = FIRE, count = 3 } }
    local files = {}
    local h = harness(sv, files)
    local c = h.client
    c.set_bag(200)
    h.settle()
    h.drop = function(body) return string.find(body, ' cputm ', 1, true) and 'answer' or nil end
    c.store_everything()
    c.confirm_store_all()
    h.settle()
    h.drop = nil
    h.settle()
    check(c.S.pending == nil and sv.craft[COPPER] == 52 and sv.craft[FIRE] == 3 and sv.applied == 2 and same_as_server(h, sv), 'a lost answer: asked about, not done twice')
    -- the game closes with a withdrawal from the craft storage under way: the next session still asks about the right place
    h.drop = function(body) return string.find(body, ' btake ', 1, true) and 'answer' or nil end
    c.select_row(c.S.cat.rows[1])
    c.withdraw()
    h.run(1)
    check(next(files) ~= nil, 'the note is written')
    h = harness(sv, files)
    h.settle()
    check(h.client.S.pending == nil and next(files) == nil and sv.craft[COPPER] == 40 and sv.applied == 3, 'settled in the next session')
end

section('client: the trove\'s materials moved over')
do
    local sv = server()
    sv.store(COPPER, 12)
    sv.store(POTION, 3)
    sv.store(COPPER, 9)
    sv.craft = { [COPPER] = 1 }
    local h = harness(sv)
    local c = h.client
    c.set_bag(200)
    h.settle()
    check(c.fill() == true and c.S.fillAsk ~= nil and sv.seen.cfill == nil, 'a question first')
    h.drop = function(body) return string.find(body, ' cfill ', 1, true) and 'answer' or nil end
    c.confirm_fill()
    h.settle()
    check(c.S.pending == nil and sv.craft[COPPER] == 22 and sv.applied == 1 and same_as_server(h, sv), 'moved once, also when the answer is lost')
    h.drop = nil
    c.fill()
    c.confirm_fill()
    h.settle()
    check(c.S.pending == nil and sv.applied == 1 and string.find(c.S.status.text, 'no plain crafting materials', 1, true) ~= nil, 'nothing left: ' .. c.S.status.text)
    sv.store(FIRE, 12)
    c.fill()
    c.confirm_fill()
    h.run(2)
    check(string.find(c.S.status.text, 'Moved 1 stack (12 x one material)', 1, true) ~= nil, 'said: ' .. c.S.status.text)
    h.settle()
    c.set_bag(0)
    h.settle()
    check(#c.S.cat.rows == 1 and c.S.info.used == 1, 'the potion stays in the trove')
end

section('client: several items on the auction house, from the trove')
do
    local sv = server()
    local a, b, pass, odd = sv.store(COPPER, 12), sv.store(COPPER, 5), sv.store(POTION, 1), sv.store(THREAD, 3)
    local own, stays = sv.store(FIRE, 4), sv.store(COPPER, 7)
    sv.trove[own].own = true -- (data of its own, which only the server sees)
    sv.prices = { [COPPER] = { 10, 100 }, [POTION] = { 5, 5, no = true }, [FIRE] = { 3, 30 } }
    local h = harness(sv)
    local c = h.client
    check(c.sell({ a, b, pass, odd, own }) == true and #c.S.sellAsk.rows == 4, 'a line per item')
    check(c.confirm_sell() == false and select(3, c.sell_total()) == 4, 'no yes while prices are on their way')
    h.settle()
    local sale = c.S.sellAsk
    check(#sale.rows == 3 and sale.no[1] == POTION and sv.seen.aprice == 4, 'what it does not take is set aside')
    local ready, gil = c.sell_total()
    check(ready == 2 and gil == 150 + 12, 'two can go, one has no price: ' .. ready .. ' ' .. gil)
    check(c.confirm_sell() == true, 'yes')
    local rowsAsked = sv.seen.rows
    h.settle()
    check(sv.up[COPPER] == 17 and sv.up[THREAD] == nil and sv.up[FIRE] == nil and sv.trove[odd] ~= nil and sv.trove[stays] ~= nil and sv.trove[own] ~= nil, 'only what was picked and priced')
    check(c.S.batch == nil and string.find(c.S.status.text, 'Put up 1 of 2 items (17 pieces); 1 stack stayed', 1, true) ~= nil, 'said: ' .. c.S.status.text)
    check(#c.S.cat.rows == 4 and c.S.info.used == 4 and sv.seen.rows == rowsAsked, 'the list follows without being read again: ' .. tostring(sv.seen.rows))

    -- cancelled and opened again while the first price is under way; then one item left out, then the last
    c.sell({ odd, stays })
    c.cancel_sell()
    check(c.S.sellAsk == nil, 'cancelled')
    c.sell({ odd, stays })
    h.settle()
    check(c.S.sellAsk ~= nil and select(3, c.sell_total()) == 0, 'every price has come')
    c.drop_sell(THREAD)
    check(#c.S.sellAsk.rows == 1, 'left out')
    c.drop_sell(COPPER)
    check(c.S.sellAsk == nil, 'nothing left: closed')
end

section('client: the auction house from the craft storage')
do
    local sv = server()
    sv.craft = { [COPPER] = 250, [FIRE] = 1300, [THREAD] = 5000 }
    sv.prices = { [COPPER] = { 10, 0, size = 1 }, [FIRE] = { 3, 30 }, [THREAD] = { 2, 0 } }
    local h = harness(sv)
    local c = h.client
    c.set_bag(200)
    h.settle()
    check(c.sell({ COPPER, FIRE, THREAD }) == true, 'asked')
    h.settle()
    local line = {}
    for _, one in ipairs(c.S.sellAsk.rows) do
        line[one.itemId] = one
    end
    check(line[COPPER].want == 250 and c.sell_ready(line[COPPER]) and c.sell_ready(line[FIRE]), 'all of it to begin with')
    local ok, why = c.sell_ready(line[THREAD])
    check(not ok and string.find(why, '5000 listings', 1, true) ~= nil, 'far too many listings: ' .. tostring(why))
    c.set_sell(THREAD, 'want', 6000)
    check(line[THREAD].want == 5000, 'no more than there is')
    c.set_sell(THREAD, 'want', 0)
    check(select(2, c.sell_ready(line[THREAD])) == 'Nothing to sell', 'none of it')
    c.set_sell(FIRE, 'want', 1250) -- 104 stacks and 2
    -- one answer is lost on the way
    local lost = 0
    h.drop = function(body)
        if string.find(body, ' list ', 1, true) and lost == 0 then
            lost = 1
            return 'answer'
        end
    end
    check(c.confirm_sell() == true, 'yes')
    h.settle(120)
    check(lost == 1 and sv.up[COPPER] == 250 and sv.craft[COPPER] == nil and sv.up[FIRE] == 1250 and sv.craft[FIRE] == 50 and sv.craft[THREAD] == 5000, 'exactly what was chosen')
    check(sv.applied == 5 and sv.gil == 2500 + 104 * 30 + 2 * 3, 'five requests (100 ore at most 99 at a time), the gil as shown: ' .. sv.applied .. ' ' .. sv.gil)
    check(string.find(c.S.status.text, 'Put up 2 of 2 items (1500 pieces)', 1, true) ~= nil and same_as_server(h, sv), 'said: ' .. c.S.status.text)

    -- stopped on the way: what went is said, the rest stays
    c.sell({ THREAD })
    h.settle()
    c.set_sell(THREAD, 'want', 500)
    c.confirm_sell()
    h.run(1)
    c.stop_batch()
    h.settle()
    check(sv.craft[THREAD] < 5000 and sv.craft[THREAD] > 4500 and sv.craft[THREAD] + sv.up[THREAD] == 5000 and same_as_server(h, sv), 'stopped: ' .. tostring(sv.craft[THREAD]))
end

section('client: which drops go to the trove')
do
    local sv = server()
    local h = harness(sv)
    local c = h.client
    check(c.drops() == 0, 'all off at first')
    check(c.set_drop('materials', true) == true and c.drops() == 2 and c.set_drop('rest', true) == false, 'one change at a time, shown at once')
    h.settle()
    check(sv.drops == 2 and c.drops() == 2, 'kept by the server')
    c.set_drop('rest', true)
    h.settle()
    c.set_drop('crystals', true)
    h.settle()
    c.set_drop('materials', false)
    h.settle()
    check(sv.drops == 5 and c.drops() == 5 and c.set_drop('rest', true) == false and c.set_drop('bogus', true) == false, 'each on its own: ' .. sv.drops)
end

---------------------------------------------------------------------------------------------------------------------
section('the window')
---------------------------------------------------------------------------------------------------------------------
do
    -- a small ImGui: what was drawn, and one click (by the start of a label) a frame
    local function mock(more)
        local m = { texts = {}, buttons = {}, rows = {}, checks = {}, images = {}, depth = 0, x = 0, y = 0 }
        local g = {}
        local function hit(label)
            return m.click ~= nil and string.sub(label, 1, #m.click) == m.click
        end

        for _, name in ipairs({ 'PushStyleColor', 'PopStyleColor', 'PushStyleVar', 'PopStyleVar', 'SameLine', 'SetNextItemWidth', 'TableSetupColumn',
            'TableNextRow', 'TableSetColumnIndex', 'Dummy', 'Separator', 'SetTooltip' }) do
            g[name] = function() end
        end

        g.BeginChild = function() m.depth = m.depth + 1 return true end
        g.EndChild = function() m.depth = m.depth - 1 end
        g.BeginTable = function(id, _, _, size) m.depth = m.depth + 1 m.tableH = m.tableH or {} m.tableH[id] = size[2] return true end
        g.EndTable = function() m.depth = m.depth - 1 end
        g.BeginCombo = function(label, text) m.combos = m.combos or {} m.combos[label] = text return false end
        g.EndCombo = function() end
        g.InputTextWithHint = function(label, _, buf)
            if m.type and m.type[label] then
                buf[1] = m.type[label]
            end

            return false
        end
        g.InputInt = function(label, buf)
            assert(type(buf[1]) == 'number', 'a number in ' .. label)
            if m.number and m.number[label] then
                buf[1] = m.number[label]
                return true
            end

            return false
        end
        g.GetIO = function() return m.keys or {} end
        g.BeginDisabled = function() m.off = true m.depth = m.depth + 1 end
        g.EndDisabled = function() m.off = false m.depth = m.depth - 1 end
        g.Button = function(label, size)
            m.buttons[label] = { on = not m.off, w = size[1] }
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
        g.Text = function(t) m.texts[#m.texts + 1] = t end
        g.TextColored = function(_, t) m.texts[#m.texts + 1] = t end
        g.TextWrapped = g.Text
        g.GetContentRegionAvail = function() return 860, 520 end
        g.CalcTextSize = function(t) return #tostring(t) * 7, 14 end
        g.IsItemHovered = function() return false end
        g.Image = function(texture) m.images[#m.images + 1] = texture end
        if not (more and more.plain) then
            g.GetCursorScreenPos = function() return m.x, m.y end
            g.SetCursorScreenPos = function(p) assert(type(p[1]) == 'number' and type(p[2]) == 'number', 'a cursor position') m.x, m.y = p[1], p[2] end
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

    local prefs = {}
    local function frame(h, sv, set, more)
        local m = mock(more)
        for k, v in pairs(set or {}) do
            m[k] = v
        end

        UI.init({ imgui = m.g, theme = Theme, client = h.client, protocol = P, view = View, xifo = Xifo,
                  inventory = { max = function() return 30 end, get = function(slot)
                      local s = sv.inv[slot]
                      return s and { id = s.id, count = s.count, extra = s.extra or EXTRA, flags = s.flags or 0 } or nil
                  end },
                  item_name = function(id) return 'item' .. id end, item = function() return {} end,
                  icon = function(id) return id end, craft_icon = function(name) return name end, prefs = prefs, craft = LIST })
        local ok, err = pcall(UI.draw)
        check(ok, 'draw: ' .. tostring(err))
        check(m.depth == 0, 'Begin and End do not balance: ' .. m.depth)
        return m
    end

    local old = server()
    old.hasCraft = false
    local m = frame(harness(old), old)
    check(m.button('Craft##') == nil and m.button('Auto-store') == nil and m.has('Trove'), 'an older server: the window as before')

    local sv = server()
    sv.store(POTION, 4)
    sv.craft = { [COPPER] = 118, [FIRE] = 148, [THREAD] = 87 }
    sv.inv = { [1] = { id = COPPER, count = 12 }, [2] = { id = POTION, count = 1 } }
    local h = harness(sv)
    m = frame(h, sv)
    check(m.button('Trove##') ~= nil and m.button('Craft##') ~= nil and m.button('Merge stacks') ~= nil and m.button('Auto-store drops: off') ~= nil, 'the ordinary trove, with the two tabs')
    check(#m.rows == 3 and m.has('1 / 1000') and m.combos['##xt-cat-trove'] ~= nil, 'and its own list and filters')
    frame(h, sv, { click = 'Craft##xt-tab' })
    h.settle()
    m = frame(h, sv)
    check(h.client.S.bag == 200 and m.has('All materials: 3') and #m.rows == 5, 'the Craft tab: ' .. #m.rows .. ' rows')
    check(m.button('Merge stacks') == nil and m.combos['##xt-cat-trove'] == nil and m.combos['##xt-sort-craft'] == 'Name A-Z', 'its own search and order only')
    check(m.button('Store all materials').on == true and m.button('Move materials from the Trove tab').on == true, 'its two buttons')
    local emblems = {}
    for _, t in ipairs(m.images) do
        emblems[t] = true
    end
    for _, one in ipairs(UI.CRAFTS) do
        check(one.pic == nil or emblems[one.pic], 'no picture for ' .. one.name)
        check(one.pic == nil or m.buttons['##xt-craft-' .. one.key] ~= nil, 'a symbol only: ' .. one.name)
    end

    frame(h, sv, { click = '##xt-craft-crystal' })
    m = frame(h, sv)
    check(prefs.craft_tab == 'crystal' and m.has('Crystals: 1') and #m.rows == 3, 'Crystals')
    frame(h, sv, { click = 'All##xt-craft-all' })
    m = frame(h, sv, { type = { ['##xt-find-craft'] = 'item640' } })
    m = frame(h, sv)
    check(#m.rows == 3 and m.button('x##xt-clear-craft').on == true, 'the search')
    frame(h, sv, { click = 'x##xt-clear-craft' })

    -- without pictures or cursor positions: names
    m = frame(h, sv, nil, { plain = true })
    check(m.buttons['Smith##xt-craft-smith'] ~= nil and m.buttons['Cooking##xt-craft-cook'] ~= nil, 'names where the pictures cannot be drawn')

    -- a material selected, and the question
    h.client.select_row(h.client.S.cat.rows[1])
    m = frame(h, sv)
    check(m.has('(craft storage)') and m.button('Withdraw##').on == true and m.button('Withdraw all') ~= nil and m.button('Sell on AH##xt-ah').on == true and m.button('Move##') == nil, 'a material selected')
    h.client.clear_selection()
    frame(h, sv, { click = 'Move materials from the Trove tab' })
    m = frame(h, sv)
    check(m.has('Move every crafting material') and sv.seen.cfill == nil, 'the question')
    frame(h, sv, { click = 'Cancel##xt-fill-no' })
    check(h.client.S.fillAsk == nil, 'cancelled')
    frame(h, sv, { click = 'Store all materials' })
    m = frame(h, sv)
    check(m.has('Store all materials: 1 stack?') and m.has('into Craft.'), 'store all materials: the question')
    frame(h, sv, { click = 'Store all##xt-all-yes' })
    h.settle()
    check(sv.craft[COPPER] == 130 and sv.inv[2] ~= nil, 'and they go')

    -- several picked, in Craft and in the trove: the buttons, the table, the yes
    local io = { KeyCtrl = true, KeyShift = false }
    local function keys(set)
        set.keys = io
        return set
    end
    sv.prices = { [COPPER] = { 10, 0, size = 1 }, [FIRE] = { 3, 30 } }
    h.client.clear_selection()
    frame(h, sv, keys({ click = 'item640##xt-craft' }))
    frame(h, sv, keys({ click = 'item816##xt-craft' }))
    m = frame(h, sv, keys({ click = 'item4096##xt-craft' }))
    m = frame(h, sv, keys({}))
    check(m.has('3 picked') and m.button('Withdraw picked').on == true and m.button('Sell on AH').on == true and m.button('Store all materials') == nil, 'three picked: what can be done')
    frame(h, sv, keys({ click = 'Sell on AH##xt-pick-ah' }))
    m = frame(h, sv)
    check(m.button('Put up 0 of 3').on == false and m.has('Asking for prices: 3 left') and m.button('Craft##') == nil and m.tableH['xt-craft'] == nil, 'the table, waiting for prices')
    h.settle()
    m = frame(h, sv)
    check(m.has('from Craft') and m.has('/ 130') and m.has('130 single = 1,300 gil') and m.has('12 stacks, 4 single = 372 gil') and m.has('Set a price') and m.has('1,672 gil if everything sells'), 'the lines')
    check(m.button('Put up 2 of 3 items').on == true, 'one has no price')
    frame(h, sv, { number = { ['##xt-sell-want-640'] = 30, ['##xt-sell-stack-4096'] = 0, ['##xt-sell-single-4096'] = 4 } })
    m = frame(h, sv)
    check(m.has('30 single = 300 gil') and m.has('148 single = 592 gil'), 'changed')
    frame(h, sv, { click = 'x##xt-sell-out-816' })
    m = frame(h, sv, { click = 'Put up 2 of 2 items' })
    check(h.client.S.batch ~= nil, 'the yes')
    m = frame(h, sv)
    check(m.button('Stop##') ~= nil, 'a Stop button while it goes')
    h.settle()
    m = frame(h, sv)
    check(sv.craft[COPPER] == 100 and sv.craft[FIRE] == nil and m.has('Put up 2 of 2 items (178 pieces)') and not m.has('picked'), 'done')

    -- the drop switches
    frame(h, sv, { click = 'Auto-store drops' })
    m = frame(h, sv)
    check(m.checks['Crystals##xt-drop-crystals'] == false and m.checks['Craft materials##xt-drop-materials'] == false and m.checks['Everything else##xt-drop-rest'] == false, 'three switches, all off')
    frame(h, sv, { click = 'Craft materials##xt-drop' })
    h.settle()
    m = frame(h, sv)
    check(sv.drops == 2 and m.checks['Craft materials##xt-drop-materials'] == true and m.button('Auto-store drops: on') ~= nil, 'one on')
    frame(h, sv, { click = 'Trove##xt-tab' })
    h.settle()
    m = frame(h, sv)
    check(h.client.S.bag == 0 and m.has('1 / 1000'), 'back to the trove')
end

print(string.format('craft: %d checks, %d failures', checks, failures))
os.exit(failures == 0 and 0 or 1)
