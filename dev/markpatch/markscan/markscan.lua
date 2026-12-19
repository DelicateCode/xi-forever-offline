--[[
markscan 0.2  (XI: Forever Offline, DEV ONLY, 2026-12-18)  -- never shipped to players.

Why: the game picks the mark beside a name (bazaar, ?, mentor, our mode shields) in its own program code, and
FFXiMain.dll is packed on disk, so that code can only be read from the running game. This add-on saves a copy of
the running FFXiMain.dll and a short list of who is nearby with their name flags. It changes nothing in the game.

Use: log in to a character, then type   /addon load markscan
It runs once by itself. "/markscan" runs it again.
Files go to C:\FFXISOLO\dev\markpatch\out\ (ffximain.bin, info.txt, and since 0.2 font.txt: the name font as
the game holds it in memory).
]]

addon.name    = 'markscan';
addon.author  = 'XI: Forever Offline (dev)';
addon.version = '0.2';
addon.desc    = 'Dev only: saves a copy of the running game program so the name-mark code can be found.';
addon.link    = 'https://xiforever.com';

require('common');
local ffi = require('ffi');

local OUT = 'C:\\FFXISOLO\\dev\\markpatch\\out\\';

pcall(ffi.cdef, [[
typedef struct {
    uint32_t BaseAddress;
    uint32_t AllocationBase;
    uint32_t AllocationProtect;
    uint32_t RegionSize;
    uint32_t State;
    uint32_t Protect;
    uint32_t Type;
} MARKSCAN_MBI;
]]);
pcall(ffi.cdef, 'void* GetModuleHandleA(const char* name);');
pcall(ffi.cdef, 'uint32_t VirtualQuery(uint32_t addr, MARKSCAN_MBI* buf, uint32_t len);');

local MEM_COMMIT, PAGE_NOACCESS, PAGE_GUARD = 0x1000, 0x01, 0x100;

local function say(text)
    print('[markscan] ' .. text);
end

local function readable(mbi)
    if mbi.State ~= MEM_COMMIT then return false; end
    local p = mbi.Protect;
    if p == 0 or bit.band(p, PAGE_NOACCESS) ~= 0 or bit.band(p, PAGE_GUARD) ~= 0 then return false; end
    return true;
end

-- Bytes at addr, or nil when any part of the range is not readable.
local function safe_bytes(addr, size)
    local mbi = ffi.new('MARKSCAN_MBI');
    local at, stop = addr, addr + size;
    while at < stop do
        if ffi.C.VirtualQuery(at, mbi, ffi.sizeof(mbi)) == 0 or not readable(mbi) then return nil; end
        at = mbi.BaseAddress + mbi.RegionSize;
    end
    return ffi.string(ffi.cast('const char*', addr), size);
end

local function hex(bytes)
    local out = {};
    for i = 1, #bytes do out[#out + 1] = string.format('%02X', bytes:byte(i)); end
    return table.concat(out);
end

local function dump_module(lines)
    local handle = ffi.C.GetModuleHandleA('FFXiMain.dll');
    if handle == nil then
        say('FFXiMain.dll is not loaded. Log in to a character first.');
        return false;
    end
    local base = tonumber(ffi.cast('uintptr_t', handle));
    local file, err = io.open(OUT .. 'ffximain.bin', 'wb');
    if not file then
        say('Could not write to ' .. OUT .. ' (' .. tostring(err) .. ')');
        return false;
    end
    local mbi = ffi.new('MARKSCAN_MBI');
    local at, total, regions = base, 0, 0;
    lines[#lines + 1] = string.format('base=%08X', base);
    while true do
        if ffi.C.VirtualQuery(at, mbi, ffi.sizeof(mbi)) == 0 then break; end
        if mbi.AllocationBase ~= base then break; end
        local size = mbi.RegionSize;
        lines[#lines + 1] = string.format('region off=%08X size=%08X state=%X protect=%X', at - base, size, mbi.State, mbi.Protect);
        if readable(mbi) then
            file:write(ffi.string(ffi.cast('const char*', at), size));
        else
            file:write(string.rep('\0', size));
        end
        total = total + size;
        regions = regions + 1;
        at = at + size;
        if total > 0x10000000 then break; end   -- 256 MB: far more than the game program; stops a runaway
    end
    file:close();
    lines[#lines + 1] = string.format('size=%08X regions=%d', total, regions);
    say(string.format('Saved the game program: %.1f MB.', total / 1048576));
    return true;
end

local function try(fn)
    local ok, value = pcall(fn);
    if ok then return value; end
    return nil;
end

local function dump_entities(lines)
    local ent = try(function() return AshitaCore:GetMemoryManager():GetEntity(); end);
    if ent == nil then lines[#lines + 1] = 'entities: none'; return; end
    local party = try(function() return AshitaCore:GetMemoryManager():GetParty(); end);
    local me = party and try(function() return party:GetMemberTargetIndex(0); end) or nil;
    local target = try(function()
        local t = AshitaCore:GetMemoryManager():GetTarget();
        return t:GetTargetIndex(t:GetIsSubTargetActive());
    end);
    lines[#lines + 1] = string.format('me=%s target=%s', tostring(me), tostring(target));
    local count = 0;
    for index = 0, 0x8FF do
        local name = try(function() return ent:GetName(index); end);
        local f0 = try(function() return ent:GetRenderFlags0(index); end);
        local is_pc = index >= 0x400 and index < 0x700;
        if name ~= nil and name ~= '' and f0 ~= nil and f0 ~= 0 and (is_pc or index == target) then
            local row = { string.format('ent idx=%04X name=%s', index, name) };
            for n = 0, 4 do
                local v = try(function() return ent['GetRenderFlags' .. n](ent, index); end);
                row[#row + 1] = string.format('f%d=%s', n, v and string.format('%08X', v) or '?');
            end
            local sid = try(function() return ent:GetServerId(index); end);
            row[#row + 1] = 'sid=' .. tostring(sid);
            local raw = try(function() return ent:GetRawEntity(index); end);
            local addr = raw and try(function() return tonumber(ffi.cast('uintptr_t', raw)); end) or nil;
            if addr == nil and raw ~= nil then
                addr = try(function() return tonumber(ffi.cast('uintptr_t', ffi.cast('void*', raw))); end);
            end
            row[#row + 1] = 'raw=' .. (addr and string.format('%08X', addr) or ('?' .. type(raw)));
            lines[#lines + 1] = table.concat(row, ' ');
            if addr ~= nil and addr > 0x10000 and count < 24 then
                local bytes = safe_bytes(addr, 0x400);
                if bytes then lines[#lines + 1] = 'bytes ' .. string.format('%04X', index) .. ' ' .. hex(bytes); end
            end
            count = count + 1;
        end
    end
    lines[#lines + 1] = 'entities listed=' .. count;
end

-- 0.2: the name font as the game holds it in memory (which letters exist, and what each one draws).
-- The font list is found by pattern; entry 0 is "font fontshp". Follows pointers three levels deep, each object once.
local FONT_PATTERN = '8B44240485C07C0D83F8127D088B0485';

local function u32(bytes, at)
    local a, b, c, d = bytes:byte(at + 1, at + 4);
    return a + b * 256 + c * 65536 + d * 16777216;
end

local function dump_font(lines)
    local hit = ashita.memory.find('FFXiMain.dll', 0, FONT_PATTERN, 0x10, 0);
    if hit == nil or hit == 0 then lines[#lines + 1] = 'font: pattern not found'; return false; end
    local list = ashita.memory.read_uint32(hit);
    local image = tonumber(ffi.cast('uintptr_t', ffi.C.GetModuleHandleA('FFXiMain.dll')));
    lines[#lines + 1] = string.format('fontlist=%08X image=%08X', list, image);
    local slots = safe_bytes(list, 0x48);
    if slots == nil then lines[#lines + 1] = 'font: list not readable'; return false; end
    lines[#lines + 1] = 'slots ' .. hex(slots);
    local seen, count = {}, 0;
    local function object(addr, size, label, depth)
        if addr < 0x10000 or seen[addr] or count >= 6000 then return; end
        if addr >= image and addr < image + 0xC17000 then return; end      -- the game program itself: not data we need
        local bytes = safe_bytes(addr, size);
        if bytes == nil then return; end
        seen[addr] = true;
        count = count + 1;
        lines[#lines + 1] = string.format('obj %s %08X %s', label, addr, hex(bytes));
        if depth <= 0 then return; end
        for at = 0, size - 4, 4 do
            object(u32(bytes, at), 0x80, label .. '.' .. string.format('%X', at), depth - 1);
        end
    end
    local res = u32(slots, 0);
    local head = safe_bytes(res, 0x80);
    if head == nil then lines[#lines + 1] = 'font: entry 0 not readable'; return false; end
    seen[res] = true;
    lines[#lines + 1] = string.format('res %08X %s', res, hex(head));
    local array = u32(head, 0);
    for index = 0, 0xDF do
        local cell = safe_bytes(array + index * 4, 4);
        if cell == nil then lines[#lines + 1] = string.format('array ends at %X', index); break; end
        local shape = u32(cell, 0);
        lines[#lines + 1] = string.format('code %02X shape %08X', index + 0x20, shape);
        object(shape, 0x40, string.format('c%02X', index + 0x20), 3);
    end
    -- the other pointers in the font object (texture list and the like)
    for at = 4, 0x7C, 4 do
        object(u32(head, at), 0x80, string.format('res.%X', at), 2);
    end
    lines[#lines + 1] = 'objects=' .. count;
    return true;
end

local function run_font()
    local lines = { 'markscan 0.2 font ' .. os.date('%Y-%m-%d %H:%M:%S') };
    local ok, err = pcall(dump_font, lines);
    if not ok then lines[#lines + 1] = 'font error: ' .. tostring(err); end
    local file = io.open(OUT .. 'font.txt', 'w');
    if file then
        file:write(table.concat(lines, '\n') .. '\n');
        file:close();
        say(string.format('Saved the name font (%d lines).', #lines));
    end
end

local function run()
    local lines = { 'markscan 0.1 ' .. os.date('%Y-%m-%d %H:%M:%S') };
    local ok, err = pcall(dump_module, lines);
    if not ok then lines[#lines + 1] = 'module error: ' .. tostring(err); say('Saving the game program failed: ' .. tostring(err)); end
    ok, err = pcall(dump_entities, lines);
    if not ok then lines[#lines + 1] = 'entity error: ' .. tostring(err); end
    local file = io.open(OUT .. 'info.txt', 'w');
    if file then
        file:write(table.concat(lines, '\n') .. '\n');
        file:close();
        say('Done. Files are in ' .. OUT);
    end
    run_font();
end

ashita.events.register('load', 'markscan_load', function()
    run();
end);

ashita.events.register('command', 'markscan_command', function(e)
    local args = e.command:args();
    if #args == 0 or args[1]:lower() ~= '/markscan' then return; end
    e.blocked = true;
    run();
end);
