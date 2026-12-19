"""The in-game Craftzilla window without the game: runs the add-on's own Lua (addons-src/craftzilla) under LuaJIT with
the Ventures window's stand-ins for Ashita and ImGui (dev/ventures/venture_window.py), and, behind it, the server's
own !craftzilla (dev/craftzilla/craftzilla.lua) with a stand-in character. What the window sends is handed to that
server, and the server's "cz|" lines come back through the add-on's chat hook, as in the game.

    python dev/craftzilla/craftzilla_window.py out.png [--size 2.5] [--recipes] [--seconds 12] [--burst nq|hq|fail]

Needs lupa (with LuaJIT), Pillow and numpy.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(KIT, "dev", "ventures"))
sys.path.insert(0, HERE)
import venture_window as VW  # noqa: E402
import test_craftzilla_game as TG  # noqa: E402

ADDON = os.path.join(KIT, "addons-src", "craftzilla")

EXTRA = r"""
local py = ...
-- what the Craftzilla add-on asks of Ashita beyond what the Ventures window does: the zone, the bags, key items
local memory = AshitaCore:GetMemoryManager()
local party = memory:GetParty()
party.GetMemberZone = function(self, i) return py.zone() end
local inventory = {}
function inventory:GetContainerCountMax(bag) return py.bag_size(bag) end
function inventory:GetContainerItem(bag, slot)
    local id, count = py.bag_item(bag, slot)
    return { Id = id or 0, Count = count or 0 }
end
function inventory:GetEquippedItem(slot) return { Index = py.worn(slot) } end
memory.GetInventory = function() return inventory end
local player = {}
function player:HasKeyItem(id) return py.has_key(id) end
memory.GetPlayer = function() return player end
"""


class Py(VW.Py):
    def zone(self):
        return self.win.zone

    def bag_size(self, bag):
        return 80 if int(bag) in (0, 5, 6, 7) else 0

    def bag_item(self, bag, slot):
        return self.win.bag_item(int(bag), int(slot))

    def worn(self, slot):
        return self.win.worn.get(int(slot), 0)

    def has_key(self, key_item):
        return int(key_item) in self.win.keys


class Server:
    """The server's !craftzilla with a stand-in character (test_craftzilla_game's)."""

    def __init__(self, gil=5000, mode=0):
        self.lua = TG.boot()
        self.lua.execute("P = T.player({ gil = %d, mode = %d }); for s = 49, 56 do P.ranks[s] = 10 end; SEED = 7" % (gil, mode))
        # (the same crafts every run: the rolls come from a small generator of our own)
        self.lua.execute("math.random = function() SEED = (SEED * 1103515245 + 12345) % 2147483648; return SEED / 2147483648 end")
        self.player = self.lua.globals().P
        self.silent = False                                   # True: it does not answer at all (an old server)

    def give(self, item, count, bag=0):
        self.lua.eval("function(i, n, loc) P:give(i, n, loc) end")(item, count, bag)

    def trove(self, craft=None, rows=None):
        """(2026-12-18) This world has XITrove (test_craftzilla_game's stand-in): `craft` is the craft storage
        ({item: count}), `rows` the trove's stacks ([(item, count), ...])."""
        self.lua.execute(TG.TROVE_STANDIN)
        self.lua.execute("X.install()")
        for item, count in (craft or {}).items():
            self.lua.eval("function(i, n) X.craft[i] = n end")(item, count)
        for item, count in rows or []:
            self.lua.eval("function(i, n) X.row(i, n) end")(item, count)

    def in_trove(self, item):
        return int(self.lua.eval("function(i) return X.inTrove(i) end")(item))

    def skill(self, craft, tenths):
        self.lua.eval("function(c, v) P.skills[49 + c] = v end")(craft, tenths)

    def count(self, item):
        return int(self.lua.eval("function(i) return P:count(i) end")(item))

    def pass_time(self, seconds):
        self.lua.eval("function(s) T.clock = T.clock + s end")(seconds)

    def say(self, text):
        """A chat line from the character: "!craftzilla ..." runs the command. Returns the lines printed to the player."""
        if self.silent or not text.startswith("!craftzilla"):
            return []
        args = text.split()[1:4]
        before = int(self.lua.eval("#P.lines"))
        self.lua.eval("function(a, b, c) T.commands.craftzilla.onTrigger(P, a, b, c) end")(*(args + [None, None, None])[:3])
        return [str(self.lua.eval("function(i) return P.lines[i] end")(i)) for i in range(before + 1, int(self.lua.eval("#P.lines")) + 1)]

    def bag_item(self, bag, slot):
        if bag == 0 and slot == 0:
            return 65535, int(self.player.gil)
        it = self.lua.eval("function(loc, slot) local it = P.bags[loc] and P.bags[loc][slot]; if it then return it[1], it[2] end end")(bag, slot)
        return it if it else (0, 0)


class Window(VW.Window):
    """The Ventures stand-ins with craftzilla.lua loaded instead, and a server behind it."""

    def __init__(self, ashita, time=1_800_000_000.0, zone=235, width=None, font=13, size=2.5, server=None, **kw):
        from PIL import ImageFont
        self.zone, self.worn, self.keys = zone, {}, set()
        self.server = server or Server()
        self.ashita, self.addon, self.time, self.started = ashita, ADDON, float(time), float(time) - 100.0
        self.me, self.me_id = "Hurami", 7
        self.font_path = next((f for f in VW.FONTS if os.path.exists(f)), None)
        self._fonts, self._images, self._ImageFont = {}, {}, ImageFont
        probe = ImageFont.truetype(self.font_path, 100) if self.font_path else None
        self._ratio = (sum(probe.getmetrics()) / 100.0) if probe else 1.2
        self.textures = {}
        self.lua = VW.lupa.LuaRuntime(unpack_returned_tuples=True)
        py = Py(self)
        self.lua.eval("function(src, py) return assert(loadstring(src))(py) end")(VW.BOOT, py)
        self.lua.eval("function(src, py) return assert(loadstring(src))(py) end")(EXTRA, py)
        self.im = self.lua.globals().IM
        self.im.base = font
        self.im["global"] = kw.get("font_scale", 1.0)
        self.im.sized = True
        self.set_width(width or int(160 * size + 20 + 16 + 14))
        self.mod = self.lua.eval("function(p) return dofile(p) end")(os.path.join(ADDON, "craftzilla.lua"))
        gfx = self.mod.gfx
        gfx.loadFile = self._load
        gfx.loadItem = lambda item_id: None
        gfx.MAX_LOADS = 10_000
        self.handlers = self.lua.globals().HANDLERS
        self.handlers["load"]()
        self.cmds, self.items, self.content = [], [], (0, 0)
        self.sent, self.hidden, self.chat = [], [], []

    def bag_item(self, bag, slot):
        return self.server.bag_item(bag, slot)

    def text_in(self, message):
        """A line arrives in the chat log. Returns True when the add-on kept it out of the log."""
        e = self.lua.table_from({"message": message, "blocked": False})
        self.handlers["text_in"](e)
        (self.hidden if e.blocked else self.chat).append(message)
        return bool(e.blocked)

    def zone_in(self):
        self.handlers["packet_in"](self.lua.table_from({"id": 0x00A, "data": b"\0" * 0x100}))

    def deliver(self):
        """What the add-on handed to the chat manager goes to the server; its answers come back as chat lines."""
        for command in self.queued(clear=True):
            self.sent.append(command)
            if command.startswith("/say "):
                for line in self.server.say(command[5:]):
                    self.text_in(line)

    def step(self, seconds=0.0, click=None):
        """A frame (after `seconds`), the mail both ways, and a frame that shows what came back."""
        self.server.pass_time(seconds)
        self.frame(click=click, advance=seconds)
        self.deliver()
        return self.frame()

    def run(self, seconds, every=1.0):
        t = 0.0
        while t < seconds:
            self.step(every)
            t += every

    def press(self, label):
        """Click the thing whose text is exactly `label`."""
        for c in self.cmds:
            if c[0] == "text" and c[4] == label:
                return self.step(click=(c[1] + 3, c[2] + 3))
        raise AssertionError(f"no text {label!r} in the window: {sorted(set(self.texts()))[:60]}")


def main(argv):
    import tempfile
    out = argv[1] if len(argv) > 1 and not argv[1].startswith("--") else "craftzilla.png"
    opt = lambda k, d: argv[argv.index(k) + 1] if k in argv else d
    size = float(opt("--size", "2.5"))
    server = Server(gil=25000)
    server.skill(1, 12)
    for item, count in ((640, 9), (641, 2), (4096, 5)):
        server.give(item, count)
    w = Window(tempfile.mkdtemp(), size=size, server=server)
    w.command("/craftzilla")
    w.step(1.0)
    w.step(1.0)
    if "--recipes" in argv:
        w.press("Recipes >")
        w.press("Smithing 1.2")
        w.step(0.5)
    else:
        w.press("Recipes >")
        w.press("Smithing 1.2")
        w.press("2  Bronze Ingot")
        if "--seconds" in argv or "--burst" in argv:
            w.press("Craft")
            if "--burst" in argv:
                for _ in range(80):                                   # until the craft is made
                    if w.mod.Z.burst is not None:
                        break
                    w.step(0.5)
                w.mod.Z.burst.kind = opt("--burst", "nq")             # (painted as asked, whatever the roll was)
                w.step(float(opt("--after", "0.5")))
            else:
                w.run(float(opt("--seconds", "12")), every=0.5)
    w.frame()
    w.paint(back=(20, 18, 30, 255)).convert("RGB").save(out)
    print("painted", out, w.content)


if __name__ == "__main__":
    main(sys.argv)
