-- luajit dev/duo-tests/test_autobox_conditions.lua addons-src
-- Real pickers, setters, profile validation, serialization and condition checks.
-- No game or filesystem writes. Only the UI and profile storage are stand-ins.
local root = assert(arg[1], 'expected addons-src')
addon, GAMBITS_TEST = {}, true
ashita = { events = { register = function() end } }
package.loaded.common = true
package.loaded.bit = package.loaded.bit or {}
package.loaded.imgui = { Separator = function() end, SameLine = function() end }
local test = assert(loadfile(root .. '/autobox/autobox.lua'))()._test
local E, S = test.E, test.S
local disk, needle, clicked, menu, button
local passed = 0
local function check(ok, label)
    assert(ok, label)
    passed = passed + 1
end
E.readfile = function() return disk end
E.writefile = function(_, data)
    disk = 'return ' .. E.serialize(data)
    return true, disk
end
E.editor_catalog_context = function() return {} end
E.popup_begin = function() return true end
E.picker_child_begin = E.popup_begin
E.popup_end = function() end
E.popup_close, E.picker_child_end, E.picker_section_header = E.popup_end, E.popup_end, E.popup_end
E.picker_search_text = function() return needle end
E.help_input_text = function(_, buffer) if button then buffer[1] = '1500' end end
E.help_button = function(label) return label == button end
E.help_selectable = function(label)
    local name = label:match('^(.-)##')
    menu[name] = true
    return name == clicked
end
E.notify_save = function(ok, err) assert(ok, err) end
local function reset()
    disk, S.profileText, S.profilePath = nil, nil, 'memory'
    S.profile = { Job = 'WAR', Rules = { { Id = 'ws', Type = 'ws_auto', Target = 'enemy' } } }
end
local function pick(slot, name, search)
    menu, needle, clicked = {}, search or '', name
    E.condition_picker(1, S.profile.Rules[1], slot)
    if name then
        check(menu[name], 'missing choice ' .. name)
        S.profile = assert((loadstring or load)(assert(disk)))()
    end
    return S.profile.Rules[1]
end
local numeric = {
    { 'Self HP < X%', 'SelfHPBelow', 50 }, { 'Self HP > X%', 'SelfHPAbove', 80 },
    { 'Self MP < X%', 'SelfMPBelow', 30 }, { 'Self MP > X%', 'SelfMPAbove', 30 },
    { 'Self TP >= X', 'SelfTPAbove', 1000 }, { 'Self TP < X', 'SelfTPBelow', 1000 },
    { 'Self TP minimum', 'TP', 1000 },
}
local mechanics = {
    interrupt = 'Interrupt', maneuver = 'Maneuver', behind = 'Behind', trick_position = 'Trick Attack position',
    double_up = 'Double Up', enemy_mp = 'Enemy MP', dispel = 'Dispel', convert = 'Convert',
}
local providers = {
    interrupt = 'EnemyCasting', behind = 'PositionSafe', trick_position = 'PositionSafe',
    double_up = 'RollTotal', enemy_mp = 'EnemyHasMP', dispel = 'EnemyDispellableBuff', convert = 'SafeConvert',
}
for slot = 1, 2 do
    for _, opt in ipairs(numeric) do
        reset()
        local row = pick(slot, opt[1])
        local c = E.condition_slot(row, slot)
        check(c[opt[2]] == opt[3] and row.Target == 'enemy', opt[2] .. ' slot ' .. slot)
        check(E.condition_slot_text(row, slot):match('^Self '), 'self label in row')
        local key, field = opt[2], opt[2]:find('HP') and 'hpp' or (opt[2]:find('MP') and 'mpp' or 'tp')
        local atLimit = key == 'SelfTPAbove' or key == 'TP'
        local ctx = { self = {}, engaged = true, [field] = opt[3] }
        local enemy = { [field] = opt[3] }
        check(E.condition(ctx, row, enemy) == atLimit, 'threshold boundary ' .. key)
        ctx[field] = opt[3] + (key:find('Below') and -1 or 1)
        check(E.condition(ctx, row, enemy), 'self side of threshold ' .. key)
    end
    for key, label in pairs(mechanics) do
        reset()
        local row = pick(slot, 'Mechanic - ' .. label, 'mechanic')
        local c = E.condition_slot(row, slot)
        check(c.Mechanic == key and row.Target == 'enemy', key .. ' slot ' .. slot)
        check(E.condition_slot_text(row, slot) == label, 'display ' .. key)
        if key == 'interrupt' or key == 'maneuver' then check(c.Combat == 'combat', key .. ' combat gate') end
        local ctx = { self = { mp = 500 }, hpMax = 1000, engaged = true }
        check(not E.condition(ctx, row, {}), key .. ' waits for verified data')
        local provider = providers[key]
        if provider then
            S.providers[provider] = function() return key == 'double_up' and 3 or true end
        else
            ctx.self.buffs = {}
        end
        check(E.condition(ctx, row, {}), key .. ' allows verified data')
        if provider then S.providers[provider] = nil end
    end
end
reset()
pick(1, 'Self TP >= X', 'self tp')
check(not menu['Target TP'], 'self search excludes target TP')
local row = pick(2, 'Target TP', 'target tp')
local ctx, foe = { self = { tp = 1000 }, tp = 1000, engaged = true }, { tp = 0 }
check(E.condition_clause(ctx, row, foe), 'self TP passes at the inclusive boundary')
check(not E.condition_clause(ctx, row.Condition2, foe), 'enemy TP below threshold')
foe.tp, ctx.tp, ctx.self.tp = 1500, 999, 999
check(E.condition_clause(ctx, row.Condition2, foe) and not E.condition_clause(ctx, row, foe), 'independent subjects')
button = 'Set##cond-set-1-1SelfTPAbove'
row = pick(1)
button = nil
check(row.SelfTPAbove == 1500 and row.Condition2.Property == 'tp', 'edit threshold without changing slot two')
row = pick(1, 'Mechanic - Convert', 'convert')
check(row.SelfTPAbove == nil and row.Condition2.Property == 'tp', 'replace only the chosen clause')
ctx.self.mp, ctx.hpMax = 500, 1000
check(not E.condition_clause(ctx, row, foe), 'Convert still requires provider approval')
local invalid = E.clone(S.profile)
invalid.Rules[1].Mechanic = 'unknown'
check(not E.profile_validate(invalid, 'WAR'), 'invalid mechanics are still rejected')
menu, clicked = {}, 'Target TP'
E.status_picker(1, row)
check(S.profile.Rules[1].Property == 'tp' and S.profile.Rules[1].Mechanic == nil, 'quick pick preserves target semantics')
for _, stat in ipairs({'HP %', 'MP %', 'HP Amount', 'MP Amount', 'TP'}) do
    check(menu['Target ' .. stat] and not menu[stat], 'quick picker subject ' .. stat)
end
print(('Autobox conditions: %d passed'):format(passed))
