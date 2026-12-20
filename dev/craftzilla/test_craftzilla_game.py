"""Craftzilla in the game (python dev/craftzilla/test_craftzilla_game.py; needs lupa).

1. The Lua rules (craftzilla_rules.lua) against worked examples from the XIFO app's rules (craftzilla_vectors.json, made
   by the app's scripts/make-crafting-vectors.js): the same recipe, skills, world and random numbers must give the same
   break or result, the same lost materials, the same skill-ups, to the last tenth.
2. The server's !craftzilla (craftzilla.lua) with a stand-in player: what a craft takes and gives, the 30 seconds between
   crafts, auto-rebuy, hardcore without the auction house, content, key items, Rare results, a full inventory.
3. The copies of the rules and the data (kit, add-on, server) are the same files."""
import hashlib
import json
import os
import sys
import unittest

try:
    from lupa import luajit21 as lupa
except ImportError:                                       # (a lupa without LuaJIT: plain Lua runs the same code)
    import lupa

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.abspath(os.path.join(HERE, "..", ".."))
RULES, DATA, MODULE = (os.path.join(HERE, n) for n in ("craftzilla_rules.lua", "craftzilla_data.lua", "craftzilla.lua"))
SERVER = os.environ.get("XIFO_SERVER", r"C:\ffxi-local\server")

BOOT = r"""
local RULES, DATA, MODULE = ...
package.preload['modules/module_utils'] = function() return true end
package.preload['modules/custom/lua/craftzilla_data'] = function() return dofile(DATA) end
package.preload['modules/custom/lua/craftzilla_rules'] = function() return dofile(RULES) end
T = { clock = 1000, commands = {} }
os.time = function() return T.clock end
xi = { msg = { channel = { SYSTEM_3 = 1 } },
       settings = { main = { RESTRICT_CONTENT = 1, ENABLE_ROTZ = 1, ENABLE_COP = 1, ENABLE_TOAU = 1, ENABLE_WOTG = 0, AH_PRICE_RATE = 1 },
                    map = { CRAFT_CHANCE_MULTIPLIER = 1, CRAFT_HQ_CHANCE_MULTIPLIER = 1, CRAFT_COMMON_CAP = 600, CRAFT_SPECIALIZATION_POINTS = 3200,
                            CRAFT_MODERN_SYSTEM = false } },
       module = { registerCommand = function(name, command) T.commands[name] = command end },
       hardcore = { mode = function(p) return p.mode end, rateFor = function(p, key) return p.rates[key] end } }
D = require('modules/custom/lua/craftzilla_data')
R = require('modules/custom/lua/craftzilla_rules')
dofile(MODULE)
T.byId = {}
for _, r in ipairs(D.recipes) do T.byId[r[1]] = r end

-- a stand-in player: bags[container][slot] = { item, quantity }
function T.player(o)
    o = o or {}
    local p = { gil = o.gil or 0, bags = { [0] = {}, [5] = {}, [6] = {}, [7] = {} }, skills = {}, ranks = {}, keys = {}, vars = {}, lines = {},
                worn = {}, held = {}, rates = {}, mode = o.mode or 0, size = o.size or 30, dead = false }
    function p:give(id, n, loc) local b = self.bags[loc or 0]; local slot = 1; while b[slot] do slot = slot + 1 end; b[slot] = { id, n } end
    function p:count(id) local n = 0; for _, b in pairs(self.bags) do for _, it in pairs(b) do if it[1] == id then n = n + it[2] end end end; return n end
    function p:printToPlayer(text) self.lines[#self.lines + 1] = text end
    function p:last() return self.lines[#self.lines] end
    -- the newest line of one kind ("result", "stop", ...)
    function p:line(kind) for i = #self.lines, 1, -1 do if self.lines[i]:sub(1, #kind + 4) == 'cz|' .. kind .. '|' then return self.lines[i] end end end
    function p:all(kind) local out = {}; for _, l in ipairs(self.lines) do if l:sub(1, #kind + 4) == 'cz|' .. kind .. '|' then out[#out + 1] = l end end
        return table.concat(out, ' ') end
    function p:getGil() return self.gil end
    function p:getID() return o.id or 7 end
    function p:delGil(n) self.gil = self.gil - n end
    function p:addGil(n) self.gil = self.gil + n end
    function p:getContainerSize(loc) return self.bags[loc] and self.size or 0 end
    function p:getStorageItem(loc, slot) local it = self.bags[loc] and self.bags[loc][slot]; if not it then return nil end
        return { getID = function() return it[1] end, getQuantity = function() return it[2] end } end
    -- worn[equipment slot] = { container, slot in it }
    function p:getEquippedItem(slot) local w = self.worn[slot]; if not w then return nil end
        return { getID = function() return self.bags[w[1]][w[2]][1] end, getLocationID = function() return w[1] end, getSlotID = function() return w[2] end } end
    function p:delItemAt(id, n, loc, slot)
        local it = self.bags[loc] and self.bags[loc][slot]
        if not it or it[1] ~= id or it[2] < n or self.held[loc * 256 + slot] then return false end
        it[2] = it[2] - n
        if it[2] == 0 then self.bags[loc][slot] = nil end
        return true
    end
    function p:hasItem(id, loc)
        for l, b in pairs(self.bags) do if loc == nil or l == loc then for _, it in pairs(b) do if it[1] == id then return true end end end end
        return false
    end
    function p:delItem(id, n, loc)
        for slot, it in pairs(self.bags[loc]) do
            if it[1] == id then
                if it[2] < n then return false end
                it[2] = it[2] - n
                if it[2] == 0 then self.bags[loc][slot] = nil end
                return true
            end
        end
        return false
    end
    function p:getFreeSlotsCount() local used = 0; for _ in pairs(self.bags[0]) do used = used + 1 end; return self.size - used end
    function p:addItem(id, n)
        local stack = D.items[id] and D.items[id][2] or 1
        while n > 0 do
            if self:getFreeSlotsCount() == 0 then return nil end
            self:give(id, math.min(n, stack)); n = n - math.min(n, stack)
        end
        return {}
    end
    function p:hasKeyItem(id) return self.keys[id] == true end
    function p:getCharSkillLevel(skill) return self.skills[skill] or 0 end
    function p:getSkillRank(skill) return self.ranks[skill] or 0 end
    function p:setSkillLevel(skill, v) self.skills[skill] = v end
    function p:isDead() return self.dead end
    function p:getLocalVar(k) return self.vars[k] or 0 end
    function p:setLocalVar(k, v) self.vars[k] = v end
    return p
end

-- the numbers of a worked example, one after the other
function T.rng(numbers) local i = 0; return function() i = i + 1; return numbers[i] or 0.5 end end
function T.fixed(v) return function() return v end end

-- one worked example through the Lua rules: nil when everything matches, else what differs
function T.replay(c)
    local recipe = T.byId[c.recipe]
    local s = { skill = {}, rank = {} }
    for i = 1, 8 do s.skill[i - 1] = c.skill[i]; s.rank[i - 1] = c.rank[i] end
    local world = { rate = c.world.rate, hq = c.world.hq, cap = c.world.cap, spec = c.world.spec, modern = c.world.modern, ahRate = c.world.ahRate, ah = c.world.ah }
    local rng = T.rng(c.numbers)
    local success, hq, tier = R.odds(recipe, s, world)
    if math.abs(success - c.success) > 1e-9 or math.abs(hq - c.hq) > 1e-9 or tier ~= c.tier then return 'odds' end
    if R.skillOk(recipe, s) ~= c.skillOk then return 'skillOk' end
    local outcome, failCraft = R.rollSynth(recipe, s, world, rng)
    if outcome ~= c.outcome or failCraft ~= c.failCraft then return 'outcome ' .. tostring(outcome) .. ' / ' .. tostring(c.outcome) end
    local lost = outcome == 'fail' and R.rollLoss(recipe, rng) or {}
    if table.concat(lost, ',') ~= table.concat(c.lost, ',') then return 'lost' end
    local ups = R.rollSkillUps(recipe, s, world, outcome, rng)
    local a, b = {}, {}
    for i, u in ipairs(ups) do a[i] = u[1] .. ':' .. u[2] end
    for i, u in ipairs(c.ups) do b[i] = u[1] .. ':' .. u[2] end
    if table.concat(a, ',') ~= table.concat(b, ',') then return 'skill-ups ' .. table.concat(a, ',') .. ' / ' .. table.concat(b, ',') end
    for i = 1, 8 do if s.skill[i - 1] ~= c.after[i] then return 'skill after' end end
    local item, qty = R.resultOf(recipe, outcome)
    if item ~= c.item or qty ~= c.qty then return 'result' end
    local source, price = R.offerOf(D.items[recipe[5][1]], world)
    if (c.offer == nil) ~= (source == nil) or (source and (source ~= c.offer[1] or price ~= c.offer[2])) then return 'offer' end
    return nil
end
"""


def boot():
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    lua.eval("function(code, ...) return assert(loadstring or load)(code)(...) end")(BOOT, RULES, DATA, MODULE)
    return lua


def table(lua, value):
    if isinstance(value, dict):
        return lua.table_from({k: table(lua, v) for k, v in value.items()})
    if isinstance(value, list):
        return lua.table_from([table(lua, v) for v in value])
    return value


class Rules(unittest.TestCase):
    def test_the_apps_examples(self):
        lua = boot()
        with open(os.path.join(HERE, "craftzilla_vectors.json"), encoding="utf-8") as f:
            cases = json.load(f)["cases"]
        self.assertGreater(len(cases), 300)
        replay = lua.eval("T.replay")
        seen = set()
        for i, case in enumerate(cases):
            self.assertIsNone(replay(table(lua, case)), f"example {i} (recipe {case['recipe']})")
            seen.add(case["outcome"])
            seen.update("up" if a > 0 else "down" for _c, a in case["ups"])
        self.assertTrue({"fail", "nq", "hq1", "hq2", "up", "down"} <= seen)          # every branch was walked

    def test_numbers(self):
        lua = boot()
        e = lua.eval
        self.assertEqual([e(f"R.successRate({d})") for d in (-40, 0, 1, 3, 4, 10, 11)], [95, 95, 90, 80, 70, 10, 0])
        self.assertEqual([e(f"R.hqTier({d})") for d in (1, 0, -10, -11, -30, -31, -50, -51)], [0, 1, 1, 2, 2, 3, 3, 4])
        self.assertEqual(e("R.hqChance(4, { hq = 3 })"), 80)
        self.assertEqual(e("R.elementOf(4096)"), 0)
        self.assertEqual(e("R.elementOf(4245)"), 7)
        self.assertEqual(e("#D.recipes > 2500 and #D.tags"), 5)


class Game(unittest.TestCase):
    def setUp(self):
        self.lua = boot()
        self.lua.execute("""
            BRONZE = nil
            for _, r in ipairs(D.recipes) do if r[1] == 10002 then BRONZE = r end end       -- 3 Copper Ore + 1 Tin Ore, Fire Crystal, Smithing 2
            function ready(o) local p = T.player(o); p:give(640, 12); p:give(641, 4); p:give(4096, 6); p.ranks[50] = 10; p.skills[50] = 10; return p end
            go = T.commands.craftzilla.onTrigger
        """)

    def run_(self, code):
        return self.lua.execute(code)

    def test_craft(self):
        r = self.run_("""
            local p = ready()
            CZ = xi.craftzilla
            local ok, outcome = CZ.craft(p, 10002, false, T.fixed(0.5))
            return ok, outcome, p:count(640), p:count(641), p:count(4096), p:count(649), p:line('result'), p.skills[50], p:last()
        """)
        self.assertEqual(r[:6], (True, "nq", 9, 3, 5, 1))
        self.assertEqual(r[6], "cz|result|10002|nq|649|1||1:1|0")
        self.assertEqual(r[7], 11)                                             # the skill-up was written to the character
        self.assertEqual(r[8], "cz|skills|0,11,0,0,0,0,0,0|0,10,0,0,0,0,0,0")
        self.assertTrue(all(len(line) < 110 for line in (r[6], r[8])))                # short lines: the chat log cuts long ones

    def test_break_keeps_or_loses(self):
        r = self.run_("""
            local p = ready()
            local ok, outcome = xi.craftzilla.craft(p, 10002, false, T.fixed(0.999))      -- breaks; 0.999 keeps every material
            local q = ready()
            xi.craftzilla.craft(q, 10002, false, T.rng({ 0.999, 0.1, 0.9, 0.1, 0.1, 0.9 }))   -- breaks; loses the 1st, 3rd and 4th
            return outcome, p:count(640), p:count(641), p:count(4096), p:count(649), q:count(640) + q:count(641), q:line('result')
        """)
        self.assertEqual(r[:5], ("fail", 12, 4, 5, 0))
        self.assertEqual(r[5], 13)
        self.assertIn("|fail|0|0|640,640,641|", r[6])

    def test_thirty_seconds(self):
        r = self.run_("""
            local p = ready()
            local a = xi.craftzilla.craft(p, 10002, false, T.fixed(0.5))
            local b, why = xi.craftzilla.craft(p, 10002, false, T.fixed(0.5))
            T.clock = T.clock + 28
            local c = xi.craftzilla.craft(p, 10002, false, T.fixed(0.5))
            T.clock = T.clock + 1
            local d = xi.craftzilla.craft(p, 10002, false, T.fixed(0.5))
            return a, b, why, c, d, p:count(649)
        """)
        self.assertEqual(r, (True, False, "wait", False, True, 2))

    def test_rebuy_and_hardcore(self):
        r = self.run_("""
            local p = T.player({ gil = 5000 }); p.ranks[50] = 10
            local ok = xi.craftzilla.craft(p, 10002, true, T.fixed(0.5))
            local cost = 5000 - p.gil
            local line = p:all('bought')
            local poor = T.player({ gil = 10 })
            local _, why = xi.craftzilla.craft(poor, 10002, true, T.fixed(0.5))
            local steel = T.player({ gil = 50000, mode = 2 }); steel:give(4096, 1)
            local okSteel = xi.craftzilla.craft(steel, 10002, true, T.fixed(0.5))            -- ores from the guild shop: fine
            local steel2 = T.player({ gil = 50000, mode = 2 })
            local _, whySteel = xi.craftzilla.craft(steel2, 10002, true, T.fixed(0.5))        -- no crystal, and no auction house to buy one
            local none = T.player({ gil = 5000 })
            local _, whyNone = xi.craftzilla.craft(none, 10002, false, T.fixed(0.5))
            local _, s1 = R.offerOf(D.items[640], { ah = true, ahRate = 1 }); local _, s2 = R.offerOf(D.items[641], { ah = true, ahRate = 1 })
            local _, s3 = R.offerOf(D.items[4096], { ah = true, ahRate = 1 })
            return ok, cost, 3 * s1 + s2 + s3, p:count(649), p:count(640), line, why, poor.gil, okSteel, whySteel, steel2.gil, whyNone
        """)
        self.assertEqual(r[0], True)
        self.assertEqual(r[1], r[2])                                           # paid exactly what was missing
        self.assertEqual(r[3:5], (1, 0))
        self.assertRegex(r[5], r"^cz\|bought\|640\|3\|\d+\|(shop|ah)\|\d+ cz\|bought\|641\|1\|\d+\|(shop|ah)\|\d+ cz\|bought\|4096\|1\|\d+\|ah\|\d+$")
        self.assertEqual(r[6:8], ("gil", 10))
        self.assertEqual(r[8:], (True, "materials", 50000, "materials"))

    def test_refusals(self):
        r = self.run_("""
            local out = {}
            local wotg, keyed, rare
            for _, rc in ipairs(D.recipes) do
                if not wotg and rc[8] == 4 then wotg = rc end
                if not keyed and rc[2] ~= 0 and rc[8] <= 3 then keyed = rc end
                if not rare and D.items[rc[6][1]][3] % 2 == 1 and rc[2] == 0 and rc[8] <= 3 then rare = rc end
            end
            local function master() local p = T.player({ gil = 10 ^ 7 }); for s = 49, 56 do p.skills[s] = 1000; p.ranks[s] = 10 end; return p end
            local p = master(); local _, why = xi.craftzilla.craft(p, wotg[1], true, T.fixed(0.5)); out[1] = why
            xi.settings.main.RESTRICT_CONTENT = 0
            p = master(); _, why = xi.craftzilla.craft(p, wotg[1], true, T.fixed(0.5)); out[2] = why ~= 'content'
            xi.settings.main.RESTRICT_CONTENT = 1
            p = master(); _, why = xi.craftzilla.craft(p, keyed[1], true, T.fixed(0.5)); out[3] = why
            p = master(); p:give(rare[6][1], 1, 5); _, why = xi.craftzilla.craft(p, rare[1], true, T.fixed(0.5)); out[4] = why
            p = ready(); p.skills[50] = 0; local hard; for _, rc in ipairs(D.recipes) do local c, lv = R.mainOf(rc); if c == 1 and lv == 60 and rc[2] == 0 then hard = rc break end end
            _, why = xi.craftzilla.craft(p, hard[1], true, T.fixed(0.5)); out[5] = why
            p = ready({ size = 3 }); _, why = xi.craftzilla.craft(p, 10002, false, T.fixed(0.5)); out[6] = why
            p = ready(); p.dead = true; _, why = xi.craftzilla.craft(p, 10002, false, T.fixed(0.5)); out[7] = why
            _, why = xi.craftzilla.craft(ready(), 1, false, T.fixed(0.5)); out[8] = why            -- no such recipe here (Abyssea)
            -- a Faceguard that is worn is not a material
            p = T.player(); p:give(12432, 1); p:give(12432, 1); p.worn[4] = { 0, 1 }; out[9] = xi.craftzilla.bagsOf(p)[12432]
            -- the game is holding a stack (a trade): nothing is used up, what was taken comes back
            p = ready(); p.held[0 * 256 + 2] = true
            _, why = xi.craftzilla.craft(p, 10002, false, T.fixed(0.5)); out[10] = why; out[11] = p:count(640) + p:count(641) + p:count(4096)
            out[12] = p:count(649)
            return unpack(out)
        """)
        self.assertEqual(r, ("content", True, "key", "rare", "skill", "full", "dead", "recipe", 1, "busy", 22, 0))

    def test_command(self):
        r = self.run_("""
            local p = ready({ gil = 1000 }); p.keys[1986] = true
            go(p, 'hello')
            local hello, skills = p:line('hello'), p:line('skills')
            go(p, 'buy', '640', '12')
            local bought = p:line('bought')
            go(p, 'buy', '640', '500')
            local toomany = p:last()
            -- something that is only ever made (no recipe uses it) is not for sale, whatever the auction house asks for it
            local used, only = {}, nil
            for _, rc in ipairs(D.recipes) do used[rc[4]] = true; for _, i in ipairs(rc[5]) do used[i] = true end end
            for _, rc in ipairs(D.recipes) do local i = rc[6][1]; if not only and not used[i] and D.items[i][5] > 0 and D.items[i][5] < 500 then only = i end end
            go(p, 'buy', tostring(only), '1')
            local made = p:last() .. ' ' .. p:count(only)
            go(p, 'craft', '10002', '0')
            local crafted = p:line('result')
            go(p)
            return hello, skills, bought, p:count(640), toomany, crafted, p:last(), made, only ~= nil
        """)
        self.assertEqual(r[7:], ("cz|stop|unsold 0", True))
        self.assertEqual(r[0], "cz|hello|1|1|600|3200|0|1|1|0|0,1,2,3|1000|30|0")   # (the 13th: no XITrove in this world)
        self.assertEqual(r[1], "cz|skills|0,10,0,0,0,0,0,0|0,10,0,0,0,0,0,0")
        self.assertRegex(r[2], r"^cz\|bought\|640\|12\|\d+\|(shop|ah)\|\d+$")
        self.assertEqual(r[3], 21)                                             # 12 + 12 bought - 3 used
        self.assertEqual(r[4], "cz|stop|unsold")
        self.assertTrue(r[5].startswith("cz|result|10002|"))
        self.assertIn("/craftzilla", r[6])                                     # typed by hand: a line that says where the window is

    def test_stock(self):
        r = self.run_("""
            local p = T.player({ gil = 100000 })
            go(p, 'stock', '10002', '12')
            local a = { p:count(640), p:count(641), p:count(4096), p:line('stocked'), 100000 - p.gil }
            go(p, 'stock', '10002', '12')                                  -- everything is there already
            local again = p:last()
            local steel = T.player({ gil = 100000, mode = 2 })
            go(steel, 'stock', '10002', '2')                               -- hardcore: the ores from the shops, no crystals
            local poor = T.player({ gil = 5 }); go(poor, 'stock', '10002', '1')
            local full = T.player({ gil = 100000, size = 2 }); go(full, 'stock', '10002', '12')
            return a[1], a[2], a[3], a[4], a[5], again, steel:count(640), steel:count(641), steel:count(4096), poor:last(), poor.gil, full:last(), full.gil
        """)
        self.assertEqual(r[:3], (36, 12, 12))
        self.assertEqual(r[3], f"cz|stocked|10002|12|{r[4]}|{100000 - r[4]}")
        self.assertEqual(r[5], "cz|stop|enough")
        self.assertEqual(r[6:9], (6, 2, 0))
        self.assertEqual(r[9:], ("cz|stop|gil", 5, "cz|stop|full", 100000))

    def test_rates_are_the_characters(self):
        r = self.run_("""
            local p = ready(); p.rates['map.CRAFT_CHANCE_MULTIPLIER'] = 3; p.mode = 2
            local w = xi.craftzilla.worldOf(p)
            return w.rate, w.ah, w.tags[3], w.tags[4]
        """)
        self.assertEqual(r, (3, False, True, False))


# A stand-in for XITrove's Lua functions (xitrove.cpp): the craft storage (one number an item) and the trove's stacks.
# X.install() puts them in place; until then the world has no XITrove. (craftzilla_window.py uses it too.)
TROVE_STANDIN = r"""
X = { craft = {}, rows = {}, calls = {}, log = {}, refuse = {}, nextRow = 100 }
function X.row(item, qty, flags) X.nextRow = X.nextRow + 1; local r = { id = X.nextRow, itemId = item, qty = qty }
    for k, v in pairs(flags or {}) do r[k] = v end; X.rows[#X.rows + 1] = r; return r.id end
local function called(name) X.calls[name] = (X.calls[name] or 0) + 1 end
local function no(code) return { ok = false, code = code } end
function X.install()
    XiTroveScope = function(p) return '0123456789abcdef' end
    XiTroveStock = function(p)
        called('stock')
        if X.refuse.stock then return no(X.refuse.stock) end
        local have = {}
        for item, n in pairs(X.craft) do have[item] = { itemId = item, craft = n, trove = 0 } end
        for _, r in ipairs(X.rows) do
            if not r.signed and not r.extra then
                have[r.itemId] = have[r.itemId] or { itemId = r.itemId, craft = 0, trove = 0 }
                have[r.itemId].trove = have[r.itemId].trove + r.qty
            end
        end
        local rows = {}
        for _, h in pairs(have) do rows[#rows + 1] = h end
        table.sort(rows, function(a, b) return a.itemId < b.itemId end)
        return { ok = true, code = 'ok', rows = rows }
    end
    XiTrovePage = function(p, after, count)
        called('page')
        if count < 1 or count > 50 then return no('badreq') end  -- xitrove.cpp MaxPageRows
        local sorted = {}
        for _, r in ipairs(X.rows) do if r.id > after then sorted[#sorted + 1] = r end end
        table.sort(sorted, function(a, b) return a.id < b.id end)
        local rows = {}
        for i = 1, math.min(count, #sorted) do rows[i] = sorted[i] end
        return { ok = true, code = 'ok', rows = rows, count = #rows, more = #sorted > count }
    end
    local function out(p, scope, reqid, item, n)
        if scope ~= '0123456789abcdef' then return no('epoch') end
        if X.log[reqid] or not reqid:match('^[%w_-]+$') or #reqid > 32 then return no('badreq') end
        if X.refuse.take then return no(X.refuse.take) end
        if n > (D.items[item] and D.items[item][2] or 1) then return no('stack') end
        if p:getFreeSlotsCount() < 1 then return no('invfull') end
        X.log[reqid] = true
        p:give(item, n)
        return { ok = true, code = 'ok' }
    end
    XiTroveBagTake = function(p, mate, scope, reqid, row, item, n)
        called('btake')
        if mate ~= 4294967295 or row ~= item or (X.craft[item] or 0) < n then return no('gone') end
        local r = out(p, scope, reqid, item, n)
        if r.ok then X.craft[item] = X.craft[item] - n end
        return r
    end
    XiTroveTake = function(p, scope, reqid, row, item, n)
        called('take')
        for i, r in ipairs(X.rows) do
            if r.id == row then
                if r.itemId ~= item or r.qty < n then return no('stale') end
                local a = out(p, scope, reqid, item, n)
                if a.ok then r.qty = r.qty - n; if r.qty == 0 then table.remove(X.rows, i) end end
                return a
            end
        end
        return no('gone')
    end
end
function X.inTrove(item) local n = X.craft[item] or 0; for _, r in ipairs(X.rows) do if r.itemId == item then n = n + r.qty end end; return n end
"""


class Trove(unittest.TestCase):
    """(2026-12-18, Hurami: "yes craftzilla should read the trove") XITrove behind !craftzilla, with a stand-in for its
    Lua functions: the craft storage (one number an item) and the trove's stacks (rows)."""

    def setUp(self):
        self.lua = boot()
        self.lua.execute("""
            CZ = xi.craftzilla
            -- 10002: 3 Copper Ore (640) + 1 Tin Ore (641), Fire Crystal (4096) -> Bronze Ingot (649), Smithing 2
            function smith(o) local p = T.player(o); p.ranks[50] = 10; p.skills[50] = 10; return p end
        """)
        self.lua.execute(TROVE_STANDIN)

    def run_(self, code):
        return self.lua.execute(code)

    def test_no_trove_is_as_before(self):
        r = self.run_("""
            local p = smith(); p:give(640, 3); p:give(641, 1)              -- no crystal anywhere, no XITrove
            local ok, why = CZ.craft(p, 10002, false, T.fixed(0.5))
            return ok, why, p:last(), p:count(640)
        """)
        self.assertEqual(r, (False, "materials", "cz|stop|materials", 3))

    def test_bags_first_and_the_trove_is_not_asked(self):
        r = self.run_("""
            X.install(); X.craft[4096] = 50; X.craft[640] = 50
            local p = smith(); p:give(640, 3); p:give(641, 1); p:give(4096, 1)
            local ok, outcome = CZ.craft(p, 10002, false, T.fixed(0.5))
            return ok, outcome, X.calls.stock or 0, X.craft[4096], X.craft[640], p:count(640), p:count(4096), p:count(649)
        """)
        self.assertEqual(r, (True, "nq", 0, 50, 50, 0, 0, 1))

    def test_crystal_from_the_craft_storage(self):
        r = self.run_("""
            X.install(); X.craft[4096] = 50
            local p = smith(); p:give(640, 3, 5); p:give(641, 1, 6)        -- the ores in the Mog Satchel and the Mog Sack
            local ok, outcome = CZ.craft(p, 10002, false, T.fixed(0.5))
            return ok, outcome, X.craft[4096], p:count(640), p:count(641), p:count(4096), p:count(649), p:line('result'), X.calls.btake, X.calls.page or 0
        """)
        self.assertEqual(r, (True, "nq", 49, 0, 0, 0, 1, "cz|result|10002|nq|649|1||1:1|0", 1, 0))

    def test_everything_from_the_trove_smallest_stacks_first(self):
        r = self.run_("""
            X.install()
            local big = X.row(640, 12); local small = X.row(640, 2); X.row(641, 5); X.row(4096, 1, { signed = true }); X.craft[4097] = 0
            X.row(4096, 3); X.row(17000, 1)
            local p = smith()
            local ok, outcome = CZ.craft(p, 10002, false, T.fixed(0.5))
            local left = {}
            for _, r in ipairs(X.rows) do left[#left + 1] = r.itemId .. 'x' .. r.qty .. (r.signed and 's' or '') end
            return ok, outcome, table.concat(left, ' '), p:count(640), p:count(641), p:count(4096), p:count(649), p:getFreeSlotsCount()
        """)
        # the stack of 2 went whole, then 1 of the 12; the signed crystal stayed; nothing is left over in the bags
        self.assertEqual(r, (True, "nq", "640x11 641x4 4096x1s 4096x2 17000x1", 0, 0, 0, 1, 29))

    def test_plain_trove_last_page_and_craft_storage_together(self):
        r = self.run_("""
            X.install()
            X.craft[640] = 2
            for i = 1, 3997 do X.row(17000, 1) end
            X.row(640, 1); X.row(641, 1); X.row(4096, 1)
            local p = smith()
            local ok, outcome = CZ.craft(p, 10002, false, T.fixed(0.5))
            return ok, outcome, X.calls.page, X.calls.take, X.calls.btake, #X.rows, X.craft[640], p:count(649)
        """)
        self.assertEqual(r, (True, "nq", 80, 3, 1, 3997, 0, 1))

    def test_a_break_leaves_what_was_not_lost_in_the_inventory(self):
        r = self.run_("""
            X.install(); X.craft[640] = 9; X.craft[641] = 9; X.craft[4096] = 9
            local p = smith(); p.skills[50] = 0; p.ranks[50] = 0
            local ok, outcome = CZ.craft(p, 10002, false, T.fixed(0.99))
            local lost = 0
            for id in (p:line('result'):match('^cz|result|%d+|fail|%d+|%d+|([^|]*)|') or ''):gmatch('%d+') do lost = lost + 1 end
            return ok, outcome, X.inTrove(4096) + p:count(4096), X.craft[640], X.craft[641], p:count(640) + p:count(641), 4 - lost
        """)
        self.assertEqual(r[:5], (True, "fail", 8, 6, 8))   # the crystal is gone; what the craft needed came out of the craft storage
        self.assertEqual(r[5], r[6])                        # and what the break did not take is in the inventory, not lost

    def test_rebuy_buys_only_what_bags_and_trove_lack(self):
        r = self.run_("""
            X.install(); X.craft[640] = 2
            local p = smith({ gil = 100000 }); p:give(640, 1, 7)                       -- 1 in the Mog Case, 2 in the craft storage
            local ok, outcome = CZ.craft(p, 10002, true, T.fixed(0.5))
            return ok, outcome, (p:all('bought'):gsub('|%d+|%a+|%d+', '')), X.craft[640], p:count(640), p:count(649)
        """)
        self.assertEqual(r[:2], (True, "nq"))
        self.assertEqual(r[2], "cz|bought|641|1 cz|bought|4096|1")                      # no Copper Ore was bought
        self.assertEqual(r[3:], (0, 0, 1))                                              # the 2 in the craft storage were used

    def test_without_rebuy_nothing_leaves_the_trove_when_it_is_not_enough(self):
        r = self.run_("""
            X.install(); X.craft[640] = 2; X.craft[4096] = 5
            local p = smith(); p:give(641, 1)
            local ok, why = CZ.craft(p, 10002, false, T.fixed(0.5))
            return ok, why, X.craft[640], X.craft[4096], X.calls.btake or 0, p:count(640)
        """)
        self.assertEqual(r, (False, "materials", 2, 5, 0, 0))

    def test_a_full_inventory(self):
        r = self.run_("""
            X.install(); X.craft[4096] = 5
            local p = smith({ size = 3 }); p:give(640, 3); p:give(641, 1); p:give(17000, 1)
            local ok, why = CZ.craft(p, 10002, false, T.fixed(0.5))
            return ok, why, X.craft[4096], p:count(640)
        """)
        self.assertEqual(r, (False, "full", 5, 3))

    def test_a_refusal(self):
        r = self.run_("""
            X.install(); X.craft[4096] = 5; X.refuse.stock = 'visitor'
            local p = smith(); p:give(640, 3); p:give(641, 1)
            local a, why = CZ.craft(p, 10002, false, T.fixed(0.5))              -- XITrove does not answer this character: as before
            X.refuse.stock = nil; X.refuse.take = 'busy'
            local b, why2 = CZ.craft(p, 10002, false, T.fixed(0.5))             -- it answers, then does not hand it out
            X.refuse.take = 'rare'
            local c, why3 = CZ.craft(p, 10002, false, T.fixed(0.5))
            p:setLocalVar('[CZ]next', 0)
            X.refuse.take = nil
            local d, outcome = CZ.craft(p, 10002, false, T.fixed(0.5))
            return a, why, b, why2, c, why3, d, outcome, X.craft[4096], p:count(640)
        """)
        self.assertEqual(r, (False, "materials", False, "trove", False, "rare", True, "nq", 4, 0))

    def test_stock_counts_the_trove(self):
        r = self.run_("""
            X.install(); X.craft[640] = 36; X.craft[641] = 12; X.craft[4096] = 12
            local p = smith({ gil = 100000 })
            local a, why = CZ.stock(p, 10002, 12)
            X.craft[641] = 2
            local b = CZ.stock(p, 10002, 12)
            return a, why, b, p:count(641), p:count(640), p:count(4096)
        """)
        self.assertEqual(r, (False, "enough", True, 10, 0, 0))

    def test_what_the_window_is_told(self):
        r = self.run_("""
            local go = T.commands.craftzilla.onTrigger
            local p = smith({ gil = 1000 })
            go(p, 'trove', '10002'); local none = p:last()
            X.install(); X.craft[4096] = 7; X.row(640, 12); X.row(640, 2); X.row(4096 + R.HQ_CRYSTAL_STEP, 3); X.row(641, 1, { signed = true })
            go(p, 'trove', '10002'); local some = p:last()
            go(p, 'hello'); local hello = p:line('hello')
            go(p, 'trove', '9999999'); local bad = p:last()
            return none, some, hello, bad, 4096 + R.HQ_CRYSTAL_STEP
        """)
        self.assertEqual(r[:4], ("cz|trove|10002|-", "cz|trove|10002|640:14,4096:7,%d:3" % r[4], "cz|hello|1|1|600|3200|0|1|1|0|0,1,2,3|1000|30|1",
                                 "cz|stop|recipe"))

    def test_hq_crystal_in_the_trove_when_it_is_the_only_one(self):
        r = self.run_("""
            X.install()
            local p = smith(); p:give(640, 3); p:give(641, 1)
            local step = R.HQ_CRYSTAL_STEP
            X.craft[4096 + step] = 2
            local ok, outcome = CZ.craft(p, 10002, false, T.fixed(0.5))
            return ok, outcome, X.craft[4096 + step], p:count(649)
        """)
        self.assertEqual(r, (True, "nq", 1, 1))


class Copies(unittest.TestCase):
    def same(self, a, b):
        with open(a, "rb") as fa, open(b, "rb") as fb:
            self.assertEqual(hashlib.md5(fa.read().replace(b"\r\n", b"\n")).hexdigest(), hashlib.md5(fb.read().replace(b"\r\n", b"\n")).hexdigest(),
                             f"{a} and {b} differ")

    def test_addon(self):
        addon = os.path.join(KIT, "addons-src", "craftzilla")
        if not os.path.isdir(addon):
            self.skipTest("no add-on folder here")
        self.same(RULES, os.path.join(addon, "rules.lua"))
        self.same(DATA, os.path.join(addon, "data.lua"))

    def test_server(self):
        if not os.path.isdir(os.path.join(SERVER, "modules", "custom")):
            self.skipTest("no server folder here (set XIFO_SERVER)")
        self.same(RULES, os.path.join(SERVER, "modules", "custom", "lua", "craftzilla_rules.lua"))
        self.same(DATA, os.path.join(SERVER, "modules", "custom", "lua", "craftzilla_data.lua"))
        self.same(MODULE, os.path.join(SERVER, "modules", "custom", "late", "craftzilla.lua"))


if __name__ == "__main__":
    unittest.main(verbosity=1)
