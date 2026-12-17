-- The new Squads menu's Squad tab and Friends tab (servermenu 1.82f: squadplan_squad.lua, squadplan_friends.lua;
-- PROTOCOL-plans1.md 4.6 and 5.7): the card's buttons send the release's commands, the controls that moved to the Plan tab
-- are not drawn, the job button and its pop-up, Release and Recruit need two clicks, Invite / Add to plan / befriend /
-- botjob, the friends' pages, the requests line, the three small tabs, and nothing of it without plans1.
-- SIMULATION: the real servermenu.lua and squadplan*.lua with the stand-ins of test_squad_menu_ui.lua and the stand-in
-- server plan_standin.lua. Not a gameplay test; nothing is written outside a temporary folder.
--   luajit test_squad_plan_tabs.lua        (from this folder)
local HERE = (arg and arg[0] and arg[0]:match('^(.*)[/\\][^/\\]*$')) or '.'
rawset(_G, 'SQUAD_MENU_UI_LIB', true)
local args = arg; arg = { [0] = HERE .. '/test_squad_menu_ui.lua' }
local LIB = assert(loadfile(HERE .. '/test_squad_menu_ui.lua'))()
arg = args
local SI = dofile(HERE .. '/plan_standin.lua')
local passed, failed = 0, 0
local function check(c, label) if c then passed = passed + 1 else failed = failed + 1 io.write('FAIL: ', label, '\n') end end
local function section(n) io.write('\n== ', n, '\n') end
local function has(text, needle) return tostring(text):find(needle, 1, true) ~= nil end
local function sentSince(W, from, needle) for i = from + 1, #W.sent do if has(W.sent[i], needle) then return W.sent[i] end end end

local PLANS = 'alliance1,alliance2,alliance3,alliance4,alliance5,alliance6,alliance7,plans1,friends1'

-- the squad panel: Oriel out, Mira away, Arias a recruited bot player (r), Grunug an enlisted squadmate (e)
local function panelLines(caps4, cap3)
    local l = { '1|Oriel|PLD|75|WAR|37|auto|balanced|1|15', '2|Mira|WHM|75|BLM|37|auto|balanced|0|15',
                '3|Arias|WAR|75|NIN|37|auto|balanced|0|15', '4|Grunug|WAR|72|MNK|36|auto|balanced|0|15',
                'jl|2|WHM:75,BLM:60,RDM:40', 'camp|0|0|0|0', 'engage|0', 'auto|1', 'idle|1', 'fighton|1', 'adv|0|0|-',
                'rec|101|Arias|WAR|75|NIN|37|0', 'rec|102|Grunug|WAR|72|MNK|36|0', 'recslot|101|3|r', 'recslot|102|4|e', 'recend|2|4',
                'cap|reapply1,campmove', 'cap3|' .. (cap3 or 'perjob,presets1,recruits,recrow,recmerits,bags3,food1'), 'cap4|' .. caps4, 'end' }
    for i, x in ipairs(l) do l[i] = 'squadpanel:' .. x end
    return l
end

-- im: the stand-in ImGui (through the strict watcher); a pop-up opens on a click on the control named W.openOn
local function popups(W)
    local im = package.loaded['imgui']
    local button = im.Button
    W.popups = {}; W.openCombos = {}
    im.Button = function(label, size) W.lastButton = label; return button(label, size) end
    im.IsItemClicked = function() return W.openOn ~= nil and W.lastButton ~= nil and has(W.lastButton, W.openOn) end
    im.OpenPopup = function(id) W.popups[id] = true; W.openOn = nil end
    im.BeginPopup = function(id) return W.popups[id] == true end
    im.EndPopup = function() end
end

local function open(opts)
    opts = opts or {}
    local W = LIB.world({ cfg = opts.cfg })
    W.command('/menu squad'); W.frame()
    local caps = opts.caps or PLANS
    local srv = SI.attach(W, 'formed', { caps = caps, panel = false })
    srv.handle('^!squad panel', function() return panelLines(caps, opts.cap3) end)
    for _, l in ipairs(panelLines(caps, opts.cap3)) do W.line(l) end
    popups(W)
    W.frame()
    return W, srv, package.loaded['squadplan']
end

section('without plans1: nothing of these tabs (the release\'s Squad and Bots tabs)')
do
    local W, srv, plan = open({ caps = 'alliance1,alliance2,alliance3,alliance4,alliance5,alliance6,alliance7' })
    srv.frames(2)
    check(not plan.on() and W.button('##tabBots') and not W.button('##tabFriends'), 'the release tabs')
    check(W.button('##sqattack') and W.button('##jobs1') and not W.button('##sqjobs1') and not W.button('##sqgear1'),
          'the release\'s Squad tab and card (Attack my target, Jobs >), none of the new card\'s controls')
    W.command('/menu bots'); srv.frames(2)
    check(srv.got and not table.concat(srv.got, '\n'):find('!bots friends panel', 1, true), 'the friends list is never asked')
    W.close()
end

section('(1.83m) Squad options: New or Classic, so a New player can go back')
do
    local CAP3 = 'perjob,presets1,recruits,recrow,recmerits,bags3,food1,bodymode'
    local W = open({ cap3 = CAP3 })
    W.line('squadpanel:body|new|1'); W.frame()
    W.click('##sqoptions', 0); W.frame()
    check(W.button('New##sqbody1') and W.button('Classic##sqbody2') and W.text('Squadmates'), 'bodymode without bodies1: Squadmates: New, Classic')
    check(W.look['New##sqbody1'] ~= W.look['Classic##sqbody2'], 'New is lit')
    local lit, from = W.look['New##sqbody1'], #W.sent
    W.click('##sqbody2', 2)
    check(sentSince(W, from, '!recruit body') == '/say !recruit body classic', 'Classic: !recruit body classic')
    check(W.look['New##sqbody1'] == lit, 'still New until the server says so (it refuses while a squadmate is out)')
    W.line('squadpanel:body|classic|1'); W.frame()
    check(W.look['Classic##sqbody2'] == lit and W.look['New##sqbody1'] ~= lit, 'the server says Classic: Classic is lit')
    from = #W.sent
    W.click('##sqbody1', 2)
    check(sentSince(W, from, '!recruit body') == '/say !recruit body new', 'New: !recruit body new')
    W.close()
    -- the launcher decides for everyone
    W = open({ cap3 = CAP3 .. ',bodies1' })
    W.line('squadpanel:body|new|1'); W.frame()
    W.click('##sqoptions', 0); W.frame()
    check(not W.button('##sqbody1') and not W.button('##sqbody2'), 'bodies1: no New or Classic button')
    check(W.text('Squadmates: New. Set in the launcher: RULES > Squad > Squadmates.'), 'bodies1: the line says where it is set')
    W.close()
    -- a server without the switch
    W = open(); W.click('##sqoptions', 0); W.frame()
    check(not W.button('##sqbody1') and not W.text('Set in the launcher'), 'no bodymode: neither')
    W.close()
end

section('(1.83p) the way to a member\'s Gambits on the Squad tab and on Friends')
do
    local W, srv, plan = open()
    srv.frames(3)
    for _, c in ipairs({ { 1, 'Oriel' }, { 2, 'Mira' }, { 3, 'Arias' } }) do
        local from = #W.sent
        W.click('##sqgambits' .. c[1], 1)
        check(sentSince(W, from, '/gambits show') == string.format('/gambits show %d %s', c[1], c[2]), 'Squad tab: Gambits on ' .. c[2] .. ' (out, away, recruited)')
    end
    W.command('/menu friends'); srv.frames(6)
    local list = plan.data.friends.list
    local with, away
    for _, r in ipairs(list) do if (r.party or 0) > 0 then with = with or r else away = away or r end end
    if with == nil then with = list[2]; with.party = 2; io.write('  (none is with you: ', with.name, ' made so)\n') end
    local from = #W.sent
    W.click('##frgambitsrow' .. with.name, 1)
    check(sentSince(W, from, '/gambits show') == string.format('/gambits show %d %s', plan.data.members.byName[with.name] and plan.data.members.byName[with.name].gid or with.id, with.name),
          'Friends, a row: a friend that is with you, by its character id: ' .. tostring((sentSince(W, from, '/gambits show'))))
    from = #W.sent
    W.hover = true; W.frame(); W.hover = false
    local why = false
    for _, t in ipairs(W.tips) do if has(t, 'Invite it first: its Gambits can be edited while it is with you.') then why = true end end
    W.click('##frgambitsrow' .. away.name, 1)
    check(why and not sentSince(W, from, '/gambits show'), 'a friend that is not with you: greyed, with the reason, nothing opened')
    W.pick = away.name; W.frame(); W.pick = nil; W.frame()
    check(W.button('Gambits##frgambits') ~= nil, 'and in the chosen friend\'s line')
    W.close()
end

section('Squad tab: the bar and the second line')
do
    local W, srv, plan = open()
    srv.frames(2)
    check(plan.on() and plan.tab() == 'Squad', 'plans1: the Squad tab')
    for _, id in ipairs({ 'Call all##callall', 'Dismiss all##dismiss', 'Refresh##refresh', 'Auto-equip: on##autoequip', 'Arrange##smarrange' }) do
        check(W.button(id), 'drawn: ' .. id)
    end
    check(W.combos['##sqoptions'] == 'Squad options', 'drawn: the Squad options dropdown (1.83a)')
    check(W.text('4 squadmates'), '"4 squadmates": recruited ones are squadmates, one count')
    check(W.text('Your squadmates, one line each: what is theirs. How they fight is on the Plan tab.'), 'the sentence of the second line')
    -- what moved to the Plan tab (and Bodies to the launcher) is not drawn
    for _, id in ipairs({ '##sqattack', '##sqstop', '##engage', '##fighton', '##advanced', '##behall', '##apply', '##bodyclassic',
                          '##bodynew', '##idlerest', '##ordersbar_x' }) do
        if id ~= '##ordersbar_x' then check(not W.button(id), 'not drawn: ' .. id) end
    end
    for _, label in ipairs({ 'Fight', 'Camp', 'Setup', 'Bodies', 'Presets', 'Rules', 'Changes take effect' }) do
        check(not W.text(label), 'no "' .. label .. '" on the Squad tab')
    end
    for _, b in ipairs(W.buttons) do
        check(not has(b, '##preset') and not has(b, '##camp'), 'no preset or camp control: ' .. b)
    end
    local from = #W.sent
    W.click('##callall', 2)
    check(sentSince(W, from, '/say !squad call all'), 'Call all: !squad call all')
    from = #W.sent
    W.click('##dismiss', 2)
    check(sentSince(W, from, '/say !squad dismiss') == '/say !squad dismiss', 'Dismiss all: !squad dismiss')
    from = #W.sent
    W.click('##autoequip', 2)
    check(sentSince(W, from, '/say !squad autoequip off'), 'Auto-equip: on -> !squad autoequip off')
    from = #W.sent
    check(not W.button('##idlefun'), 'Idle emotes is not on the bar any more')
    check(W.text('Unlock an item for the whole squad') and W.text('!squad unlock <item>'), 'the unlock hint at the bottom')
    W.click('##sqoptions', 0); W.frame()
    check(W.openCombos['##sqoptions'] and W.text('Squad options'), 'Squad options opens the pop-out (its title line)')
    check(W.look['On##sqidle1'] ~= W.look['Off##sqidle2'], 'Idle emotes shows its state (sent by the server)')
    check(W.look['Come in##sqtown1'] == W.look['Wait outside##sqtown2'], 'In towns: no state from the server, nothing lit')
    for _, c in ipairs({ { '##sqidle2', '/say !squad idle off' }, { '##sqidle1', '/say !squad idle on' },
                         { '##sqtown1', '/say !squad town off' }, { '##sqtown2', '/say !squad town on' },
                         { '##sqmount1', '/say !squad mount ride' }, { '##sqmount2', '/say !squad mount wait' },
                         { '##sqchat1', '/say !squad chat on' }, { '##sqchat2', '/say !squad chat off' } }) do
        from = #W.sent
        W.click(c[1], 2)
        check(sentSince(W, from, c[2]), 'Squad options ' .. c[1] .. ': ' .. c[2])
    end
    -- (server glue) town / mount / chat lines: lit as the server says; town 2 (never chosen) lights neither
    W.line('squadpanel:town|2'); W.line('squadpanel:mount|1'); W.line('squadpanel:chat|0'); W.frame(); W.frame()
    check(W.look['Come in##sqtown1'] == W.look['Wait outside##sqtown2'] and W.look['Wait##sqmount2'] ~= W.look['Ride along##sqmount1']
          and W.look['Off##sqchat2'] ~= W.look['On##sqchat1'], 'town 2 lights neither; mount wait and chat off lit')
    W.popups = {}; W.openCombos = {}
    W.click('##smarrange', 0)
    W.frame()
    check(W.button('##arrdown1') and W.button('##smarrreset'), 'Arrange: the release\'s arrange list')
    from = #W.sent
    W.click('##arrdown1', 3)
    check(sentSince(W, from, '/say !squad order '), 'a move in Arrange: !squad order (also the Call all order)')
    W.click('##smarrange', 0)
    W.close()
end

section('Squad tab: one table of every squadmate, no pages (1.83a, F2)')
do
    local W, srv, plan = open({ cfg = 'mates_page=2\n' })
    srv.frames(2)
    local t = W.tables['##sqmates']
    check(t ~= nil and t.rows == 4, 'one table, a row for each of the 4 squadmates: ' .. tostring(t and t.rows))
    check(W.button('##sqgear1') and W.button('##sqgear3') and W.button('##sqgear4'), 'every squadmate on one screen, whatever "Mates on a page" says')
    check(not W.button('##smpagenext') and not W.button('##smpageprev') and not W.text('Page 1'), 'no pages, no arrows')
    check(table.concat(W.headers, ',') == 'Squadmate,Job,State,,Gear,Bag,Food,Profile,Gambits,Recruit', 'the heading: ' .. table.concat(W.headers, ','))
    local width = 0
    for _, c in ipairs(t.cols) do width = width + c.w + 8 end
    check(width >= 700 and width <= 844, 'the table uses the width of the 860 window: ' .. width)
    local from = #W.sent
    plan.K.ask(); for _ = 1, 3 do W.frame(2.5) end
    check(sentSince(W, from, '/say !squad panel') and not sentSince(W, from, '/say !squad panel 1,2'), 'the panel is asked for everyone, not a page')
    W.close()
end

section('Squad tab: the card')
do
    local W, srv, plan = open()
    srv.frames(2)
    check(W.combos['##sqjobs1'] == 'PLD75 / WAR37' and W.combos['##sqjobs2'] == 'WHM75 / BLM37', 'the job field: main / sub with levels')
    check(W.button('Dismiss##sqdismiss1') and W.button('Call##sqcall2') and W.text('Out') and W.text('Away'), 'Out / Away with Dismiss / Call')
    for _, id in ipairs({ 'Gear##sqgear1', 'Bag##sqbag1', 'Food##sqfood1', 'Profile##sqprofile1' }) do check(W.button(id), 'on every card: ' .. id) end
    -- what is not on the card any more
    for _, id in ipairs({ '##jobs1', '##gsq1', '##more1', '##applyone1', '##act1', '##wait1', '##crecrel3' }) do
        check(not W.button(id), 'not on the card: ' .. id)
    end
    check(not W.text('Rules') and not W.text('Range '), 'no Rules line, no settings summary')
    -- Release and Merits
    check(W.button('Release##sqrelease3') and W.button('Merits##sqmerits3'), 'a recruited bot player: Merits and Release')
    check(W.button('Merits##sqmerits4') and not W.button('##sqrelease4'), 'an enlisted squadmate: Merits as the release has it, no Release')
    check(not W.button('##sqrelease1') and not W.button('##sqmerits1'), 'a squadmate that is not a recruit: neither')
    -- the release's commands
    local from = #W.sent
    W.click('##sqcall2', 2)
    check(sentSince(W, from, '/say !squad call 2'), 'Call: !squad call <slot>')
    from = #W.sent
    W.click('##sqdismiss1', 2)
    check(sentSince(W, from, '/say !squad dismiss 1'), 'Dismiss: !squad dismiss <slot>')
    W.click('##sqgear1', 1)
    check(plan.K.S.sheetSlot == 1 and plan.K.S.sheetTab == 'gear', 'Gear: the profile window on Gear (the release\'s)')
    W.click('##sqprofile2', 1)
    check(plan.K.S.sheetSlot == 2 and plan.K.S.sheetTab == 'stats', 'Profile: the profile window')
    W.click('##sqfood2', 1)
    check(plan.K.S.sheetSlot == 2 and plan.K.S.sheetTab == 'food', 'Food (food1): the profile window on Food')
    from = #W.sent
    W.click('##sqbag2', 0)
    check(sentSince(W, from, '/trove bag 2'), 'Bag: /trove bag <slot>')
    W.click('##sqmerits3', 2)
    check(plan.K.X.recMerits.open == 101, 'Merits: its merits page')
    -- Release: two clicks
    from = #W.sent
    W.click('##sqrelease3', 0); W.frame()
    check(W.button('Sure?##sqrelease3') and not sentSince(W, from, '!recruit release'), 'Release, first click: "Sure?", nothing sent')
    W.click('##sqrelease3', 3)
    check(sentSince(W, from, '/say !recruit release Arias'), 'Release, second click: !recruit release <Name>')
    W.close()
    -- without food1: the game's food menu, as the release
    W, srv, plan = open({ cap3 = 'perjob,recruits,recrow' })
    srv.frames(1)
    from = #W.sent
    W.click('##sqfood2', 2)
    check(sentSince(W, from, '/say !squad food 2'), 'Food without food1: !squad food <slot>')
    check(not W.button('##sqbag2') and not W.button('##sqmerits3') and W.button('##sqrelease3'), 'no bags3: no Bag; no recmerits: no Merits; Release stays')
    W.close()
end

section('Squad tab: the job pop-up')
do
    local W, srv, plan = open()
    srv.frames(2)
    W.openCombos['##sqjobs2'] = true; W.frame()
    check( W.text('Main job') and W.text('Sub job') and W.combos['##sqjob2'] == 'WHM 75' and W.combos['##sqsub2'] == 'BLM 60',
          'the pop-up: Main job and Sub job with its levels')
    check(W.text('!squad plan member Mira job WHM'), 'it shows the chat words')
    local from = #W.sent
    W.openCombo, W.pick = '##sqjob2', 'RDM'
    W.frame(); W.openCombo, W.pick = nil, nil
    srv.frames(1)
    check(sentSince(W, from, '/say !squad plan member Mira job=RDM'), 'Main job: the plan\'s setter, as on Plan > Members (1.82g: one job control)')
    from = #W.sent
    W.openCombo, W.pick = '##sqsub2', 'none'
    W.frame(); W.openCombo, W.pick = nil, nil
    srv.frames(1)
    check(sentSince(W, from, '/say !squad plan member Mira sub=none'), 'Sub job: the plan\'s setter, sub=none')
    W.close()
end

section('Friends tab: off and on')
do
    local W, srv, plan = open({ caps = 'alliance1,alliance2,alliance3,alliance4,alliance5,alliance6,alliance7,plans1' })
    W.command('/menu friends'); srv.frames(2)
    check(W.text('This server has no friends list yet.'), 'plans1 without friends1: one line')
    check(not table.concat(srv.got, '\n'):find('!bots friends panel', 1, true), 'nothing asked')
    W.close()
end

section('Friends tab: the list')
do
    local W, srv, plan = open()
    W.command('/menu friends'); srv.frames(3)
    check(table.concat(srv.got, '\n'):find('!bots friends panel', 1, true), 'page 1 asked on open')
    check(W.button('Friends 25###frlist1') and W.button('Party members, not friends 2###frlist2') and W.button('Know you well 3###frlist3'),
          'three small tabs with counts')
    check(W.text('Recruit makes a') or W.text('Bot players who are your friends'), 'the help line')
    check(table.concat(W.headers, ',') == 'Friend,Job,Where,Doing,Friendship,', 'the table\'s headings: ' .. table.concat(W.headers, ','))
    local n = 0
    for _, label in ipairs(W.offered) do if has(label, '##frFriend') then n = n + 1 end end
    check(n == 20, '20 friends on the first page: ' .. n)
    check(W.text('WHM55 / NIN25') and W.text('area 105'), 'job as main / sub with levels; the area (no resource here: its number)')
    check(W.text('2 friend requests waiting: answer them in the game\'s own Friend List.'), 'the requests line')
    check(W.button('5 more##frmore'), 'a "more" row: 5 more')
    local from = #W.sent
    W.click('##frmore', 0); srv.frames(3)
    check(sentSince(W, from, '/say !bots friends panel 2'), 'more: the next page')
    n = 0
    for _, label in ipairs(W.offered) do if has(label, '##frFriend') then n = n + 1 end end
    check(n == 25 and not W.button('##frmore'), 'all 25 after page 2; no more row')
    -- 30 s later page 1 again, then page 2 (the player had opened it)
    from = #W.sent
    srv.frames(14)
    check(sentSince(W, from, '/say !bots friends panel') and sentSince(W, from, '/say !bots friends panel 2'), 'the refresh asks page 1, then page 2 again')
    W.close()
end

section('Friends tab: the selected friend')
do
    local W, srv, plan = open()
    W.command('/menu friends'); srv.frames(3)
    check(W.text('Click a friend'), 'nothing selected: a hint')
    W.pick = 'Friend05'; W.frame(); W.pick = nil; W.frame()
    check(W.combos['##frjobs'] == 'WHM55 / NIN25' and W.button('Invite##frinvite') and W.combos['##fraddplan'] == 'Add to plan...'
          and W.button('Tell##frtell') and W.button('Recruit##frrecruitFriend05'), 'job button, Invite, Add to plan..., Tell, Recruit')
    check(W.text('Coming later') and W.button('Quests##frlaterQuests') and W.button('Personality##frlaterPersonality'), 'the row kept for later')
    local from = #W.sent
    W.click('##frlaterQuests', 1)
    check(#W.sent == from, 'a kept button sends nothing')
    W.click('##frinvite', 2)
    check(sentSince(W, from, '/say !bots invite Friend05'), 'Invite: !bots invite <Name>')
    from = #W.sent
    W.openCombo, W.pick = '##fraddplan', 'Party 2'
    W.frame(); W.openCombo, W.pick = nil, nil
    srv.frames(1)
    check(sentSince(W, from, '/say !squad alliance add Friend05 pt2'), 'Add to plan... Party 2: !squad alliance add <Name> pt2')
    -- the job pop-up: !botjob
    W.openCombos['##frjobs'] = true; W.frame()
    check( W.text('ask it to change job') and W.text('only the jobs it levelled itself'), 'the pop-up says a bot player has only its own jobs')
    from = #W.sent
    W.openCombo, W.pick = '##frjob', 'BLM'
    W.frame(); W.openCombo, W.pick = nil, nil
    srv.frames(1)
    check(sentSince(W, from, '/say !botjob Friend05 BLM/NIN'), 'Main job: !botjob <Name> <JOB>/<SUB>')
    from = #W.sent
    W.openCombo, W.pick = '##frsub', 'WAR'
    W.frame(); W.openCombo, W.pick = nil, nil
    srv.frames(1)
    check(sentSince(W, from, '/say !botjob Friend05 WHM/WAR'), 'Sub job: !botjob <Name> <JOB>/<SUB>')
    W.popups = {}; W.openCombos = {}
    -- Tell: into the chat line when the chat manager can, else what to type
    W.click('##frtell', 0)
    check(W.text('Type  /tell Friend05'), 'Tell without SetInputText: says what to type')
    local typed = nil
    AshitaCore.GetChatManager().SetInputText = function(_, text) typed = text end
    W.click('##frtell', 0); W.frame()
    check(typed == '/tell Friend05 ' and W.text('is in your chat line'), 'Tell: "/tell <Name> " in the chat line')
    -- Recruit: two clicks
    from = #W.sent
    W.click('##frrecruitFriend05', 0); W.frame()
    check(W.button('Sure? It becomes your squadmate##frrecruitFriend05') and not sentSince(W, from, '!recruit add'), 'Recruit, first click: the question')
    W.click('##frrecruitFriend05', 3)
    check(sentSince(W, from, '/say !recruit add Friend05'), 'Recruit, second click: !recruit add <Name>')
    W.close()
end

section('Friends tab: a refused Invite, a friend that cannot come')
do
    local W, srv, plan = open()
    srv.handle('^!bots invite ', function(cmd) return { 'squadpanel:alno|fr|' .. cmd:match('invite (%S+)') .. '|-|It is on a boat.' } end)
    W.command('/menu friends'); srv.frames(3)
    W.pick = 'Friend06'; W.frame(); W.pick = nil
    W.click('##frinvite', 0); srv.frames(3)
    check(W.text('Invite refused: It is on a boat.'), 'the reason under the friend')
    local inRow = 0
    for _, t in ipairs(W.texts) do if t.text == 'It is on a boat.' then inRow = inRow + 1 end end
    check(inRow == 1, 'and beside it in the list')
    W.pick = 'Friend04'; W.frame(); W.pick = nil; W.frame()
    local from = #W.sent
    W.click('##frinvite', 2)
    check(not sentSince(W, from, '!bots invite'), 'a friend in a battlefield: Invite is grey and sends nothing')
    W.close()
end

section('Friends tab: Party members, not friends; Know you well')
do
    local W, srv, plan = open()
    W.command('/menu friends'); srv.frames(3)
    W.click('##frlist2', 0)
    check(W.text('Hana') and W.text('RDM73 / BLM36') and W.button('Add friend##frbefriendHana'), 'party members: name, jobs, Add friend')
    check(W.text('Bot players in your party who are not on your friend list'), 'its help line')
    local from = #W.sent
    W.click('##frbefriendHana', 2)
    check(sentSince(W, from, '/say !bots befriend Hana'), 'Add friend: !bots befriend <Name>')
    from = #W.sent
    W.click('##frprecruitQuill', 0)
    check(not sentSince(W, from, '!recruit add'), 'Recruit, first click: nothing')
    W.click('##frprecruitQuill', 3)
    check(sentSince(W, from, '/say !recruit add Quill'), 'Recruit, second click: !recruit add <Name>')
    W.click('##frlist3', 0)
    check(W.text('Ostrava') and W.button('Ask to be friends##fraskOstrava'), 'know you well: Ask to be friends')
    from = #W.sent
    W.click('##fraskOstrava', 2)
    check(sentSince(W, from, '/say !bots befriend Ostrava'), 'Ask to be friends: !bots befriend <Name>')
    check(W.text('2 friend requests waiting'), 'the requests line on every small tab')
    W.close()
end

section('Friends tab: invites, supplies, loot')
do
    local W, srv, plan = open()
    W.command('/menu friends'); srv.frames(3)
    check(W.text('Bot players may invite me:') and W.button('On##frinviteson') and W.button('Off##frinvitesoff'), 'the invites switch')
    check(W.look['On##frinviteson'] ~= W.look['Off##frinvitesoff'], 'frset: the invites switch lit as the server says')
    check(W.text('Bot players in your party:') and W.combos['##frsupplies'] == 'Supplies: World default (now: Free)' and W.button('Lot##frlootlot') and W.button('Pass##frlootpass'),
          'the party line under the list: Supplies, Loot')
    local cases = { { '##frinviteson', '/say !bots invites on' }, { '##frinvitesoff', '/say !bots invites off' },
                    { '##frlootlot', '/say !botloot lot' }, { '##frlootpass', '/say !botloot pass' } }
    for _, c in ipairs(cases) do
        local from = #W.sent
        W.click(c[1], 2)
        check(sentSince(W, from, c[2]), c[1] .. ': ' .. c[2])
    end
    W.openCombos['##frsupplies'] = true; W.frame()
    check( W.text('always buy their own'), 'Supplies v opens its pop-up')
    for _, c in ipairs({ { '##frsupfree', '/say !bots supplies job free' }, { '##frsupstocked', '/say !bots supplies job stocked' },
                         { '##frsupdefault', '/say !bots supplies job default' } }) do
        local from = #W.sent
        W.click(c[1], 2)
        check(sentSince(W, from, c[2]), c[1] .. ': ' .. c[2])
    end
    W.popups = {}; W.openCombos = {}
    W.click('##frlist3', 0)
    check(W.button('##frlootlot') and W.button('##frinviteson'), 'on every small tab')
    -- (server glue) frset: the switches as the server has them
    W.line('squadpanel:frset|1|default|timer|free'); W.frame()
    check(W.look['On##frinviteson'] ~= W.look['Off##frinvitesoff'] and W.combos['##frsupplies'] == 'Supplies: World default (now: Free)',
          'frset: invites lit, supplies the chosen one with what is in force')
    check(W.text('bot lotting is off in the launcher'), 'frset loot timer: says neither happens')
    W.close()
end

section('Friends tab: no requests line for - or 0')
for _, value in ipairs({ '-', '0' }) do
    local W, srv, plan = open()
    srv.handle('^!bots friends panel', function()
        local l = SI.answer('formed', '!bots friends panel')
        l[#l] = 'squadpanel:frend|25|2|3|' .. value .. '|1|2'
        return l
    end)
    W.command('/menu friends'); srv.frames(3)
    check(plan.data.friends.at ~= nil and not W.text('friend request'), 'requests ' .. value .. ': no line')
    W.close()
end

section('Friends tab (1.83b, F3): Kick for a friend in your party, Supplies named by its option')
do
    local W, srv, plan = open()
    W.command('/menu friends'); srv.frames(3)
    W.pick = 'Friend07'; W.frame(); W.pick = nil; W.frame()
    check(W.button('Kick##frkickFriend07') and not W.button('Invite##frinvite'), 'a friend in your party (fr field 13 = 1): Kick where Invite was')
    local from = #W.sent
    W.click('##frkickFriend07', 0)
    check(not sentSince(W, from, 'kick'), 'Kick asks first')
    W.click('##frkickFriend07', 2)
    check(sentSince(W, from, '/say !squad alliance kick Friend07'), 'the second click: !squad alliance kick Friend07')
    check(W.button('Invite##frinvite'), 'shown at once: Invite again')
    W.pick = 'Friend05'; W.frame(); W.pick = nil; W.frame()
    check(W.button('Invite##frinvite') and not W.button('##frkickFriend05'), 'a friend not with you (0): Invite')
    W.line('squadpanel:frset|1|default|lot|stocked'); W.frame()
    check(W.combos['##frsupplies'] == 'Supplies: World default (now: Bought)', 'now: names the option (Bought, not stocked): ' .. tostring(W.combos['##frsupplies']))
    W.close()
end

io.write(string.format('\npassed %d, failed %d\n', passed, failed + STRICT_DONE()))
os.exit((failed + STRICT_DONE()) == 0 and 0 or 1)
