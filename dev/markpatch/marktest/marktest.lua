--[[
marktest 0.2  (XI: Forever Offline, DEV ONLY, 2026-12-18)  -- never shipped to players.

A proof that the game itself can draw a mark we ask for, with no server flag behind it.

How the game does it: the marks beside a name are letters of the name font (codes 0x8E and up; the font table
"fontshp" in the game files says which cell of the icon sheet each code shows). One routine in FFXiMain.dll picks
the code for a character from its name flags. The game asks that routine for two marks per name; the second is
always empty. This add-on puts five bytes at the start of that routine that jump to a few instructions of its own:
"if this add-on listed a mark for this character, return it", otherwise the game's own routine runs unchanged.
Unloading the add-on puts the five bytes back.

  /marktest <mark>           your own character shows the mark
  /marktest target <mark>    your current target shows the mark (until you change area)
  /marktest slot 0|1         1 (default): beside the game's own mark; 0: instead of it
  /marktest off              no marks from this add-on
  <mark>: steel, era, perma, random, iron, question, silver, bazaar, or a code 8E..AC
  0.2, once the launcher has added the marks' own letters to the game files (22 of them, B2..C7):
  iron2, steel2, silver2, random2, perma2, era2 (the six shields in their own cells), eraplus, or a code B2..C7.
  The add-on reads how many letters the name font has in the game's memory and only allows letters that exist.

Checked before it touches anything: the routine is found by its pattern and its first five bytes are the expected
ones. If not (a new game version), nothing is changed.
]]

addon.name    = 'marktest';
addon.author  = 'XI: Forever Offline (dev)';
addon.version = '0.2';
addon.desc    = 'Dev only: has the game draw a chosen mark beside a name.';
addon.link    = 'https://xiforever.com';

require('common');
local ffi = require('ffi');

pcall(ffi.cdef, 'void* VirtualAlloc(void* addr, uint32_t size, uint32_t kind, uint32_t protect);');
pcall(ffi.cdef, 'int VirtualProtect(void* addr, uint32_t size, uint32_t protect, uint32_t* old);');

local PATTERN  = '8B4424045685C00F85????????8BB124010000F7C600000004';
local ORIGINAL = { 0x8B, 0x44, 0x24, 0x04, 0x56 };   -- mov eax,[esp+4] / push esi
local TABLE_AT, TABLE_SIZE = 0x100, 0x900;            -- one byte per entity index
local NAMES = { steel = 0x8E, era = 0x8F, perma = 0x90, random = 0x91, iron = 0x93, question = 0xA1, silver = 0xA2, bazaar = 0x9C,
                iron2 = 0xB2, steel2 = 0xB3, silver2 = 0xB4, random2 = 0xB5, perma2 = 0xB6, era2 = 0xB7, eraplus = 0xB8 };
local LOW, HIGH = 0x8E, 0xAC;                         -- codes the game's own font table is sure to have
local FONT_PATTERN = '8B44240485C07C0D83F8127D088B0485';   -- the routine that hands out the fonts; entry 0 is the name font
local STOCK, OWN = 0x92, 22;                          -- the game's own letters (20..B1), and the launcher's added ones (B2..C7)

local state = { picker = 0, cave = 0, hooked = false, slot = 1, mine = 0, my_index = nil, high = HIGH };

local function say(text)
    print('[marktest] ' .. text);
end

--BUILD-BEGIN
local function le32(value)
    value = value % 4294967296;
    local b0 = value % 256; value = (value - b0) / 256;
    local b1 = value % 256; value = (value - b1) / 256;
    local b2 = value % 256; value = (value - b2) / 256;
    return string.char(b0, b1, b2, value % 256);
end

-- The instructions at the cave, and the five bytes that jump to it.
local function build(cave, picker, slot)
    local code = string.char(
        0x8B, 0x44, 0x24, 0x04,             -- mov eax,[esp+4]        which of the two marks is asked for
        0x83, 0xF8, slot,                   -- cmp eax,slot
        0x75, 0x18,                         -- jne original
        0x8B, 0x41, 0x74,                   -- mov eax,[ecx+0x74]     the character's index
        0x3D, 0x00, 0x09, 0x00, 0x00,       -- cmp eax,0x900
        0x73, 0x0E,                         -- jae original
        0x0F, 0xB6, 0x80) .. le32(cave + 0x100) ..   -- movzx eax,byte [eax+table]
        string.char(
        0x84, 0xC0,                         -- test al,al
        0x74, 0x03,                         -- je original
        0xC2, 0x08, 0x00,                   -- ret 8                  our mark
        0x8B, 0x44, 0x24, 0x04,             -- original: the two instructions the jump replaced
        0x56,
        0xE9) .. le32((picker + 5) - (cave + 43));   -- jmp back into the game's routine
    local hook = string.char(0xE9) .. le32(cave - (picker + 5));
    return code, hook;
end
--BUILD-END

local function table_ptr()
    return ffi.cast('uint8_t*', state.cave + TABLE_AT);
end

local function write_code(address, bytes)
    local old = ffi.new('uint32_t[1]');
    ffi.C.VirtualProtect(ffi.cast('void*', address), #bytes, 0x40, old);
    ffi.copy(ffi.cast('uint8_t*', address), bytes, #bytes);
    ffi.C.VirtualProtect(ffi.cast('void*', address), #bytes, old[0], old);
end

-- How many letters the name font has in the game's memory, or 0 when it can't be read.
local function font_letters()
    local hit = ashita.memory.find('FFXiMain.dll', 0, FONT_PATTERN, 0x10, 0);
    if hit == nil or hit == 0 then return 0; end
    local list = ashita.memory.read_uint32(hit);
    if list == nil or list == 0 then return 0; end
    local font = ashita.memory.read_uint32(list);
    if font == nil or font == 0 then return 0; end
    if ashita.memory.read_uint32(font + 4) ~= 0x746E6F66 then return 0; end     -- its name starts "font"
    return ashita.memory.read_uint32(font + 0x1C);
end

local function install()
    local picker = ashita.memory.find('FFXiMain.dll', 0, PATTERN, 0, 0);
    if picker == nil or picker == 0 then
        say('The mark routine was not found (new game version?). Nothing was changed.');
        return;
    end
    for i = 1, #ORIGINAL do
        if ashita.memory.read_uint8(picker + i - 1) ~= ORIGINAL[i] then
            say('The mark routine does not start as expected. Nothing was changed.');
            return;
        end
    end
    local memory = ffi.C.VirtualAlloc(nil, 0x2000, 0x3000, 0x40);
    if memory == nil then
        say('Could not get memory for the patch. Nothing was changed.');
        return;
    end
    state.picker = picker;
    state.cave = tonumber(ffi.cast('uintptr_t', memory));
    local code, hook = build(state.cave, picker, state.slot);
    ffi.copy(ffi.cast('uint8_t*', state.cave), code, #code);
    write_code(picker, hook);
    state.hooked = true;
    local ok, letters = pcall(font_letters);
    letters = ok and letters or 0;
    if letters == STOCK + OWN then
        state.high = 0x20 + letters - 1;
        say(string.format('Ready (routine at %08X). The name font has the %d added letters: try /marktest target silver2', picker, OWN));
    else
        say(string.format('Ready (routine at %08X). The name font has %d letters (the game\'s own): try /marktest silver', picker, letters));
    end
end

local function uninstall()
    if not state.hooked then return; end
    local bytes = '';
    for i = 1, #ORIGINAL do bytes = bytes .. string.char(ORIGINAL[i]); end
    write_code(state.picker, bytes);
    state.hooked = false;
end

local function clear()
    if state.cave ~= 0 then ffi.fill(table_ptr(), TABLE_SIZE, 0); end
    state.my_index = nil;
end

local function mark_of(word)
    if word == nil then return nil; end
    local code = NAMES[word:lower()] or tonumber(word, 16);
    if code == nil or code < LOW or code > state.high then return nil; end
    return code;
end

local function my_index()
    local ok, index = pcall(function() return AshitaCore:GetMemoryManager():GetParty():GetMemberTargetIndex(0); end);
    if ok and index ~= nil and index > 0 and index < TABLE_SIZE then return index; end
    return nil;
end

ashita.events.register('load', 'marktest_load', function()
    local ok, err = pcall(install);
    if not ok then say('Could not start: ' .. tostring(err)); end
end);

ashita.events.register('unload', 'marktest_unload', function()
    pcall(uninstall);
end);

-- A new area hands out the indexes again, so the list starts over; your own mark follows you.
ashita.events.register('packet_in', 'marktest_packet_in', function(e)
    if e.id == 0x00A and state.hooked then clear(); end
end);

ashita.events.register('d3d_present', 'marktest_present', function()
    if not state.hooked or state.mine == 0 then return; end
    local index = my_index();
    if index ~= state.my_index then
        if state.my_index ~= nil then table_ptr()[state.my_index] = 0; end
        state.my_index = index;
    end
    if index ~= nil then table_ptr()[index] = state.mine; end
end);

ashita.events.register('command', 'marktest_command', function(e)
    local args = e.command:args();
    if #args == 0 or args[1]:lower() ~= '/marktest' then return; end
    e.blocked = true;
    if not state.hooked then say('Not running (see the message when it loaded).'); return; end
    local word = args[2] and args[2]:lower() or '';
    if word == 'off' then
        state.mine = 0;
        clear();
        say('No marks.');
    elseif word == 'slot' then
        local slot = tonumber(args[3] or '');
        if slot ~= 0 and slot ~= 1 then say('/marktest slot 0   or   /marktest slot 1'); return; end
        state.slot = slot;
        ffi.cast('uint8_t*', state.cave)[6] = slot;
        say(slot == 1 and 'The mark shows beside the game\'s own mark.' or 'The mark shows instead of the game\'s own mark.');
    elseif word == 'target' then
        local code = mark_of(args[3]);
        if code == nil then say('Which mark? steel, era, perma, random, iron, question, silver, bazaar, or 8E..AC'); return; end
        local ok, index = pcall(function()
            local target = AshitaCore:GetMemoryManager():GetTarget();
            return target:GetTargetIndex(target:GetIsSubTargetActive());
        end);
        if not ok or index == nil or index <= 0 or index >= TABLE_SIZE then say('Target someone first.'); return; end
        table_ptr()[index] = code;
        say(string.format('Target shows mark %02X.', code));
    else
        local code = mark_of(args[2]);
        if code == nil then say('Which mark? steel, era, perma, random, iron, question, silver, bazaar, or 8E..AC'); return; end
        state.mine = code;
        say(string.format('You show mark %02X.', code));
    end
end);
