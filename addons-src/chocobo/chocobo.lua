-- Chocobo Raising for Ashita v4. OPTIONS > Addons or /addon load chocobo.
-- /chocobo toggles the window. Also show, hide, refresh and size 1.5 to 3.
-- The home world handles every request using its own raising system.
addon.name = 'chocobo'
addon.version = '1.2.1'
addon.author = 'XI: Forever Offline'
addon.desc = 'Chocobo Raising with Biscuit. Open /chocobo for care, supplies, training, breeding, whistle registration and retirement.'
addon.link = 'https://xiforever.com'

require('common')
local root = addon.path or debug.getinfo(1, 'S').source:sub(2):gsub('[^\\/]*$', '')
if not root:match('[\\/]$') then root = root .. '\\' end
local function part(name) return dofile(root .. name .. '.lua') end
local gfx = part('gfx')
local esc = part('xifo_escape') -- Escape closes the window (the choice is in the Squads menu's Options)
local stable = part('stable').new(function(command)
    AshitaCore:GetChatManager():QueueCommand(1, command)
end, part('supplies'))
local window = part('window').new(stable, gfx, part('scene'), root .. 'assets\\', part('trainer'), part('names'), esc)

local function character()
    local party = AshitaCore:GetMemoryManager():GetParty()
    local id = tonumber(party:GetMemberServerId(0))
    local zone = tonumber(party:GetMemberZone(0))
    local name = party:GetMemberName(0)
    if id and id > 0 and zone and zone > 0 and name and name ~= '' then
        return name .. '_' .. tostring(id) .. '_' .. tostring(zone)
    end
end

ashita.events.register('unload', 'chocobo_unload', function()
    gfx.release()
end)

ashita.events.register('command', 'chocobo_command', function(e)
    local args = e.command:args()
    if (args[1] or ''):lower() ~= '/chocobo' then return end
    e.blocked = true
    local verb = (args[2] or ''):lower()
    if verb == '' or verb == 'toggle' then
        stable.open[1] = not stable.open[1]
    elseif verb == 'show' or verb == 'open' or verb == 'refresh' then
        stable.open[1] = true
        if not stable.pending then stable.refresh() end
    elseif verb == 'hide' or verb == 'close' then
        stable.open[1] = false
    elseif verb == 'size' and tonumber(args[3]) then
        stable.resize = math.max(1.5, math.min(3, tonumber(args[3])))
        stable.open[1] = true
    else
        print('[Chocobo Raising] /chocobo, /chocobo show, /chocobo hide, /chocobo refresh, /chocobo size 1.5 to 3')
    end
end)

ashita.events.register('packet_in', 'chocobo_zone', function(e)
    if e.id == 0x00A then
        stable.reset(nil)
        stable.zoneUntil = os.clock() + 2
    end
end)

ashita.events.register('text_in', 'chocobo_text', function(e)
    if stable.receive(e.message or e.message_modified) then e.blocked = true end
end)

esc.register('chocobo')

local function present()
    esc.frame()
    local now = os.clock()
    if stable.open[1] or stable.pending then
        local ok, who = pcall(character)
        stable.tick(now, ok and who or nil)
        if stable.open[1] then window.render() end
    else
        stable.active, stable.confirm, stable.edit = false, nil, nil
        if gfx.count() > 0 then gfx.now = now gfx.sweep() end
    end
end

ashita.events.register('d3d_present', 'chocobo_present', function()
    local ok, err = pcall(present)
    if not ok and stable.lastError ~= err then
        stable.lastError = err
        print('[Chocobo Raising] ' .. tostring(err))
    end
end)

return { stable = stable, gfx = gfx }
