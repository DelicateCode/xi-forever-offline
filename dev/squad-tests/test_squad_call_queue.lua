-- luajit test_squad_call_queue.lua <kit root>
-- Exercise the real servermenu queue picker with a simulated clock.
local root = assert(arg[1], 'kit root required')
local f = assert(io.open(root .. '/addons-src/servermenu/servermenu.lua', 'rb'))
local src = f:read('*a')
f:close()
local start = assert(src:find('local holding = X.probing();', 1, true))
local stop = assert(src:find('local chatLine = S.queue[pick]', start, true))
local send = assert(loadstring([[
    local S, t, probing, writing = ...
    local function chatManager() return nil end
    local function typing() return writing == true end -- (text in the chat line)
    local X = { probing = function() return probing end }
    local function isRefresh(command) return command == '/say !squad panel' end
]] .. src:sub(start, stop - 1) .. [[
    return table.remove(S.queue, pick).command
]]))

local order = '/say !squad order 12,2,1'
local reset = '/say !squad order reset'
local call = '/say !squad call all'
local panel = '/say !squad panel'
local function item(command, at, click)
    return { command = command, at = at, click = click }
end

local checks = 0
local function expect(q, t, result, reason, probing, writing)
    assert(send({ queue = q }, t, probing, writing) == result, reason)
    checks = checks + 1
end

for _, priority in ipairs({ false, true }) do
    local q = { item(panel, 0), item(order, 0.8), item(call, 0, priority and 1 or nil) }
    expect(q, 0.1, nil, 'probe holds both commands', true)
    expect(q, 0.1, order, 'a fast Call all must send the order first')
    expect(q, 2.5, call, 'the call still goes out')
    expect(q, 5, panel, 'refresh stays behind the call')
end

expect({ item(reset, 0), item(call, 0, 1) }, 1, reset, 'a click cannot overtake a reset')
expect({ item(order, 0.8), item(panel, 0) }, 0.1, panel, 'keep the edit delay without Call all')
expect({ item(call, 0, 1), item(order, 0.8) }, 1, call, 'edits after a call stay after it')
expect({ item(order, 0.8), item('/say !squad call 1', 0, 1) }, 0.1, '/say !squad call 1', 'single calls remain independent')
expect({ item('/addon load Gambits', 0, 1), item(call, 0, 2) }, 1, call, 'text in the chat line: an add-on command waits, the call does not', nil, true)
print(string.format('test_squad_call_queue: %d passed', checks))
