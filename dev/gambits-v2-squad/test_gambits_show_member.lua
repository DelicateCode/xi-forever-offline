-- Gambits 0.4.59: "/gambits show <id> <Name>" (the Squads menu's Gambits buttons) lands on THAT member: a squad mate that is out
-- or at home, you (99), a bot of your party by its character id; before the member list has come; with the window open on somebody
-- else and unsaved edits in it (kept as the unsaved draft, as a pick in the list does); for a member that joined after the list was
-- read (the list is read again); and it says so when the member is not in the list, instead of showing another one without a word.
-- SIMULATION: the real add-on and the real server modules with the stand-in game client of test_gambitsv2_addon.lua.
--   luajit test_gambits_show_member.lua <server>/modules/custom/lua <server>/scripts/globals/gambits.lua
--                                       <server>/scripts/enum/job_ability.lua <kit>/addons-src/Gambits <work folder>
local here = (arg and arg[0] and arg[0]:match('^(.*)[/\\][^/\\]*$')) or '.'
local f = assert(io.open(here .. '/test_gambitsv2_addon.lua', 'rb'))
local base = f:read('*a'):gsub('\r\n', '\n')
f:close()
local cut = assert(base:find('\nevents.load.gv2_load()\n', 1, true), 'test_gambitsv2_addon.lua: the load line was not found')
local prefix = base:sub(1, cut) .. 'events.load.gv2_load()\n'

local body = [==[
do
local S = Ed._S
local function idle() return not Ed.busy() and S.apply == nil and S.progress == nil end
local function settle(limit) return run_until(function() return idle() and not Tr.busy() end, limit or 60) end
local KOTEN = { slot = 2, id = 12, name = 'Koten', mjob = 3, sjob = 0, jobs = { [3] = { level = 40 } } }
GetSquad = function() return { MIRA, KOTEN } end
-- you and the bots of the party (gambits_member.lua xi.squad.extraMembers): HANA is there once she has joined
local ME = { slot = 99, id = 1, name = 'Tester', mjob = 3, sjob = 0, jobs = { [3] = { level = 30 } }, me = true }
local HANA = { slot = 21000042, id = 21000042, name = 'Hana', mjob = 3, sjob = 0, jobs = { [3] = { level = 50 } }, bot = true, party = 2 }
local joined = false
xi.squad.extraMembers = function() return joined and { ME, HANA } or { ME } end
local function shown() local m = Ed.mate(); return m and m.name or '-' end
local function message() return tostring(S.message or '') end

section('1. the window opens on the member asked for, before any list has come')
cmd('/gambits show 2 Koten')
check(S.mateSlot == nil, 'no list yet: nobody is shown')
run_until(function() return S.server ~= nil and #S.mates > 0 and S.mateSlot ~= nil end, 30)
settle()
check(shown() == 'Koten', 'a squad mate at home (slot 2), not the first of the list: ' .. shown())
check(not message():find('cannot be shown', 1, true), 'and no complaint')

section('2. open on somebody else, with unsaved edits')
cmd('/gambits show 1 Mira')
settle()
check(shown() == 'Mira', 'the window goes to Mira: ' .. shown())
Ed.open_set(1, true)
settle()
S.draft.dirty = true
local edited = S.draft
cmd('/gambits show 2 Koten')
settle()
check(shown() == 'Koten' and S.restorable == edited and S.draft ~= edited, 'to Koten; the edits are the unsaved draft')
cmd('/gambits show 2 Koten')
settle()
check(shown() == 'Koten', 'asked for again: it stays')

section('3. you, and a bot of your party')
cmd('/gambits show 99 you')
settle()
check(shown() == 'Tester', 'you (99): ' .. shown())
S.message = nil
cmd('/gambits show 21000042 Hana')
settle()
check(shown() == 'Tester' and message():find('Hana\'s Gambits cannot be shown: a bot player is listed only while it is in your party or alliance. This is you.', 1, true) ~= nil,
    'a bot that is not with you: the window says so and names who it shows: ' .. message())
joined = true -- (she joined after the list was read)
S.message = nil
cmd('/gambits show 21000042 Hana')
settle()
check(shown() == 'Hana' and not message():find('cannot be shown', 1, true), 'she joined since: the list is read again and the window goes to her: ' .. shown())

section('4. a member that is nowhere, and the old command without a name')
cmd('/gambits show 7 Ghost')
settle()
check(shown() == 'Hana' and message():find('Ghost\'s Gambits cannot be shown: it is not in your squad. This is Hana.', 1, true) ~= nil, message())
S.message = nil
cmd('/gambits show 1')
settle()
check(shown() == 'Mira', 'without a name as before: ' .. shown())
cmd('/gambits show 8')
settle()
check(shown() == 'Mira' and message():find('That member\'s Gambits cannot be shown', 1, true) ~= nil, 'and nobody is shown silently: ' .. message())
check(S.wantSlot == nil and S.wantName == nil, 'the wish is not kept for later')

section('5. the same with the plans window (savenow1)')
S.server.caps.savenow1 = true
S.message = nil
cmd('/gambits show 2 Koten')
settle()
check(shown() == 'Koten', 'Koten: ' .. shown())
cmd('/gambits show 21000042 Hana')
settle()
check(shown() == 'Hana', 'Hana: ' .. shown())
end

check(balanced(gui), 'ImGui pushes and pops balanced')
io.write(string.format('\npassed %d, failed %d\n', passed, failed))
os.exit(failed == 0 and 0 or 1)
]==]

local chunk, err = (loadstring or load)(prefix .. body, '=test_gambits_show_member')
assert(chunk, err)
chunk()
