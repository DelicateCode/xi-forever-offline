"""hcicons 1.9, the shields as letters of their own: the add-on's logic on a stand-in for Ashita and the game's memory.

    python test_hcicons_letters.py [kit folder]        needs lupa (pip install lupa)

What it cannot check: the machine instructions themselves (those were run in an x86 emulator against the game's code
when they were written, 2026-12-18) and the real Ashita functions.
"""
import os
import sys

from lupa import LuaRuntime

KIT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SOURCE = open(os.path.join(KIT, "addons-src", "hcicons", "hcicons.lua"), encoding="utf-8").read()
passed = 0


def check(cond, msg):
    global passed
    if not cond:
        raise SystemExit("FAIL: " + msg)
    passed += 1
    print("ok  " + msg)


STAND_IN = r'''
local W = { mem = {}, handlers = {}, said = {}, sent = {}, names = {}, shown = {}, letters = 168, clock = 100, font = true,
            picker_bytes = { 0x8B, 0x44, 0x24, 0x04, 0x56 } }
local FONTS, FONT, PICKER, PLATE, CAVE = 0x4764008, 0x243A2898, 0x41975F0, 0x419798F, 0x20000000
local function put32(at, v) for i = 0, 3 do W.mem[at + i] = v % 256; v = (v - v % 256) / 256 end end
local function get32(at) local v = 0; for i = 3, 0, -1 do v = v * 256 + (W.mem[at + i] or 0) end; return v end
function W.setup()
    put32(0x42CA300, FONTS); put32(FONTS, W.font and FONT or 0); put32(FONT + 4, 0x746E6F66); put32(FONT + 0x1C, W.letters)
    for i, b in ipairs(W.picker_bytes) do W.mem[PICKER + i - 1] = b end
end
local function pointer(at)
    return setmetatable({ at = at }, { __index = function(_, i) return W.mem[at + i] or 0 end,
                                       __newindex = function(_, i, v) W.mem[at + i] = v end })
end
local ffi = { C = { D3DTS_VIEW = 0, D3DTS_PROJECTION = 0 } }
function ffi.cdef() end
function ffi.new() return { [0] = 0 } end
function ffi.cast(kind, v)
    if type(v) == 'table' and v.at then v = v.at end
    if kind == 'uint8_t*' then return pointer(v) end
    return v
end
function ffi.copy(to, bytes, n) for i = 1, n do W.mem[to.at + i - 1] = bytes:byte(i) end end
function ffi.fill(to, n, v) for i = 0, n - 1 do W.mem[to.at + i] = v end end
function ffi.C.VirtualAlloc() W.allocs = (W.allocs or 0) + 1; return CAVE end
function ffi.C.VirtualProtect() return 1 end
package.preload['ffi'] = function() return ffi end
package.preload['common'] = function() return true end
package.preload['imgui'] = function() error('none') end
package.preload['d3d8'] = function() error('none') end
getmetatable('').__index.args = function(text) local out = {}; for word in text:gmatch('%S+') do out[#out + 1] = word end; return out end
os.clock = function() return W.clock end
print = function(text) W.said[#W.said + 1] = (tostring(text):gsub('[^\32-\126]', '')) end
addon = { path = '.' }
ashita = { events = { register = function(event, _, fn) W.handlers[event] = fn end }, fs = { create_directory = function() end },
           memory = { read_uint32 = get32, read_uint8 = function(at) return W.mem[at] or 0 end,
                      find = function(_, _, pattern, offset)
                          if pattern:sub(1, 16) == '8B44240485C07C0D' then return 0x42CA2F0 + offset end
                          if pattern:sub(1, 10) == '8B44240456' then
                              for i, b in ipairs({ 0x8B, 0x44, 0x24, 0x04, 0x56 }) do if W.mem[PICKER + i - 1] ~= b then return 0 end end
                              return PICKER + offset
                          end
                          if pattern:sub(1, 8) == '8A443410' then return PLATE - 13 + offset end
                          return 0
                      end } }
local entity = { GetName = function(_, i) return W.names[i] or '' end, GetRenderFlags0 = function(_, i) return W.shown[i] and 0x200 or 0 end }
local party = { GetMemberIsActive = function() return 0 end }
local manager = { GetEntity = function() return entity end, GetParty = function() return party end }
AshitaCore = { GetMemoryManager = function() return manager end, GetInstallPath = function() return '.' end,
               GetChatManager = function() return { QueueCommand = function(_, _, text) W.sent[#W.sent + 1] = text end } end }
function W.fire(event, e) return W.handlers[event](e) end
function W.frame(n) for _ = 1, n or 1 do W.clock = W.clock + 0.02; W.handlers.d3d_present() end end
function W.line(text) local e = { message = text }; W.handlers.text_in(e); return e.blocked end
function W.command(text) W.handlers.command({ command = text }) end
function W.list(i) return W.mem[CAVE + 0x100 + i] or 0 end
function W.byte(at) return W.mem[at] or 0 end
function W.char(i, name) W.names[i] = name; W.shown[i] = name ~= nil end
W.PICKER, W.CAVE = PICKER, CAVE
return W
'''


def world(**settings):
    lua = LuaRuntime(unpack_returned_tuples=True)
    w = lua.execute(STAND_IN)
    for key, value in settings.items():
        w[key] = lua.table_from(value) if isinstance(value, list) else value
    w.setup()
    lua.execute(SOURCE)
    w.fire("load")
    return w


def hooked(w):
    return w.byte(w.PICKER) == 0xE9


w = world()
w.char(0x400, "Yurami")
w.char(0x401, "Bob")
w.char(0x402, "Carol")
w.frame(30)
check(not hooked(w) and (w.allocs or 0) == 0, "before the server says anything the game's routine is left alone")
check(w.line("[HC-ICONS] !Yurami=4,Bob=1") is True, "the server's list is hidden from the chat log")
w.frame(30)
check(not hooked(w), "a server that still lends the game's marks: the routine is left alone")
w.line("[HC-ICONS] !~own~Yurami=5,Bob=1,Dave=6")
w.frame(1)
check(hooked(w) and w.allocs == 1, "a server that leaves the game's marks alone: the routine is patched, once")
check((w.list(0x400), w.list(0x401), w.list(0x402)) == (0xB6, 0xB2, 0),
      "Randomized permadeath shows its own letter, Iron its own, a regular character none")
jump = sum(w.byte(w.PICKER + 1 + i) << (8 * i) for i in range(4))
check((w.PICKER + 5 + jump) & 0xFFFFFFFF == w.CAVE and w.byte(w.CAVE) == 0x8B and w.byte(w.CAVE + 0x5D) == 0xE9,
      "the five bytes jump to the add-on's instructions")
w.char(0x403, "Dave")
w.frame(10)
check(w.list(0x403) == 0xB7, "someone coming into view has their shield within ten frames (Era)")
w.line("[HC-ICONS] Carol=3")
w.frame(1)
check(w.list(0x402) == 0xB4, "a character the server names later gets their shield at the next frame (Silver)")
w.char(0x401, None)
w.frame(10)
check(w.list(0x401) == 0, "a character who left loses the mark")
w.fire("packet_in", {"id": 0x00A})
w.frame(10)
check(w.list(0x400) == 0xB6, "in a new area your shield stays until the new list arrives")
w.line("[HC-ICONS] !~own~Yurami=5")
w.frame(1)
check((w.list(0x400), w.list(0x402), w.list(0x403)) == (0xB6, 0, 0), "the new area's list replaces the old one")
w.command("/hcicons")
w.frame(1)
check(w.list(0x400) == 0 and hooked(w), "/hcicons (off) clears the marks")
w.command("/hcicons")
w.frame(1)
check(w.list(0x400) == 0xB6, "/hcicons (on) brings them back")
w.command("/hcicons marks")
check("letters of their own" in w.said[len(w.said)], "/hcicons marks says the game draws them")
w.fire("unload")
check([w.byte(w.PICKER + i) for i in range(5)] == [0x8B, 0x44, 0x24, 0x04, 0x56], "unloading puts the game's five bytes back")

w = world(letters=146)
w.char(0x400, "Yurami")
w.line("[HC-ICONS] !~own~Yurami=1")
w.frame(200)
check(not hooked(w) and (w.allocs or 0) == 0 and sum("146 letters" in text for text in w.said.values()) == 1,
      "a game without the added letters is not patched, and the reason is said once")

# (2026-12-19, hcicons 1.9.1) the count is two bytes; the two beside it were 0xFFFF on Hurami's PC, and 1.9 read all four
w = world(letters=0xFFFF00A8)
w.char(0x400, "Yurami")
w.line("[HC-ICONS] !~own~Yurami=1")
w.frame(200)
check(hooked(w) and w.list(0x400) == 0xB2 and len(w.said) == 0,
      "168 letters with other bytes beside the count (4294901928 read as four bytes): the patch goes in, nothing is said")

w = world(letters=0xFFFF0092)
w.char(0x400, "Yurami")
w.line("[HC-ICONS] !~own~Yurami=1")
w.frame(200)
check(not hooked(w) and sum("146 letters" in text for text in w.said.values()) == 1,
      "146 letters with other bytes beside the count: not patched, and the message gives the real number")

w = world(font=False)
w.char(0x400, "Yurami")
w.line("[HC-ICONS] !~own~Yurami=1")
w.frame(50)
check(not hooked(w) and len(w.said) == 0, "while the game has not loaded its font yet nothing happens and nothing is said")
w.font = True
w.setup()
w.frame(200)
check(hooked(w) and w.list(0x400) == 0xB2, "once the font is there the patch goes in")

w = world(picker_bytes=[0xE9, 0, 0, 0, 0])
w.char(0x400, "Yurami")
w.line("[HC-ICONS] !~own~Yurami=1")
w.frame(200)
check(w.byte(w.PICKER) == 0xE9 and w.byte(w.PICKER + 1) == 0 and (w.allocs or 0) == 0,
      "a routine that does not start as expected (another patch on it) is left alone")

w = world()
w.char(0x400, "Yurami")
w.line("[HC-ICONS] !Yurami=4")
w.command("/hcicons marks force")
w.frame(1)
check(hooked(w) and w.list(0x400) == 0xB5, "/hcicons marks force: letters of their own on an old server, for testing")
print("%d checks passed" % passed)
