-- The client only plays acknowledged actions. Nothing drawn here sends a command.
local M = {}
local motion
local stages = { [0]='nest', 'nest', 'chick', 'adolescent', 'adult' }

local function loadMotion()
    if not motion then
        local here = debug.getinfo(1, 'S').source:sub(2):gsub('[^\\/]*$', '')
        motion = dofile(here .. 'motion.lua')
    end
end

-- Native inventory art can take several frames to load. Fall back to the
-- matching full serving in the scene's snack atlas for shop and care rows.
function M.itemIcon(gfx, assets, id, x, y, size)
    local icon = gfx.item(id)
    if icon then
        gfx.image(icon, x, y, x+size, y+size)
        return
    end
    loadMotion()
    local sheet = motion.sheets.snack
    local w, h = sheet[1]*sheet[7], sheet[2]*sheet[7]
    local v = (motion.food[id] or 0)*h
    gfx.image(gfx.tex(assets .. 'snack.png'), x, y, x+size, y+size,
        .5/sheet[5], (v+.5)/sheet[6], (w-.5)/sheet[5], (v+h-.5)/sheet[6])
end

-- Crop the moving layers to the stall while keeping the window's own clip.
local function drawSprite(gfx, assets, x, y, scale, sheet, index, dx, dy)
    local s = motion.sheets[sheet]
    local width, height, cols, tw, th, zoom = s[1],s[2],s[3],s[5],s[6],s[7]
    local u, v = (index % cols) * width, math.floor(index / cols) * height
    local l, t = math.max(dx,0), math.max(dy,0)
    local r, b = math.min(dx+width,200), math.min(dy+height,116)
    if l < r and t < b then
        local tex = gfx.tex(assets .. sheet .. '.png')
        gfx.image(tex,x+l*scale,y+t*scale,x+r*scale,y+b*scale,
            ((u+l-dx)*zoom+.5)/tw,((v+t-dy)*zoom+.5)/th,
            ((u+r-dx)*zoom-.5)/tw,((v+b-dy)*zoom-.5)/th)
    end
end

function M.draw(gfx, assets, x, y, scale, bird, action, elapsed, now, arg, oldColor, partnerColor, oldStage, oldTraits)
    loadMotion()
    local age = math.min(4, math.max(0, tonumber(bird and bird.stage) or 0))
    local liveAge = age
    if action == 'giveup' or action == 'retire' then
        age = math.min(4, math.max(1, tonumber(oldStage) or (action == 'retire' and 4 or 2)))
    end
    local key = motion.actions[action]
    if key == 'feed' then key = 'feed' .. (age-2) end
    if key == 'walk' and age < 2 then key = nil end
    if key == 'giveup' and age == 1 then key = 'giveupEgg' end
    if action == 'finish' and arg ~= 1 then key = 'lost' end
    local clip = motion.clips[key]
    local i = math.floor((elapsed or 0) * motion.fps)
    if not clip or i < 0 or i >= #clip then
        age, oldColor = liveAge, nil
        clip = motion.clips.idle
        i = math.floor((now or 0) * motion.fps) % #clip
    end
    local name = stages[age]
    local color = age < 2 and age or math.min(4, math.max(0, tonumber(bird and bird.color) or 0))
    local main = math.min(4, math.max(0, tonumber(oldColor) or color))
    if action == 'giveup' and age >= 2 then color = main end
    local progress = bird and bird.extra and bird.extra.progress
    local mask = progress and progress[1] and progress[1].a or 0
    local retiring = action == 'retire' and clip ~= motion.clips.idle
    if retiring then mask = oldTraits or mask end
    if age ~= 4 or (action == 'card' and clip ~= motion.clips.idle) then mask = 0 end
    for _,layer in ipairs(clip[i+1]) do
        local sheet, index, dx, dy = layer[1], layer[2], layer[3], layer[4]
        local pose, ownCoat = index+1, nil
        if sheet == 'bird' or sheet == 'step' or sheet == 'bite' then
            ownCoat = color
            sheet = sheet == 'bird' and name or name .. '_' .. sheet
            index = index + motion.sheets[sheet][3] * color
        elseif sheet == 'grown' or sheet == 'partner' or sheet == 'rival' or sheet == 'depart' then
            if retiring and (sheet == 'grown' or sheet == 'depart') then ownCoat = main end
            local mate = math.min(4, math.max(0, tonumber(partnerColor) or (main+1)%5))
            local coat = sheet == 'partner' and mate or sheet == 'rival' and (main+1)%5 or main
            sheet = sheet == 'partner' and 'court' or sheet == 'grown' and 'adult' or 'adult_step'
            index = index + motion.sheets[sheet][3] * coat
        elseif sheet == 'shadow' then
            sheet, index = 'shade', age == 2 and 1 or 0
        elseif sheet == 'snack' then
            index = index + 3 * (motion.food[(tonumber(arg) or 0) % 65536] or 0)
        end
        if age > 0 or sheet ~= 'heart' or clip ~= motion.clips.idle then
            drawSprite(gfx, assets, x, y, scale, sheet, index, dx, dy)
            local poses = mask > 0 and ownCoat and motion.traits and motion.traits[sheet]
            if poses and poses[pose] then
                -- Bits 1, 2 and 4 select large talons, full tail and large beak.
                -- The atlas stores offsets from the uncoloured pose.
                for n, mark in ipairs(poses[pose]) do
                    if math.floor(mask / 2^(n-1)) % 2 == 1 then
                        drawSprite(gfx, assets, x, y, scale, 'traits', mark[1]+ownCoat*mark[4], dx+mark[2], dy+mark[3])
                    end
                end
            end
        end
    end
end

return M
