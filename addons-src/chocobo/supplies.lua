-- The list is the app's Trainer > Breeding > Food & care menu. Descriptions
-- refer to feeding. Buying only puts supplies in inventory. Stock, price,
-- stack limit, source and eligibility all come from the home-world snapshot.
local M = {}
local groups = {'Feed', 'Remedies', 'Training'}
local descriptions = {
    [4545] = {1, "Gysahl Greens", "Raises fullness and affection."},
    [5605] = {1, "Sharug Greens", "May improve strength or endurance."},
    [5606] = {1, "Azouph Greens", "May improve discernment or receptivity."},
    [2210] = {1, "Vegetable Paste", "Extra filling for a chick."},
    [2208] = {1, "Herb Paste", "A chick remedy. Can lower affection in older birds."},
    [2211] = {1, "Carrot Paste", "Filling chick food. Can change a stat."},
    [2209] = {1, "Worm Paste", "Filling for chicks. Can lower a stat."},
    [534] = {2, "Gausebit Grass", "Treats injury."},
    [2201] = {2, "Tokopekko Wildgrass", "Treats illness."},
    [2202] = {2, "Garidav Wildgrass", "Treats a stomachache."},
    [2207] = {2, "Celerity Salad", "Treats multiple ailments."},
    [2346] = {2, "Tornado Salad", "Treats multiple ailments with less fullness."},
    [2206] = {2, "Chocolixir", "Restores energy."},
    [2345] = {2, "Hi-Chocolixir", "Restores energy with less fullness."},
    [2197] = {2, "Chocotonic", "Wakes a sleeping bird but lowers affection. Serve alone."},
    [4389] = {3, "San d'Oria Carrot", "May affect one of the four attributes."},
    [5607] = {3, "Vomp Carrot", "Helps strength and endurance at the expense of mental stats."},
    [5608] = {3, "Zegham Carrot", "Helps mental stats at the expense of strength and endurance."},
    [2203] = {3, "Cupid Worm", "Raises affection at the expense of physical stats."},
    [2205] = {3, "Gregarious Worm", "Provides energy but can lower mental stats."},
    [2204] = {3, "Parasite Worm", "Rerolls a gene and can lower a stat."},
    [2568] = {3, "Lethe Consomme", "May permanently erase a learned ability."},
    [2569] = {3, "Lethe Potage", "May permanently erase a learned ability."},
}

function M.gil(amount)
    return tostring(amount):reverse():gsub('(%d%d%d)', '%1,'):reverse():gsub('^,', '') .. ' gil'
end

-- A shop result replaces all earlier quotes, even when the offer list is empty.
function M.catalog(b)
    local account = b.extra.account and b.extra.account[1]
    local guard = b.extra.guard and b.extra.guard[1]
    if not account or #b.extra.account ~= 1 or not guard or guard.a == 0 or b.enabled ~= 1 then return end
    local stock = { list={}, byId={}, gil=account.a, slots=account.b }
    local held = {}
    for _, food in ipairs(b.foods) do held[food.id] = food.count end
    for _, food in ipairs(b.extra.risk or {}) do held[food.a] = food.b end
    for _, source in ipairs({'shop', 'auction'}) do
        for _, x in ipairs(b.extra[source] or {}) do
            local info = descriptions[x.a]
            if info then
                -- The second command field contains both the price and the
                -- quantity in a signed 32-bit integer. Reject ambiguous rows.
                if stock.byId[x.a] or x.b < 1 or x.b > 21474835 or x.c < 1 or x.c > 99 then return end
                local item = {
                    id=x.a, price=x.b, limit=x.c, held=held[x.a] or 0,
                    source=source == 'auction' and 'Simulated AH' or 'NPC shop',
                    group=info[1], name=info[2], effect=info[3],
                    max=account.b > 0 and math.min(x.c, math.floor(account.a/x.b)) or 0,
                }
                stock.byId[x.a] = item
                stock.list[#stock.list+1] = item
            end
        end
    end
    table.sort(stock.list, function(a,b)
        if a.price == b.price then return a.id < b.id end
        return a.price < b.price
    end)
    return stock
end

-- The confirmation belongs to one specific quoted snapshot. A refreshed or
-- expired selection must be reviewed again, even when the price is unchanged.
function M.confirmed(s, id, packed)
    local stock, choice, confirm = s.bird.stock, s.choose, s.confirm
    local item = stock and stock.byId[id]
    return s.shopping and item and choice and choice.item == item and confirm and
        confirm.action == 'buy' and confirm.arg == id and confirm.slot == packed and
        choice.qty >= 1 and choice.qty <= item.max and choice.qty == math.floor(choice.qty) and
        packed == item.price*100 + choice.qty
end

local function detail(s, stock, y, kind, ui, review)
    local c, choice, w = ui.colors, s.choose, ui.width()
    local item = choice.item
    ui.itemIcon(item.id, 0, y, 33)
    if ui.button('allSupplies', w-92, y+3, 92, 'All supplies') then s.choose = nil end
    ui.text(40, y+8, item.name, c.gold, 16, true, w-136)
    y = ui.note(y+39, item.effect, c.text)
    y = ui.note(y, item.source .. '  /  ' .. M.gil(item.price) .. ' each  /  ' .. item.held .. ' on hand', c.dim)
    y = ui.heading(y+3, 'Quantity', 'Stack limit ' .. item.limit)
    local half = math.floor(w/2)
    if ui.button('minusQty', 0, y, 43, '-', choice.qty == 1 and 'off') then choice.qty = choice.qty-1 end
    if ui.button('plusQty', half-3, y, 43, '+', choice.qty >= item.max and 'off') then choice.qty = choice.qty+1 end
    if ui.button('maxQty', half+47, y, w-half-47, 'Max  ' .. item.max, item.max < 1 and 'off') then choice.qty = item.max end
    ui.box(47,y,half-54,26,c.panel,3)
    ui.text(47, y+3, tostring(choice.qty), c.gold, 18, true, half-54, .5)
    y = y+33
    local width = (w-15)/4
    for i, n in ipairs({1, 3, 6, 12}) do
        local style = n > item.max and 'off' or n == choice.qty and 'on'
        if ui.button('qty' .. n, (i-1)*(width+5), y, width, 'x' .. n, style) then choice.qty = n end
    end
    local total = item.price * choice.qty
    local enough = choice.qty <= item.max
    y = y+34
    ui.box(0,y,w,29,c.wood,4)
    ui.text(8,y+6,'Total',c.text,15,true,w/3)
    ui.text(8,y+5,M.gil(total),c.gold,17,true,w-16,1)
    y = y+35
    if stock.slots < 1 then
        y = ui.note(y, 'Make room for one stack in inventory.', c.warn)
    elseif not enough then
        y = ui.note(y, 'You need ' .. M.gil(total-stock.gil) .. ' more for this order.', c.warn)
    else
        y = ui.note(y, M.gil(stock.gil-total) .. ' remaining. Feed from inventory under Care.', c.mint)
    end
    if ui.button('reviewBuy', 0, y, w, 'Review purchase', not enough and 'off' or kind or 'on') then
        local detailText = 'Spend ' .. M.gil(total) .. ' at ' .. M.gil(item.price) .. ' each (' .. item.source ..
            ')? The order goes to inventory. You will have ' .. M.gil(stock.gil-total) .. ' left.'
        review('buy', item.id, item.price*100+choice.qty, 'Buy ' .. choice.qty .. ' x ' .. item.name .. '?',
            detailText, 'Buy now')
    end
    return y+33
end

function M.draw(s, b, y, kind, ui, review)
    local stock, c = b.stock, ui.colors
    if s.pending then return y end
    if not s.fresh or not stock then
        return ui.note(y, s.active and 'No current prices. Refresh the stable to check again.' or 'Checking prices...', c.dim)
    end
    if s.choose and s.choose.item then return detail(s, stock, y, kind, ui, review) end
    if #stock.list == 0 then return ui.note(y, 'No supplies available from the trainer on this world.', c.dim) end
    local w = (ui.width()-10)/3
    for i, title in ipairs(groups) do
        if ui.button('stockGroup' .. i, (i-1)*(w+5), y, w, title, i == s.group and 'on') then s.group = i end
    end
    y = ui.heading(y+35, 'Chocobo supplies', 'Best eligible unit price')
    local any = false
    for _, item in ipairs(stock.list) do
        if item.group == s.group then
            any = true
            if ui.offer(y, item, M.gil) then s.choose = {item=item, qty=1} end
            y = y+44
        end
    end
    if not any then return ui.note(y, 'No eligible offers here. Try another category or check your world settings.', c.dim) end
    return ui.note(y+1, 'The trainer compares NPC shop and simulated auction house prices for your character.', c.dim)
end

return M
