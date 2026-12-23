--[[
XITrove's Recipes view (0.8.0, owner 2026-12-19; built after the approved mockup): every recipe, what the character can
make out of the storages now, and a button that makes it. Drawn by ui.lua in place of the two lists.

  local View = load_local('recipes_ui')
  local view = View.new(H)    H: ui.lua's drawing helpers (see the end of ui.lua)
  view.draw(w, h)             the craft row, the filters, the list on the left and the recipe on the right

Everything it shows comes from recipes.lua (through client.lua: M.recipe_*, M.craft_*). It decides nothing.
]]

local V = {}

V.MODES = { { key = 'now', label = 'Can craft now', tip = 'What your materials and your skill allow now. Craft, Trove and your inventory all count.' },
            { key = 'missing', label = 'Missing materials', tip = 'What your skill allows, but something is short.' },
            { key = 'all', label = 'Show all', tip = 'Every recipe of this world, also far above your skill.' } }
V.KINDS = { { key = 'syn', label = 'Synthesis', tip = 'Make things.' }, { key = 'des', label = 'Desynthesis', tip = 'Take things apart with a desynthesis recipe.' } }
V.SORTS = { { key = 'level', label = 'Level high-low' }, { key = 'level_up', label = 'Level low-high' }, { key = 'name', label = 'Name A-Z' } }

function V.commas(n)
    local text = string.format('%d', n)
    while true do
        local more, k = string.gsub(text, '^(%d+)(%d%d%d)', '%1,%2')
        text = more
        if k == 0 then
            return text
        end
    end
end

function V.percent(v)
    return v >= 99.95 and '100%' or (v % 1 < 0.05 and string.format('%d%%', math.floor(v)) or string.format('%.1f%%', v))
end

function V.duration(seconds)
    seconds = math.ceil(seconds)
    if seconds < 60 then
        return seconds .. ' s'
    elseif seconds < 3600 then
        return math.floor(seconds / 60) .. ' min' .. (seconds % 60 > 0 and ' ' .. seconds % 60 .. ' s' or '')
    end

    return math.floor(seconds / 3600) .. ' h ' .. math.floor(seconds % 3600 / 60) .. ' min'
end

function V.new(H)
    local M = { search = { '' }, sel = nil, count = { 1 } }
    local g, c, s = H.g, H.c, H.s

    local function client()
        return H.api().client
    end

    local function chosen_craft()
        local key = H.pref('rec_craft', 'all')
        for _, one in ipairs(H.crafts) do
            if one.key == key and one.index ~= nil then
                return one.index, one
            end
        end

        return nil, H.crafts[1]
    end

    -- text cut so that it fits in `w`
    local function fit(text, w)
        if H.text_size(text) <= w then
            return text
        end

        local n = #text
        while n > 1 and H.text_size(string.sub(text, 1, n) .. '..') > w do
            n = n - 1
        end

        return string.sub(text, 1, n) .. '..'
    end

    -- plain text (Ashita's TextColored shows it as it is: a '%' doubled here showed as "80%%" in the game)
    local function say(color, text)
        H.colored(color, text)
    end

    -- a line with `left` and, at the right edge of the room `w`, `right`; hint (0.8.6): draws the tooltip of either text
    local function line(left, right, colorL, colorR, w, hint)
        local rightW = H.text_size(right)
        local x = g().GetCursorPosX and g().GetCursorPosX() or nil
        say(colorL, fit(left, math.max(s(40), w - rightW - s(10))))
        if hint ~= nil then
            hint()
        end

        if x ~= nil and g().SetCursorPosX then
            H.same(0)
            g().SetCursorPosX(math.max(x, x + w - rightW))
        else
            H.same(s(12))
        end

        say(colorR, right)
        if hint ~= nil then
            hint()
        end
    end

    -- ------------------------------------------------------------ above the two columns
    local function crafts_row(w)
        local info = client().recipe_skills()
        local row = {}
        for _, one in ipairs(H.crafts) do
            if one.key == 'all' or one.index ~= nil then
                local skill = one.index ~= nil and info and info.skill[one.index] or nil
                row[#row + 1] = { key = one.key, pic = one.pic, short = one.key == 'all' and 'All' or one.short, text = skill and string.format('%.1f', skill / 10) or nil,
                                  name = one.key == 'all' and 'All crafts' or one.name .. (skill and string.format(', skill %.1f', skill / 10) or '') }
            end
        end

        local _, now = chosen_craft()
        H.craft_row(w, row, now.key, 'xt-rec-craft-', function(key) H.set_pref('rec_craft', key) end)
    end

    local function choice(list, key, id, default)
        local now = H.pref(key, default)
        for i, one in ipairs(list) do
            if i > 1 then
                H.same(s(3))
            end

            if H.button(one.label .. '##' .. id .. one.key, true, one.key == now and H.primary() or nil) and one.key ~= now then
                H.set_pref(key, one.key)
            end

            H.tip(one.tip)
        end
    end

    local function width_of(list)
        local w = 0
        for _, one in ipairs(list) do
            w = w + math.ceil(H.text_size(one.label) + s(12)) + s(3)
        end

        return w
    end

    local function filters(w)
        local before = H.pref('rec_kind', 'syn')
        choice(V.KINDS, 'rec_kind', 'xt-rec-kind-', 'syn')
        if H.pref('rec_kind', 'syn') ~= before then
            M.sel = nil
            client().clear_craft_log()
        end

        H.same(s(14))
        choice(V.MODES, 'rec_mode', 'xt-rec-mode-', 'now')
        local used = width_of(V.KINDS) + s(14) + width_of(V.MODES)
        local sortW, clearW = H.combo_width(V.SORTS), math.ceil(H.text_size('x') + s(12))
        local room = w - used - s(14)
        if room - sortW - clearW - s(8) >= s(90) then
            H.same(s(14))
        else
            room = w
        end

        if g().SetNextItemWidth then
            g().SetNextItemWidth(math.max(s(60), room - sortW - clearW - s(12)))
        end

        local hinted = false
        if g().InputTextWithHint and not M.noHint then
            hinted = pcall(g().InputTextWithHint, '##xt-find-rec', 'Search item or material', M.search, 48)
            M.noHint = not hinted or nil
        end

        if not hinted and g().InputText then
            g().InputText('##xt-find-rec', M.search, 48)
        end

        H.tip('Shows the recipes whose result or material contains this text.')
        H.same(s(2))
        if H.button('x##xt-clear-rec', (M.search[1] or '') ~= '', nil, clearW) then
            M.search[1] = ''
        end

        H.same(s(6))
        local sort = H.combo('xt-sort-rec', H.pref('rec_sort', 'level'), V.SORTS, sortW)
        if sort then
            H.set_pref('rec_sort', sort)
        end
    end

    -- ------------------------------------------------------------ the list
    local VERDICT = { missing = 'missing', skill = 'skill too low', key = 'needs a key item' }

    local function select(recipe)
        if M.sel ~= recipe.id then
            M.sel, M.count = recipe.id, { 1 }
            client().clear_craft_log()
        end
    end

    local function text_height()
        local _, textH = H.text_size('Ag')
        return math.max(s(14), textH)
    end

    -- Only the lines in sight are drawn: "Show all" has four thousand.
    local function list(w, h)
        if client().recipes_reading() then
            H.wrapped(c().muted, 'Reading your storages...')
            return
        end

        local craft = chosen_craft()
        local entries = client().recipe_list({ craft = craft, desynth = H.pref('rec_kind', 'syn') == 'des', mode = H.pref('rec_mode', 'now'),
                                               search = M.search[1] or '', sort = H.pref('rec_sort', 'level') })
        M.entries = entries
        if #entries == 0 then
            H.wrapped(c().muted, (M.search[1] or '') ~= '' and 'No recipe matches the search here.' or 'No recipe here. Try another craft or Show all.')
            return
        end

        local rowH, size = s(34), s(24)
        local im = g()
        local placed = im.SetCursorPosY ~= nil and im.GetCursorPosY ~= nil and im.GetScrollY ~= nil and im.SetCursorPosX ~= nil and im.GetCursorPosX ~= nil
        local x0, y0, scroll = 0, 0, 0
        if placed then
            x0, y0, scroll = im.GetCursorPosX(), im.GetCursorPosY(), im.GetScrollY()
        end

        local first = math.max(1, math.floor((scroll - y0) / rowH) + 1)
        local last = math.min(#entries, placed and first + math.ceil(h / rowH) + 1 or 200)
        local t = H.times
        H.with_colors({ { 'ImGuiCol_Header', c().rowSel }, { 'ImGuiCol_HeaderHovered', t(c().rowSel, 1.25) }, { 'ImGuiCol_HeaderActive', c().rowSel } }, function()
            for i = first, last do
                local e = entries[i]
                local r, y = e.recipe, y0 + (i - 1) * rowH
                if placed then
                    im.SetCursorPosX(x0)
                    im.SetCursorPosY(y)
                end

                if im.Selectable('##xt-rec-' .. r.id, M.sel == r.id, 0, { 0, rowH - s(4) }) then
                    select(r)
                end

                H.item_tip(r.results[1])
                local right = e.verdict == 'now' and 'x ' .. V.commas(e.count) or VERDICT[e.verdict] or ''
                local color = e.verdict == 'now' and c().ok or (e.verdict == 'missing' and c().muted or c().bad)
                local rightW = H.text_size(right)
                local tall = text_height()
                if placed then
                    im.SetCursorPosX(x0 + s(3))
                    im.SetCursorPosY(y + s(3))
                else
                    H.same(0)
                end

                H.icon(r.results[1], size)
                local textX = x0 + size + s(10)
                local function at(x, dy)
                    if placed then
                        im.SetCursorPosX(x)
                        im.SetCursorPosY(y + dy)
                    else
                        H.same(s(8))
                    end
                end

                at(textX, 0)
                local made = e.name .. (r.amounts[1] > 1 and ' x' .. r.amounts[1] or '')
                say(e.verdict == 'now' and c().text or c().secondary, fit(made, math.max(s(40), w - size - rightW - s(30))))
                at(textX, tall)
                say(c().muted, fit(string.format('%s %d%s', H.craft_name(r.main), r.level, e.ups and ' - skill-ups' or ''), math.max(s(40), w - size - rightW - s(30))))
                at(x0 + w - rightW - s(10), tall / 2)
                say(color, right)
            end
        end)

        if placed then
            im.SetCursorPosX(x0)
            im.SetCursorPosY(y0 + #entries * rowH)
            im.Dummy({ 1, 1 }) -- (the list is as long as all its lines)
        end
    end

    -- ------------------------------------------------------------ one recipe
    local function where_text(id, crystal)
        local craft, trove, carried = client().recipe_stock(id)
        local out = {}
        for _, one in ipairs({ { craft, ' in Craft' }, { trove, ' in Trove' }, { carried, ' carried' } }) do
            if one[1] > 0 then
                out[#out + 1] = V.commas(one[1]) .. one[2]
            end
        end

        local all = craft + trove + carried
        if crystal then
            local a, b, d = client().recipe_stock(id + H.recipes.HQ_STEP)
            if a + b + d > 0 then
                out[#out + 1] = V.commas(a + b + d) .. ' HQ'
                all = all + a + b + d
            end
        end

        return #out > 0 and table.concat(out, ', ') or 'none', all
    end

    local function running(w)
        local run, part, left = client().craft_run()
        H.wrapped(c().gold, string.format('Crafting %s: %d of %d', H.name_of(run.recipe.results[1]), math.min(run.n, run.done + 1), run.n))
        local text = run.asked and 'Crafting...' or run.hold and 'Waiting...' or string.format('%d s', math.ceil(left))
        if g().ProgressBar then
            local whole = math.min(1, (run.done + (run.hold and 0 or part)) / run.n)
            pcall(g().ProgressBar, whole, { w, s(16) }, text)
        else
            say(c().secondary, text)
        end

        if run.hold then
            H.wrapped(c().gold, run.hold)
        end

        if H.button('Stop##xt-rec-stop', not run.stop) then
            client().craft_stop()
        end

        H.same()
        say(c().muted, run.stop and 'Stops after this one.' or V.duration(left + (run.n - run.done - 1) * 30) .. ' left')
        H.wrapped(c().muted, 'You can walk around, change area and close the window meanwhile.')
    end

    local function start_box(r, w)
        local verdict, count = client().recipe_verdict(r)
        local most = math.min(H.recipes.MAX_RUN, count)
        local n = math.max(1, math.min(math.max(1, most), math.floor(tonumber(M.count[1]) or 1)))
        local ready = verdict == 'now' and client().craft_run() == nil
        if g().SetNextItemWidth then
            g().SetNextItemWidth(s(60))
        end

        if g().InputInt then
            local buf = { n }
            if g().InputInt('##xt-rec-n', buf, 0, 0) then
                n = math.max(1, math.min(math.max(1, most), math.floor(tonumber(buf[1]) or 1)))
            end
        end

        H.same(s(3))
        if H.button('Max##xt-rec-max', ready and n ~= most) then
            n = most
        end

        M.count[1] = n
        H.same()
        local why = client().craft_blocked(r, n)
        local put = H.pref('rec_put', 'true') == 'true'
        if H.button('Craft ' .. n .. '##xt-rec-go', why == nil, H.primary()) then
            client().craft_start(r, n, put, H.pref('rec_stop', 'false') == 'true')
            return
        end

        H.same()
        say(c().muted, ready and V.duration(n * 30) or '')
        if why ~= nil then
            H.wrapped(verdict == 'missing' and c().muted or c().bad, why)
        end

        local uses = {}
        for _, one in ipairs(r.need) do
            if H.recipes.gear[one[1]] then
                uses[#uses + 1] = H.name_of(one[1])
            end
        end

        if #uses > 0 then
            H.wrapped(c().gold, 'Uses up equipment: ' .. table.concat(uses, ', ') .. '.')
            H.tip('Only plain pieces are used: nothing you wear, nothing signed, augmented or in your bazaar.')
        end

        if g().Checkbox then
            local box = { put }
            local place = (H.api().craft or {})[r.results[1]] ~= nil and 'Craft' or 'Trove'
            if g().Checkbox('Put the result in ' .. place .. '##xt-rec-put', box) then
                H.set_pref('rec_put', box[1] and 'true' or 'false')
            end

            H.tip('Off: the result goes to your inventory.')
            box = { H.pref('rec_stop', 'false') == 'true' }
            if g().Checkbox('Stop when it gives no more skill-ups##xt-rec-cap', box) then
                H.set_pref('rec_stop', box[1] and 'true' or 'false')
            end
        end
    end

    local function detail(w)
        local run = client().craft_run()
        local r = M.sel ~= nil and client().recipe(M.sel) or nil
        if r == nil and run ~= nil then
            r = run.recipe
        end

        if r == nil then
            H.wrapped(c().muted, 'Pick a recipe. Materials come out of Craft, Trove and your inventory, in that order.')
            return
        end

        local info = client().recipe_info(r)
        H.icon(r.results[1], s(32))
        H.same(s(8))
        local name = H.name_of(r.results[1]) .. (r.amounts[1] > 1 and ' x ' .. r.amounts[1] or '')
        say(c().gold, fit(name, math.max(s(60), w - s(44))))
        H.item_tip(r.results[1])
        for _, e in ipairs(r.skills) do
            local have = info.skills.skill[e[1]]
            local bonus = info.skills.bonus[e[1]] or 0
            local low = have + 10 * bonus < e[2] * 10 - 150
            say(low and c().bad or c().secondary, string.format('%s %d (you: %.1f%s)', H.craft_name(e[1]), e[2], have / 10, bonus ~= 0 and string.format(' %+d', bonus) or ''))
        end

        if r.key ~= 0 then
            local has = client().recipe_verdict(r) ~= 'key'
            H.wrapped(has and c().secondary or c().bad, 'Key item: ' .. (client().key_name(r.key) or 'number ' .. r.key) .. (has and '' or ' (you do not have it)'))
        end

        g().Separator()
        for _, one in ipairs(r.need) do
            local text, all = where_text(one[1], one.crystal)
            line(one[2] .. ' x ' .. H.name_of(one[1]), text, all >= one[2] and c().text or c().bad, all >= one[2] and c().muted or c().bad, w, function() H.item_tip(one[1]) end)
        end

        g().Separator()
        line('Success', V.percent(info.success), c().muted, c().text, w)
        local better, at, finer = {}, {}, {}
        for i = 2, 4 do
            local text = H.name_of(r.results[i]) .. ' x' .. r.amounts[i]
            if (r.results[i] ~= r.results[1] or r.amounts[i] ~= r.amounts[1]) and not at[text] then
                at[text] = true
                better[#better + 1] = text
                if r.results[i] ~= r.results[1] and not at[r.results[i]] then
                    at[r.results[i]] = true
                    finer[#finer + 1] = r.results[i]
                end
            end
        end

        -- (0.8.6) what high quality gives, with the stats of the better pieces
        line('High quality', info.hq > 0 and V.percent(info.hq) or 'none at this skill', c().muted, info.hq > 0 and c().text or c().muted, w, #better > 0 and function()
            H.item_tip(finer, 'High quality gives ' .. table.concat(better, ' or ') .. '.')
        end or nil)

        line('Skill-up', info.ups and 'possible' or 'none', c().muted, info.ups and c().text or c().muted, w)
        g().Separator()
        if run ~= nil then
            running(w)
        else
            start_box(r, w)
        end

        local log = client().craft_log()
        if #log > 0 then
            g().Separator()
            for i = #log, 1, -1 do -- (the newest first)
                H.wrapped(c()[H.LEVEL[log[i].level] or 'muted'], log[i].text)
            end
        end
    end

    function M.draw(w, h)
        crafts_row(w)
        filters(w)
        local _, roomH = H.avail()
        roomH = math.max(s(150), roomH - s(28))
        local leftW = math.floor((w - s(6)) / 2)
        H.child('##xt-rec-list', { leftW, roomH }, function()
            list((H.avail()), roomH)
        end)
        H.same()
        H.child('##xt-rec-detail', { 0, roomH }, function()
            detail((H.avail()))
        end)
    end

    return M
end

return V
