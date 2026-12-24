-- texluajit dev/stinkshell/test_stinkshell_ignore.lua   (from the kit folder)
-- (2026-12-23, Darkroot) /stink ignore for people who talk from the website, the app or Discord. Takes the add-on's own
-- functions out of its source and runs them.
local f = assert(io.open('addons-src/stinkshell/stinkshell.lua', 'rb'))
local src = f:read('*a'):gsub('\r\n', '\n')
f:close()
local from = assert(src:find('local PLACES = ', 1, true))
local to = assert(src:find('local function ignoreNames()', from, true))
S = { ignore = {}, people = {}, lines = {} }
local ignored, ignoreName = assert(loadstring(src:sub(from, to - 1) .. '\nreturn ignored, ignoreName'))()
local pass, fail = 0, 0
local function check(ok, what) if ok then pass = pass + 1 else fail = fail + 1 print('FAIL: ' .. what) end end
local function name(...) return ignoreName({ '/stink', 'ignore', ... }, 3) end
local function put(n) S.ignore[n:lower()] = n end

check(name('website:', 'Bob_1') == 'website:Bob_1', 'website: Bob_1')
check(name('website:Bob') == 'website:Bob', 'no space')
check(name('Web', 'Bob') == 'website:Bob', 'web Bob')
check(name('app:', 'Bob') == 'mobile:Bob', 'app is mobile')
check(name('discord:', 'Bob') == 'discord:Bob', 'discord')
check(name('<website:', 'Bob>') == 'website:Bob', 'as shown between < >')
check(name('Bob') == 'Bob', 'a character')
check(name('Some', 'Guy') == nil, 'two words that are no place')
check(name('a|b') == nil, 'odd characters')
S.lines = { { screen = 'website: Loud' } }
check(name('Loud') == 'website:loud', 'a bare name finds the one visitor')
S.people = { 'Loud' }
check(name('Loud') == 'Loud', 'a character of that name wins')
S.people = { 'discord: Loud' }
check(name('Loud') == 'Loud', 'two visitors of one name: not guessed')
put('website:Loud')
check(ignored('website: Loud') and ignored('Website: loud'), 'the visitor is skipped')
check(not ignored('Loud') and not ignored('discord: Loud'), 'nobody else is')
put('Tetsu')
check(ignored('Tetsu') and not ignored('website: Tetsu'), 'a character as before')
-- the list survives settings.txt (values there hold no spaces)
local k, v = ('ignore=' .. name('website:', 'Bob') .. ',Tetsu'):match('^(%a+)=(%S*)')
check(k == 'ignore' and v == 'website:Bob,Tetsu', 'saved and read back whole')
print(('%d passed, %d failed'):format(pass, fail))
os.exit(fail == 0 and 0 or 1)
