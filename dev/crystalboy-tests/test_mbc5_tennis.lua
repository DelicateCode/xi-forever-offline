-- Run from the kit with LuaJIT, no Ashita session or saved data needed:
--   luajit dev/crystalboy-tests/test_mbc5_tennis.lua ["path/to/Moogle Tennis.gbc"]
local kit = arg[0]:match("^(.*)[/\\]dev[/\\]") or "."
local base = kit .. "/crystalboy-lua/"
package.path = base .. "?.lua;" .. base .. "?/init.lua;" .. package.path

local Header = require("gameboy/rom_header")
local Mbc5 = require("gameboy/mbc/mbc5")

-- Exercise the header parser and actual mapper together with a sparse
-- cartridge. A write to $3000 must have no effect below the 8 MiB size.
local function cart(size_code)
    local data = {}
    for i = 0x134, 0x14B do data[i] = 0 end
    data[0x143], data[0x147], data[0x148], data[0x149] = 0xC0, 0x1B, size_code, 2
    local m = Mbc5.new()
    m.header = Header.parse_cartridge_header(data)
    m:reset()
    return m
end

for code = 0, 8 do
    local m = cart(code)
    assert(m.header.rom_size == 32768 * 2^code, "wrong ROM size for code " .. code)
    m[0x3000] = 1
    assert(m.rom_bank == (code == 8 and 257 or 1))
end

local m = cart(8)
for bank = 0, 511 do
    local offset = bank * 0x4000
    m.raw_data[offset] = bank % 256
    m.raw_data[offset + 0x3FFF] = math.floor(bank / 256)
end
for bank = 511, 0, -1 do
    m[0x3000] = math.floor(bank / 256)
    m[0x2000] = bank % 256
    assert(m[0] == 0 and m[0x4000] + 256 * m[0x7FFF] == bank)
end
m[0x2000], m[0x3000] = 255, 1
local state = m:save_state()
m:reset()
assert(m.rom_bank == 1)
m:load_state(state)
assert(m.rom_bank == 511)
print("PASS MBC5 size codes 0 through 8, all 512 banks, reset and state restore")

-- Boot the shipped cartridge with a fresh, in-memory save. Only joypad
-- presses drive the game. The read-only checks use Moogle Tennis v11 WRAM.
local file = assert(io.open(arg[1] or kit .. "/crystalboy-games/Moogle Tennis.gbc", "rb"))
local bytes = file:read("*a")
file:close()
assert(#bytes == 8 * 1024 * 1024 and bytes:sub(0x135, 0x141) == "MOOGLE TENNIS")
local gb = require("gameboy/init").new({})
if jit then
    jit.off(gb.run_until_vblank)
    jit.off(gb.run_until_hblank)
end
gb.cartridge.load(bytes, #bytes)
gb:reset()
local h = gb.cartridge.header
assert(h.title == "MOOGLE TENNIS" and h.manufacturer == "" and h.mbc_name == "MBC5+RAM+BATTERY")
assert(h.color and h.mbc_type == 0x1B and h.rom_size == #bytes and h.ram_size == 8192)

local function frames(n)
    for _ = 1, n do gb:run_until_vblank() end
end
local function press(key)
    gb.input.keys[key] = 1
    gb.input.update()
    frames(2)
    gb.input.keys[key] = 0
    gb.input.update()
    frames(7)
end

local ram = gb.memory
local mode, scene, hero, picker, ball_y = 0xC100, 0xC107, 0xC212, 0xC213, 0xC1D2
frames(15)
assert(ram[scene] == 2 and ram[mode] == 0, "title")
press("Right")
press("A")
assert(ram[mode] == 9, "character select")
press("Down")
for _ = 1, 3 do press("Right") end
assert(ram[picker] == 7, "Sol selected")
press("A")
assert(ram[hero] == 7 and ram[scene] == 4 and ram[mode] == 2, "West Ronfaure")
press("A")
local old_y = ram[ball_y]
frames(10)
assert(ram[mode] == 3 and ram[ball_y] < old_y, "serve in flight")
for _ = 1, 240 do
    if ram[mode] == 4 then break end
    frames(1)
end
assert(ram[mode] == 4 and ram[0xC1B2] + ram[0xC1B3] == 1, "first point")
print("PASS Moogle Tennis boots, selects Sol, serves and scores a point")
