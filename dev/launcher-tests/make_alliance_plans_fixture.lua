-- (2026-12-15) The launcher's plan fixtures are written by the server: this reads a fixture (CODE, FILE, STORE) and writes
-- it again through the server's own alliance_plans.lua (plans.parse, plans.encode, plans.fileText, plans.readStore,
-- plans.storeText), with the stand-ins of the server's plan tests. Run it with the server a fixture is for; a fixture that
-- comes out the same is what that server writes.
--   luajit make_alliance_plans_fixture.lua <server root> <fixture in> <fixture out>
local root, src, dst = assert(arg[1], 'usage: make_alliance_plans_fixture.lua <server root> <in> <out>'), assert(arg[2]), assert(arg[3])
local T = dofile(root .. '/modules/custom/tests/alliance_plans_prelude.lua')(root)
local plans = T.plans
local f = assert(io.open(src, 'rb'))
local raw = f:read('*a'):gsub('\r\n', '\n')
f:close()
local code = assert(raw:match('^CODE\n(.-)\nFILE\n'), 'no CODE part')
local file = assert(raw:match('\nFILE\n(.-)STORE\n'), 'no FILE part')
local store = assert(raw:match('STORE\n(.*)$'), 'no STORE part')
local fromCode = plans.toShare(assert(plans.parse(code)), function() return nil end)
local fromFile = plans.toShare(assert(plans.parse(file)), function() return nil end)
T.disk[plans.PATH] = store
local kept = assert(plans.readStore(plans.PATH, T.fs))
local out = assert(io.open(dst, 'wb'))
out:write('CODE\n', assert(plans.encode(fromCode)), '\nFILE\n', assert(plans.fileText(fromFile)), 'STORE\n', plans.storeText(kept))
out:close()
print('written: ' .. dst)
