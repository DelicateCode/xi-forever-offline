"""LAB launcher: a WORLD slider is dragged like a real slider. In a hidden window, the mouse is pressed on the Town life
slider, moved along it in steps (and past its end), then let go: the value must follow every step, the slider must not be
redrawn under the mouse while held, and the setting is put back afterwards. Nothing is written to config.json.
Run with the kit's build Python:   build\\venv\\Scripts\\python.exe launcher-lab\\test_slider_drag.py"""
import importlib.machinery
import importlib.util
import os
import sys
import time
from tkinter import messagebox

LAB = os.path.dirname(os.path.abspath(__file__))
loader = importlib.machinery.SourceFileLoader("launcher_gui_lab", os.path.join(LAB, "launcher_gui.pyw"))
spec = importlib.util.spec_from_loader("launcher_gui_lab", loader)
gui = importlib.util.module_from_spec(spec)
sys.modules["launcher_gui_lab"] = gui
loader.exec_module(gui)
import launcher_theme as theme  # noqa: E402

for name in ("askyesno", "askokcancel", "askyesnocancel"):
    setattr(messagebox, name, lambda *a, **k: False)
theme.save_all = lambda changes: None
theme.PLAYER.play = lambda *a, **k: False


def pump(app, seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.update()
        time.sleep(0.01)


app = gui.App()
app.geometry("+20000+20000")
pump(app, 0.4)
app.go("World")
pump(app, 0.6)
page = app.world_page
slider = None
for index in range(len(page.categories)):     # the first slider that is switched on (its section may be off)
    page.pick(index)
    pump(app, 0.6)
    slider = next((a for a in page.anim if a["kind"] == "slider" and a["enabled"]), None)
    if slider is not None:
        break
if slider is None:
    print("no slider is switched on to drag")
    sys.exit(1)
s = page.sheet
x0, y0, x1, y1 = s.bbox(slider["item"])
mid = (y0 + y1) // 2
item_before = slider["item"]
fails, seen, knob = [], [], []
var = None
s.event_generate("<Motion>", x=x0 + 14, y=mid)
s.event_generate("<ButtonPress-1>", x=x0 + 14, y=mid)
app.update()
meta = page.drag
if meta is None:
    fails.append("pressing the slider did not take hold of it")
else:
    var = meta["var"]
    start = var.get()
    for x in list(range(x0 + 14, x1 + 40, 12)) + list(range(x1 + 40, x0 - 20, -20)):
        s.event_generate("<B1-Motion>", x=x, y=mid + (6 if x % 2 else -6), state=0x100)
        app.update()
        seen.append(var.get())
        knob.append(meta["anim"]["value"])
    if s.type(item_before) is None:
        fails.append("the slider was redrawn while it was held")
    s.event_generate("<ButtonRelease-1>", x=x0, y=mid)
    pump(app, 0.4)
    values = [float(v) for v in seen]
    distinct = sorted(set(values))
    if len(distinct) < 4:
        fails.append(f"the value did not follow the drag: {seen}")
    if min(knob) != 0.0 or max(knob) < 0.3:       # the knob follows the setting (the launcher may hold it lower, e.g.
        fails.append(f"the knob did not follow: {min(knob)} .. {max(knob)}")   # bots online never above the roster)
    if any(abs(k - (float(v) - meta["lo"]) / meta["span"]) > 1e-6 for k, v in zip(knob, seen)):
        fails.append("the knob and the setting disagree")
    if page.drag is not None:
        fails.append("letting go did not release the slider")
    print(f"dragged: {start} -> up to {max(values):g} -> down to {min(values):g}; {len(distinct)} different values along the way")
    var.set(start)
    pump(app, 0.3)
app.theme_rebuild = None
app.destroy()
if fails:
    print("problems:")
    for line in fails:
        print("  " + line)
    sys.exit(1)
print("OK: the slider follows the mouse while held, past both ends, and lets go")
