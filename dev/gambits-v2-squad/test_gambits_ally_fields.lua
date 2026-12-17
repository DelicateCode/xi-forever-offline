-- Gambits 0.4.56 (2026-12-16, the review of the alliances PR): "Show alliance fields". Off by default and remembered; the
-- alliance parts of a rule (Reach, Game state, Tactics, In turn, Fires on its own, the Main / Off tank targets, conditions 5
-- to 8, the alliance conditions) and the Stock Alliance sets are offered only with it, or by themselves while an alliance is
-- formed (a member of the list in party 2 or 3), without changing the player's own choice. A field a rule uses is shown
-- anyway. Also (review K1): Export of a set with held rows is refused, as Duplicate is.
-- SIMULATION: the real add-on and the real server modules with the stand-in game client of test_gambitsv2_addon.lua. The
-- server's capabilities ally1 / ally2 are switched on in the editor's copy (the stand-in server has alliances off).
--   luajit test_gambits_ally_fields.lua <server>/modules/custom/lua <server>/scripts/globals/gambits.lua
--                                       <server>/scripts/enum/job_ability.lua <kit>/addons-src/Gambits <work folder>
local here = (arg and arg[0] and arg[0]:match('^(.*)[/\\][^/\\]*$')) or '.'
local f = assert(io.open(here .. '/test_gambitsv2_addon.lua', 'rb'))
local base = f:read('*a'):gsub('\r\n', '\n')
f:close()
local cut = assert(base:find('\nevents.load.gv2_load()\n', 1, true), 'test_gambitsv2_addon.lua: the load line was not found')
local prefix = base:sub(1, cut) .. 'events.load.gv2_load()\n'

local body = [==[
-- ================================================================= from here: this file's own checks
do
local S = Ed._S
local function idle() return not Ed.busy() and S.apply == nil and not S.pendingApply and not S.afterSaveRun and S.progress == nil end
local function settle(limit) return run_until(idle, limit or 60) end

cmd('/gv2')
settle()
run_until(function() return S.server ~= nil and S.cat ~= nil and #S.sets > 0 end, 30)
Ed.switch_mate(1)
settle()
Ed.open_set(1, true)
settle()
check(S.draft ~= nil and #S.draft.rules > 0 and not S.draft.readonly, 'an editable set to look at')

-- the server of an alliance build with the switch on: ally1 / ally2, and the catalog's alliance entries
S.server.caps.ally1, S.server.caps.ally2 = true, true
S.cat.conds.ENEMY_WATCH = S.cat.conds.ENEMY_WATCH or { kind = 'w' }
local hasMT = false
for _, t in ipairs(S.cat.targets) do hasMT = hasMT or t == 'MAIN_TANK' end
if not hasMT then
    S.cat.targets[#S.cat.targets + 1] = 'MAIN_TANK'
    S.cat.targets[#S.cat.targets + 1] = 'OFF_TANK'
end

-- one frame with rule 1 selected: the checkboxes drawn, the texts, the targets offered
local function frame(party, rule)
    for _, m in ipairs(S.mates or {}) do m.party = 1 end
    if party and #S.mates > 0 then S.mates[#S.mates].party = party end
    S.sel = 1
    if rule then S.draft.rules[1] = rule end
    local boxes, targets = {}, {}
    local cb, bc, sel = gui.Checkbox, gui.BeginCombo, gui.Selectable
    gui.Checkbox = function(label, t) boxes[label] = { value = t[1], disabled = gui.disabled > 0 }; return cb(label, t) end
    local inTarget = false
    gui.BeginCombo = function(id) inTarget = id == '##gsq-target'; return inTarget end
    gui.Selectable = function(label, ...) if inTarget then targets[#targets + 1] = label end; return sel(label, ...) end
    gui.texts, gui.tips = {}, {}
    step()
    gui.Checkbox, gui.BeginCombo, gui.Selectable = cb, bc, sel
    local texts = table.concat(gui.texts, '\n') .. '\n' .. table.concat(gui.tips, '\n')
    return { boxes = boxes, targets = table.concat(targets, '|'), texts = texts }
end
local function subjects()
    local keys = {}
    for _, subj in ipairs(Ed.subjects_for(1, 'TARGET', S.cat, true, nil)) do keys[subj.key] = true end
    return keys
end
local plain = {}
for k, v in pairs(S.draft.rules[1]) do plain[k] = v end
plain.target, plain.scope, plain.turn, plain.tacticsIn, plain.tacticsNot = 'PARTY', nil, nil, nil, nil
local BOX = 'Show alliance fields##gsq-ally'

section('1. option off (the default), no alliance: the editor as without alliances')
check(S.showAlly == false, 'off by default')
local fr = frame(nil, plain)
check(fr.boxes[BOX] ~= nil and fr.boxes[BOX].value == false and not fr.boxes[BOX].disabled, 'the option is drawn, off, changeable')
check(fr.boxes['In turn##gsq-turn'] == nil, 'no In turn')
check(not fr.texts:find('Reach', 1, true) and not fr.texts:find('Game state', 1, true) and not fr.texts:find('Tactics', 1, true),
    'no Reach, Game state or Tactics')
check(not fr.targets:find('Main tank', 1, true) and fr.targets:find('Party', 1, true) ~= nil, 'no Main tank target: ' .. fr.targets)
check(not subjects().WATCH and not subjects().FOUGHT, 'no alliance conditions offered')

section('2. option on: everything shown, remembered')
gui.clicks[BOX] = true
frame(nil, plain)
check(S.showAlly == true and GV.settings.show_ally == true, 'ticked: on, and in the settings')
fr = frame(nil, plain)
check(fr.boxes['In turn##gsq-turn'] ~= nil and fr.texts:find('Reach', 1, true) ~= nil and fr.texts:find('Game state', 1, true) ~= nil
    and fr.texts:find('Tactics', 1, true) ~= nil, 'In turn, Reach, Game state and Tactics shown')
check(fr.targets:find('Main tank', 1, true) ~= nil, 'the Main tank target offered')
check(subjects().WATCH == true, 'the alliance conditions offered')
gui.clicks[BOX] = true
frame(nil, plain)
check(S.showAlly == false and GV.settings.show_ally == false, 'unticked: off again')

section('3. an alliance formed: on by itself, fixed, the choice kept')
fr = frame(2, plain)
check(fr.boxes[BOX] and fr.boxes[BOX].value == true and fr.boxes[BOX].disabled, 'ticked and not changeable')
check(fr.texts:find('on while you are in an alliance', 1, true) ~= nil, 'with the note')
check(fr.boxes['In turn##gsq-turn'] ~= nil and fr.texts:find('Reach', 1, true) ~= nil, 'the fields shown')
gui.clicks[BOX] = true
frame(2, plain)
check(S.showAlly == false, 'a click while it is fixed changes nothing')
fr = frame(nil, plain)
check(fr.boxes[BOX].value == false and fr.boxes['In turn##gsq-turn'] == nil, 'the alliance over: back to the player\'s choice (off)')
S.showAlly = true
frame(2, plain)
fr = frame(nil, plain)
check(fr.boxes[BOX].value == true and fr.boxes['In turn##gsq-turn'] ~= nil, '... and to on, when that was the choice')
S.showAlly = false

section('4. a field in use is shown with the option off')
local used = {}
for k, v in pairs(plain) do used[k] = v end
used.turn, used.scope = true, 'A'
fr = frame(nil, used)
check(fr.boxes['In turn##gsq-turn'] ~= nil and fr.boxes['In turn##gsq-turn'].value == true, 'In turn, ticked')
check(fr.texts:find('Reach', 1, true) ~= nil, 'Reach')
local mt = {}
for k, v in pairs(plain) do mt[k] = v end
mt.target = 'MAIN_TANK'
fr = frame(nil, mt)
check(fr.targets:find('Main tank', 1, true) ~= nil, 'the rule\'s Main tank target is offered: ' .. fr.targets)
check(S.draft.rules[1].turn == nil and S.draft.rules[1].target == 'MAIN_TANK', 'nothing in the data changed by hiding')
S.draft.rules[1] = plain

section('4b. the Stock Alliance set in the set list')
S.server.caps.stock1, S.server.caps.allyset1 = true, true
local function allyRow()
    local seen, sel = false, gui.Selectable
    gui.Selectable = function(label, ...) seen = seen or label:find('##gsq-set-ally', 1, true) ~= nil; return sel(label, ...) end
    step()
    gui.Selectable = sel
    return seen
end
local mate = Ed.mate()
local hasAllyT = mate and Ed.ALLIANCE_TEMPLATES and Ed.ALLIANCE_TEMPLATES[mate.job] ~= nil
check(hasAllyT, 'the member\'s job has a Stock Alliance set: ' .. tostring(mate and mate.job))
local chosen = mate.chosen
mate.chosen = 0
check(not allyRow(), 'option off: not listed')
S.showAlly = true
check(allyRow(), 'option on: listed')
S.showAlly = false
mate.chosen = Ed.ALLY_NUM
check(allyRow(), 'option off, but the member has it chosen: listed')
mate.chosen = chosen

section('4c. (0.4.58b) server cap savenow1: no option, every alliance field shown, also in one party')
S.server.caps.savenow1 = true
S.showAlly = false
fr = frame(nil, plain)
check(fr.boxes[BOX] == nil and fr.boxes['Advanced conditions##gsq-more'] == nil, 'neither Show alliance fields nor Advanced conditions is drawn')
check(fr.boxes['In turn##gsq-turn'] ~= nil and fr.texts:find('Reach', 1, true) ~= nil and fr.texts:find('Game state', 1, true) ~= nil
    and fr.texts:find('Tactics', 1, true) ~= nil, 'In turn, Reach, Game state and Tactics shown with the option off')
check(fr.targets:find('Main tank', 1, true) ~= nil, 'the Main tank target offered')
check(subjects().WATCH == true, 'the alliance conditions offered')
mate = Ed.mate()
mate.chosen = 0
check(allyRow(), 'the Stock Alliance set listed')
check(S.showAlly == false and GV.settings.show_ally ~= true, 'the player\'s stored choice is not touched')
S.server.caps.savenow1 = nil
fr = frame(nil, plain)
check(fr.boxes[BOX] ~= nil and fr.boxes['In turn##gsq-turn'] == nil, 'savenow1 gone: the option is back, off')
mate.chosen = chosen

section('5. Export with held rows (review K1): refused, as Duplicate')
local d = S.draft
local code, why = Ed.export_code(d)
check(code ~= nil, 'without held rows: exported')
d.held = { { pos = 2, text = 'PARTY -> family CURE' } }
code, why = Ed.export_code(d)
check(code == nil and tostring(why):find('1 row of this set needs alliances, which are switched off on this server, and a share code would lose it', 1, true) ~= nil,
    'with one held row: refused, saying why: ' .. tostring(why))
d.held = nil
end

check(balanced(gui), 'ImGui pushes and pops balanced')
io.write(string.format('\npassed %d, failed %d\n', passed, failed))
os.exit(failed == 0 and 0 or 1)
]==]

local chunk, err = (loadstring or load)(prefix .. body, '=test_gambits_ally_fields')
assert(chunk, err)
chunk()
