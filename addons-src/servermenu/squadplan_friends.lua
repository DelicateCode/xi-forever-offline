--[[
squadplan_friends.lua (servermenu 1.82f): the Friends tab of the new Squads menu (plans1; the list needs friends1). It
replaces the release's Bots tab: independent bot players only (a recruited one is a squadmate, on the Squad tab).
Small tabs: Friends | Party members, not friends | Know you well. Friends is a scrolling table (Friend, Job, Where, Doing,
Friendship) asked 20 a page; under it the selected friend: its job button, Invite, Add to plan..., Tell, Recruit (two
clicks), and the row kept for later. Friend requests are answered in the game's own Friend List (decision "Friends"):
here only their count.
Lines: PROTOCOL-plans1.md 4.6 (fr, frp, frk, frend; read by squadplan.lua into plan.data.friends). Commands: 5.7, and the
F1 builder's contract changes: !bots friends panel [page], !bots invite <Name> (a refusal: alno|fr|<Name>|-|<why>),
!bots befriend <Name>, !recruit add <Name>, !squad alliance add <Name> pt<n>, !botjob <Name> <JOB>/<SUB>.
]]

local M = {};
local plan, K = nil, nil;

M.LISTS = { 'Friends', 'Party members, not friends', 'Know you well' };
M.REFRESH = 30;          -- s: page 1 is asked again this long after the last ask while the tab is shown (P 3)
M.REFUSAL_KEPT = 60;     -- s a refused Invite's reason stays beside the friend
M.HELP = 'Bot players who are your friends. They live their own lives and come along when you invite them. Recruit makes a '
    .. 'friend your squadmate (a card on the Squad tab); Release on that card makes it an independent friend again.';
M.NO_LIST = 'This server has no friends list yet.';
M.REQUEST_TIP = 'It sends you a friend request, which you accept in the game\'s Friend List.';

M.list = 'Friends';      -- the small tab shown
M.selected = nil;        -- the friend chosen in the table
M.want = 1;              -- the pages the player has opened (asked again after each refresh of page 1)
M.asking = nil;          -- the page asked and not answered yet
M.refused = {};          -- [Name] = { why, at }: a refused Invite
M.told = nil;            -- { name, ok }: the last Tell

-- an area's name from the game's own resources (as other add-ons of the kit do); else its number
local zoneNames = {};
local function zoneName(id)
    if id == nil then return ''; end
    if zoneNames[id] == nil then
        local ok, text = pcall(function() return AshitaCore:GetResourceManager():GetString('zones.names', id); end);
        zoneNames[id] = (ok and type(text) == 'string' and text ~= '') and text or string.format('area %d', id);
    end
    return zoneNames[id];
end

local function pageLine(page)
    if page == nil or page <= 1 then return '/say !bots friends panel'; end
    return string.format('/say !bots friends panel %d', page);
end

local function askPage(page)
    M.asking = page;
    plan.ask(pageLine(page));
end

-- after an answer: the next page the player had opened; a refused Invite kept beside the friend
local function onAnswer(what, n)
    local F = plan.data.friends;
    if what == 'friends' then
        M.asking = nil;
        if F.page < F.pages and F.page < M.want then askPage(F.page + 1); end
    elseif what == 'no' and n == 'fr' then
        for _, r in ipairs(F.list) do
            local no = plan.refusal('fr', r.name);
            if no then M.refused[r.name] = { why = no.why, at = K.now() }; end
        end
        if M.selected and F.byName[M.selected] == nil then
            local no = plan.refusal('fr', M.selected);
            if no then M.refused[M.selected] = { why = no.why, at = K.now() }; end
        end
    end
end

local function refusedWhy(name)
    local r = M.refused[name];
    if r and K.now() - r.at < M.REFUSAL_KEPT then return r.why; end
    M.refused[name] = nil;
    return nil;
end

-- Tell: "/tell <Name> " put into the chat line (Ashita's chat manager SetInputText, as stinkshell does); without it the
-- menu says what to type
function M.tell(name)
    local chat = K.chatManager();
    local ok = false;
    if chat ~= nil then
        ok = pcall(function() chat:SetInputText(string.format('/tell %s ', name)); end);
    end
    M.told = { name = name, ok = ok };
end

-- the selected friend's job button: the shared control (squadplan.lua plan.jobButton); a bot player is asked through
-- !botjob (only jobs it levelled itself; it keeps the job while with you)
local function jobButton(r)
    plan.jobButton({ name = r.name, kind = 'b', job = r.job, lvl = r.lvl, sub = r.sub, slvl = r.slvl },
        { button = 'frjobs', popup = 'frjobs', main = 'frjob', sub = 'frsub' });
end

-- (1.83p) a friend's Gambits: the server lists a bot player's rules only while it is in your party or alliance, by its character id
function M.gambitsWhy(r)
    if M.partyOf(r) > 0 then return nil; end
    return plan.GAMBITS_AWAY;
end
function M.gid(r)
    local m = plan.data.members.byName[r.name];
    return (m and m.gid) or r.id;
end

-- the actions under the list for the friend chosen
local function selectedFriend(r)
    local X, C, imgui = K.X, K.C, K.imgui;
    K.colorText(C.gold, r.name);
    imgui.SameLine(0, 10);
    jobButton(r);
    X.fit(70, 10);
    -- (1.83b, F3) a friend in your party or alliance (fr's last field 1-3) shows Kick where Invite was; a click shows the other
    -- at once (M.withYou), until the friends list says it or WITH_SHOWN s
    local party = M.partyOf(r);
    if party > 0 then
        if plan.confirm('Kick', 'frkick' .. r.name, 70, 'Sure?', r.name) then
            if plan.say(string.format('/say !squad alliance kick %s', r.name)) then M.withYou[r.name] = { party = 0, at = K.now() }; end
        end
        K.tooltip(string.format('%s leaves your %s. Click twice.\nSends:  !squad alliance kick %s', r.name, party > 1 and string.format('alliance (party %d)', party) or 'party', r.name));
    else
        local why = (r.state == 'bf' and 'It is in a battlefield and cannot leave now.') or (r.state == 'coop' and 'It is with another player.') or nil;
        if K.button('Invite', 'frinvite', 70, 0, why and 'busy' or 'go') then
            M.refused[r.name] = nil;
            if plan.say(string.format('/say !bots invite %s', r.name)) then M.withYou[r.name] = { party = 1, at = K.now() }; end
        end
        K.tooltip(why or 'It stops what it is doing and joins your party. One that is resting wakes up first.');
    end
    X.fit(130);
    local items, labels = { '-', 'pt1', 'pt2', 'pt3' }, { ['-'] = 'Add to plan...', pt1 = 'Party 1', pt2 = 'Party 2', pt3 = 'Party 3' };
    local pt = K.combo('fraddplan', '-', items, 130, nil, nil, labels);
    if pt and pt ~= '-' then plan.say(string.format('/say !squad alliance add %s %s', r.name, pt)); end
    K.tooltip('Puts it in a party of your plan (Plan > Members).');
    X.fit(56);
    if K.button('Tell', 'frtell', 56, 0) then M.tell(r.name); end
    K.tooltip(string.format('Puts "/tell %s " into your chat line.', r.name));
    X.fit(plan.buttonNeed(plan.GAMBITS));
    plan.gambitsButton('frgambits', r.name, M.gid(r), M.gambitsWhy(r));
    X.fit(220, 12);
    if plan.confirm('Recruit', 'frrecruit' .. r.name, 0, 'Sure? It becomes your squadmate', r.name) then
        plan.say(string.format('/say !recruit add %s', r.name));
        K.ask(4);
        K.enqueue(pageLine(1), 5);
        M.selected = nil;
    end
    K.tooltip('It becomes your squadmate, with a card on the Squad tab. Release on that card undoes it. Click twice.');
    local no = refusedWhy(r.name);
    if no then K.colorText(C.warn, 'Invite refused: ' .. no); end
    local noKick = plan.refusal('lineup', r.name);
    if noKick then K.colorText(C.warn, 'Kick refused: ' .. tostring(noKick.why)); end
    if M.told and M.told.name == r.name then
        K.dimText(M.told.ok and string.format('"/tell %s " is in your chat line: type your words after it.', r.name)
            or string.format('Type  /tell %s <your words>  in the chat.', r.name));
    end
    K.gap(4);
    K.colorText(C.faint, 'Coming later, as bot players gain more of a life of their own:');
    for i, label in ipairs({ 'Quests', 'Missions', 'Bags', 'Shopping', 'Personality' }) do
        if i > 1 then X.fit(84); end
        K.button(label, 'frlater' .. label, 84, 0, 'busy');
        K.tooltip('Not built yet.');
    end
end

local function friendsList()
    local F, X, C, imgui = plan.data.friends, K.X, K.C, K.imgui;
    if F.at == nil then plan.placeholder('Loading...'); return; end
    if #F.list == 0 then
        plan.placeholder('No bot player is your friend yet. Party with one and tell it "can I add you", or use Know you well.');
        return;
    end
    if M.selected and F.byName[M.selected] == nil then M.selected = nil; end
    local cols = { { 'Friend', 120, min = 108 }, { 'Job', 110, min = 96 }, { 'Where', 150, min = 80 }, { 'Doing', 200, min = 100, grow = true }, { 'Friendship', 76 },
                   { '', 56, fit = { plan.GAMBITS } } };
    plan.table('frlist', cols, { height = K.px(230), freeze = 1 }, function(T)
        for _, r in ipairs(F.list) do
            T.row(); T.col();
            if plan.rowSelect(r.name, 'fr' .. r.name, M.selected == r.name) then M.selected = r.name; end
            T.col(); K.colorText(C.text, plan.jobText(r.job, r.lvl, r.sub, r.slvl));
            T.col(); K.colorText(C.text, zoneName(r.zone));
            T.col();
            local no = refusedWhy(r.name);
            if no then K.colorText(C.warn, no); else K.dimText(r.doingText ~= '' and r.doingText or tostring(r.doing or '')); end
            T.col(); K.colorText(C.text, (r.word ~= nil and r.word ~= '-') and r.word or '');
            if r.points and r.points > 0 then K.tooltip(string.format('%d friendship points', r.points)); end
            T.col();
            plan.gambitsButton('frgambitsrow' .. r.name, r.name, M.gid(r), M.gambitsWhy(r));
        end
        if F.page < F.pages then
            T.row(); T.col();
            local more = math.max(0, (F.counts.friends or 0) - #F.list);
            if K.button(string.format('%d more', more), 'frmore', 0, 0, M.asking and 'busy' or nil) then
                M.want = F.page + 1;
                askPage(F.page + 1);
            end
            K.tooltip('Shows the next friends (20 at a time).');
            -- scrolled to the end of the list: the next page comes by itself
            if M.asking == nil and K.has('GetScrollY') and K.has('GetScrollMaxY') then
                local okY, y = pcall(imgui.GetScrollY);
                local okM, maxY = pcall(imgui.GetScrollMaxY);
                if okY and okM and type(y) == 'number' and type(maxY) == 'number' and maxY > 0 and y >= maxY - K.px(4) then
                    M.want = F.page + 1;
                    askPage(F.page + 1);
                end
            end
        end
    end);
    local r = M.selected and F.byName[M.selected];
    if r then
        K.gap(4);
        selectedFriend(r);
    else
        plan.placeholder('Click a friend for Invite, Add to plan, Tell and Recruit.');
    end
end

local function partyList()
    local F, C = plan.data.friends, K.C;
    if #F.party == 0 then
        plan.placeholder('No bot player in your party who is not your friend.');
    else
        plan.table('frparty', { { 'Bot player', 120 }, { 'Job', 110 }, { 'Party', 60 }, { '', 200, fit = { 'Add friend', 'Sure? Recruit', plan.GAMBITS } } }, { height = K.px(160) }, function(T)
            for _, r in ipairs(F.party) do
                T.row(); T.col(); K.colorText(C.gold, r.name);
                T.col(); K.colorText(C.text, plan.jobText(r.job, r.lvl, r.sub, r.slvl));
                T.col(); K.dimText(string.format('Party %d', r.party or 1));
                T.col();
                if K.button('Add friend', 'frbefriend' .. r.name, 84, 0) then plan.say(string.format('/say !bots befriend %s', r.name)); end
                K.tooltip(M.REQUEST_TIP);
                K.imgui.SameLine(0, 4);
                if plan.confirm('Recruit', 'frprecruit' .. r.name, 0, 'Sure? Recruit') then
                    plan.say(string.format('/say !recruit add %s', r.name));
                    K.ask(4);
                    K.enqueue(pageLine(1), 5);
                end
                K.tooltip('It becomes your squadmate, with a card on the Squad tab. Click twice.');
                K.imgui.SameLine(0, 4);
                plan.gambitsButton('frpgambits' .. r.name, r.name, r.id);
            end
        end);
    end
    K.wrapped('Bot players in your party who are not on your friend list. Add one as a friend to invite it again later, or recruit it to make it yours.', K.C.dim);
end

local function knowList()
    local F, C = plan.data.friends, K.C;
    if #F.know == 0 then
        plan.placeholder('Nobody yet.');
    else
        plan.table('frknow', { { 'Bot player', 120 }, { 'Job', 110 }, { 'Points', 60 }, { '', 140, fit = { 'Ask to be friends' } } }, { height = K.px(160) }, function(T)
            for _, r in ipairs(F.know) do
                T.row(); T.col(); K.colorText(C.gold, r.name);
                T.col(); K.colorText(C.text, plan.jobText(r.job, r.lvl));
                T.col(); K.dimText(tostring(r.points or 0));
                T.col();
                if K.button('Ask to be friends', 'frask' .. r.name, 0, 0) then plan.say(string.format('/say !bots befriend %s', r.name)); end
                K.tooltip(M.REQUEST_TIP);
            end
        end);
    end
    K.dimText('Bot players you have played with who are not friends yet.');
end

-- a few plain buttons on one line, none lit (the server does not tell these states to the menu yet): { label, command, tip }
-- a few buttons on one line: { label, command, tip, id, value }; the one whose value is lit (the server's frset) shows lit
local function plainButtons(list, lit)
    for i, b in ipairs(list) do
        if i > 1 then K.imgui.SameLine(0, 4); end
        if K.button(b[1], b[4], 0, 0, (lit ~= nil and b[5] ~= nil and b[5] == lit) and 'on' or nil) then plan.say('/say ' .. b[2]); end
        K.tooltip(b[3] .. '\nIn a macro:  /say ' .. b[2]);
    end
end

-- the friends panel's switches (server glue: frset with page 1 and after each command); nil from an older server: none lit
local function settings() return plan.data.friends.set or {}; end

-- !bots invites on|off (bots.lua): bot parties may invite the player
local function invitesRow()
    local imgui = K.imgui;
    local set = settings();
    K.dimText('Bot players may invite me:');
    imgui.SameLine(0, 8);
    local tip = 'Bot parties may invite you to join them. It applies only while your Seek Party flag is on, no squadmates are out '
        .. 'and you are in no party.';
    local lit = nil;
    if set.invites ~= nil then lit = set.invites and 'on' or 'off'; end
    plainButtons({ { 'On', '!bots invites on', tip, 'frinviteson', 'on' }, { 'Off', '!bots invites off', tip, 'frinvitesoff', 'off' } }, lit);
end

-- (1.83b) the party of yours a friend stands in, as shown: a Kick or Invite just clicked counts until the list says so
M.withYou = {};
M.WITH_SHOWN = 10;
function M.partyOf(r)
    local stored = r.party or 0;
    local o = M.withYou[r.name];
    if o ~= nil then
        -- (review) a refused kick answers alno|lineup|<Name>|-|<why> (alliance_form.lua), an invite alno|fr: either takes it back
        local refused = (refusedWhy and refusedWhy(r.name)) or plan.refusal('lineup', r.name);
        if (o.party > 0) == (stored > 0) or K.now() - o.at > M.WITH_SHOWN or refused then M.withYou[r.name] = nil; return stored; end
        return o.party;
    end
    return stored;
end

-- the bot players in your party: their job supplies (!bots supplies, bots_live_fixes.lua) and their loot (!botloot)
M.SUPPLIES = { free = 'Free', stocked = 'Bought', default = 'World default' };
local function partyRow()
    local X, imgui = K.X, K.imgui;
    local set = settings();
    K.dimText('Bot players in your party:');
    imgui.SameLine(0, 8);
    local label = 'Supplies';
    if set.supplies then
        label = string.format('Supplies: %s%s', M.SUPPLIES[set.supplies] or set.supplies,
            -- (1.83b, F3) "now:" names the choice in force by its option's word: Bought, not stocked
            (set.supplies == 'default' and set.suppliesNow) and string.format(' (now: %s)', M.SUPPLIES[set.suppliesNow] or set.suppliesNow) or '');
    end
    -- (1.83a) a dropdown field (the framework's combo); its list is the pop-out with the three choices, each with its help
    plan.style.dropdown('frsupplies', label, nil, function()
        plainButtons({
            { 'Free', '!bots supplies job free', 'They get their job consumables for free, topped up in the field too.', 'frsupfree', 'free' },
            { 'Bought', '!bots supplies job stocked', 'They buy their job consumables with their own gil, in town.', 'frsupstocked', 'stocked' },
            { 'World default', '!bots supplies job default', 'What this world does by default.', 'frsupdefault', 'default' } }, set.supplies);
        K.dimText('Bot players outside your party always buy their own.');
    end, { title = 'Job supplies of the bot players in your party', popW = 380,
           tip = 'How the bot players in your party get their job consumables (ninja tools, cards, ammo).' });
    X.fit(150, 16);
    K.dimText('Loot:');
    imgui.SameLine(0, 6);
    local loot = set.loot == 'timer' and 'lot' or set.loot;
    plainButtons({
        { 'Lot', '!botloot lot', 'They lot on drops by their rules (an item you may want gets a countdown first).', 'frlootlot', 'lot' },
        { 'Pass', '!botloot pass', 'They pass on every drop.', 'frlootpass', 'pass' } }, loot);
    if set.loot == 'timer' then
        imgui.SameLine(0, 6);
        K.colorText(K.C.warn or K.C.gold, 'Lot is chosen, but bot lotting is off in the launcher: they neither lot nor pass.');
    end
end

function M.draw()
    local X, imgui = K.X, K.imgui;
    if not plan.friendsOn() then plan.placeholder(M.NO_LIST); return; end
    local F = plan.data.friends;
    -- page 1 on open and every 30 s while shown (the pages opened follow it: onAnswer)
    if plan.every('friends', M.REFRESH, pageLine(1)) then M.asking = 1; end
    K.wrapped(M.HELP, K.C.dim);
    invitesRow();
    local counts = { Friends = F.counts.friends, ['Party members, not friends'] = F.counts.party, ['Know you well'] = F.counts.know };
    -- (1.83a) real tabs (squadstyle.lua Y.tabs), ids by place: frlist1 ...
    local labels, ids = {}, {};
    for i, name in ipairs(M.LISTS) do
        labels[name] = counts[name] and string.format('%s %d', name, counts[name]) or name;
        ids[name] = tostring(i);
    end
    local pick = plan.style.tabs('frlist', M.LISTS, M.list, { compact = true, labels = labels, ids = ids });
    if pick then M.list = pick; end
    K.gap(X.sv(3));
    if M.list == 'Party members, not friends' then partyList();
    elseif M.list == 'Know you well' then knowList();
    else friendsList(); end
    K.gap(4);
    partyRow();
    local waiting = F.counts.requests or 0;
    if waiting > 0 then
        K.gap(4);
        K.colorText(K.C.text, waiting == 1 and '1 friend request waiting: answer it in the game\'s own Friend List.'
            or string.format('%d friend requests waiting: answer them in the game\'s own Friend List.', waiting));
    end
end

function M.init(p)
    plan, K = p, p.K;
    p.registerTab('Friends', M.draw);
    p.onAnswer(onAnswer);
end

return M;
