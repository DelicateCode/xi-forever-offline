-----------------------------------
-- host.lua: what the Gambits add-on expects from the game client, outside the game (XI: Forever Offline, XIFO app).
--
-- The add-on's own files (Gambits.lua, squad_editor.lua, transport.lua, share_code.lua, xifo_ui.lua and its data
-- files) are loaded unchanged. This file gives them the few things Ashita gives them in game:
--   addon, ashita.events / ashita.time / ashita.fs, AshitaCore (chat manager, packet manager, install path),
--   require('imgui') (xgui.lua), require('settings'), and io / os calls that read and write the add-on's own
--   settings and draft files (kept by the page, per character).
-- The page calls:
--   xifo_put(path, text)        a file of the add-on, or one of its saved files, before the start
--   xifo_start(setup)           loads the add-on and fires its 'load' event
--   xifo_frame(...)             one frame: the server's lines in, the pointer in; the drawing list and lines out
-- Nothing here knows anything about Rule Sets: that is all the add-on's.
-----------------------------------
local VFS = {}          -- path -> text (the add-on's files under addon/, its saved files under xifo/)
local OUT = {}          -- lines for the page, added during a frame
local NOW = 0           -- ms, given by the page
local handlers = {}     -- [event] = { fn, ... }
local realIo, realOs = io, os

local function norm(path)
    return (string.gsub(tostring(path or ''), '\\', '/'))
end

local ESC = { ['\\'] = '\\\\', ['\n'] = '\\n', ['\t'] = '\\t', ['\r'] = '\\r' }
local function esc(text)
    return (string.gsub(tostring(text or ''), '[\\\n\t\r]', ESC))
end

local function out(...)
    OUT[#OUT + 1] = table.concat({ ... }, '\t')
end

local function saved(path)
    return string.sub(path, 1, 5) == 'xifo/'
end

-- ---------------------------------------------------------------- files
local File = {}
File.__index = File

function File:read(what)
    if self.closed or self.mode ~= 'r' then
        return nil
    end

    what = what or '*l'
    local text = self.text
    if what == '*a' or what == '*all' or what == 'a' then
        local rest = string.sub(text, self.at)
        self.at = #text + 1
        return rest
    elseif type(what) == 'number' then
        if self.at > #text then
            return nil
        end

        local part = string.sub(text, self.at, self.at + what - 1)
        self.at = self.at + what
        return part
    end

    if self.at > #text then
        return nil
    end

    local stop = string.find(text, '\n', self.at, true)
    local line = string.sub(text, self.at, (stop or #text + 1) - 1)
    self.at = (stop or #text) + 1
    return (string.gsub(line, '\r$', ''))
end

function File:lines()
    return function()
        return self:read('*l')
    end
end

function File:write(...)
    if self.closed or self.mode == 'r' then
        return nil, 'not open for writing'
    end

    for _, part in ipairs({ ... }) do
        self.parts[#self.parts + 1] = tostring(part)
    end

    return self
end

function File:flush() end
function File:seek() return 0 end
function File:setvbuf() end

function File:close()
    if self.closed then
        return
    end

    self.closed = true
    if self.mode ~= 'r' then
        local text = (self.mode == 'a' and (VFS[self.path] or '') or '') .. table.concat(self.parts)
        VFS[self.path] = text
        if saved(self.path) then
            out('P', esc(self.path), esc(text))
        end
    end

    return true
end

local vio = {}
function vio.open(path, mode)
    path = norm(path)
    local m = string.sub(mode or 'r', 1, 1)
    if m == 'r' then
        if VFS[path] == nil then
            return nil, path .. ': No such file or directory', 2
        end

        return setmetatable({ path = path, mode = 'r', text = VFS[path], at = 1 }, File)
    end

    return setmetatable({ path = path, mode = m, parts = {} }, File)
end

function vio.lines(path)
    local f = assert(vio.open(path, 'r'))
    return f:lines()
end

vio.write = function() end
vio.read = function() return nil end
vio.stdout = { write = function() end, flush = function() end }
vio.stderr = vio.stdout
vio.type = function(f)
    return getmetatable(f) == File and (f.closed and 'closed file' or 'file') or nil
end

local vos = {}
for k, v in pairs(realOs) do
    vos[k] = v
end

function vos.remove(path)
    path = norm(path)
    if VFS[path] == nil then
        return nil, path .. ': No such file or directory'
    end

    VFS[path] = nil
    if saved(path) then
        out('X', esc(path))
    end

    return true
end

function vos.rename(from, to)
    from, to = norm(from), norm(to)
    if VFS[from] == nil then
        return nil, from .. ': No such file or directory'
    end

    VFS[to], VFS[from] = VFS[from], nil
    if saved(to) then
        out('P', esc(to), esc(VFS[to]))
    end

    if saved(from) then
        out('X', esc(from))
    end

    return true
end

function vos.clock()
    return NOW / 1000
end

function vos.time(t)
    if t ~= nil then
        return realOs.time(t)
    end

    return math.floor((XIFO_EPOCH or 0) + NOW / 1000)
end

vos.exit = function() end
vos.execute = function() return nil end
vos.getenv = function() return nil end
vos.tmpname = function() return 'xifo/tmp' end

io, os = vio, vos

local function loadText(path)
    path = norm(path)
    local text = VFS[path]
    if text == nil then
        return nil, 'cannot open ' .. path
    end

    return loadstring(text, '@' .. path)
end

function loadfile(path)
    return loadText(path)
end

function dofile(path)
    local fn, err = loadText(path)
    if not fn then
        error(err, 2)
    end

    return fn()
end

-- require: the add-on's own files first
table.insert(package.loaders, 1, function(name)
    local path = 'addon/' .. string.gsub(name, '%.', '/') .. '.lua'
    if VFS[path] ~= nil then
        local fn, err = loadstring(VFS[path], '@' .. path)
        if not fn then
            error(err, 0)
        end

        return fn
    end

    return '\n\tno file ' .. path .. ' (page)'
end)

-- ---------------------------------------------------------------- a plain serializer for the settings file
local function lit(v, indent)
    local kind = type(v)
    if kind == 'string' then
        return string.format('%q', v)
    elseif kind == 'number' or kind == 'boolean' then
        return tostring(v)
    elseif kind ~= 'table' then
        return 'nil'
    end

    local keys = {}
    for k in pairs(v) do
        if type(k) == 'string' or type(k) == 'number' then
            keys[#keys + 1] = k
        end
    end

    table.sort(keys, function(a, b) return tostring(a) < tostring(b) end)
    local parts = {}
    for _, k in ipairs(keys) do
        local key = type(k) == 'number' and ('[' .. k .. ']') or ('[' .. string.format('%q', k) .. ']')
        parts[#parts + 1] = indent .. '    ' .. key .. ' = ' .. lit(v[k], indent .. '    ')
    end

    return '{\n' .. table.concat(parts, ',\n') .. '\n' .. indent .. '}'
end

-- ---------------------------------------------------------------- what Ashita gives an add-on
local SETTINGS = 'xifo/config/addons/GambitsV2/settings.lua'
local settingsTable

package.preload['settings'] = function()
    local lib = {}
    function lib.load(defaults)
        local s = {}
        for k, v in pairs(defaults or {}) do
            s[k] = v
        end

        local fn = loadText(SETTINGS)
        local ok, old = pcall(function() return fn and fn() end)
        if ok and type(old) == 'table' then
            for k, v in pairs(old) do
                s[k] = v
            end
        end

        settingsTable = s
        return s
    end

    function lib.save()
        if settingsTable then
            local f = vio.open(SETTINGS, 'w')
            f:write('return ' .. lit(settingsTable, '') .. '\n')
            f:close()
        end
    end

    function lib.register() end
    return lib
end

package.preload['common'] = function()
    return {}
end

package.preload['imgui'] = function()
    return require('xgui')
end

addon = { name = '', author = '', version = '', desc = '', link = '', path = 'addon/' }

ashita = {
    events = {
        register = function(event, name, fn)
            handlers[event] = handlers[event] or {}
            handlers[event][#handlers[event] + 1] = fn
        end,
        unregister = function() end,
    },
    time = {
        get_tick64 = function()
            return NOW
        end,
    },
    fs = {
        create_directory = function() return true end,
        exists = function(path) return VFS[norm(path)] ~= nil end,
    },
}

local chatManager = {
    IsInputOpen = function() return false end,
    QueueCommand = function(self, mode, line)
        line = tostring(line or '')
        -- lines to the server leave the page; the add-on's own signals to the Squads menu have nobody to hear them
        if string.match(line, '^/[sS][aA]?[yY]? !') then
            out('S', esc((string.gsub(line, '^/%a+ ', ''))))
            -- the game shows a typed line back at once; the transport waits for that before it counts the line as sent
            XIFO_ECHO[#XIFO_ECHO + 1] = (XIFO_NAME or 'You') .. ' : ' .. (string.gsub(line, '^/%a+ ', ''))
        end
    end,
}

local packetManager = {
    -- the add-on channel packet (0x1F0): its text is a "!" line for the server, as in game
    AddOutgoingPacket = function(self, id, a, b)
        local bytes = type(a) == 'table' and a or b
        if type(bytes) ~= 'table' then
            error('no packet bytes')
        end

        local chars = {}
        for i = 9, #bytes do
            if bytes[i] == 0 then
                break
            end

            chars[#chars + 1] = string.char(bytes[i])
        end

        out('S', esc(table.concat(chars)))
        return true
    end,
}

AshitaCore = {
    GetInstallPath = function() return 'xifo/' end,
    GetChatManager = function() return chatManager end,
    GetPacketManager = function() return packetManager end,
    GetMemoryManager = function() return nil end,
}

XIFO_ECHO = {}

local function fire(event, e)
    for _, fn in ipairs(handlers[event] or {}) do
        fn(e)
    end
end

-- ---------------------------------------------------------------- the page's calls
function xifo_put(path, text)
    VFS[norm(path)] = text
end

local G

-- setup: "key=value" lines (w, h, font, touch, adv, advOther, name, epoch)
function xifo_start(setup)
    local cfg = {}
    for key, value in string.gmatch(setup or '', '([%w_]+)=([^\n]*)') do
        cfg[key] = value
    end

    XIFO_NAME = cfg.name ~= '' and cfg.name or 'You'
    XIFO_EPOCH = tonumber(cfg.epoch) or 0
    local X = require('xgui')
    X._setup({ w = tonumber(cfg.w), h = tonumber(cfg.h), font = tonumber(cfg.font), touch = cfg.touch == '1', adv = cfg.adv, advOther = cfg.advOther })
    -- the game answers through the hub and the launcher, not in the same moment: the add-on's transport waits longer for an
    -- answer before it asks again (its own setting; nothing in its files is changed)
    local okT, T = pcall(require, 'transport')
    if okT and type(T) == 'table' and type(T.DEFAULTS) == 'table' then
        T.DEFAULTS.timeout = tonumber(cfg.timeout) or 25
        T.DEFAULTS.retries = 1
    end

    G = dofile('addon/Gambits.lua')
    fire('load', {})
    if type(G) == 'table' and type(G.open) == 'table' then
        G.open[1] = true
    end

    local lines = table.concat(OUT, '\n')
    OUT = {}
    return tostring(addon.version) .. '\n' .. lines
end

local function unesc(text)
    return (string.gsub(text, '\\(.)', function(c)
        return c == 'n' and '\n' or (c == 't' and '\t' or (c == 'r' and '\r' or c))
    end))
end

-- one frame. flags: c clicked, r released, d down, b double click. extra: lines "L<tab>text" (a line from the server),
-- "E<tab>id<tab>text" (typed into a field), "B<tab>id" (a field left). -> the drawing list and the page's lines
function xifo_frame(now, w, h, mx, my, flags, wheel, extra)
    NOW = tonumber(now) or NOW
    OUT = {}
    local X = require('xgui')
    local inp = { w = tonumber(w), h = tonumber(h), x = tonumber(mx), y = tonumber(my), wheel = tonumber(wheel) or 0, edits = {}, blurs = {} }
    flags = flags or ''
    inp.clicked = string.find(flags, 'c', 1, true) ~= nil
    inp.released = string.find(flags, 'r', 1, true) ~= nil
    inp.down = string.find(flags, 'd', 1, true) ~= nil
    inp.dbl = string.find(flags, 'b', 1, true) ~= nil
    local lines = {}
    for line in string.gmatch((extra or '') .. '\n', '(.-)\n') do
        local kind, rest = string.match(line, '^(%a)\t(.*)$')
        if kind == 'L' then
            lines[#lines + 1] = unesc(rest)
        elseif kind == 'E' then
            local id, text = string.match(rest, '^(.-)\t(.*)$')
            if id then
                inp.edits[unesc(id)] = unesc(text)
            end
        elseif kind == 'B' then
            inp.blurs[#inp.blurs + 1] = unesc(rest)
        end
    end

    -- the game's own echo of the lines typed in the frame before, then the server's lines
    local echo = XIFO_ECHO
    XIFO_ECHO = {}
    for _, line in ipairs(echo) do
        fire('text_in', { message = line, message_modified = line })
    end

    for _, line in ipairs(lines) do
        local e = { message = line, message_modified = line }
        fire('text_in', e)
        if not e.blocked then
            out('G', esc(line))
        end
    end

    X._begin(inp)
    local ok, err = pcall(fire, 'd3d_present', {})
    local ops = X._finish()
    if not ok then
        out('G', esc('frame: ' .. tostring(err)))
    end

    return ops .. '\n' .. table.concat(OUT, '\n')
end

function xifo_command(line)
    OUT = {}
    fire('command', { command = line, blocked = false })
    return table.concat(OUT, '\n')
end

function xifo_stop()
    OUT = {}
    pcall(fire, 'unload', {})
    return table.concat(OUT, '\n')
end

-- print goes to the page's log
local realPrint = print
function print(...)
    local parts = {}
    for i = 1, select('#', ...) do
        parts[#parts + 1] = tostring((select(i, ...)))
    end

    out('G', esc(table.concat(parts, ' ')))
end
