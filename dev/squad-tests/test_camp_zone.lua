-- luajit dev/squad-tests/test_camp_zone.lua
-- The compact Camp bar while the Squads menu stays closed.
local here = arg[0]:match('^(.*)[/\\][^/\\]*$') or '.'
SQUAD_MENU_UI_LIB = true
local ui = dofile(here .. '/test_squad_menu_ui.lua')
local W = ui.world({ cfg = 'theme=squad\nbutton_wide=true\ncamp_compact=true\n' })
local mm = AshitaCore:GetMemoryManager()
local zone = 116
function mm:GetEntity() return {} end
local party = mm:GetParty()
function party:GetMemberZone() return zone end
function AshitaCore:GetMemoryManager() return mm end

ui.feed(W, { extra = { 'squadpanel:campst|1|0|pulling|3|40|0' } })
W.frame()
assert(W.button('Pause##barpause') and W.text('Pulling'), 'active camp before zoning')
W.frame(2) -- send the startup panel request before the zone change
local start = #W.sent + 1
W.zoning = 1
zone = 117
W.frame()
assert(W.said('!squad panel', start) == 0, 'no ask while zoning')
W.zoning = 0
W.frame()
assert(W.button('Set camp here##barset') and not W.button('Pause##barpause'), 'old camp forgotten on arrival')
for _ = 1, 12 do W.frame(1) end
assert(W.said('!squad panel', start) == 1, 'refresh once with menu closed')
assert(W.said('!squad camp off', start) == 0, 'do not issue a camp command')
ui.feed(W, { extra = { 'squadpanel:campst|1|1|paused|3|40|0' } })
W.frame()
assert(W.button('Resume##barpause') and W.text('Paused'), 'new zone panel remains authoritative')
assert(STRICT_DONE() == 0, 'UI checks')
W.close()
io.write('Camp zone checks passed\n')
