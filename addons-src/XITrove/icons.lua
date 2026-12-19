--[[
XITrove item icons: the game's own item pictures, as the Squads menu, the squad panel and squadtrade draw them (the
item resource's Bitmap, made into a texture once and kept). No other add-on needed. (0.8.0) The crafts have pictures of
XITrove's own (icons/*.png), made by dev/make_xitrove_craft_icons.py.

  local icons = Icons.new({ item = function(id) -> item resource, ffi = ..., d3d8 = ..., device = function() -> device,
                            time = os.time })
  icons.get(id)    -> a texture handle for imgui.Image, or nil (no picture yet, or none at all)
  icons.file(name) -> the texture of XITrove's own icons/<name>.png, or nil (deps.read(name) -> the file's bytes)
  icons.frame()    once per drawn frame: new pictures are made a few per frame, not all at once

An item without a usable picture, or a game where pictures cannot be made (no ffi, no d3d8), simply has none: the
window then shows the row without one. A failed attempt is tried again after ten seconds, not every frame.
]]

local I = {}
I.PER_FRAME = 8   -- pictures made in one frame at most (a long list fills in over a few frames)
I.RETRY = 10      -- seconds before an item that gave no picture is tried again

function I.new(deps)
    deps = deps or {}
    local M = { cache = {}, tried = {}, made = 0, budget = I.PER_FRAME }
    local ffi, d3d8 = deps.ffi, deps.d3d8
    local time = deps.time or os.time

    local function make(id)
        local device = deps.device and deps.device() or nil
        if device == nil then
            return nil
        end

        -- the game's pictures have black for "nothing here"; a .png of our own says it itself
        local bytes, size, clear
        if type(id) == 'string' then
            bytes, clear = deps.read and deps.read(id) or nil, 0
            size = bytes and #bytes or 0
        else
            local item = deps.item(id)
            if item ~= nil and item.Bitmap ~= nil and item.ImageSize ~= nil then
                bytes, size, clear = item.Bitmap, item.ImageSize, 0xFF000000
            end
        end

        if bytes == nil or size <= 0 then
            return nil
        end

        local raw = ffi.new('IDirect3DTexture8*[1]')
        local result = ffi.C.D3DXCreateTextureFromFileInMemoryEx(
            ffi.cast('IDirect3DDevice8*', device), bytes, size,
            0xFFFFFFFF, 0xFFFFFFFF, 1, 0, ffi.C.D3DFMT_A8R8G8B8, ffi.C.D3DPOOL_MANAGED,
            ffi.C.D3DX_DEFAULT, ffi.C.D3DX_DEFAULT, clear, nil, nil, raw)
        if result ~= 0 or raw[0] == nil then
            return nil
        end

        local image = d3d8.gc_safe_release(ffi.cast('IDirect3DTexture8*', raw[0]))
        return { image = image, ptr = tonumber(ffi.cast('uint32_t', image)) }
    end

    function M.frame()
        M.budget = I.PER_FRAME
    end

    local function fetch(id)
        local cached = M.cache[id]
        if cached then
            return cached.ptr
        end

        if cached == false and time() - (M.tried[id] or 0) < I.RETRY then
            return nil
        end

        if M.budget <= 0 then
            return nil -- (this frame has made its share: the row shows its picture a frame or two later)
        end

        M.budget = M.budget - 1
        local ok, texture = pcall(make, id)
        M.cache[id] = (ok and texture) or false
        M.tried[id] = time()
        if M.cache[id] then
            M.made = M.made + 1
            return M.cache[id].ptr
        end

        return nil
    end

    function M.get(id)
        id = tonumber(id)
        if id == nil or ffi == nil or d3d8 == nil or deps.item == nil then
            return nil
        end

        return fetch(id)
    end

    function M.file(name)
        if type(name) ~= 'string' or not string.match(name, '^[a-z]+$') or ffi == nil or d3d8 == nil or deps.read == nil then
            return nil
        end

        return fetch(name)
    end

    return M
end

return I
