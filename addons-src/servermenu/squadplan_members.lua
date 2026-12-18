--[[
squadplan_members.lua (servermenu 1.82d): Plan > Members, drawn only with the server's word plans1 (squadplan.lua loads it
and calls init; without plans1 nothing here is drawn or sent). It mirrors who is out: one table, a heading row per party,
a row per member (you first in party 1, with no controls), the Add a member button on its header (1.83b).

  top bar      one party: "One party: you and N", + Add a second party (!squad alliance parties 3), Send all home
               (!squad alliance home); lined up: Form the alliance (!squad alliance form), "lined up: N members in 3
               parties", Fill by job... (!squad alliance fill [yes]), Remove parties 2 and 3 (!squad alliance parties 1);
               formed: "Alliance formed: you and N", Ready check (/p readycheck), Break up (!squad alliance breakup)
  a heading    (1.83b, F4) a party header line with its own buttons: "Party 2 [Orders]" | "6 of 6" | where it stands | whether it
               joins fights | Add a member | Dismiss party (!squad alliance home pt<n>) | Remove party (parties 2 and 3:
               home pt<n>, then clear pt<n>; not while formed). Orders: the orders bar's For (what a click on the header did)
  a row        name (tag "bot" for a bot player that is not yours, "down" when fallen) | Job "WHM75 / BLM37" (Main job /
               Sub job pickers: !squad plan member <Name> job <JOB> / sub <JOB>; a bot player is asked: !botjob <Name>
               <JOB>/<SUB>) | Gambit (!squad plan member <Name> gambit auto|alliance|<num>) + Edit (/gambits show <gid>) |
               Range | Attack | Position (!squad plan member <Name> range|attack|pos <word>; Range and Attack show
               what is in effect; the job's own value is stored as auto) | Call, Remove (!squad alliance kick <Name>, two clicks); a click on the
               name: squadally.lua M.memberMenuBody. (1.83b) Rest in fights is a row of Plan > Defaults (base row 7)
  add          !squad alliance add <Name> pt<n> (squadmates who can come: alav; friends: the Friends list)
A changed value shows at once and goes merged (plan.member); a refusal (alno) puts the server's value back and its reason
shows beside the name and above the table for 5 s. Nothing needs an Apply.
]]

local M = {
    -- the mockup's widths (about 760 px with the cell spacing; the menu opens at 800 on this path)
    -- (fix round 2) Call and take out before Rest in fights, the least needed column: what a narrow window cuts is never them
    -- (1.83b, F4) Rest in fights went to the Defaults (base row 7): its width went to Range and Attack, which show the job's own
    -- value, Position ("For my Trick Attack") and the party header's buttons
    -- (1.83p) see M.fitColumns: every width is measured; GAMBIT_COMBO / POS_MIN = what the Gambit and Position dropdowns keep in a
    -- narrow window
    COLUMNS = { { 'Member', 112 }, { 'Job', 104 }, { 'Gambit', 90 }, { 'Range', 0 }, { 'Attack', 0 }, { 'Position', 0 }, { '', 0 } },
    GAMBIT_COMBO = 72, POS_MIN = 76,
    PLACES = { 5, 6, 6 },   -- places besides you: party 1 holds you and 5
    TIPS = {
        range = 'How far from the enemy it stands.',
        attack = 'What it attacks with besides its rules.',
        pos = 'Where it stands in a fight.',
    },
    ROW_TIP = 'Click for more commands and options for this member.',
    FRIENDS_EVERY = 300,   -- s: the Friends list is asked for the Add row at most this often while Members is shown
};

local plan, K = nil, nil;

M.CELL_PAD = { 6, 4 };   -- (1.83g, review) the Members table's cell padding
M.PARTY_GAP = 8;         -- px of air above a party's header after the first
M.cellW = {};            -- the combo widths of Range, Attack, Position this frame (M.fitColumns)
-- (1.83p) the columns, measured with the font in use (P.columns): Job as wide as its widest text, Range and Attack as their widest
-- choice, Position as the widest one chosen now, the name with its tags whole, Gambit its dropdown and the whole Gambits button, the party header's buttons whole in the cells they stand in. A narrow
-- window takes from the Gambit dropdown, then from Position (the whole text is in the tooltip); then the table scrolls sideways.
-- A wide one gives its room to Gambit. M.needW: what the whole row needs of the window, nothing shortened. Every width here and in
-- M.cellW is at the usual size (px() is applied once, where it is drawn); no window limit is made of them
function M.fitColumns(list)
    local Y = plan.style;
    local need = { range = 0, attack = 0 };
    local jobs, pos = { 'WWW75 / WWW37' }, {};
    local hasPos = not plan.round4();   -- (1.86: there it is a row of the Defaults, and the column goes)
    -- (the first column: a party header's "Party 2 [Orders]", a name with its bot tag)
    local X = K.X;
    local scale = K.px(1000) / 1000;
    local member = plan.buttonNeed('Party 2') + plan.buttonNeed('Orders');
    for _, r in ipairs(list) do
        local w = X.textW(r.name) + X.sv(6);
        if r.kind == 'b' then w = w + X.textW(' bot ') + X.sv(6); end
        if r.state == 'd' then w = w + X.textW(' down ') + X.sv(6); end
        member = math.max(member, math.ceil(w / scale));
        local cur = plan.value('member', r.name, 'pos', plan.word('pos', r.pos)) or 'normal';
        pos[#pos + 1] = plan.rows.MEMBER_LABELS.pos[cur] or tostring(cur);
        jobs[#jobs + 1] = plan.jobText(r.job, r.lvl, r.sub, r.slvl) .. ((r.flags or ''):find('f', 1, true) and ' *' or '');
        if r.kind ~= 'y' then
            local job = (r.kind == 'b') and r.job or plan.value('member', r.name, 'job', r.job);
            for field in pairs(need) do
                local labels, _, items = M.choices(field, job);
                need[field] = math.max(need[field], Y.comboNeed(items, labels));
            end
        end
    end
    local C = M.COLUMNS;
    local btn = plan.buttonNeed(plan.GAMBITS) + 8;
    local dismiss = math.max(plan.buttonNeed('Dismiss party'), plan.buttonNeed('Sure? Dismiss'));
    local cols = {
        { 'Member', math.max(C[1][2], member) },
        { 'Job', math.max(C[2][2], Y.comboNeed(jobs) + 2) },
        { 'Gambit', C[3][2] + btn, min = M.GAMBIT_COMBO + btn, grow = true },
        { 'Range', need.range + 4, fit = { 'Add a member' } },
        { 'Attack', need.attack + 4, fit = { 'Attack' } } };
    if hasPos then
        cols[6] = { 'Position', math.max(Y.comboNeed(pos) + 4, dismiss), fit = { 'Dismiss party' }, min = math.max(M.POS_MIN, dismiss) };
    else
        cols[5][2] = math.max(cols[5][2], dismiss);   -- (Dismiss party stands there)
    end
    cols[#cols + 1] = { '', 0, fit = { 'Call', 'Remove' } };
    if M.state() ~= 'o' then
        cols[#cols][2] = math.max(plan.buttonNeed('Remove party'), plan.buttonNeed('Sure? Remove'));
    end
    local total = 0;
    for _, c in ipairs(cols) do total = total + math.max(c[2], c.fit and plan.lineNeed(c.fit) or 0) + 2 * M.CELL_PAD[1]; end
    M.needW = total + 16 + plan.SCROLLBAR;
    local w = plan.columns(cols, { cellPadding = M.CELL_PAD });
    M.cellW = { job = w[2] - 2, gambit = w[3] - btn, range = w[4] - 4, attack = w[5] - 4, pos = hasPos and (w[6] - 4) or nil };
    return cols;
end

-- (server fix round, almb's last field) where a member of the plan is, in a few plain words; out: nothing
M.WHERE = { leaving = 'leaving after the fight', coming = 'coming', ['wait-mount'] = 'waiting: mounted',
            ['wait-town'] = 'waiting outside town', ['wait-venture'] = 'on a venture', home = 'at home' };
function M.whereText(where)
    if where == nil or where == 'out' then return nil; end
    local why = where:match('^cannot:(.*)$');
    if why then return 'could not come: ' .. why; end
    return M.WHERE[where] or where;
end
-- (fix round 2) a bot player that is not out: the server keeps its settings, but sets them only while it is with you (its
-- Range, Attack, Position, Rest, Wait, gambit and jobs are refused; After a Raise and its party roles are kept)
M.AWAY_BOT = 'Set while it is out with you: a bot player keeps its settings only then.';
function M.botAway(r)
    return r.kind == 'b' and r.where ~= nil and r.where ~= 'out';
end

-- a member the player can call from its row: in the plan and at home, or called and it could not come; in parties 2 and 3
-- only once formed (before, they are a line-up: Form calls them)
function M.callable(r)
    if not (r.where == 'home' or (r.where ~= nil and r.where:find('^cannot:') ~= nil)) then return false; end
    return (r.party or 1) == 1 or (plan ~= nil and M.state() == 'f');
end

local function isOut(r) return r.state == 'o' or r.state == 'd' or r.state == 'z'; end

local function closePopup()
    if K.has('CloseCurrentPopup') then K.imgui.CloseCurrentPopup(); end
end

local function openPopup(id)
    if K.has('OpenPopup') then K.imgui.OpenPopup('##' .. id); end
end

-- the plan's state: o one party, l lined up, f formed (al; else read from the rows)
function M.state()
    local p = plan.data.plan;
    if p and p.state then return p.state; end
    if p and p.formed then return 'f'; end
    for _, r in ipairs(plan.data.members.list) do if r.party > 1 then return 'l'; end end
    return 'o';
end

local function others(party)
    local n = 0;
    for _, r in ipairs(plan.data.members.list) do
        if r.kind ~= 'y' and (party == nil or r.party == party) then n = n + 1; end
    end
    return n;
end

-- a refusal of an edit of this member (its settings, its role, its place in the line-up, a friend request): { why }
local function refusalOf(name)
    for _, what in ipairs({ 'member', 'role', 'lineup', 'fr' }) do
        local r = plan.refusal(what, name);
        if r then return r; end
    end
    return nil;
end

-- ---------------------------------------------------------------- the top bar
local function say(line)
    local ok, why = plan.say(line);
    if not ok then M.notice = { text = 'Not sent: ' .. tostring(why), at = K.now() }; end
    return ok;
end

function M.topBar()
    local imgui, C = K.imgui, K.C;
    local st, n = M.state(), others(nil);
    if st == 'f' then
        K.colorText(C.good or C.gold, string.format('Alliance formed: you and %d', n));
        imgui.SameLine(0, 10);
        if K.button('Ready check', 'k3ready', 0, 0) then plan.order('readycheck'); end
        K.tooltip('Asks every member whether it is ready.\nChat: /p readycheck');
        imgui.SameLine(0, 6);
        if plan.confirm('Break up', 'k3breakup', 0) then say('/say !squad alliance breakup'); end
        K.tooltip('Ends the alliance; the line-up and the plan stay saved. Click twice.\nChat: !squad alliance breakup');
    elseif st == 'l' then
        if K.button('Form the alliance', 'k3form', 0, 0, 'go') then say('/say !squad alliance form'); end
        K.tooltip('Calls exactly this line-up (at home: called now; bot players log in) and forms the alliance.\nChat: !squad alliance form');
        imgui.SameLine(0, 8);
        K.dimText(string.format('lined up: %d members in 3 parties', n));
        imgui.SameLine(0, 10);
        local replaces = plan.data.fill == 'h';
        local fill = replaces and plan.confirm('Fill by job...', 'k3fill', 0) or (not replaces and K.button('Fill by job...', 'k3fill', 0, 0));
        if fill then say(replaces and '/say !squad alliance fill yes' or '/say !squad alliance fill'); end
        K.tooltip('Proposes a line-up by job (a tank party, a melee party, a mage party, a healer in each). Nobody is called: change it here, then Form.'
            .. (replaces and '\nThe line-up has changes of your own: they are replaced. Click twice.\nChat: !squad alliance fill yes' or '\nChat: !squad alliance fill'));
        K.X.fit(plan.buttonNeed('Remove parties 2 and 3'));
        if plan.confirm('Remove parties 2 and 3', 'k3parties1', 0) then say('/say !squad alliance parties 1'); end
        K.tooltip('Back to one party: parties 2 and 3 and their line-up go (nobody is called or sent home). Click twice.\nChat: !squad alliance parties 1');
    else
        K.colorText(C.text or C.gold, string.format('One party: you and %d', n));
        imgui.SameLine(0, 10);
        if K.button('+ Add a second party', 'k3parties3', 0, 0) then say('/say !squad alliance parties 3'); end
        K.tooltip('Two or three parties make an alliance: you lead up to 17 members. Parties 2 and 3 are a line-up until you form it.\nChat: !squad alliance parties 3');
        imgui.SameLine(0, 6);
        if plan.confirm('Send all home', 'k3homeall', 0) then say('/say !squad alliance home'); end
        K.tooltip('Everyone goes home: squadmates are dismissed, bot players leave the party. Click twice.\nChat: !squad alliance home');
    end
    local r = plan.refusal('lineup', nil);
    if r then K.colorText(C.warn or C.gold, tostring(r.why)); end
    if M.notice and K.now() - M.notice.at < plan.REFUSED_SHOWN then K.colorText(C.warn or C.gold, M.notice.text); end
    -- the refusals of member edits, by name, where they can be read whole (the row has a mark with the reason too)
    for _, row in ipairs(plan.data.members.list) do
        local rr = row.kind ~= 'y' and refusalOf(row.name) or nil;
        if rr then K.colorText(C.warn or C.gold, string.format('%s: %s', row.name, tostring(rr.why))); end
    end
end

-- ---------------------------------------------------------------- the job button
-- (the shared control of squadplan.lua; almb flags: f its job change waits for the fight to end, x its jobs differ from
-- the plan's (a bot player keeps its own))
function M.jobButton(r)
    local flags = r.flags or '';
    plan.jobButton({ name = r.name, kind = r.kind, job = r.job, lvl = r.lvl, sub = r.sub, slvl = r.slvl,
                     slot = (r.kind == 'm') and r.gid or nil, waits = flags:find('f', 1, true) ~= nil,
                     note = flags:find('x', 1, true) and 'Its jobs are not the ones this plan has for it.' or nil },
                   { button = 'k3job' .. r.name, popup = 'k3jobs' .. r.name, main = 'k3jobmain' .. r.name, sub = 'k3jobsub' .. r.name },
                   { width = M.cellW.job or 102 });
end

-- ---------------------------------------------------------------- the cells of a row
-- the gambits for a job: automatic (Stock, or a bot player's own job rules), Stock Alliance, the player's Rule Sets
function M.gambitItems(r, job, cur)
    local items = { 'auto', 'alliance' };
    local labels = { auto = r.kind == 'b' and 'Its own job rules' or ('Stock ' .. tostring(job or '')),
                     alliance = string.format('Stock %s alliance', tostring(job or '')) };
    for _, s in ipairs(plan.data.sets[job or ''] or {}) do
        local key = tostring(s.num);
        items[#items + 1] = key;
        labels[key] = s.name ~= '' and s.name or ('Set ' .. key);
    end
    if cur and labels[cur] == nil then
        items[#items + 1] = cur;
        labels[cur] = 'Set ' .. cur;
    end
    return items, labels;
end

-- the choices of a field for this member, their labels and their help. (1.83p, the owner) Range and Attack show what is in effect:
-- the job's own value (stored auto) is the word that does the same (On, Off, Melee ...), and picking that word stores auto, so a
-- change of job still follows the job. Only where no word does what the job does (R.autoWord) auto is a choice of its own
function M.choices(field, job)
    local rows = plan.rows;
    local own, ownLabel = nil, nil;
    if field == 'range' or field == 'attack' then own, ownLabel = rows.autoWord(field, job); end
    -- (1.86, round 4) Attack: "By job" is a choice of its own and says what it is for this member
    if field == 'attack' and plan.round4() then own, ownLabel = nil, rows.jobDefault('attack', job); end
    local items, labels, help = {}, {}, {};
    for _, v in ipairs(plan.choicesOf(field)) do
        if v ~= 'auto' or own == nil then
            items[#items + 1] = v;
            labels[v] = (v == 'auto' and ownLabel) or rows.R.memberLabel(field, v) or v;
            local tip = v == 'auto' and rows.autoTip(field, job) or rows.R.memberTip(field, v) or '';
            if field == 'range' and v ~= 'melee' and v ~= 'auto' then tip = tip .. ' ' .. rows.R.rangeNote(); end
            tip = tip .. rows.R.jobNote(field, v, job);
            if field == 'pos' then tip = labels[v] .. ': ' .. tip; end   -- (the cell may show it cut)
            if v == own then tip = tip .. string.format('\nThe job\'s own value for %s.', tostring(job)); end
            help[v] = tip;
        end
    end
    return labels, help, items, own;
end

local function pickCell(r, field, width)
    local cur = plan.value('member', r.name, field, plan.word(field, r[field])) or plan.choicesOf(field)[1];
    local job = (r.kind == 'b') and r.job or plan.value('member', r.name, 'job', r.job);
    local labels, help, items, own = M.choices(field, job);
    if cur == 'auto' and own ~= nil then cur = own; end
    if labels[cur] == nil then
        -- (a stored value the list does not offer: Away n is the order Stand back now, D20)
        local away = tostring(cur):match('^away(%d+)$');
        labels[cur] = (away and ('Away ' .. away)) or tostring(cur);
    end
    if M.botAway(r) then
        K.dimText(tostring(labels[cur]));
        if plan.hovered() then K.tooltip(M.AWAY_BOT); end
        return;
    end
    local p = plan.combo('k3' .. field .. r.name, cur, items, width, { labels = labels, help = help, exact = true });
    if not help[cur] and plan.hovered() then
        K.tooltip(string.format('%s\nChat: !squad plan member %s %s <%s>', M.TIPS[field], r.name, field, table.concat(plan.choicesOf(field), ' | ')));
    end
    if p then plan.member(r.name, field, (own ~= nil and p == own) and 'auto' or p); end
end

local function memberRow(T, r)
    local imgui, C = K.imgui, K.C;
    local name = r.name;
    T.row(); T.col();
    if plan.rowSelect(name, 'k3sel' .. name, false) then openPopup('k3mem' .. name); end
    K.tooltip(M.ROW_TIP);
    if r.kind == 'b' then imgui.SameLine(0, 4); plan.tag('bot'); K.tooltip('A bot player in your party, not your squadmate.'); end
    if r.state == 'd' then imgui.SameLine(0, 4); plan.tag('down', C.warn); end
    local refused = refusalOf(name);
    if refused then imgui.SameLine(0, 4); plan.tag('!', C.warn); K.tooltip(tostring(refused.why)); end
    if plan.sending('member', name) or plan.sending('role', name) then imgui.SameLine(0, 4); K.dimText('...'); K.tooltip('Sending.'); end
    local where = M.whereText(r.where);
    if where then imgui.SameLine(0, 4); K.dimText(where); K.tooltip(where); end
    plan.popup('k3mem' .. name, function() K.ally.memberMenuBody(r, plan); end);
    -- Job: the shared job button (squadplan.lua plan.jobButton)
    T.col();
    local job = (r.kind == 'b') and r.job or plan.value('member', name, 'job', r.job);
    if M.botAway(r) then
        K.dimText(plan.jobText(r.job, r.lvl, r.sub, r.slvl));
        if plan.hovered() then K.tooltip(M.AWAY_BOT); end
    else
        M.jobButton(r);
    end
    -- Gambit, and the way to its rules
    T.col();
    local cur = plan.value('member', name, 'gambit', plan.word('gambit', r.gambit)) or 'auto';
    local items, labels = M.gambitItems(r, job, cur);
    local g = nil;
    if M.botAway(r) then
        -- (a text, no dropdown: cut to the room the dropdown has, so the button beside it stays in the cell)
        local text = tostring(labels[cur] or cur);
        K.dimText(K.X.clip and K.X.clip(text, K.px(M.cellW.gambit or 108)) or text);
        if plan.hovered() then K.tooltip(text .. '\n' .. M.AWAY_BOT); end
    else
        g = plan.combo('k3gs' .. name, cur, items, M.cellW.gambit or 108, { labels = labels, exact = true });
    end
    if plan.hovered() and not M.botAway(r) then K.tooltip(string.format('%s\nThe gambit (Rule Set) %s runs in this plan, for its job now.\nChat: !squad plan member %s gambit <auto | alliance | number>', tostring(labels[cur] or cur), name, name)); end
    if g then plan.member(name, 'gambit', g); end
    imgui.SameLine(0, 4);
    plan.gambitsButton('k3edit' .. name, name, r.gid, M.botAway(r) and plan.GAMBITS_AWAY or nil);
    -- Range, Attack, Position
    for _, field in ipairs(plan.round4() and { 'range', 'attack' } or { 'range', 'attack', 'pos' }) do
        T.col();
        pickCell(r, field, M.cellW[field]);
    end
    -- Call and Remove
    T.col();
    local one = M.state() == 'o';
    if M.callable(r) then
        -- (at home or could not come: Call, where take out is, then take out)
        if K.button('Call', 'k3call' .. name, 34, 0, 'go') then say(string.format('/say !squad alliance add %s pt%d', name, r.party)); end
        K.tooltip(string.format('Calls %s to party %d.\nChat: !squad alliance add %s pt%d', name, r.party, name, r.party));
        imgui.SameLine(0, 2);
    end
    -- (1.83b, F4) a button that says Remove, two clicks
    if plan.confirm('Remove', 'k3out' .. name, 60, 'Sure?', name) then say('/say !squad alliance kick ' .. name); end
    K.tooltip(string.format('Takes %s out of the plan: %s Click twice.\nChat: !squad alliance kick %s', name,
        one and 'it goes home.' or 'it leaves the line-up (once formed: the alliance).', name));
end

local function youRow(T, r)
    T.row(); T.col();
    K.colorText(K.C.gold, r.name);
    K.tooltip('You: your own jobs. Nothing to set here.');
    T.col();
    K.dimText(plan.jobText(r.job, r.lvl, r.sub, r.slvl));
    T.col();
    plan.gambitsButton('k3edit' .. r.name, 'you', r.gid or 99);
end

-- who can be added to party n: the pop-out of the header's Add a member (squadmates and bot players from alav, then friends)
local function addPopup(n)
    plan.popup('k3addpop' .. n, function()
        local inPlan = {};
        for _, r in ipairs(plan.data.members.list) do inPlan[r.name] = true; end
        local function entry(name, text)
            if K.button(text, 'k3addm' .. n .. name, 0, 0) then
                say(string.format('/say !squad alliance add %s pt%d', name, n));
                closePopup();
            end
        end
        K.colorText(K.C.gold, 'Your squadmates and bot players');
        local any = false;
        for _, a in ipairs(plan.data.avail) do
            if not inPlan[a.name] then
                any = true;
                inPlan[a.name] = true;
                local where = (a.state == 0 and 'at home') or (a.state == 2 and 'in another area') or 'here';
                entry(a.name, string.format('%s %s%s (%s)', a.name, a.job or '', a.lvl > 0 and tostring(a.lvl) or '', where));
            end
        end
        if not any then K.dimText('nobody'); end
        K.colorText(K.C.gold, 'Friends');
        any = false;
        for _, f in ipairs(plan.data.friends.list) do
            if not inPlan[f.name] then
                any = true;
                entry(f.name, string.format('%s %s', f.name, plan.jobText(f.job, f.lvl, f.sub, f.slvl)));
            end
        end
        if not any then K.dimText(plan.friendsOn() and 'none listed' or 'not on this server'); end
    end, { title = 'Add to party ' .. n, width = 340 });
end

-- (1.83b, F4) a party's header line: "Party 2 [Orders] | 6 of 6 | at mark ledge | joins fights | Add a member | Dismiss party |
-- Remove party", on its own ground and taller than a member line (squadstyle.lua Y.partyHeader). Its buttons:
--   Orders            (with a second party) the orders bar gives its orders to this party (its For) and comes up: what a click
--                     on the header did before 1.83b, now a control of its own
--   Add a member      the pop-out of who can come (the free places: "6 of 6" is full)
--   Dismiss party     !squad alliance home pt<n> (two clicks): its members go home; a party of the line-up keeps its places
--   Remove party  party 2 and 3: home pt<n>, then clear pt<n> (two clicks): also off the line-up; offered only while no
--                     alliance is formed (in party 1 Dismiss party is the same: not shown)
local function heading(T, n, count)
    local st = M.state();
    local imgui = K.imgui;
    local pt = plan.data.parties[n] or {};
    T.row(); T.col();
    local isFor = st ~= 'o' and plan.orders ~= nil and plan.orders.sel == n;
    local where;
    if n > 1 and st == 'l' then where = 'not called yet';
    elseif (pt.mark and pt.held) or (pt.place and pt.place ~= 's' and pt.place ~= 'x' and pt.place ~= '-') then where = 'at mark ' .. tostring(pt.place or pt.mark);
    elseif pt.place == 's' then where = 'holds its spot';
    else where = 'follows you'; end
    local joins = nil;
    if not (n > 1 and st == 'l') then
        joins = (pt.assist == '0' and 'waits for orders') or (pt.assist == 'm' and 'some join fights') or 'joins fights';
    end
    plan.style.partyHeader('Party ' .. n, 'k3pty' .. n, nil, { selected = isFor });
    if st ~= 'o' and plan.setOrdersFor then
        imgui.SameLine(0, 6);
        if K.button('Orders', 'k3ptyfor' .. n, 0, 0, isFor and 'on' or nil) then plan.setOrdersFor(n); plan.setBarOpen(true); end
        K.tooltip(string.format('The orders bar gives its orders to party %d (its For) and comes up.', n));
    end
    T.col();
    plan.style.headerText(string.format('%s%d of %d', n == 1 and 'you and ' or '', count, M.PLACES[n]));
    T.col();
    local stands = where .. (joins and (', ' .. joins) or '');
    plan.style.headerText(stands);
    K.tooltip(stands);
    -- Add a member
    T.col();
    local full = count >= M.PLACES[n];
    if K.button('Add a member', 'k3add' .. n, 0, 0, full and 'busy' or nil) and not full then openPopup('k3addpop' .. n); end
    K.tooltip(full and string.format('Party %d is full.', n) or string.format('A free place in party %d: pick who takes it.%s\nChat: !squad alliance add <Name> pt%d', n,
        (n > 1 and st == 'l') and ' It comes when you form.' or ' It is called at once.', n));
    addPopup(n);
    -- Dismiss party (only with somebody of it out: the server refuses it for a party nobody of which is out)
    T.col();
    if not plan.round4() then T.col(); end   -- (1.83p: not in the narrow Attack column; 1.86: it is wide enough for By job (Ranged))
    local out = 0;
    for _, r in ipairs(plan.data.members.list) do if r.party == n and r.kind ~= 'y' and isOut(r) then out = out + 1; end end
    if out == 0 then
        K.button('Dismiss party', 'k3ptyhome' .. n, 0, 0, 'busy');
        K.tooltip(string.format('Nobody of party %d is out.', n));
    else
        if plan.confirm('Dismiss party', 'k3ptyhome' .. n, 0, 'Sure? Dismiss', n) then say(string.format('/say !squad alliance home pt%d', n)); end
        K.tooltip(string.format('Everyone of party %d goes home: squadmates are dismissed, bot players leave the party.%s Click twice.\nChat: !squad alliance home pt%d',
            n, n > 1 and ' The party keeps its places in the line-up.' or '', n));
    end
    -- Remove party (parties 2 and 3)
    if n > 1 then
        T.col();
        local formed = st == 'f';
        if formed then
            K.button('Remove party', 'k3ptyclear' .. n, 0, 0, 'busy');
            K.tooltip('Break up the alliance first.');
        else
            if plan.confirm('Remove party', 'k3ptyclear' .. n, 0, 'Sure? Remove', n) then
                if out > 0 then say(string.format('/say !squad alliance home pt%d', n)); end
                say(string.format('/say !squad alliance clear pt%d', n));
            end
            K.tooltip(string.format('Party %d goes home and leaves the line-up: its places are emptied. Click twice.\nChat: %s!squad alliance clear pt%d', n,
                out > 0 and string.format('!squad alliance home pt%d, then ', n) or '', n));
        end
    end
end

-- ---------------------------------------------------------------- the part
function M.draw()
    if not plan.on() then return; end
    M.topBar();
    local list = plan.data.members.list;
    if #list == 0 then plan.placeholder('Loading the plan...'); return; end
    -- (the friends for the Add rows: asked now and then while Members is shown)
    if plan.friendsOn() then plan.every('k3friends', M.FRIENDS_EVERY, '/say !bots friends panel'); end
    local st = M.state();
    local parties = (st == 'o') and 1 or 3;
    -- (1.83g, review) Range, Attack and Position as wide as their widest choice for these members' jobs; the window follows
    local cols = M.fitColumns(list);
    plan.table('k3members', cols, { height = 0, freeze = 1, cellPadding = M.CELL_PAD }, function(T)
        for n = 1, parties do
            local count = others(n);
            -- (1.83g, review) air above each party's header after the first: its "Add a member" reads as its own party's
            if n > 1 then T.row(); T.col(); if K.has('Dummy') then K.imgui.Dummy({ K.px(1), K.X.sv(M.PARTY_GAP) }); end end
            heading(T, n, count);
            for _, r in ipairs(list) do
                if r.party == n then
                    if r.kind == 'y' then youRow(T, r); else memberRow(T, r); end
                end
            end
        end
    end);
end

function M.init(p)
    plan, K = p, p.K;
    p.registerPart('Members', M.draw);
    p.members = M;   -- (tests)
end

return M;
