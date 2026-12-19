"""Select a Character opens in the middle of the launcher's screen (python dev/launcher-tests/test_charcards_centre.py).

(2026-12-18, AntmanIV's patch) CardScreen.centre and recentre with stand-ins for the window and for Windows' user32:
no window is opened, so this runs anywhere."""
import ctypes
import os
import sys

import ast

KIT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
# the two methods are taken out of the file as they stand (no tkinter is needed to check them)
with open(os.path.join(KIT, "launcher_charcards_gui.py"), encoding="utf-8-sig") as f:
    tree = ast.parse(f.read())
screen = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "CardScreen")
G = {}
exec(compile(ast.Module(body=[n for n in screen.body if isinstance(n, ast.FunctionDef) and n.name in ("centre", "recentre")],
                        type_ignores=[]), "launcher_charcards_gui.py", "exec"), G)

passed = failed = 0


def check(ok, what):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print("FAIL:", what)


class User32:
    """A second screen to the right of the first: 1920x1080 at x 1920, its taskbar 40 high."""
    class Fn:
        def __init__(self, fn):
            self.fn, self.restype = fn, None

        def __call__(self, *a):
            return self.fn(*a)

    def __init__(self):
        self.MonitorFromWindow = self.Fn(lambda hwnd, flags: 7)
        self.GetMonitorInfoW = self.Fn(self.info)

    @staticmethod
    def info(monitor, out):
        for i, v in enumerate((40, 1920, 0, 3840, 1080, 1920, 0, 3840, 1040, 0)):
            out[i] = v
        return 1


class App:
    def winfo_id(self):
        return 99


class Window:
    def __init__(self, mapped):
        self.app, self.mapped, self.pos, self.geo, self.spots, self.placed = App(), mapped, (30, 30), None, None, None

    def winfo_x(self): return self.pos[0]
    def winfo_y(self): return self.pos[1]
    def winfo_rootx(self): return self.pos[0] + 8
    def winfo_rooty(self): return self.pos[1] + 31
    def winfo_ismapped(self): return self.mapped
    def state(self): return "normal"

    def geometry(self, text):
        self.geo = text
        self.pos = tuple(int(n) for n in text.strip("+").split("+"))

    centre = G["centre"]
    recentre = G["recentre"]


class Event:
    def __init__(self, widget, width, height):
        self.widget, self.width, self.height = widget, width, height


ctypes.WinDLL = lambda name: User32()          # (the stand-in; on Windows the real one is never called here)

w = Window(False)
w.centre(1060, 600)
check(w.geo == "+2342+204", "not shown yet: the middle of the launcher's screen, less the frame (got %r)" % w.geo)
check(w.placed == (1060, 600) and w.spots == ((30, 30), (2342, 204)), "it remembers the size and both spots")

w.mapped = True
w.recentre(Event(w, 1060, 600))
check(w.geo == "+2342+204" and w.spots is not None, "the same size again: nothing moves")
w.recentre(Event(w, 1060, 800))
check(w.geo == "+2342+104", "taller: centred again (got %r)" % w.geo)
w.recentre(Event(object(), 500, 500))
check(w.geo == "+2342+104", "a part inside the window changing size moves nothing")

w.pos = (100, 100)                             # the player dragged it
w.recentre(Event(w, 1060, 900))
check(w.spots is None and w.pos == (100, 100), "moved by the player: left alone from then on")
w.recentre(Event(w, 1060, 500))
check(w.pos == (100, 100), "... also at the next change of size")

big = Window(False)
big.centre(4000, 2000)
check(big.geo == "+1920+0", "bigger than the screen: at its top left corner, never off it (got %r)" % big.geo)

print("%d checks passed, %d failed" % (passed, failed))
sys.exit(1 if failed else 0)
