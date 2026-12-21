-- Diabolos in the editor (0.4.65, server capability smn5): offered only by a server that has him for squad mates.
--   luajit test_gambits_diabolos.lua <kit>/addons-src/Gambits
local ADDON_DIR = assert(arg[1], 'usage: test_gambits_diabolos.lua <addon folder>')
package.path = ADDON_DIR .. '/?.lua;' .. package.path
local passed, failed = 0, 0
local function check(ok, label)
    if ok then passed = passed + 1 else failed = failed + 1; print('FAIL: ' .. label) end
end

local M = require('squad_editor')
local caps = {}
M.cap = function(word) return caps[word] == true end
local function line(list) return table.concat(list, ' ') end

check(line(M.smn_avatar_values()) == '0 1 2 3 4 5 6 7 8 9', 'an old server: as before')
caps.smn4 = true
check(line(M.smn_avatar_values()) == '0 1 2 3 4 5 6 7 8 9 10', 'smn4: None as before')
check(#M.pet_choices('CALL', 'SMN') == 8, 'no smn5: the Call rule offers eight avatars')
caps.smn5 = true
check(line(M.smn_avatar_values()) == '0 1 2 3 4 5 6 7 8 11 9 10', 'smn5: Diabolos after Fenrir, then Keep and None')
check(line(M.smn_avatar_values(true)) == '0 1 2 3 4 5 6 7 8 11 9', 'the starter panel: without None')
check(M.SMN_AVATARS[8] == 'Fenrir' and M.SMN_AVATARS[9] == 'Keep current' and M.SMN_AVATARS[10] == 'None: only for pacts'
    and M.SMN_AVATARS[11] == 'Diabolos', 'every number has its name')
for _, v in ipairs(M.smn_avatar_values()) do check(type(M.SMN_AVATARS[v]) == 'string', 'choice ' .. v .. ' has a name') end
local list = M.pet_choices('CALL', 'SMN')
check(#list == 9 and list[9] == 'DIABOLOS', 'smn5: the Call rule offers him')
check(#M.pet_choices('CALL', 'SMN') == 9 and #M.PET_WHICH.CALL.SMN == 8, 'asking twice adds him once')
check(#M.pet_choices('CALL', 'BST') == 25 and M.pet_choices('FIGHT', 'SMN') == nil, 'the other lists are untouched')
local cmd, which = M.pet_split(M.pet_join('CALL', 'DIABOLOS'))
check(cmd == 'CALL' and which == 'DIABOLOS', 'the rule name is read back')

print(string.format('gambits_diabolos: %d passed, %d failed', passed, failed))
os.exit(failed == 0 and 0 or 1)
