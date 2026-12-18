--[[
squadally.lua (servermenu 1.83; 1.82b a library; 1.82g what is left of it): the click menus of Plan > Members (a member's
menu, a party heading's menu) and the turn orders they and Plan > Roles share, for the plans menu (squadplan.lua and its
part files, which reach this file as plan.K.ally). Loaded by servermenu.lua when it is beside it; nothing here draws by
itself, and nothing is drawn without the server's cap word plans1.

  (1.82b) removed: the Alliance tab and its Alliance view, the party selector of the Squad tab's Fight and Camp rows, the Raid
  row, the Bots tab's party headings. (1.82g) removed: the old Plan view and tactic editor, the Raid bar, the old plan list,
  import and share code, the marks and roles pieces and this file's own line reader: the plans menu's files took each over
  (squadplan_bar.lua, squadplan_orders.lua, squadplan_parts.lua, squadplan_rows.lua, squadplan_roles.lua; the reader is
  squadplan.lua's). The self-check (squadcheck.lua) draws the plans menu's own screens.
]]

local M = {};
local K = nil;   -- the menu's own helpers (M.init)

-- (1.96, review U1) the body of a pop-up or a child window: its End is called also when the body fails
local function within(body, finish)
    local ok, err = pcall(body);
    finish();
    if not ok then error(err, 0); end
end
M.within = within;

-- k: servermenu's helpers { S, X, C, U, imgui, enqueue, now, button, tooltip, dimText, colorText, ... }
function M.init(k)
    K = k;
end

-- (1.97) a tactic's lists (alliance_plans.lua): at most 8 calls each, each at most 100 characters; its line about it at most 80.
-- The server's !squad takes nine words after "plan" and drops the rest, so (1.98) a call or a text goes with _ for its blanks:
-- one word of the command, never cut (M.oneWord; the server turns them back)
M.TAC_CALLS, M.TAC_CALL_MAX, M.TAC_ABOUT = 8, 100, 80;
function M.oneWord(text)
    return (tostring(text or ''):gsub('%s+', '_'));
end

-- ---------------------------------------------------------------- the click menus (1.83; 1.82d: Plan > Members' menus)
M.ROLE_ONE = { tanks = 'tank', healers = 'healer', sleepers = 'sleeper', stunners = 'stunner' };

local function inList(list, name)
    for i, other in ipairs(list) do if other:lower() == name:lower() then return i; end end
    return nil;
end

-- (1.82d) how the click menus send and read: through the plan core (squadplan.lua), so a value shows at once and a refusal
-- puts it back
local function via(plan) return plan; end
M.via = via;

local function closePopup()
    if K.has('CloseCurrentPopup') then K.imgui.CloseCurrentPopup(); end
end

-- (1.82d) a turn order as shown: the list the player named (alr), else the one read from jobs and spells (alrl), with a
-- change on its way shown at once (plan.edit 'turn'). -> names in turn order, read from jobs
function M.turnNames(P, role)
    P = via(P);
    local data = P.data or {};
    local list, byJob, named = {}, false, nil;
    for _, r in ipairs(data.roles or {}) do if r.role == role then named = r.who; end end
    if named then
        for name in named:gmatch('[^,%s]+') do list[#list + 1] = name; end
    elseif data.rl and data.rl[role] then
        for _, name in ipairs(data.rl[role].names or {}) do list[#list + 1] = name; end
        byJob = data.rl[role].byJob == true;
    end
    local stored = table.concat(list, ',');
    local shown = P.value('turn', role, 'names', stored);
    if shown ~= stored then
        list = {};
        for name in tostring(shown):gmatch('[^,]+') do list[#list + 1] = name; end
        byJob = #list == 0;
    end
    return list, byJob;
end

-- (1.82d) a turn order changed: !squad role <role> <names in turn order>, or <role> off (read from jobs again). The whole
-- list each time, so a second change while the first waits replaces it. -> true, or false and why (over 120 bytes)
function M.setTurn(P, role, names)
    P = via(P);
    local lower = {};
    for i, name in ipairs(names) do lower[i] = name:lower(); end
    local line = #lower > 0 and string.format('/say !squad role %s %s', role, table.concat(lower, ' '))
        or string.format('/say !squad role %s off', role);
    local ok, why = P.edit('turn', role, 'turn:' .. role, line, { names = table.concat(names, ',') });
    if not ok then M.turnWhy = { text = why, at = K.now() }; end
    return ok, why;
end

-- (1.82d) a turn order with this member placed at i (1 the first), or taken out (i nil)
local function placed(list, name, i)
    local out = {};
    for _, other in ipairs(list) do if other:lower() ~= name:lower() then out[#out + 1] = other; end end
    if i then table.insert(out, math.min(i, #out + 1), name); end
    return out;
end

-- (1.96; 1.82d the Members part's Role row) Main tank and Off tank: first and second in the tanks' turn order (Swap tank passes
-- it on); lit while the member is there, a click on a lit one takes it out of the tanks. Offered for every job: the player
-- decides who tanks
function M.tankEntries(m, plan)
    local P = via(plan);
    local list, byJob = M.turnNames(P, 'tanks');
    local at = inList(list, m.name);
    local note = byJob and '\nThe tanks are read from jobs now: this makes the list yours.' or '';
    for i, label in ipairs({ 'Main tank', 'Off tank' }) do
        if i > 1 then K.imgui.SameLine(0, 4); end
        local lit = at == i;
        if K.button(label, 'k3tank' .. i .. m.name, 0, 0, lit and 'on' or nil) then
            M.setTurn(P, 'tanks', placed(list, m.name, (not lit) and i or nil));
            closePopup();
        end
        K.tooltip((lit and string.format('%s is the %s. Click: no longer a tank.', m.name, label:lower())
            or (i == 1 and string.format('%s goes first in the tanks\' turn order: the main tank.', m.name)
                or string.format('%s goes second in the tanks\' turn order: the off tank, who takes over at Swap tank.', m.name)))
            .. note .. '\nChat: !squad role tanks <names in turn order>');
    end
end

-- (1.82d) Healer, Sleeper, Stunner: in that role's turn order or not (added at the end, or taken out; nobody left: read
-- from jobs again). Offered for every job, lit while it holds the role
local function roleEntry(m, role, plan)
    local P = via(plan);
    local list, byJob = M.turnNames(P, role);
    local at = inList(list, m.name);
    local word = M.ROLE_ONE[role]:sub(1, 1):upper() .. M.ROLE_ONE[role]:sub(2);
    if K.button(word, 'k3role' .. role .. m.name, 0, 0, at and 'on' or nil) then
        M.setTurn(P, role, placed(list, m.name, (not at) and (#list + 1) or nil));
        closePopup();
    end
    K.tooltip((at and string.format('%s is a %s%s. Click: no longer.', m.name, M.ROLE_ONE[role], byJob and ' (read from its job and spells)' or '')
        or string.format('%s becomes a %s, after the others in turn.', m.name, M.ROLE_ONE[role]))
        .. (byJob and '\nThis role is read from jobs now: a click makes the list yours.' or '')
        .. string.format('\nChat: !squad role %s <names in turn order>', role));
end
M.roleEntry = roleEntry;

M.GETUP_ITEMS = { 'default', 'safe', 'now', 'call' };
M.GETUP_LABELS = { default = 'as the Defaults', safe = 'get up when safe', now = 'get up at once', call = 'wait for my order' };
M.WAIT_ITEMS = { 'job', '0', '1', '2', '3', '4', '5', '6', '7', '8', '9', '10' };

-- out in the world (here, down, or in another area): almb states o d z; the old store's 1
local function isOut(m)
    return m.state == 'o' or m.state == 'd' or m.state == 'z' or m.state == 1;
end

-- click a member's name (Plan > Members): its role, what to tell it now, Wait, its After a Raise exception, another party,
-- take out; a bot player that is not yours also Add friend and Recruit
function M.memberMenuBody(m, plan)
    local P = via(plan);
    local imgui, C = K.imgui, K.C;
    local name = m.name;
    local lname = name:lower();
    K.colorText(C.gold, name);
    imgui.SameLine(0, 6);
    K.dimText(P.jobText(m.job, m.lvl, m.sub, m.slvl));
    if m.kind == 'b' then imgui.SameLine(0, 6); P.tag('bot'); end
    if m.kind == 'b' then
        K.colorText(C.gold, 'A bot player, not your squadmate');
        if K.button('Add friend', 'k3befriend' .. name, 0, 0) then P.say('/say !bots befriend ' .. name); closePopup(); end
        K.tooltip(string.format('Asks %s to be your friend: it sends you a game friend request when it is ready (answer it in the game\'s Friend List).\nChat: !bots befriend %s', name, name));
        imgui.SameLine(0, 4);
        if P.confirm('Recruit...', 'k3recruit' .. name, 0, 'Sure? It becomes your squadmate') then P.say('/say !recruit add ' .. name); closePopup(); end
        K.tooltip(string.format('Recruiting makes %s your squadmate. Click twice.\nChat: !recruit add %s', name, name));
    end
    -- (1.83p) its Gambits, as on its row
    P.gambitsButton('k3memgambits' .. name, name, m.gid, (m.kind == 'b' and m.where ~= nil and m.where ~= 'out') and P.GAMBITS_AWAY or nil);
    K.colorText(C.gold, 'Role');
    M.tankEntries(m, plan);
    for _, role in ipairs({ 'healers', 'sleepers', 'stunners' }) do
        imgui.SameLine(0, 4);
        roleEntry(m, role, plan);
    end
    if M.turnWhy and K.now() - M.turnWhy.at < 5 then K.colorText(C.warn or C.gold, 'Not sent: ' .. tostring(M.turnWhy.text)); end
    -- tell it now: only to a member out here (Get up only to one that is down). (1.83b, F4) the two-hour is not here: it is on
    -- the orders bar and in chat, where a rare, timed order is not a misclick away
    K.colorText(C.gold, 'Tell it now');
    local out, down = isOut(m), m.state == 'd';
    local tells = { { 'Hold', 'hold', string.format('%s stops its damage now (keeps hate and cures).', name), out and not down, 'k3tell1' },
                    { 'Get up', 'get up', string.format('%s is down: with a Raise offered or its own Reraise it gets up now.', name), down, 'k3tell3' } };
    for i, t in ipairs(tells) do
        if i > 1 then imgui.SameLine(0, 4); end
        local id = t[5] .. name;
        local clicked;
        if not t[4] then K.button(t[1], id, 0, 0, 'busy');
        else clicked = K.button(t[1], id, 0, 0); end
        if clicked then P.order(t[2], lname); closePopup(); end
        K.tooltip(t[3] .. (t[4] and '' or (down and '\nNot now: it is down.' or '\nNot now: it is not out.'))
            .. string.format('\nChat: /p %s %s', lname, t[2]));
    end
    -- Wait and its own After a Raise: kept in the plan for this member (merged into one !squad plan member line)
    K.colorText(C.gold, 'More');
    K.dimText('Wait');
    imgui.SameLine(0, 4);
    local waitNow = P.value('member', name, 'wait', P.word('wait', m.wait) or 'job') or 'job';
    local waitLabels = { job = 'as its job' };
    for s = 0, 10 do waitLabels[tostring(s)] = tostring(s) .. ' s'; end
    -- (fix round 2) a bot player not out: its Wait is set only while it is with you
    local away = m.kind == 'b' and m.where ~= nil and m.where ~= 'out';
    local greyed = {};
    if away then for _, item in ipairs(M.WAIT_ITEMS) do greyed[item] = 'Set while it is out with you.'; end end
    -- (1.83b, F4) each choice says what it does (ORDER-TERMS.md "Wait"); "as its job" names this job's seconds
    local jobWait = ({ WHM = 3, BLM = 3, RDM = 3, SCH = 3, GEO = 3 })[tostring(m.job or ''):upper()] or 0;
    waitLabels.job = string.format('as its job (%d s)', jobWait);
    local waitHelp = { job = 'Its job\'s own wait: 3 s for WHM, BLM, RDM, SCH and GEO, 0 for every other job.' };
    for sec = 0, 10 do
        waitHelp[tostring(sec)] = string.format('It waits %d s where it is before joining a fight, counted from when the monster becomes its target (only while it is not yet engaged).', sec);
    end
    local w = P.combo('k3wait' .. name, waitNow, M.WAIT_ITEMS, 120, { labels = waitLabels, greyed = greyed, help = waitHelp });
    if w and not away then P.member(name, 'wait', w); end
    K.tooltip(away and 'Set while it is out with you: a bot player keeps its settings only then.'
        or string.format('Seconds %s waits before joining a fight ("as its job": its job\'s own wait).\nChat: !squad plan member %s wait <job | 0-10>', name, name));
    imgui.SameLine(0, 10);
    K.dimText('After a Raise');
    imgui.SameLine(0, 4);
    local getupNow = P.value('member', name, 'getup', P.word('getup', m.getup) or 'default') or 'default';
    local g = P.combo('k3getup' .. name, getupNow, M.GETUP_ITEMS, 130, { labels = M.GETUP_LABELS });
    if g then P.member(name, 'getup', g); end
    K.tooltip(string.format('%s\'s own After a Raise. It wins over the row "After a Raise" of the Defaults; an order or a tactic wins over both. "as the Defaults": no exception.\nChat: !squad plan member %s getup <default | safe | now | call>', name, name));
    -- another party, take out
    K.colorText(C.gold, 'Party');
    local parties = P.data and P.data.plan and P.data.plan.state ~= 'o';
    local first = true;
    if parties then
        for n = 1, 3 do
            if n ~= m.party then
                if not first then imgui.SameLine(0, 4); end
                first = false;
                if K.button('Move to Party ' .. n, 'k3move' .. n .. name, 0, 0) then
                    P.say(string.format('/say !squad alliance move %s pt%d', name, n));
                    closePopup();
                end
                K.tooltip(string.format('%s goes to party %d.\nChat: !squad alliance move %s pt%d', name, n, name, n));
            end
        end
    end
    if not first then imgui.SameLine(0, 4); end
    if P.confirm('Take out', 'k3takeout' .. name, 0) then P.say('/say !squad alliance kick ' .. name); closePopup(); end
    K.tooltip(string.format('%s leaves the plan: %s Click twice.\nChat: !squad alliance kick %s', name,
        parties and 'out of the line-up (once formed: out of the alliance).' or 'it goes home.', name));
end

-- (1.83b, F4) the party heading's click menu went: its Send this party home is the header's Dismiss party, its Empty this party
-- is in Remove party, and its For is the header's Orders button (squadplan_members.lua)

return M;
