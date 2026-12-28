-- Gambits 0.4.58b (2026-12-16, plans; server cap savenow1): the window of the plans design. With savenow1 the window has one
-- Save over the rules (the server gives the new rules to every member that runs the set and says who: GSQ|n|now|...),
-- "Use for <member>" (the release's "!squad ruleset" word, no Apply), the plan in the top bar with jumps to the Squads
-- menu ("/menu plan roles|tactics"), the plans that use the set (GSQ|n|pln / plu / ptc), the rule in four groups, every
-- condition listed (the ones that can never be true here greyed, with why), tactic chips from the plan, and no Advanced /
-- Show alliance ticks and no Party roles section. Without savenow1 the window is the release's (0.4.58a), checked first.
-- Gambits 0.4.58d (the owner's first client session), section 11: a line before each group, the list's buttons right under
-- it with arrow buttons, the resize bar under them (the window cannot move while it is hovered or held), the chips' three
-- states in words and colour, Save above the scrolling child on every frame, Options without a text arrow.
-- SIMULATION: the real add-on and the real server modules with the stand-in game client of test_gambitsv2_addon.lua. The
-- server's pln request and now line are stand-ins here (the server side is built by another task): STUB below.
--   luajit test_gambits_plan_window.lua <server>/modules/custom/lua <server>/scripts/globals/gambits.lua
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
local function settle(limit) return run_until(function() return idle() and not Tr.busy() end, limit or 60) end

-- STUB: the server's side of savenow1 (protocol plans1, 4.8): "!gsq pln <n> <num>" and the now line after a save's ok
local STUB = { plan = 'General', general = '1', uses = {}, tactics = 'air.burn', now = { 2, 'Mira,Wabu' }, plnAsked = 0, plnFail = false,
               noNow = false }
local realHandle = Gs.handle
Gs.handle = function(p, line)
    local id, num = line:match('^pln (%d+) (%-?%d+)')
    if id then
        STUB.plnAsked, STUB.lastNum = STUB.plnAsked + 1, tonumber(num)
        if STUB.plnFail then
            return realHandle(p, line) -- (an older server: "unknown request")
        end

        local lines = { string.format('GSQ|%s|pln|%s|%s', id, STUB.plan, STUB.general) }
        for _, name in ipairs(tonumber(num) > 0 and STUB.uses or {}) do lines[#lines + 1] = string.format('GSQ|%s|plu|%s', id, name) end
        lines[#lines + 1] = string.format('GSQ|%s|ptc|%s', id, STUB.tactics)
        for _, l in ipairs(lines) do p:printToPlayer(l) end
        p:printToPlayer(string.format('GSQ|%s|end|%d', id, #lines))
        return
    end

    local before = #game.served
    realHandle(p, line)
    for i = before + 1, #game.served do
        local okId = game.served[i]:match('^GSQ|(%d+)|ok|')
        if okId and Ed.cap('savenow1') and not STUB.noNow then
            p:printToPlayer(string.format('GSQ|%s|now|%d|%s', okId, STUB.now[1], STUB.now[2]))
        end
    end
end

-- the client's commands (the jumps to the Squads menu are client commands, not chat)
local cmds = {}
local realQueue = chatMgr.QueueCommand
chatMgr.QueueCommand = function(self, mode, line) cmds[#cmds + 1] = line; return realQueue(self, mode, line) end
local function sent(pattern) local n = 0 for _, l in ipairs(cmds) do if l:find(pattern) then n = n + 1 end end return n end

cmd('/gv2')
settle()
run_until(function() return S.server ~= nil and S.cat ~= nil and #S.sets > 0 end, 30)
Ed.switch_mate(1)
settle()
-- the server of an alliance build with the switch on: ally1 / ally2 (the stand-in server has alliances off)
S.server.caps.ally1, S.server.caps.ally2 = true, true

-- one frame: what was drawn (texts, tooltips with everything hovered, button and checkbox labels)
local function frame(hover)
    local labels = {}
    local bt, cb, hov = gui.Button, gui.Checkbox, gui.IsItemHovered
    gui.Button = function(label, ...) labels[#labels + 1] = label; return bt(label, ...) end
    gui.Checkbox = function(label, ...) labels[#labels + 1] = label; return cb(label, ...) end
    if hover then gui.IsItemHovered = function() return true end end
    gui.texts, gui.tips = {}, {}
    step()
    gui.Button, gui.Checkbox, gui.IsItemHovered = bt, cb, hov
    return { labels = table.concat(labels, '\n'), texts = table.concat(gui.texts, '\n'), tips = table.concat(gui.tips, '\n'),
             list = gui.texts }
end
local function has(t, part) return t:find(part, 1, true) ~= nil end

section('1. without savenow1 (ally1 on): the release window, nothing of the plans one')
Ed.open_set(1, true)
settle()
S.sel = 1
local asked = STUB.plnAsked
local fr = frame()
check(not Ed.plan_path(), 'no savenow1: not the plans window')
check(has(fr.labels, 'Advanced conditions##gsq-more') and has(fr.labels, 'Show alliance fields##gsq-ally'), 'the two ticks are there')
check(has(fr.labels, 'Party roles (who Tank'), 'the Party roles section is there')
check(has(fr.labels, '##gsq-save') and not has(fr.labels, '##gsq-plan-save') and not has(fr.labels, 'Use for'), 'the release save bar, no one Save, no Use for')
check(has(fr.texts, 'Selected rule 1: Target -> Conditions -> Action') and not has(fr.texts, 'With others'), 'the release rule heading, no groups')
step(); settle()
check(STUB.plnAsked == asked, 'no pln request is sent')

section('2. with savenow1: the top bar, the plan facts, the jumps')
S.server.caps.savenow1 = true
STUB.uses = { 'General', 'Kirin' }
step(); settle()
check(STUB.plnAsked == asked + 1 and STUB.lastNum == 0, 'pln asked once for the open set (a new one: 0)')
step(); step(); settle()
check(STUB.plnAsked == asked + 1, 'not asked again while nothing changed')
run_until(function() return false end, Ed.PLAN_INFO_EVERY + 1) -- (0.4.58j: 120 s)
settle()
check(STUB.plnAsked == asked + 2, 'asked again after ' .. Ed.PLAN_INFO_EVERY .. ' s (the plan may have changed in the Squads menu)')
asked = asked + 1
check(S.planInfo and S.planInfo.name == 'General' and S.planInfo.general and #S.planInfo.tactics == 2, 'plan General, two tactics')
fr = frame(true)
local mira = Ed.mate()
check(has(fr.texts, 'WHM25') and not has(fr.texts, 'WHM 25'), 'jobs as main / sub with levels (WHM25): ' .. tostring(Ed.jobs_text(mira)))
check(has(fr.texts, 'runs') and has(fr.texts, (Ed.plan_runs(mira))) and has(fr.texts, 'in the plan') and has(fr.texts, 'General'),
    'runs <gambit> in the plan <plan>')
check(has(fr.texts, 'Set in Squads > Plan:') and has(fr.labels, 'Party roles##gsq-to-roles') and has(fr.labels, 'Tactics##gsq-to-tactics'),
    'the jumps to Plan > Roles and Plan > Tactics')
check(not has(fr.labels, 'Advanced conditions##gsq-more') and not has(fr.labels, 'Show alliance fields##gsq-ally'), 'no Advanced / Show alliance ticks')
check(not has(fr.labels, 'Party roles (who Tank'), 'no Party roles section')
check(not has(fr.labels, '##gsq-save-apply') and not has(fr.labels, '##gsq-assign') and not has(fr.labels, '##gsq-apply')
    and has(fr.labels, 'Save##gsq-plan-save'), 'one Save, no Save & Apply / Assign / Apply')
gui.clicks['Party roles##gsq-to-roles'] = true
frame()
gui.clicks['Tactics##gsq-to-tactics'] = true
frame()
check(sent('^/menu plan roles$') == 1 and sent('^/menu plan tactics$') == 1, 'the jumps send /menu plan roles and /menu plan tactics')
check(balanced(gui), 'balanced')

section('3. the rule in four groups; everything always shown')
local d = S.draft
local r = d.rules[1]
r.target = 'PARTY'
fr = frame()
local order = {}
for _, t in ipairs(fr.list) do
    if t == 'Who' or t == 'When' or t == 'Do' or t == 'With others' then order[#order + 1] = t end
end
check(table.concat(order, ',') == 'Who,When,Do,With others', 'Who, When, Do, With others in that order: ' .. table.concat(order, ','))
check(has(fr.texts, 'Reach') and has(fr.texts, 'Game state') and has(fr.texts, 'Turns') and has(fr.labels, 'In turn##gsq-turn'),
    'Reach, Game state, Turns (In turn) shown in one party')
check(has(fr.texts, 'Rule 1') and not has(fr.texts, 'Selected rule'), 'the rule heading names the rule only')
-- the order inside Do: the action before its options and the gear
local at = {}
for i, t in ipairs(fr.list) do if t == 'Action' or t == 'Options' or t == 'Do' or t == 'With others' then at[t] = at[t] or i end end
check(at.Do and at.Action and at.Options and at.Do < at.Action and at.Action < at.Options and at.Options < at['With others'],
    'Do holds Action, then Options (Wake to act, Also out of combat)')

section('4. every condition listed; the ones never true here greyed, with why; not pickable')
-- (the stand-in server's catalog is an older one: every condition is reported here, as by a server with the switch on)
local added = {}
for _, subj in ipairs(Ed.SUBJECTS) do
    for _, op in ipairs(subj.ops) do
        if S.cat.conds[op[2]] == nil then S.cat.conds[op[2]] = { kind = 'r', lo = 0, hi = 100 }; added[#added + 1] = op[2] end
    end
end
local subjects, greyed = Ed.plan_subjects(1, 'SELF', S.cat, nil)
local keys = {}
for _, subj in ipairs(subjects) do keys[subj.key] = true end
check(keys.LEVEL and keys.TIMER and keys.RANDOM and keys.MISSING and keys.WATCH and keys.FOUGHT, 'advanced and alliance conditions listed')
check(keys.ROLL and greyed.ROLL and has(greyed.ROLL, 'only for COR') and has(greyed.ROLL, 'Mira is WHM25'), 'Phantom Roll for a WHM: listed, greyed: ' .. tostring(greyed.ROLL))
check(keys.PET and greyed.PET and has(greyed.PET, 'BST, DRG, PUP, SMN'), 'Pet: greyed with the jobs: ' .. tostring(greyed.PET))
-- (0.4.71) a Geomancer's luopan is a pet too: the job is named only on a server that has it switched on (cap optjobs1)
do
    local cap = Ed.cap
    Ed.cap = function(word) return word == 'optjobs1' or cap(word) end
    local _, withGeo = Ed.plan_subjects(1, 'SELF', S.cat, nil)
    Ed.cap = cap
    check(withGeo.PET and has(withGeo.PET, 'BST, DRG, GEO, PUP, SMN'), 'Pet with Geomancer switched on: ' .. tostring(withGeo.PET))
end
check(greyed.HP == nil and greyed.ROLE == nil, 'HP and Party role about a member: not greyed')
local _, gEnemy = Ed.plan_subjects(1, 'TARGET', S.cat, nil)
check(gEnemy.ROLE and has(gEnemy.ROLE, 'monster has no party role'), 'Party role about the enemy: greyed, saying why')
local groups = {}
for _, k in ipairs(Ed.grouped_keys(subjects, Ed.PLAN_SUBJECT_GROUPS)) do if Ed.is_group_header(k) then groups[#groups + 1] = k:sub(5) end end
check(table.concat(groups, ',') == 'Basics,Fight,Job,Counts and enemy,Other,With others', 'the groups: ' .. table.concat(groups, ','))
-- drawn: the condition list open, everything hovered, a click on Phantom Roll
r.target, r.cond = 'SELF', 'HPP_LT'
local entries, bc, sel = {}, gui.BeginCombo, gui.Selectable
gui.BeginCombo = function(id) gui.inSubj = id == '##gsq-subj1'; return gui.inSubj end
gui.Selectable = function(label, ...)
    if gui.inSubj then entries[#entries + 1] = label; if label:find('^Phantom Roll##') then return true end end
    return sel(label, ...)
end
fr = frame(true)
gui.BeginCombo, gui.Selectable, gui.inSubj = bc, sel, nil
local listed = table.concat(entries, '|')
check(has(listed, 'Phantom Roll##') and has(listed, 'Level##') and has(listed, 'Fought by##') and has(listed, '-- With others --'),
    'the list shows Phantom Roll, Level, Fought by and the With others heading')
check(has(fr.tips, 'Never true here: only for COR'), 'the greyed entry\'s tooltip says why')
check(r.cond == 'HPP_LT', 'clicking a greyed condition changes nothing')
-- (fix pass, B5) a rule that already uses a condition never true here: the closed list says so too
local rollOp = nil
for _, subj in ipairs(Ed.SUBJECTS) do if subj.key == 'ROLL' then rollOp = subj.ops[1][2] end end
r.cond = rollOp
fr = frame(true)
check(rollOp ~= nil and has(fr.tips, 'Never true here: only for COR') and has(fr.tips, 'kept as saved'),
    'a saved condition never true here: the closed list\'s tooltip says why')
r.cond = 'HPP_LT'
for _, k in ipairs(added) do S.cat.conds[k] = nil end
check(balanced(gui), 'balanced')

section('5. tactic chips from the plan; a name the plan lacks is marked; New tactic... jumps')
r.tacticsIn, r.tacticsNot = 'cleave', nil
fr = frame()
check(has(fr.labels, 'air##gsq-ptac') and has(fr.labels, 'burn##gsq-ptac'), 'the plan\'s tactics as chips')
check(has(fr.labels, 'Only while on: cleave (not in this plan)##gsq-ptac'), 'the set\'s own name, not in the plan: marked')
check(not has(fr.labels, '##gsq-tac-new') and not has(fr.labels, 'Add##gsq-tac-add'), 'no free text field for a new tactic')
gui.clicks['air##gsq-ptac1'] = true
frame()
check(Ed.tactic_state(r, 'air') == 'in', 'a click: only while air')
gui.clicks['Only while on: air##gsq-ptac1'] = true
frame()
check(Ed.tactic_state(r, 'air') == 'not', 'a second click: Only while off: air')
-- (fix pass, B3) a set that names the most tactics: a name the set already has may still be added to another rule
local full = {}
for i = 1, Ed.MAX_TACTICS - 1 do full[#full + 1] = string.format('t%02d', i) end
full[#full + 1] = 'air'
d.rules[#d.rules + 1] = { target = 'SELF', cond = 'HPP_LT', arg = '50', action = 'WAIT', tacticsIn = table.concat(full, '.') }
r.tacticsIn, r.tacticsNot = nil, nil
fr = frame()
local airChip = tostring(fr.labels):match('%f[%w](air##gsq%-ptac%d+)')
local burnChip = tostring(fr.labels):match('%f[%w](burn##gsq%-ptac%d+)')
gui.clicks[airChip or 'air##gsq-ptac1'] = true
frame()
check(Ed.tactic_state(r, 'air') == 'in', 'the set names 32 tactics, air among them: air may still be added to this rule')
gui.clicks[burnChip or 'burn##gsq-ptac2'] = true
frame()
check(Ed.tactic_state(r, 'burn') == nil, 'a 33rd name is refused')
table.remove(d.rules)
r.tacticsIn, r.tacticsNot = nil, nil
gui.clicks['New tactic...##gsq-ptac-new'] = true
frame()
check(sent('^/menu plan tactics$') == 2, 'New tactic... opens Plan > Tactics')
r.tacticsIn, r.tacticsNot = nil, nil

section('6. one Save: the server gives it to the members and says who; nothing to apply')
d.dirty = true
fr = frame()
check(has(fr.texts, 'not saved yet') or has(fr.texts, 'changed since saved'), 'the state word: not saved yet')
local sends0 = #game.sends
asked = STUB.plnAsked
gui.clicks['Save##gsq-plan-save'] = true
frame()
settle(60)
check(d.num > 0 and not d.dirty, 'saved as a set of the player\'s: #' .. tostring(d.num))
check(S.message and has(S.message, 'Saved "') and has(S.message, 'Mira and Wabu use it now.') and S.messageOk, 'the message: ' .. tostring(S.message))
local reapply, ruleset = 0, 0
for i = sends0 + 1, #game.sends do
    if game.sends[i].line:find('!squad reapply', 1, true) then reapply = reapply + 1 end
    if game.sends[i].line:find('!squad ruleset', 1, true) then ruleset = ruleset + 1 end
end
check(reapply == 0 and ruleset == 0, 'no Apply and no Assign sent')
step(); settle()
check(STUB.plnAsked > asked and STUB.lastNum == d.num, 'the plan facts asked again for the saved number')
fr = frame()
check(has(fr.texts, '"' .. d.name .. '" is used by the plans General and Kirin: a change to its rules shows in both.'), 'the plans note')
check(has(fr.texts, 'saved') and not has(fr.texts, 'Apply needed'), 'saved; never "Apply needed"')

section('7. the now line missing: still saved, never sent twice, said honestly')
STUB.noNow = true
d.rules[1].arg = '33'
d.dirty = true
local before = #game.sends
gui.clicks['Save##gsq-plan-save'] = true
frame()
settle(90)
local parts, twice = 0, 0
local seenLine = {}
for i = before + 1, #game.sends do
    local l = game.sends[i].line
    if l:find('^/say !gsq [wx] ') and game.sends[i].decision ~= 'reject' then
        parts = parts + 1
        if seenLine[l] then twice = twice + 1 end
        seenLine[l] = true
    end
end
check(not d.dirty and parts >= 1 and twice == 0, 'saved, no part sent twice: ' .. parts .. ' parts, ' .. twice .. ' again')
check(S.message and has(S.message, 'Who uses it now was not reported'), 'the message says so: ' .. tostring(S.message))
STUB.noNow = false

section('8. Use for <member>: the release word, kept in the plan by the server, no Apply')
local num = d.num
check(Ed.use_for_target(d, Ed.mate()) == num, 'the saved set can be used for Mira')
before = #game.sends
gui.clicks['Use for Mira##gsq-usefor'] = true
frame()
settle(60)
local word, reap = 0, 0
for i = before + 1, #game.sends do
    if game.sends[i].line == '/say !squad ruleset 1 ' .. num then word = word + 1 end
    if game.sends[i].line:find('!squad reapply', 1, true) then reap = reap + 1 end
end
check(word >= 1 and reap == 0, '"!squad ruleset 1 ' .. num .. '" sent, no reapply')
check(Ed.mate().chosen == num, 'Mira has it (read back)')
-- (fix pass, B4) on the plan path the message says what is true: no "applies when called again"
check(S.message and (has(S.message, 'Mira uses it now.') or has(S.message, 'Mira uses it when it is next out.')) and not has(S.message, 'called again'),
    'the Use for message: ' .. tostring(S.message))
local n2, why = Ed.use_for_target(d, Ed.mate())
check(n2 == nil and has(why, 'runs it already'), 'then: Mira runs it already')
fr = frame()
check(has(fr.labels, 'Back to the Stock set##gsq-off'), 'Back to the Stock set is offered')
d.dirty = true
n2, why = Ed.use_for_target(d, Ed.mate())
check(n2 == nil and has(why, 'Save first'), 'unsaved changes: Save first')
d.dirty = false

section('9. now line texts; pln refused by an older server')
check(Ed.now_text(0, '') == 'No member runs it now.', 'nobody')
check(Ed.now_text(1, 'Mira') == 'Mira uses it now.', 'one')
check(Ed.now_text(2, 'Mira,Wabu') == 'Mira and Wabu use it now.', 'two')
check(Ed.now_text(5, 'Mira,Wabu+3') == 'Mira, Wabu and 3 more use it now.', 'cut with +k: ' .. Ed.now_text(5, 'Mira,Wabu+3'))
check(Ed.now_text(4, 'Mira,Wabu,+2') == 'Mira, Wabu and 2 more use it now.', 'cut with ,+k')
check(Ed.plan_words(Ed.TARGET_HELP.TANK):find('Party roles (Squads menu, Plan > Roles)', 1, true) ~= nil
    and not Ed.plan_words(Ed.TARGET_HELP.TANK):find('(below)', 1, true), 'help texts point at Plan > Roles, not at a section below')
STUB.plnFail = true
S.planInfo = nil
asked = STUB.plnAsked
step(); settle()
fr = frame(true)
check(S.planInfo and S.planInfo.error ~= nil, 'the refusal is kept: ' .. tostring(S.planInfo and S.planInfo.error))
check(has(fr.tips, 'The plan in use is not known'), 'the top bar says the plan is not known')
step(); step(); settle()
check(STUB.plnAsked == asked + 1, 'asked once, not again every frame')
STUB.plnFail = false

section('9b. (fix pass, B2 / C4) deleting a set that plans use: the question names them, the answer says what the server did')
S.planInfo = { key = S.planInfo and S.planInfo.key, num = d.num, name = 'General', general = true, uses = { 'General', 'Kirin' }, tactics = {} }
S.confirmDelete = nil; S.selectedSet = d.num
fr = frame()
local delBtn = has(fr.labels, 'Delete##gsq-del')
gui.clicks['Delete##gsq-del'] = true
frame()
fr = frame()
check(delBtn and has(fr.labels, 'Really delete?##gsq-del2') and has(fr.texts, 'Used by the plans General and Kirin'),
    'Really delete? names the plans that use it')
S.confirmDelete = nil; S.selectedSet = d.num
local plansOf = Ed.deleted_plans({ 'GSQ', '5', 'ok', '7', '-', '-', 'General,Kirin' })
check(plansOf and #plansOf == 2 and plansOf[2] == 'Kirin', 'the answer\'s plan names are read (field 7)')
check(#Ed.deleted_plans({ 'GSQ', '5', 'ok', '7', '-', '-', '-' }) == 0, '- : no plan used it')
check(Ed.deleted_plans({ 'GSQ', '5', 'ok', '7', '-', '-' }) == nil, 'an older answer names none')
check(has(Ed.deleted_text(7, { 'General', 'Kirin' }), 'Taken out of the plans General and Kirin: those members use their automatic gambit now'),
    'the message names them')
check(not has(Ed.deleted_text(7, {}), 'Taken out'), 'nothing more when no plan used it')
check(has(Ed.deleted_text(7, nil), 'automatic gambit'), 'an older server: says what happens')
check(Ed.names_text({ 'A', 'B', 'C' }) == 'A, B and C', 'three names in words')

section('11. (0.4.58d) the owner\'s first client session: group lines, list buttons with arrows, the grip, chips, Save in view')
S.confirmDelete, S.selectedSet = nil, nil
S.planInfo = { key = S.planInfo and S.planInfo.key, num = d.num, name = 'General', general = true, uses = {}, tactics = { 'air', 'burn' } }
while #d.rules < 3 do d.rules[#d.rules + 1] = { on = true, target = 'SELF', cond = 'HPP_LT', arg = tostring(20 + #d.rules), kind = 'family', name = 'CURE' } end
d.dirty = false
S.sel = 1
d.rules[1].tacticsIn, d.rules[1].tacticsNot = nil, nil
-- one frame through the real add-on (Gambits.lua draws the window), every call in order with the children open around it
local winFlags = {}
local function trace(opts)
    opts = opts or {}
    local seq, open, last = {}, {}, nil
    local saved = { Button = gui.Button, ArrowButton = gui.ArrowButton, Separator = gui.Separator, BeginChild = gui.BeginChild,
                    EndChild = gui.EndChild, TextColored = gui.TextColored, IsItemHovered = gui.IsItemHovered,
                    IsItemActive = gui.IsItemActive, GetMouseDragDelta = gui.GetMouseDragDelta,
                    ResetMouseDragDelta = gui.ResetMouseDragDelta, Begin = gui.Begin }
    local function path() return table.concat(open, '>') end
    gui.Begin = function(title, o, flags) winFlags[#winFlags + 1] = flags or 0; return saved.Begin(title, o, flags) end
    gui.Button = function(label, size) last = label; seq[#seq + 1] = { k = 'button', v = label, at = path(), size = size }; return saved.Button(label, size) end
    gui.ArrowButton = function(id, dir) last = id; seq[#seq + 1] = { k = 'arrow', v = id, at = path(), dir = dir }; return saved.ArrowButton(id, dir) end
    gui.Separator = function() seq[#seq + 1] = { k = 'sep', at = path() } end
    gui.BeginChild = function(id, ...) open[#open + 1] = id; seq[#seq + 1] = { k = 'child', v = id }; return saved.BeginChild(id, ...) end
    gui.EndChild = function() seq[#seq + 1] = { k = 'end', v = open[#open] }; open[#open] = nil; return saved.EndChild() end
    gui.TextColored = function(c, t) last = nil; seq[#seq + 1] = { k = 'text', v = t, at = path() }; return saved.TextColored(c, t) end
    gui.IsItemHovered = function() return opts.hover ~= nil and last == opts.hover end
    gui.IsItemActive = function() return opts.active ~= nil and last == opts.active end
    gui.GetMouseDragDelta = function() return { 0, opts.dy or 0 } end
    gui.ResetMouseDragDelta = function() opts.dy = 0 end
    gui.texts = {}
    step()
    for k, v in pairs(saved) do gui[k] = v end
    return seq
end
local function find(seq, k, v, from) for i = from or 1, #seq do if seq[i].k == k and (v == nil or seq[i].v == v) then return i end end return nil end

local NOMOVE = 4
rawset(_G, 'ImGuiWindowFlags_NoMove', NOMOVE)
local seq = trace()
-- point 1: a line before each group title
local lined = 0
for _, name in ipairs({ 'Who', 'When', 'Do', 'With others' }) do
    local at = find(seq, 'text', name)
    if at and seq[at - 1] and seq[at - 1].k == 'sep' then lined = lined + 1 end
end
check(lined == 4, 'a separator line right before each of Who, When, Do, With others (' .. lined .. ' of 4)')

-- point 2: the buttons right under the list, arrows for up / down, the resize bar under the buttons
local listEnd = find(seq, 'end', '##gsq-rules')
local addAt = find(seq, 'button', 'Add rule##gsq-add')
local upAt, downAt = find(seq, 'arrow', '##gsq-up'), find(seq, 'arrow', '##gsq-down')
local removeAt, gripAt = find(seq, 'button', 'Remove##gsq-remove'), find(seq, 'button', '##gsq-list-grip')
check(listEnd and addAt and addAt == find(seq, 'button', nil, listEnd), 'the first button after the rule list is Add rule (the resize bar is not between)')
check(upAt and downAt and addAt < upAt and upAt < downAt and downAt < removeAt, 'up and down are arrow buttons, between Add rule and Remove')
check(seq[upAt].dir == rawget(_G, 'ImGuiDir_Up') and seq[downAt].dir == rawget(_G, 'ImGuiDir_Down'), 'ImGuiDir_Up / ImGuiDir_Down')
check(not find(seq, 'button', 'Up##gsq-up') and not find(seq, 'button', 'Down##gsq-down'), 'no Up / Down words')
check(gripAt and gripAt > removeAt, 'the resize bar is under the buttons')
check(gripAt and seq[gripAt].size and seq[gripAt].size[2] >= 12, 'the resize bar is a real control, at least 12 px high: ' .. tostring(gripAt and seq[gripAt].size and seq[gripAt].size[2]))
local hovered = frame(true)
check(has(hovered.tips, 'Move the selected rule up: it is tried earlier.') and has(hovered.tips, 'Move the selected rule down: it is tried later.'),
    'the arrows have tooltips')
local first, second = d.rules[1], d.rules[2]
gui.clicks['##gsq-down'] = true
frame()
check(S.sel == 2 and d.rules[2] == first and d.rules[1] == second and d.dirty, 'the down arrow moves the selected rule down')
gui.clicks['##gsq-up'] = true
frame()
check(S.sel == 1 and d.rules[1] == first, 'the up arrow moves it back')
d.dirty = false

-- the resize bar: hovered or held, the window cannot move (next frame's flags); a drag changes the list's height only
winFlags = {}
trace({ hover = '##gsq-list-grip' })
trace({ hover = '##gsq-list-grip' })
check(Ed.hold_window() and #winFlags == 2 and winFlags[2] % (2 * NOMOVE) >= NOMOVE, 'hovering the bar: the window opens with NoMove on the next frame')
winFlags = {}
trace()
trace()
check(not Ed.hold_window() and winFlags[2] % (2 * NOMOVE) < NOMOVE, 'off the bar: the window is movable again')
S.listRows = 0
winFlags = {}
trace({ hover = '##gsq-list-grip', active = '##gsq-list-grip' })
local rows0 = S.listRows
trace({ hover = '##gsq-list-grip', active = '##gsq-list-grip', dy = 96 })
trace({ hover = '##gsq-list-grip', active = '##gsq-list-grip', dy = 0 })
check(S.listRows and S.listRows > 0 and S.listRows ~= rows0, 'dragging the bar 96 px: the list is taller (' .. tostring(S.listRows) .. ' rows)')
check(winFlags[2] % (2 * NOMOVE) >= NOMOVE and winFlags[3] % (2 * NOMOVE) >= NOMOVE, 'the window cannot move while the bar is held')
trace()
check(S.grip == nil, 'let go: the drag is over')
S.listRows = 0

-- point 3: a chip's words and colour for each of the three states; the click order; the tooltip names all three
local r1 = d.rules[1]
fr = frame()
check(has(fr.labels, '\nair##gsq-ptac1') or fr.labels:find('^air##gsq%-ptac1'), 'neutral: the tactic\'s name only')
gui.clicks['air##gsq-ptac1'] = true
frame()
fr = frame()
check(Ed.tactic_state(r1, 'air') == 'in' and has(fr.labels, 'Only while on: air##gsq-ptac1'), 'one click: "Only while on: air"')
gui.clicks['Only while on: air##gsq-ptac1'] = true
frame()
fr = frame()
check(Ed.tactic_state(r1, 'air') == 'not' and has(fr.labels, 'Only while off: air##gsq-ptac1'), 'two clicks: "Only while off: air"')
gui.clicks['Only while off: air##gsq-ptac1'] = true
frame()
fr = frame()
check(Ed.tactic_state(r1, 'air') == nil and r1.tacticsIn == nil and r1.tacticsNot == nil and has(fr.labels, 'air##gsq-ptac1'),
    'three clicks: back to not considered, nothing stored')
check(Ed.plan_chip_text({ name = 'air', inPlan = true }, nil) == 'air' and Ed.plan_chip_text({ name = 'air', inPlan = true }, 'in') == 'Only while on: air'
    and Ed.plan_chip_text({ name = 'air', inPlan = true }, 'not') == 'Only while off: air', 'the three labels')
local cin, cnot = Ed.plan_chip_colors('in'), Ed.plan_chip_colors('not')
check(cin[1][1] == 'ImGuiCol_Button' and cin[1][2] == Ed.theme.on and cnot[1][2] == Ed.theme.tabSel and #Ed.plan_chip_colors(nil) == 0,
    'colours: on = theme.on (mockup button.lit), off = theme.tabSel (button.selb), neutral = the plain button')
local tipN, tipIn, tipNot = Ed.plan_chip_tip('air', nil), Ed.plan_chip_tip('air', 'in'), Ed.plan_chip_tip('air', 'not')
check(has(tipN, 'not considered') and has(tipN, 'Only while on: air') and has(tipN, 'Only while off: air') and has(tipN, 'Click: Only while on.'),
    'tooltip: the three states, and a click makes it Only while on')
check(has(tipIn, 'Click: Only while off.') and has(tipNot, 'Click: not considered.'), 'tooltip: what the next click does in each state')
fr = frame(true)
check(has(fr.tips, 'A click moves the rule to the next of three states'), 'the chip shows that tooltip')
r1.tacticsIn = 'air'
local inForm = Ed.encode_rule(r1)
r1.tacticsIn, r1.tacticsNot = nil, nil
gui.clicks['air##gsq-ptac1'] = true
frame()
check(Ed.encode_rule(r1) == inForm, 'what a click stores is what was stored before (same wire form)')
r1.tacticsIn, r1.tacticsNot = nil, nil

-- point 4: Save outside the scrolling child on every frame: clean, changed, a long list scrolled to its last rule
local function save_outside(label)
    local s2 = trace()
    local at = find(s2, 'button', 'Save##gsq-plan-save')
    local body = find(s2, 'child', '##gsq-right-body')
    return at ~= nil and body ~= nil and at < body and not s2[at].at:find('##gsq-right-body', 1, true), s2, label
end
local okA = save_outside()
d.dirty = true
local okB, sB = save_outside()
local unsavedShown = false
for _, e in ipairs(sB) do if e.k == 'text' and tostring(e.v):find('* Unsaved changes', 1, true) and not e.at:find('##gsq-right-body', 1, true) then unsavedShown = true end end
for i = #d.rules + 1, 32 do d.rules[i] = { on = true, target = 'SELF', cond = 'HPP_LT', arg = tostring(i), kind = 'family', name = 'CURE' } end
S.listRows, S.sel = 32, 32
local okC = save_outside()
local okD = save_outside()
check(okA and okB and okC and okD, 'Save is drawn above the scrolling child ##gsq-right-body on every frame (clean, changed, 32 rules, last rule selected)')
check(unsavedShown, 'changed: "* Unsaved changes" beside Save, outside the scrolling child')
while #d.rules > 3 do table.remove(d.rules) end
S.listRows, S.sel, d.dirty = 0, 1, false

-- point 5: Options is a toggle, no text arrow
fr = frame()
check(has(fr.labels, 'Options##gsq-options') and not has(fr.labels, 'Options >') and not has(fr.labels, 'Options <'), 'Options without a text arrow')
check(balanced(gui), 'balanced')

section('10. savenow1 gone again: the release window is back')
S.server.caps.savenow1 = nil
fr = frame()
check(has(fr.labels, 'Advanced conditions##gsq-more') and has(fr.labels, 'Party roles (who Tank') and not has(fr.labels, 'Use for'),
    'ticks, Party roles, no Use for')
check(Ed.plan_words(Ed.TARGET_HELP.TANK) == Ed.TARGET_HELP.TANK, 'help texts as the release\'s')
check(has(fr.labels, 'Up##gsq-up') and has(fr.labels, 'Down##gsq-down') and has(fr.labels, 'Options >##gsq-options'), 'the release\'s Up / Down words and Options >')
step()
check(not Ed.hold_window(), 'the release window never holds the window still')
check(has(Ed.deleted_text(7, { 'General' }), 'A mate that used it goes back to its job rules'), 'the release\'s delete message without savenow1')
check(balanced(gui), 'balanced')
end

check(balanced(gui), 'ImGui pushes and pops balanced')
io.write(string.format('\npassed %d, failed %d\n', passed, failed))
os.exit(failed == 0 and 0 or 1)
]==]

local chunk, err = (loadstring or load)(prefix .. body, '=test_gambits_plan_window')
assert(chunk, err)
chunk()
