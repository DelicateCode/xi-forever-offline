-- luajit dev/port-tests/test_port_map_warp.lua (kit root).
-- Simulate stale entity indices while the map is open. No game memory, graphics or network.
package.path = 'addons-src/Port/?.lua'
local reads, floors, messages, checks = 0, 0, 0, 0
local function check(ok, label)
    assert(ok, label)
    checks = checks + 1
end
local flag, login, here, index = 0, 2, 100, 24
local player = {
    GetIsZoning = function() return flag end,
    GetLoginStatus = function() return login end,
}
local party = {
    GetMemberTargetIndex = function() return index end,
    GetMemberZone = function() return here end,
}
local function position() return 1 end
local entity = {
    GetLocalPositionX = position, GetLocalPositionY = position,
    GetLocalPositionZ = position, GetLocalPositionYaw = position,
}
local mm = {
    GetPlayer = function() return player end,
    GetParty = function() return party end,
    GetEntity = function() reads = reads + 1; return entity end,
}
AshitaCore = { GetMemoryManager = function() return mm end }
package.loaded.imgui = { TextDisabled = function() messages = messages + 1 end }
local zone, maps, view = require('port.zone'), require('port.maps'), require('port.ui.mapview')
-- This is a native client call in production. Count it without calling any native code here.
maps.playerFloor = function() floors = floors + 1; return 1 end
maps.floorOf = function(_, floor) return floor end
maps.project = function() return 100, 100 end
view.init({zone = zone, maps = maps})
zone.tick(0)
view.showPlayer()
check(reads == 1 and floors == 1 and view.view().zone == 100, 'ready map shows player')
local function held(label)
    local r, f, m = reads, floors, messages
    view.view().press = { x = 2 }
    view.showPlayer() -- /port map
    check(reads == r and floors == f, label .. ' command accessed player')
    check(view.draw({}) == nil and messages == m + 1, label .. ' should show loading state')
    check(view.view().press == nil, label .. ' kept an old click')
    check(reads == r and floors == f, label .. ' map accessed player')
end
zone.onPacket({id = 0x000B}, 25)
held('leave before the flag rises')
flag = true
zone.tick(100)
held('zoning')
zone.onPacket({id = 0x000A}, 200)
flag, here = false, 101
zone.tick(300)
zone.tick(14000)
held('inventory not ready')
zone.onPacket({id = 0x001D, data = string.rep('\0', 4) .. string.char(1)}, 15000)
zone.tick(15900)
held('settling')
zone.tick(16100)
view.showPlayer()
check(reads == 2 and floors == 2 and view.view().zone == 101, 'new zone resumes map')
-- The flag can change between zone polls. The player accessor must also check it.
for _, v in ipairs({true, 1}) do
    flag = v
    check(maps.player() == nil and reads == 2, 'live zoning flag')
end
flag, login = 0, 0
check(maps.player() == nil and reads == 2, 'logged out with stale party index')
login, index = 2, 0
check(maps.player() == nil and reads == 2, 'no entity')
index = 24
check(maps.player() == 1 and reads == 3, 'entity usable again')
print('Port map warp checks passed: ' .. checks)
