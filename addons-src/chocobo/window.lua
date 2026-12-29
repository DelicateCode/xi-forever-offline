-- Ashita overlay. The scene, meters and controls all use the same complete snapshot.
local imgui = require('imgui')
local M = {}
local C = {
    base = '#181823', panel = '#232235', card = '#322F46', hover = '#48415A', edge = '#51445B',
    rim = '#67536A', shade = '#110F1B', wood = '#422E32', brass = '#945D3C', gilt = '#D29552',
    text = '#FFF4DF', dim = '#C9C2D3', gold = '#FFDA8D', dark = '#412521', mint = '#79DEBB',
    rose = '#FF91A5', amber = '#FFC064', warn = '#FFAD96', sky = '#96CAFF', off = '#A29AAC',
    glint = '#FFF3BE', vellum = '#FFDD91',
}

-- Tiny pixel details drawn in the same units as the text. Compile each colour
-- run once instead of visiting every pixel of every icon on every frame.
local ink = { f=C.gold, w=C.glint, a='#FFAB39', s='#DE7232', d='#8C4433', b=C.dark,
    p=C.rose, m=C.mint, t='#439D8F', r='#D55068', v=C.sky, c='#69B3E5' }
local function glyph(lines)
    local spans = {}
    for y, row in ipairs(lines) do
        local x = 1
        while x <= #row do
            local xx, ch = x+1, row:sub(x,x)
            while row:sub(xx,xx) == ch do xx = xx+1 end
            if ink[ch] then spans[#spans+1] = {x-1, y-1, xx-x, ink[ch]} end
            x = xx
        end
    end
    return spans
end
local feather = glyph({
    '         ffff', '       fwwwwf', '     ffwwwfad', '    fwwfwfad ', '   fwwfwfaaad',
    '   fwfwfaasd ', '  fffwfaasd  ', '  ffwfasd    ', '  fwwaassd   ', '  wwasdd     ',
    ' wwsd        ', ' wd          ', 'd            ',
})
local sun = glyph({'   f   ',' a   a ','  fff  ','afwwffa','  fff  ',' a   a ','   f   '})
local clock = glyph({'  aaa  ',' a   a ','a  w  a','a  ww a','a     a',' a   a ','  aaa  '})
local coin = glyph({'  aaa  ',' afwfa ','afwfafa','afffafa','afafffa',' saaas ','  sss  '})
local stats = {
    Energy=glyph({'   mm  ','  mw   ',' mm    ',' mmmmm ','    mt ','   mt  ','  mt   '}),
    Fullness=glyph({'   d mm','   dm  ',' ff ff ','awfffaa','afaaaas',' saaas ','  s s  '}),
    Affection=glyph({' pp pp ','pwppppp','ppppppr','ppppprr',' ppppr ','  ppr  ','   r   '}),
}
local trainIcons = {
    stories=glyph({'   a   ','ff   ff','fwfffwf','fwafaaf','ffafaff','aaafaaa','   s   '}),
    scold=glyph({'   pp  ','   pp  ','   pp  ','   pr  ','       ','   pp  ','   pr  '}),
    compete=glyph({'vcc vv ','vcc vv ','v  vvcc','v  vvcc','v      ','v      ','v      '}),
}
local foot = glyph({'   aa  ','   ffa ','  fffa ','  afa  ','       ',' aa    ',' as    '})
local ages = { 'Egg', 'Chick', 'Adolescent', 'Adult', 'Adult', 'Adult', 'Retirement' }
local towns = { "San d'Oria", 'Bastok', 'Windurst' }
local colors = { [0] = 'Yellow', 'Black', 'Blue', 'Red', 'Green' }
local traits = { [0] = 'Very easygoing', 'Ill-tempered', 'Very patient', 'Quite sensitive', 'Enigmatic' }
local talents = { 'Gallop', 'Canter', 'Burrow', 'Bore', 'Auto Regen', 'Treasure Finder' }
local walks = { 'Short walk', 'Regular walk', 'Long walk' }
local cost = { '24-30', '32-40', '38-48' }
local conditions = { 'Injured', 'Sick', 'Stomachache', 'Lonely', 'High spirits', 'Sleeping', 'Very ill',
    'Bored', 'Spoiled', 'Run away', 'Lovesick', 'Crying at night', 'Full of energy', 'Bright and focused' }
local plans = { [0] = 'Basic care', 'Rest', 'Take a walk', 'Listen to music', 'Exercise alone', 'Exercise in a group',
    'Play with children', 'Play with chocobos', 'Carry packages', 'Exhibit to the public', 'Deliver messages',
    'Dig for treasure', 'Act in a play' }
local focus = { [0] = 'All four attributes', 'Recovery', 'Strength and endurance', 'Discernment and receptivity',
    'Strength', 'Endurance', 'Discernment', 'Receptivity', 'Strength and endurance', 'Discernment and receptivity',
    'Strength', 'Discernment', 'Receptivity' }
local tabs = { 'Care', 'Schedule', 'Growth', 'Trainer', 'Log' }

local function birdName(b)
    if b.stage == 0 then return "Biscuit's stable" end
    if b.stage == 1 then return 'Chocobo egg' end
    if b.firstName == '' or (b.firstName == 'Chocobo' and b.lastName == 'Chocobo') then
        return b.stage == 2 and 'Little chick' or 'Your chocobo'
    end
    return b.firstName .. b.lastName
end
local function duration(sec)
    local m = math.ceil(sec / 60)
    if m < 60 then return m .. 'm' end
    return math.floor(m / 60) .. 'h' .. (m % 60 > 0 and ' ' .. (m % 60) .. 'm' or '')
end

local function flag(b, i)
    return math.floor(b.conditions / 2^i) % 2 == 1
end

local function slotInfo(b, slot)
    local byte = math.floor(b.carePlan / 256^(3-slot)) % 256
    if byte < 16 then return 0, 7 end
    return byte % 16, math.floor(byte / 16)
end

function M.new(s, gfx, scene, assets, trainer, names, esc)
    local X, Y, W, k
    local function text(x, y, str, color, size, bold, w, align)
        size = size or 14
        local font = size * k
        if w then
            str = gfx.fit(str, font, w * k, bold)
            if align then x = x + align * (w - gfx.width(str, font, bold) / k) end
        end
        gfx.text(X + x * k, Y + y * k, gfx.col(color), str, font, bold)
    end
    local function box(x, y, w, h, fill, rounding)
        if w > 0 and h > 0 then
            gfx.rect(X + x*k, Y + y*k, X + (x+w)*k, Y + (y+h)*k, gfx.col(fill), (rounding or 0)*k)
        end
    end
    local function mark(icon, x, y, step)
        for _, run in ipairs(icon) do
            box(x+run[1]*step, y+run[2]*step, run[3]*step, step, run[4])
        end
    end
    local function diamond(x, y, color)
        box(x-1,y-3,2,6,color)
        box(x-3,y-1,6,2,color)
    end
    local function face(x, y, w, h, lit, over, off)
        local fill = lit and (over and C.glint or C.vellum) or (off and C.panel or over and C.hover or C.card)
        local rim = lit and C.gilt or off and C.panel or over and C.gilt or C.edge
        box(x, y+1, w, h-1, lit and C.brass or C.shade, 4)
        box(x, y, w, h-2, rim, 4)
        box(x+1, y+1, w-2, h-4, fill, 3)
        if not off then box(x+4, y+1, w-8, 1, lit and C.glint or over and C.gilt or C.rim) end
    end
    local function button(id, x, y, w, label, kind, sub, style)
        local h = sub and 42 or 27
        imgui.SetCursorScreenPos({ X + x*k, Y + y*k })
        local clicked = imgui.InvisibleButton('##stable_' .. id, { w*k, h*k })
        local over = imgui.IsItemHovered and imgui.IsItemHovered()
        local lit, off = kind == 'on', kind == 'off'
        if style == 'line' or style == 'page' then
            local tab = style == 'page'
            if over or lit or tab then box(x, y, w, h-1, lit and C.wood or over and C.card or C.panel, 3) end
            box(x+1, y+h-2, w-2, lit and 2 or 1, lit and C.amber or over and C.gilt or C.edge)
            text(x+2, y+5, label, off and C.off or lit and C.gold or over and C.text or C.dim, 14, lit, w-4, .5)
            return clicked and not off
        end
        face(x, y, w, h, lit, over, off)
        local fg = off and C.off or lit and C.dark or over and C.gold or C.text
        local labelWidth = gfx.width(label,14*k,true)/k
        local icon = trainIcons[id] or (id:match('^walk%d$') and foot)
        local withIcon = icon and not off and labelWidth+27 <= w
        local pad = withIcon and 18 or 0
        if withIcon then mark(icon, x+(w-labelWidth-pad)/2, y+6, 2) end
        text(x+3+pad, y+5, label, fg, 14, true, w-6-pad, .5)
        if sub then
            local shade = off and C.off or lit and C.dark or icon and C.gold or C.dim
            text(x+3, y+21, sub, shade, 13, false, w-6, .5)
        end
        return clicked and not off
    end
    local function note(y, str, color)
        local line = ''
        for word in str:gmatch('%S+') do
            local longer = line == '' and word or line .. ' ' .. word
            if line ~= '' and gfx.width(longer, 14*k) > (W-4)*k then
                text(2, y, line, color, 14, false, W-4)
                y, line = y+18, word
            else
                line = longer
            end
        end
        text(2, y, line, color, 14, false, W-4)
        return y+23
    end
    local function meter(x, y, width, name, amount, max, color)
        local value = tostring(amount)
        local room = width-gfx.width(value,14*k,true)/k-4
        local icon = stats[name]
        local inset = icon and gfx.width(name,13*k,true)/k+17 <= room and 17 or 0
        if inset > 0 then mark(icon, x, y, 2) end
        text(x+inset, y, name, C.text, 13, true, room-inset)
        text(x, y-1, value, color, 14, true, width, 1)
        local fill = math.max(0, math.min(width-2, (width-2)*amount/max))
        box(x, y+18, width, 9, C.shade, 2)
        box(x+1, y+19, width-2, 7, C.edge, 1)
        box(x+1, y+19, fill, 7, color, 1)
        box(x+2, y+20, fill-2, 1, 'rgba(255,255,255,0.55)')
        box(x+1, y+24, fill, 2, 'rgba(46,14,43,0.23)')
        for tick=1,3 do box(x+width*tick/4, y+19, 1, 7, 'rgba(23,11,29,0.5)') end
    end
    local function heading(y, title, detail)
        local size = gfx.width(title,15*k,true)/k
        local right = detail and gfx.width(detail,13*k)/k or 0
        diamond(5, y+8, C.gilt)
        text(14, y, title, C.gold, 15, true, W-16)
        if detail and size+right+27 > W then
            text(14, y+18, detail, C.dim, 13, false, W-16)
            return y+40
        end
        if detail then text(2, y+1, detail, C.dim, 13, false, W-4, 1) end
        box(size+23,y+8,W-size-right-(detail and 34 or 25),1,C.edge)
        return y+23
    end
    local function filter(y, buffer)
        if not imgui.InputText then return y end
        text(2, y+3, 'Find', C.dim, 13)
        imgui.SetCursorScreenPos({X+44*k, Y+y*k})
        if imgui.SetNextItemWidth then imgui.SetNextItemWidth((W-46)*k) end
        imgui.InputText('##stable_name_filter', buffer, 16)
        return y+32
    end
    local function itemIcon(id, x, y, size)
        box(x,y,size,size,C.brass,4)
        box(x+1,y+1,size-2,size-2,C.base,3)
        box(x+3,y+1,size-6,1,C.gilt)
        scene.itemIcon(gfx, assets, id, X+(x+2)*k, Y+(y+2)*k, (size-4)*k)
    end
    local function offer(y, item, gil)
        local id, cost = 'offer' .. item.id, gil(item.price)
        imgui.SetCursorScreenPos({X, Y+y*k})
        local clicked = imgui.InvisibleButton('##stable_' .. id, {W*k, 40*k})
        local over = imgui.IsItemHovered and imgui.IsItemHovered()
        box(0, y, W, 40, over and C.hover or C.panel, 4)
        itemIcon(item.id,4,y+3,34)
        local right = math.max(76, gfx.width(cost, 14*k, true)/k+16)
        text(45, y+4, item.name, C.text, 14, true, W-right-54)
        local source = item.source .. '  /  ' .. item.held .. ' on hand'
        text(45, y+21, source, C.dim, 13, false, W-right-54)
        face(W-right-4, y+5, right, 31, over, over, false)
        text(W-right, y+12, cost, over and C.dark or C.gold, 14, true, right-8, .5)
        return clicked
    end
    local function pendingMessage()
        local request = s.pending and s.pending.kind
        if request == 'buy' then return 'Waiting for the trainer to confirm your purchase...' end
        if request == 'shop' then return 'Checking prices and inventory...' end
        return 'Checking with the stable...'
    end
    local function account(y, gil, free)
        mark(coin, 1, y+1, 2)
        text(22, y, gil, C.gold, 15, true, W-148)
        text(W-128, y+1, free, C.dim, 13, false, 126, 1)
        return y+23
    end
    local service = trainer.new(s, {button=button, heading=heading, note=note, filter=filter,
        colors=C, birdName=birdName, duration=duration, width=function() return W end, offer=offer, text=text,
        account=account, itemIcon=itemIcon, box=box}, names)
    local function confirm(y, kind)
        local pick = s.confirm
        if pick.title then
            local extraStep = pick.permanent and not pick.ack
            y = heading(y, pick.title)
            y = note(y, pick.detail, pick.permanent and C.warn or C.text)
            if pick.permanent then y = note(y, 'This cannot be undone.', C.warn) end
            local w = (W-6)/2
            if button('cancel', 0, y, w, 'Cancel') then s.confirm = nil end
            local id = (extraStep and 'review_' or 'confirm_') .. pick.action
            if button(id, w+6, y, w, extraStep and 'I understand' or pick.submit, kind or 'on') then
                if extraStep then pick.ack = true else s.visit(pick.action, pick.arg, pick.slot, pick.days) end
            end
            return y+34
        end
        local report = pick.action == 'report'
        y = heading(y, report and 'Collect the daily report?' or ('Feed ' .. pick.name .. '?'))
        y = note(y, report and 'Apply all due days now and skip their report scenes. Visit the trainer instead to watch them.'
            or 'Biscuit will use one from your inventory.', C.text)
        local w = (W-6)/2
        if button('cancel', 0, y, w, 'Cancel') then s.confirm = nil end
        if button('confirm_' .. pick.action, w+6, y, w, report and 'Collect report' or 'Feed one', kind or 'on') then
            s.visit(pick.action, pick.id)
        end
        return y+32
    end
    local function care(b, y, kind)
        if s.choose and s.choose.meal then return service.meal(b, y, kind, s.choose.meal) end
        local egg, asleep = b.stage == 1, flag(b, 5)
        if button('watch', 0, y, W, egg and 'Watch over the egg' or 'Watch over    /    3-4 energy', kind or 'on') then
            s.visit('watch')
        end
        y = y+34
        if egg then return note(y, 'Keep the nest warm for free. Feeding and walks unlock after hatching.', C.dim) end
        if not asleep then
            local n = math.min(3, b.stage-1)
            local width = (W - 6*(n-1))/n
            for i = 1, n do
                if button('walk' .. i, (width+6)*(i-1), y, width, walks[i], kind, cost[i] .. ' energy') then
                    s.visit('walk', i)
                end
            end
            y = y+49
        end
        y = service.training(b, y, kind)
        y = heading(y, 'Feed from inventory', asleep and 'Sleeping' or nil)
        local full = b.hunger >= 224
        if full and not b.extra.guard then return note(y, 'Your chocobo is full.', C.dim) end
        if full then y = note(y, 'Full. Force-feeding gives no energy and risks a stomachache.', C.warn) end
        y = service.meal(b, y, kind)
        local empty = true
        for _, f in ipairs(b.foods) do
            if not asleep or f.id == 2197 then
                empty = false
                box(0,y,W,34,C.panel,3)
                itemIcon(f.id, 3, y+2, 30)
                local count = 'x' .. f.count
                local cw = gfx.width(count,14*k,true)/k
                text(39, y+9, f.name, C.text, 14, false, W-123-cw)
                text(W-77-cw, y+9, count, C.gold, 14, true)
                if button('food' .. f.id, W-68, y+4, 64, full and 'Review' or 'Feed', kind) then
                    service.feeding(b, f.id, f.name)
                end
                y = y+38
            end
        end
        if empty and (not b.extra.risk or asleep) then
            return note(y, asleep and 'Chocotonic can wake your chocobo.' or
                'Put food such as Gysahl Greens in your inventory and refresh.', C.dim)
        end
        return service.special(b, y, kind)
    end
    local function schedule(b, y, kind)
        local edit = s.edit
        if not edit then
            y = heading(y, 'Today', plans[b.lockedPlan] or 'Basic care')
            y = note(y, 'These four plans start tomorrow, in order.', C.dim)
            for slot = 0, 3 do
                local plan, days = slotInfo(b, slot)
                text(2, y+5, tostring(slot+1), C.gold, 14, true)
                text(24, y+5, plans[plan] or 'Basic care', C.text, 14, false, W-156)
                text(W-127, y+5, days .. (days == 1 and ' day' or ' days'), C.dim, 14, false, 56)
                if button('edit' .. slot, W-64, y, 64, 'Edit', kind) then
                    s.edit = { slot = slot, plan = plan, days = days }
                end
                y = y+32
            end
            return y
        end
        y = heading(y, 'Slot ' .. (edit.slot+1), focus[edit.plan])
        local count = ({1,4,10,13,13,13})[b.stage] or 1
        local w = (W-6)/2
        for i = 0, count-1 do
            if button('plan' .. i, (i%2)*(w+6), y+32*math.floor(i/2), w, plans[i], i == edit.plan and 'on') then
                edit.plan = i
            end
        end
        y = heading(y+32*math.ceil(count/2)+2, 'Raising days')
        local dayWidth = (W-30)/7
        for i = 1, 7 do
            if button('days' .. i, (i-1)*(dayWidth+5), y, dayWidth, tostring(i), edit.days == i and 'on') then
                edit.days = i
            end
        end
        y = y+36
        if button('discard', 0, y, w, 'Cancel') then s.edit = nil end
        if button('save', w+6, y, w, 'Save plan', kind or 'on') then s.visit('plan', edit.plan, edit.slot, edit.days) end
        return y+34
    end
    local function growth(b, y)
        y = heading(y, 'Growth', '1 day = ' .. duration(b.dayLength))
        local w = (W-12)/4
        for i = 1, 4 do
            local x, current = (w+4)*(i-1), i == math.min(b.stage, 4)
            face(x, y, w, 24, current, false, false)
            text(x+2, y+4, ages[i], current and C.dark or C.dim, 13, current, w-4, .5)
        end
        y = y+31
        if b.stage == 1 then return note(y, 'Still incubating. Check the daily report for changes.', C.dim) end
        local width = (W-16)/2
        meter(0, y, width, 'Strength', b.strength, 255, C.amber)
        meter(width+16, y, width, 'Endurance', b.endurance, 255, C.mint)
        meter(0, y+35, width, 'Discernment', b.discernment, 255, C.sky)
        meter(width+16, y+35, width, 'Receptivity', b.receptivity, 255, C.rose)
        y = heading(y+72, traits[b.personality] or 'Temperament', b.stage >= 3 and colors[b.color] or 'Chick')
        local known = { talents[b.ability1], talents[b.ability2] }
        local progress = b.extra.progress and b.extra.progress[1]
        if progress then
            local marks = {}
            for i, label in ipairs({'Large talons', 'Full tail', 'Large beak'}) do
                if math.floor(progress.a / 2^(i-1)) % 2 == 1 then marks[#marks+1] = label end
            end
            if b.stage >= 4 and #marks > 0 then
                local span = (W+5)/#marks
                for i, label in ipairs(marks) do
                    local x = (i-1)*span
                    box(x,y,span-5,22,C.wood,3)
                    text(x+2,y+4,label,C.gold,13,true,span-9,.5)
                end
                y = y+28
            end
            if progress.c > 0 then y = note(y, progress.c .. '% lower energy cost from gear.', C.mint) end
        end
        return note(y, known[1] and table.concat(known, '  /  ') or known[2] or 'No abilities learned yet.', C.dim)
    end
    local function body(b, y)
        local due = b.created + b.day * b.dayLength - b.now - (s.now-b.at)
        local ready = s.available() and s.fresh
        local kind = not ready and 'off' or nil
        if b.stage > 1 then
            local w = (W-24)/3
            meter(0, y, w, 'Energy', b.energy, 100, C.mint)
            meter(w+12, y, w, 'Fullness', b.hunger, 255, C.amber)
            meter((w+12)*2, y, w, 'Affection', b.affection, 255, C.rose)
            y = y+34
        end
        local flags = {}
        for i, name in ipairs(conditions) do if flag(b, i-1) then flags[#flags+1] = name end end
        if flag(b, 30) then flags[#flags+1] = 'Overfed / check the next report' end
        if #flags > 0 then y = note(y, table.concat(flags, '  /  '), C.warn) end
        local retired = b.stage == 7
        local finishing = b.extra.guard and b.extra.guard[1].b == 4
        local report = finishing and 'Retirement pending' or retired and 'Ready to retire' or due <= 0 and 'Daily report ready' or 'Next report in ' .. duration(due)
        mark(clock, 2, y+6, 2)
        text(22, y+5, report, C.gold, 14, true, W-108)
        if button('refresh', W-82, y, 82, 'Refresh', not s.available() and 'off') then s.refresh() end
        y = y+33
        if s.pending then y = note(y, pendingMessage(), C.dim)
        elseif s.message and s.tab ~= 'Log' then y = note(y, s.message, s.success and C.mint or C.warn) end
        local pending = s.confirm and s.confirm.action
        if due <= 0 and (pending == 'feed' or pending == 'special' or pending == 'force' or pending == 'meal' or pending == 'forcemeal') then
            s.confirm = nil
        end
        if s.confirm then return confirm(y, kind) end
        local tw = (W-16)/5
        for i, tab in ipairs(tabs) do
            local title = tab == 'Schedule' and tw < 74 and 'Plan' or tab
            if button('tab' .. tab, (tw+4)*(i-1), y, tw, title, tab == s.tab and 'on') then
                if tab ~= s.tab then s.edit, s.choose, s.shopping = nil, nil, false end
                s.tab = tab
            end
        end
        y = y+36
        if s.tab == 'Log' then
            if #s.recent == 0 then return note(y, 'Visits during this session will appear here.', C.dim) end
            for i, row in ipairs(s.recent) do
                y = note(y, row.text, row.ok and C.mint or C.warn)
                if row.action and row.stage == b.stage then
                    local label = row.action == 'walk' and 'Replay walk' or row.action == 'buy' and 'Replay delivery' or
                        row.action == 'quest' and 'Replay search' or 'Replay feeding'
                    if button('replay' .. i, 0, y, 124, label, s.pending and 'off') then s.replay(row) end
                    text(134, y+5, 'Animation only', C.dim, 14)
                    y = y+33
                end
                y = y+4
            end
            return y
        end
        if s.tab == 'Growth' then return growth(b, y) end
        if s.tab == 'Trainer' then return service.services(b, y, kind, due <= 0 or flag(b,9)) end
        if finishing then return note(y, 'Rewards delivered. Open Trainer to finish retirement.', C.dim) end
        if retired then return note(y, b.extra.guard and 'Open Trainer to retire your bird or collect its rewards.' or 'Speak with your trainer to finish retirement.', C.dim) end
        if due <= 0 then
            if button('review', 0, y, W, 'Review daily report', kind or 'on') then s.confirm = { action = 'report' } end
            return y+32
        end
        if flag(b, 9) then return note(y, 'Your chocobo is away. Check the next report.', C.dim) end
        if s.tab == 'Schedule' then return schedule(b, y, kind) end
        return care(b, y, kind)
    end
    local function layout()
        local b = s.bird or { stage = 0, color = 0 }
        local active = b.stage > 0 and b.enabled == 1
        local y = active and 49 or 39
        local band = y-4
        box(0,0,W,band,C.panel,4)
        box(0,0,4,band,C.brass,2)
        box(1,4,1,band-8,C.gold)
        mark(feather, 10, math.floor((band-26)/2), 2)
        text(44, active and 2 or 7, birdName(b), C.gold, 19, true, W-(active and 141 or 50))
        if active then
            box(W-90,8,84,29,C.brass,4)
            box(W-89,9,82,27,C.wood,3)
            mark(sun,W-83,15,2)
            text(W-67, 15, 'Day ' .. b.day, C.gold, 14, true, 59, .5)
            local sep = W < 356 and ' / ' or '   /   '
            local info = (towns[b.location] or 'Stable') .. sep .. ages[b.stage]
            if b.stage > 1 then info = info .. sep .. (b.sex == 1 and 'Female' or 'Male') end
            text(44, 24, info, C.dim, 13, false, W-138)
        end
        local motion = s.motion
        local elapsed = motion and s.now-motion.at or 0
        scene.draw(gfx, assets, X, Y+y*k, W*k/200, b, motion and motion.kind or 'idle', elapsed, s.now,
            motion and motion.arg or 0, motion and motion.oldColor or b.color, motion and motion.partnerColor,
            motion and motion.oldStage, motion and motion.oldTraits)
        local height = W*116/200
        box(0,y-1,W,1,C.brass)
        box(0,y+height,W,1,C.brass)
        for _, x in ipairs({0,W-2}) do
            box(x, y, 2, height, C.brass)
            local left = x == 0 and 0 or W-13
            box(x, y, 2, 13, C.gold)
            box(x, y+height-13, 2, 13, C.gold)
            box(left, y, 13, 2, C.gold)
            box(left, y+height-2, 13, 2, C.gold)
        end
        y = y + height + 11
        if active then return body(b, y) end
        if not s.who then return note(y, 'Log in to your character to visit the stable.', C.dim) end
        if s.pending or (not s.active and not s.bird) then return note(y, pendingMessage(), C.dim) end
        if s.message then y = note(y, s.message, s.success and C.mint or C.warn) end
        if s.bird then
            if b.enabled == 0 then
                y = note(y, 'Raising is unavailable here. For an Era character, visit the trainer in game.', C.dim)
            elseif b.extra.guard then
                local kind = not (s.available() and s.fresh) and 'off' or nil
                if s.confirm then return confirm(y, kind) end
                local latest = s.recent[1]
                if latest and latest.action == 'buy' and latest.stage == 0 then
                    if button('replay1', 0, y, 124, 'Replay delivery') then s.replay(latest) end
                    text(134, y+5, 'Animation only', C.dim, 14)
                    y = y+33
                end
                if button('refresh', W-82, y, 82, 'Refresh', not s.available() and 'off') then s.refresh() end
                text(2,y+5,'Trainer services',C.gold,15,true,W-90)
                y = y+34
                return service.services(b, y, kind)
            else
                y = heading(y, 'Ready for an egg')
                y = note(y, 'Check your delivery box or buy an egg from Dabih Jajalioh in Ru\'Lude Gardens. Trade it to a trainer, then refresh.', C.text)
                y = note(y, 'Hantileon in Southern San d\'Oria, Zopago in Bastok Mines or Pulonono in Windurst Woods.', C.dim)
            end
        end
        if button('refresh', 0, y, W, 'Refresh', not s.available() and 'off' or 'on') then s.refresh() end
        return y+32
    end
    local style = {
        ImGuiCol_WindowBg = C.base, ImGuiCol_TitleBg = C.panel, ImGuiCol_TitleBgActive = C.card,
        ImGuiCol_Text = C.text, ImGuiCol_Border = C.edge, ImGuiCol_ScrollbarGrab = C.edge,
        ImGuiCol_ScrollbarGrabHovered = C.sky, ImGuiCol_ScrollbarGrabActive = C.gold,
    }
    local function render()
        local always, first = ImGuiCond_Always or 1, ImGuiCond_FirstUseEver or 4
        imgui.SetNextWindowSize({ 200*(s.resize or 2)+36, 670 }, s.resize and always or first)
        s.resize = nil
        if imgui.SetNextWindowSizeConstraints then imgui.SetNextWindowSizeConstraints({336,260}, {836,4000}) end
        local pushed = 0
        for key, col in pairs(style) do
            if _G[key] and pcall(imgui.PushStyleColor, _G[key], gfx.parse(col)) then pushed = pushed+1 end
        end
        local flags = (ImGuiWindowFlags_AlwaysVerticalScrollbar or 16384) + (ImGuiWindowFlags_NoCollapse or 32)
        local visible = imgui.Begin('Chocobo Raising###xifo_chocobo', s.open, flags)
        if esc then esc.window(imgui, 'chocobo', s.open) end
        local ok, err = pcall(function()
            if not visible then return end
            gfx.begin(s.now)
            gfx.sweep()
            if s.scrollTop and imgui.SetScrollY then imgui.SetScrollY(0) end
            s.scrollTop = false
            local avail = gfx.pair(imgui.GetContentRegionAvail())
            X, Y = gfx.pair(imgui.GetCursorScreenPos())
            k = math.max(.8, math.min(2.5, gfx.base()/13, avail/302))
            W = avail/k
            local height = layout()
            imgui.SetCursorScreenPos({X,Y})
            imgui.Dummy({avail, height*k})
        end)
        gfx.clip()
        pcall(gfx.finish)
        imgui.End()
        if pushed > 0 then imgui.PopStyleColor(pushed) end
        if not ok then error(err, 0) end
    end
    return { render = render }
end

return M
