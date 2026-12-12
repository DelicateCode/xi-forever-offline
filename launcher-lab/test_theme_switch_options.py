"""LAB launcher: live theme switches the way the real launcher does them, with OPTIONS in use. Like main(): a window,
its mainloop, a theme picked by CLICKING its card on Options > Theme, the window closed, wear_new_theme(), the next
window. Before each switch WORLD, RULES and every Options category are opened (their pictures and boxes made), a
dropdown list is opened and closed, and a typing box gets the keyboard. Python's faulthandler prints where a hard crash
happens. The window is kept off the screen; nothing is written to config.json, nothing is started.
Run with the kit's build Python:   build\\venv\\Scripts\\python.exe launcher-lab\\test_theme_switch_options.py"""
import faulthandler
import importlib.machinery
import importlib.util
import os
import sys
import traceback
from tkinter import messagebox

faulthandler.enable()
HERE_DIR = os.path.dirname(os.path.abspath(__file__))
loader = importlib.machinery.SourceFileLoader("launcher_gui_lab", os.path.join(HERE_DIR, "launcher_gui.pyw"))
spec = importlib.util.spec_from_loader("launcher_gui_lab", loader)
gui = importlib.util.module_from_spec(spec)
sys.modules["launcher_gui_lab"] = gui
loader.exec_module(gui)
import launcher_theme as theme  # noqa: E402

for name in ("askyesno", "askokcancel", "askyesnocancel", "showinfo", "showwarning", "showerror"):
    setattr(messagebox, name, lambda *a, **k: None)
real_config = theme.config
PICK = {}
theme.config = lambda: dict(real_config(), **PICK)
theme.save_all = lambda changes: PICK.update({k: v for k, v in changes.items() if k in ("theme", "theme_event")})
theme.PLAYER.play = lambda *a, **k: False

keys = [theme.DEFAULT] + [t["key"] for t in theme.looks()]
plan = keys[1:] + keys[:1]
PICK["theme"] = theme.DEFAULT                    # start from Classic, whatever this PC wears
gui.wear_new_theme()
errors, done, where = [], [], None


def card_click(app, target):
    """Clicks the theme's card on Options > Theme, like the mouse."""
    page = app.options_page
    s = page.sheet
    items = s.find_withtag(f"theme:{target}")
    if not items:
        errors.append(f"no card for {target}")
        app.destroy()
        return
    x0, y0, x1, y1 = s.bbox(items[0])
    s.yview_moveto(0)
    top = s.canvasy(0)
    s.event_generate("<Motion>", x=(x0 + x1) // 2, y=int((y0 + y1) // 2 - top))
    s.event_generate("<Button-1>", x=(x0 + x1) // 2, y=int((y0 + y1) // 2 - top))


for target in plan + [None]:
    app = gui.App()
    app.report_callback_exception = lambda *exc: errors.append("".join(traceback.format_exception(*exc))[-800:])
    app.geometry("+20000+20000")
    if where:
        app.reopen_after_theme(where)
    steps = [lambda a=app: a.go("World"), lambda a=app: a.go("Rules"), lambda a=app: a.go("Options")]
    page = getattr(app, "options_page", None)
    if page is not None:
        for index in range(len(page.categories)):
            steps.append(lambda a=app, i=index: a.options_page.pick(i))
        steps.append(lambda a=app: a.go("Graphics"))                       # Display: open a list, close it, type in a box
        steps.append(lambda a=app: a.options_page.open_menu(200, 120, 200, "x", ["one", "two"], lambda v: None))
        steps.append(lambda a=app: a.options_page.close_menu())
        steps.append(lambda a=app: next(iter(a.options_page.boxes.values())).focus_set() if a.options_page.boxes else None)
        steps.append(lambda a=app: a.go("Theme"))
    if target is None:
        steps.append(lambda a=app: (setattr(a, "theme_rebuild", None), a.destroy()))
    else:
        steps.append(lambda a=app, t=target: card_click(a, t))
    for n, step in enumerate(steps):
        app.after(500 + n * 350, lambda s=step: (lambda: s())() if True else None)
    app.after(500 + len(steps) * 350 + 8000, lambda a=app: (errors.append("a window did not close"), a.destroy()))
    app.mainloop()
    where = getattr(app, "theme_rebuild", None)
    if target is not None:
        if not where:
            errors.append(f"switching to {target} did not make a new window")
            break
        gui.wear_new_theme()
        done.append(target)
print(f"switched {len(done)} times by clicking cards on Options > Theme: {', '.join(done)}")
for line in errors[:5]:
    print("ERROR", line)
if errors:
    sys.exit(1)
print("OK: every switch made a new window, with WORLD, RULES and every Options category open before it, and nothing crashed")
