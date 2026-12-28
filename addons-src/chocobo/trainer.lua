-- Extra trainer services appear only when the server provides a guarded view.
-- Inventory selections are per slot. A new snapshot clears every selection.
local M = {}
local pages = { 'Stable', 'Whistle', 'Breeding', 'Lost chick' }
local cities = { "San d'Oria", 'Bastok', 'Windurst' }
local plans = { 'Gourmet', 'Sports', 'Hiking', 'Jeuno Tour' }
local colors = { [0]='Yellow', 'Black', 'Blue', 'Red', 'Green' }
local stories = {
    [4]='Impatient / Gallop', [5]='Curious / Canter', [6]='Worrisome / Burrow',
    [7]='Youthful / Bore', [8]='Happy / Auto Regen', [9]='Diligent / Treasure Finder',
}
local handkerchief = {
    'White handkerchief received. Wait for a report day, then change zones.',
    'Handkerchief returned. Check the next report.',
    'White handkerchief complete.',
    'The white handkerchief was taken back.',
    'A report day has passed. Change zones, then refresh.',
}
local whistle = {
    [0]='The whistle quest has not started.', 'Hantileon has news for you.',
    'Search for the handkerchief by taking your adult chocobo on walks. Try different distances.',
    'You found the handkerchief. Return it to Hantileon.', 'Whistle quest complete.',
}
local function has(mask, bit) return math.floor(mask / 2^bit) % 2 == 1 end
local function first(b, key) return b.extra[key] and b.extra[key][1] end
local function price(n) return tostring(n) .. ' gil' end
local function place(n) return 'slot ' .. n end
local function name(row, fallback) return row.label ~= '' and row.label or fallback end

function M.new(s, ui, menu)
    local button, note, heading = ui.button, ui.note, ui.heading
    local text, dim, warn, good = ui.colors.text, ui.colors.dim, ui.colors.warn, ui.colors.mint
    local ids = {}
    for id in pairs(menu.names) do ids[#ids+1] = id end
    table.sort(ids, function(a, b) return menu.names[a] < menu.names[b] end)

    local function review(action, arg, slot, label, detail, commit, permanent, days)
        s.confirm = {
            action = action, arg = arg, slot = slot, days = days, title = label,
            detail = detail, submit = commit, permanent = permanent,
        }
        s.scrollTop = true
    end

    local function one(y, key, label, style)
        return button(key, 0, y, ui.width(), label, style)
    end

    local function pair(y, leftId, left, rightId, right, kind, leftKind, style)
        local w = (ui.width()-6)/2
        return button(leftId, 0, y, w, left, leftKind, nil, style), button(rightId, w+6, y, w, right, kind, nil, style)
    end

    local function disable(kind, disabled)
        return disabled and 'off' or kind
    end

    local function training(b, y, kind)
        local care = first(b, 'care')
        if not care or b.stage < 2 then return y end
        local asleep = has(b.conditions, 5)
        local progress = first(b, 'progress')
        if progress and progress.b > 0 then
            y = note(y, 'An item is waiting. Watch over your chocobo with a free inventory slot.', good)
        end
        local quest = first(b, 'quest')
        if quest and quest.a == 2 and b.stage >= 4 then
            y = note(y, 'Search for the handkerchief on a walk.', good)
        end
        y = heading(y, 'Training', 'Base energy before gear')
        if asleep or b.stage == 2 then
            if one(y, 'scold', asleep and 'Scold to wake up   /   16-20 energy' or 'Scold   /   16-20 energy', kind) then
                review('scold', 0, 0, 'Scold your chocobo?', 'This uses energy, can lower affection and can wake a sleeping bird.', 'Scold')
            end
            return y+33
        end
        local w = (ui.width()-12)/3
        if button('stories', 0, y, w, 'Tell a story', kind, '11-14 energy') then
            if s.choose and s.choose.stories then s.choose = nil else s.choose = { stories = true } end
        end
        if button('scold', w+6, y, w, 'Scold', kind, '16-20 energy') then
            review('scold', 0, 0, 'Scold your chocobo?', 'This uses energy and can lower affection.', 'Scold')
        end
        if button('compete', 2*w+12, y, w, 'Compete', disable(kind, care.b ~= 1), '27-34 energy') then
            review('compete', 0, 0, 'Face the rivals?', 'Your chocobo spends energy even if the rivals win.', 'Compete')
        end
        y = y+47
        y = note(y, care.b == 1 and ('Rival wins so far: ' .. care.c) or 'Meet the rivals on walks to unlock competition.', dim)
        if s.choose and s.choose.stories then
            if one(y, 'story0', 'Chitchat', kind) then s.visit('story', 0) end
            y = y+32
            local found = false
            for i = 4, 9 do
                if has(care.a, i) then
                    found = true
                    if one(y, 'story' .. i, stories[i], kind) then
                        review('story', i, 0, 'Tell a story?', stories[i] .. '. This costs energy. Learning or inspiration uses up the story.', 'Tell story')
                    end
                    y = y+32
                end
            end
            if not found then y = note(y, 'Find more stories through meetings, competition and the lost chick.', dim) end
            if one(y, 'closeStory', 'Close storybook') then s.choose = nil end
            y = y+33
        end
        return y
    end

    local function foodRisk(id)
        return id == 2204 and ' A parasite worm lowers a physical stat, rerolls a color gene and may change the future color of a chick.'
            or ' Lethe food may permanently erase one learned ability at random.'
    end

    local function feeding(b, id, label, risk)
        local full = b.hunger >= 224
        if not full and not risk then
            s.confirm = { action = 'feed', id = id, name = label }
            s.scrollTop = true
            return
        end
        local effect = 'Use one ' .. label .. ' from inventory?'
        if full then
            effect = effect .. ' Your chocobo is full. Force-feeding gives no energy and may cause a stomachache at the next report. Other effects still apply.'
        end
        if risk then effect = effect .. foodRisk(id) end
        review(full and 'force' or 'special', id, 0, full and 'Force-feed your chocobo?' or 'Special feeding',
            effect, full and 'Force-feed one' or 'Feed one', true)
    end

    -- Only the server knows each food's age-dependent fullness and priority.
    -- Insert after all foods of the same category to preserve selected order.
    local function mealFoods(b)
        if not (b.extra.portion and b.extra.guard) or has(b.conditions, 5) then return end
        local quantities, options, total = {}, {}, 0
        for _, row in ipairs(b.extra.portion) do quantities[row.a] = row end
        local function add(id, label, count, risk)
            local p = quantities[id]
            if p and id ~= 2197 and id > 0 and id <= 32767 and count > 0 then
                options[#options+1] = {id=id, label=label, count=count, gain=p.b, category=p.c, risk=risk}
                total = total + count
            end
        end
        for _, f in ipairs(b.foods) do add(f.id, f.name, f.count) end
        for _, f in ipairs(b.extra.risk or {}) do add(f.a, f.label, f.b, true) end
        if total >= 2 then return options end
    end

    local function meal(b, y, kind, selected)
        local options = mealFoods(b)
        if not options then return y end
        if not selected then
            if one(y, 'meal', 'Prepare a meal   /   2 to 4 servings', kind) then
                s.choose, s.scrollTop = {meal={}}, true
            end
            return y+33
        end
        local width, fullness = ui.width(), b.hunger
        local counts, ids, labels, forced, worm, lethe = {}, {0,0,0,0}, {}
        for i, food in ipairs(selected) do
            ids[i], labels[i] = food.id, food.label
            counts[food.id] = (counts[food.id] or 0)+1
            forced = forced or fullness >= 224
            fullness = math.min(255, fullness + food.gain)
            if food.risk then
                if food.id == 2204 then worm = true else lethe = true end
            end
        end
        y = heading(y, 'Prepare a meal', #selected .. ' / 4 servings')
        y = note(y, 'The trainer sets serving order. Chocotonic must be served alone.', dim)
        for _, food in ipairs(options) do
            local count = counts[food.id] or 0
            local label = food.label .. '   x' .. food.count
            if button('addFood' .. food.id, 0, y, width-91, '+  ' .. label,
                disable(kind, #selected >= 4 or count >= food.count), '+' .. food.gain .. ' fullness' .. (food.risk and ' / permanent risk' or '')) then
                local i = #selected+1
                while i > 1 and selected[i-1].category > food.category do i = i-1 end
                table.insert(selected, i, food)
            end
            if button('removeFood' .. food.id, width-85, y, 85, 'Remove', disable(kind, count == 0), count .. ' added') then
                for i = #selected, 1, -1 do
                    if selected[i].id == food.id then table.remove(selected, i) break end
                end
            end
            y = y+47
        end
        y = heading(y, 'Serving order', 'Fullness ' .. b.hunger .. ' to ' .. fullness)
        y = note(y, #labels > 0 and table.concat(labels, ' / ') or 'Select at least two servings.', text)
        local warning = forced and ' Food served at 224 fullness or more gives no energy and may cause a stomachache at the next report.' or ''
        if worm then warning = warning .. foodRisk(2204) end
        if lethe then warning = warning .. foodRisk(2568) end
        if warning ~= '' then y = note(y, warning, warn) end
        local cancel, choose = pair(y, 'cancelMeal', 'Cancel', 'reviewMeal', 'Review meal', disable(kind or 'on', #selected < 2))
        if cancel then s.choose = nil end
        if choose then
            review(forced and 'forcemeal' or 'meal', ids[1]+ids[2]*65536, ids[3]+ids[4]*65536,
                forced and 'Force-feed this meal?' or 'Serve this meal?',
                'Use ' .. #labels .. ' servings from inventory in this order. ' .. table.concat(labels, ', ') .. '.' .. warning,
                forced and 'Force-feed meal' or 'Serve meal', warning ~= '')
        end
        return y+33
    end

    local function special(b, y, kind)
        if not b.extra.risk or has(b.conditions, 5) then return y end
        y = heading(y, 'Special food', 'Permanent effects')
        for _, row in ipairs(b.extra.risk) do
            if one(y, 'risk' .. row.a, 'Review ' .. row.label .. '   x' .. row.b, kind) then
                feeding(b, row.a, row.label, true)
            end
            y = y+32
        end
        return y
    end

    local function naming(y, n, kind)
        local left, right = menu.names[n.first], menu.names[n.last]
        local title = (left or 'First') .. ' + ' .. (right or 'Last')
        y = heading(y, 'Choose a name', title)
        local a, z = pair(y, 'firstName', 'First part', 'lastName', 'Last part',
            n.part == 'last' and 'on', n.part == 'first' and 'on')
        if a or z then n.part, n.search, n.page = a and 'first' or 'last', {''}, 1 end
        y = y+34
        local other = n.part == 'first' and (right or '') or (left or '')
        local previous = n.search[1]
        y = ui.filter(y, n.search)
        if previous ~= n.search[1] then n.page = 1 end
        local query, matches = n.search[1]:lower(), {}
        for _, id in ipairs(ids) do
            local word = menu.names[id]
            if #word+#other <= 15 and word:lower():find(query, 1, true) then matches[#matches+1] = id end
        end
        local pages = math.max(1, math.ceil(#matches/12))
        n.page = math.min(pages, n.page)
        y = heading(y, n.part == 'first' and 'First part' or 'Last part', n.page .. ' / ' .. pages)
        local width = (ui.width()-12)/3
        for i = 0, 11 do
            local id = matches[12*(n.page-1)+i+1]
            if id and button('word' .. id, (i%3)*(width+6), y+math.floor(i/3)*32, width, menu.names[id], n[n.part] == id and 'on') then
                n[n.part] = id
                if n.part == 'first' then n.part, n.search, n.page = 'last', {''}, 1 end
            end
        end
        y = y+128
        local back, nextPage = pair(y, 'prevWord', 'Previous', 'nextWord', 'Next')
        if back then n.page = (n.page-2)%pages+1 end
        if nextPage then n.page = n.page%pages+1 end
        y = y+34
        local valid = left and right and #left+#right <= 15
        for _, pairId in ipairs(menu.banned) do
            if n.first == pairId[1] and n.last == pairId[2] then valid = false end
        end
        if not valid then y = note(y, 'Choose two allowed parts, 15 letters or fewer in total.', dim) end
        local cancel, choose = pair(y, 'cancelName', 'Cancel', 'reviewName', 'Review name', disable(kind or 'on', not valid))
        if cancel then s.choose = nil end
        if choose then
            review('name', n.first, n.last, 'Name your chocobo?', left .. right .. ' will be the permanent name of this bird.', 'Use this name', true)
        end
        return y+33
    end

    local function documents(b, y, kind, slot, label, canRegister, canCard)
        local w = canCard and canRegister and (ui.width()-6)/2 or ui.width()
        if canCard and button('card' .. slot, 0, y, w, 'Chococard   /   300 gil', kind) then
            review('card', slot, 0, 'Issue a chococard?', 'Spend 300 gil on breeding documentation for ' .. label .. '. This needs one inventory slot.', 'Pay 300 gil')
        end
        if canRegister and button('register' .. slot, ui.width()-w, y, w, 'Register   /   250 gil', kind) then
            review('register', slot, 0, 'Register for riding?', 'Spend 250 gil to register ' .. label .. '. This replaces any previous mount registration and saves the current riding and digging stats.', 'Register')
        end
        if canCard or canRegister then y = y+33 end
        return y
    end

    local function stable(b, y, kind, guard, locked)
        if guard.b == 4 then
            y = note(y, 'Your retirement rewards have already arrived. The trainer still needs to close the raising record.', good)
            if one(y, 'collect', 'Finish retirement', kind or 'on') then
                review('collect', 0, 0, 'Finish retirement?', 'Retry closing the raising record. No more items will be delivered. You can do this with a full inventory.', 'Finish retirement')
            end
            return y+34
        end
        if guard.b > 0 then
            y = note(y, 'The trainer is holding retirement rewards. Make room in inventory.', good)
            if one(y, 'collect', 'Collect retirement rewards', kind or 'on') then
                review('collect', 0, 0, 'Collect held rewards?', 'Receive what fits. Collecting the last item finishes retirement.', 'Collect')
            end
            return y+34
        end
        if b.stage == 0 then
            local choice = s.choose
            if choice and choice.egg then
                local egg = choice.egg
                y = heading(y, 'Choose a home stable', place(egg.b))
                y = note(y, egg.label, text)
                for id, city in ipairs(cities) do
                    if one(y, 'town' .. id, city, kind) then
                        review('egg', egg.b, id, 'Start raising a chocobo?', 'Trade ' .. egg.label .. ' from inventory ' .. place(egg.b) .. ' to the trainer in ' .. city .. '. This commits the egg to this stable.', 'Trade egg')
                    end
                    y = y+32
                end
                if one(y, 'cancelEgg', 'Cancel') then s.choose = nil end
                return y+32
            end
            y = heading(y, 'Ready for an egg')
            if not b.extra.egg then
                return note(y, "Check your delivery box or buy an egg from Dabih Jajalioh in Ru'Lude Gardens. Move it to inventory, then refresh.", dim)
            end
            for _, egg in ipairs(b.extra.egg) do
                if one(y, 'egg' .. egg.b, egg.label .. '   /   ' .. place(egg.b), kind) then s.choose = { egg = egg } end
                y = y+32
            end
            return y
        end
        if s.choose and s.choose.part then return naming(y, s.choose, kind) end
        if locked and b.stage ~= 7 then return note(y, 'Complete the report or wait for your bird to return before changing its care.', dim) end
        if b.stage > 1 and guard.c == 0 and b.stage < 7 then
            if one(y, 'nameBird', 'Name your chocobo', kind or 'on') then
                s.choose = { part = 'first', search = {''}, page = 1 }
            end
            y = y+34
        end
        local label = ui.birdName(b)
        if b.stage >= 4 and b.stage < 7 then
            local q = first(b, 'quest')
            y = documents(b, y, kind, 0, label, q and q.a == 4, guard.c == 1)
        end
        local retire = b.stage >= 4
        y = heading(y+5, retire and 'Retirement' or 'End raising', 'Permanent')
        if one(y, 'endRaising', retire and 'Review retirement' or 'Review giving up', kind) then
            review(retire and 'retire' or 'giveup', 0, 0, retire and 'Retire your chocobo?' or 'Give up your chocobo?',
                label .. '. This permanently ends raising. You lose stored stories and any item your chocobo is holding. ' ..
                'Any lost chick search ends. An outstanding white handkerchief counts as missed. Your registered mount stays. ' ..
                (retire and 'The trainer gives a VCS registration card and plaque, holding what cannot fit.' or 'You receive no card or plaque.'),
                retire and 'Retire forever' or 'Give up forever', true)
        end
        return y+32
    end

    local function whistles(b, y, kind)
        local q, mount = first(b, 'quest'), first(b, 'mount')
        if not q then return note(y, 'No whistle status received. Refresh your stable.', dim) end
        y = heading(y, 'Chocobo Whistle', has(q.c, 4) and 'Owned' or nil)
        y = note(y, whistle[q.a] or 'Ask Hantileon about the quest.', text)
        if q.a == 1 or q.a == 3 then
            local found = q.a == 3
            if one(y, 'quest', found and 'Return the handkerchief' or 'Speak to Hantileon', kind or 'on') then
                review('quest', q.a, 0, 'Whistle quest', found and 'Hand the quest item to Hantileon and collect your reward.' or
                    'Begin searching for the handkerchief with Hantileon.', found and 'Hand over' or 'Start search')
            end
            y = y+34
        end
        if q.b ~= 0 then y = note(y, handkerchief[q.b] or 'Ask the trainer about your handkerchief.', dim) end
        if has(q.c, 5) then
            if one(y, 'white', 'Return white handkerchief', kind) then
                review('white', 0, 0, 'Return white handkerchief?', 'Give the trainer the white handkerchief for your chick.', 'Hand over')
            end
            y = y+33
        end
        if has(q.c, 0) then
            if one(y, 'receive', 'Collect quest whistle', kind) then
                review('receive', 0, 0, 'Receive your whistle?', 'Make room for the quest reward in your inventory.', 'Collect')
            end
            y = y+33
        elseif has(q.c, 1) then
            if one(y, 'replace', 'Replacement   /   20,000 gil', kind) then
                review('replace', 0, 0, 'Buy another whistle?', 'Spend 20,000 gil on a replacement Chocobo Whistle.', 'Pay 20,000 gil')
            end
            y = y+33
        end
        for _, row in ipairs(b.extra.whistle or {}) do
            y = heading(y, 'Whistle in ' .. place(row.a), row.b .. ' / 25 charges')
            if row.c > 0 then
                local coupon = has(q.c, 3)
                local w = coupon and (ui.width()-6)/2 or ui.width()
                if button('refill' .. row.a, 0, y, w, 'Refill   /   ' .. price(row.c), kind) then
                    review('refill', row.a, 0, 'Refill your whistle?', 'Spend ' .. price(row.c) .. ' on the whistle in ' .. place(row.a) .. '.', 'Pay and refill')
                end
                if coupon and button('coupon' .. row.a, w+6, y, w, 'Use coupon', kind) then
                    review('refill', row.a, 1, 'Use one coupon?', 'Trade a Whistle Coupon to refill the whistle in ' .. place(row.a) .. '.', 'Use coupon')
                end
                y = y+34
            end
        end
        if mount then
            y = heading(y, 'Registered mount', colors[mount.c])
            y = note(y, 'Speed ' .. mount.a .. '   /   ' .. mount.b .. ' minutes. Riding requires a Chocobo License.', dim)
        end
        if q.a == 4 and b.stage >= 4 and b.stage < 7 then
            y = documents(b, y, kind, 0, ui.birdName(b), true, false)
        end
        for _, row in ipairs(b.extra.vcs or {}) do
            local label = name(row, 'Retired chocobo') .. ' (' .. place(row.a) .. ')'
            y = heading(y, label, row.b == 1 and 'VCS / F' or 'VCS / M')
            y = documents(b, y, kind, row.a, label, q.a == 4, true)
        end
        return y
    end

    local function breeding(b, y, kind)
        local r = first(b, 'romance')
        if not r then return note(y, 'No honeymoon details received. Refresh your stable.', dim) end
        y = heading(y, 'Finbarr', 'Upper Jeuno')
        if r.b > 0 then
            local wait = r.b - b.now - (s.now-b.at)
            if wait > 0 then return note(y, 'The honeymoon egg will be ready in ' .. ui.duration(wait) .. '.', good) end
            if one(y, 'claim', 'Collect honeymoon egg', kind or 'on') then
                review('claim', r.b, 0, 'Collect the egg?', 'Make room for the bred egg in your inventory.', 'Collect egg')
            end
            return y+34
        end
        if not b.extra.ticket then
            y = note(y, 'Choose a honeymoon ticket. The date also needs one male and one female chococard.', dim)
            for i, plan in ipairs(plans) do
                if one(y, 'ticket' .. i, plan .. '   /   ' .. price(r.a), disable(kind, r.c < r.a)) then
                    review('ticket', i, r.a, 'Buy a honeymoon ticket?', 'Spend ' .. price(r.a) .. ' on the ' .. plan .. ' ticket.', 'Buy ticket')
                end
                y = y+32
            end
            if r.c < r.a then y = note(y, 'You need ' .. price(r.a) .. ' for a ticket.', warn) end
        end
        local picked = s.choose or {}
        local function detail(row, key)
            local desc = key == 'ticket' and name(row, plans[row.b] or 'Ticket') or
                name(row, 'Chococard') .. ' / ' .. (colors[row.b] or 'Unknown')
            return desc .. ' / ' .. place(row.c)
        end
        for i, key in ipairs({'ticket','sire','dam'}) do
            local list = b.extra[key]
            if list then
                y = heading(y, ({'Ticket','Sire / male chococard','Dam / female chococard'})[i])
                for _, row in ipairs(list) do
                    if button(key .. 'Key' .. row.a, 0, y, ui.width(), detail(row, key), picked[key] == row and 'on') then
                        picked[key] = row
                        s.choose = picked
                    end
                    y = y+32
                end
            end
        end
        if b.extra.ticket then
            if not b.extra.sire or not b.extra.dam then
                return note(y, 'Keep one male and one female chococard in inventory. Request a card under Stable or Whistle.', dim)
            end
            local complete = picked.ticket and picked.sire and picked.dam
            if one(y, 'date', 'Review honeymoon', disable(kind or 'on', not complete)) then
                local detailText = 'Use ' .. detail(picked.ticket, 'ticket') .. ', ' .. detail(picked.sire, 'sire') .. ' and ' .. detail(picked.dam, 'dam') .. '. The ticket and both chococards will be consumed.'
                review('date', picked.ticket.a, picked.sire.a, 'Send them on a honeymoon?', detailText, 'Start date', true, picked.dam.a)
            end
            y = y+34
        end
        return y
    end

    local function lost(b, y, kind)
        local row = first(b, 'chick')
        if not row then return note(y, 'Take short walks to find a lost chick. Meetings on other walks may reveal clues.', dim) end
        if row.c > 0 then
            y = note(y, row.c == 1 and 'You found the right owner.' or 'That was the wrong owner. A future walk can start another search.', text)
            if one(y, 'finish', 'Acknowledge the result', kind) then s.visit('finish') end
            return y+34
        end
        y = heading(y, cities[row.a] or 'Stable clerk', row.b .. ' / 3 clues')
        if row.label ~= '' then y = note(y, 'The first letter is ' .. row.label .. '.', good) end
        if row.b > 1 then y = note(y, 'Visit the stable clerk for the race and job clues you have collected.', dim) end
        y = note(y, 'One guess ends this search. Take more walks for clues if you are unsure.', warn)
        for _, owner in ipairs(b.extra.owner or {}) do
            if one(y, 'owner' .. owner.a, owner.label, kind) then
                review('owner', owner.a, owner.b, 'Return the lost chick?', 'Choosing ' .. owner.label .. ' ends this search, even if the answer is wrong.', 'Choose owner')
            end
            y = y+32
        end
        return y
    end

    local function services(b, y, kind, locked)
        local guard, account = first(b, 'guard'), first(b, 'account')
        if not guard then return note(y, 'Update the server to use trainer services.', dim) end
        if account then y = ui.account(y, s.supplies.gil(account.a), account.b .. (account.b == 1 and ' free slot' or ' free slots')) end
        local width = (ui.width()-12)/4
        for i, page in ipairs(pages) do
            if button('page' .. i, (width+4)*(i-1), y, width, page, page == s.page and 'on', nil, 'page') then
                if page ~= s.page then s.shopping = false end
                s.page, s.choose = page, nil
            end
        end
        y = y+32
        if s.page == 'Whistle' then return whistles(b, y, kind) end
        if s.page == 'Breeding' then
            local home, shop = pair(y, 'honeymoons', 'Honeymoons', 'supplies', 'Food & care',
                s.pending and 'off' or s.shopping and 'on', not s.shopping and 'on', 'line')
            if home then s.shopping, s.choose = false, nil end
            if shop and not s.shopping then
                s.shopping = true
                s.refresh()
            end
            y = y+36
            if s.shopping then return s.supplies.draw(s, b, y, kind, ui, review) end
            return breeding(b, y, kind)
        end
        if s.page == 'Lost chick' then return lost(b, y, kind) end
        return stable(b, y, kind, guard, locked)
    end
    return { services=services, training=training, special=special, feeding=feeding, meal=meal }
end

return M
