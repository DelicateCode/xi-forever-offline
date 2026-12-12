"""LAB launcher: live theme switches the way the real launcher does them. Like main(): a window, its mainloop, a theme
picked on the Theme page (App.rebuild_for_theme closes the window), wear_new_theme(), the next window. Before each switch
the WORLD and RULES pages are opened (their animations run), so a crash between two windows shows here. The window is
kept off the screen; nothing is written to config.json (the picks stay in memory), nothing is started.
Run with the kit's build Python:   build\\venv\\Scripts\\python.exe launcher-lab\\test_theme_switch_loop.py"""
import faulthandler
import importlib.machinery
import importlib.util
import os
import sys
import traceback
from tkinter import messagebox

faulthandler.enable()                            # a hard crash still prints where it happened
LAB = os.path.dirname(os.path.abspath(__file__))
loader = importlib.machinery.SourceFileLoader("launcher_gui_lab", os.path.join(LAB, "launcher_gui.pyw"))
spec = importlib.util.spec_from_loader("launcher_gui_lab", loader)
gui = importlib.util.module_from_spec(spec)
sys.modules["launcher_gui_lab"] = gui
loader.exec_module(gui)
import launcher_theme as theme  # noqa: E402

for name in ("askyesno", "askokcancel", "askyesnocancel"):
    setattr(messagebox, name, lambda *a, **k: False)
for name in ("showinfo", "showwarning", "showerror"):
    setattr(messagebox, name, lambda *a, **k: None)
real_config = theme.config
PICK = {}
theme.config = lambda: dict(real_config(), **PICK)
theme.save_all = lambda changes: PICK.update({k: v for k, v in changes.items() if k in ("theme", "theme_event")})
theme.PLAYER.play = lambda *a, **k: False

keys = [theme.DEFAULT] + [t["key"] for t in theme.looks()]
plan = (keys[1:] + keys[:1]) * 1
errors, done, where = [], [], None
for target in plan + [None]:
    app = gui.App()
    app.report_callback_exception = lambda *exc: errors.append("".join(traceback.format_exception(*exc))[-700:])
    app.geometry("+20000+20000")
    if where:
        app.reopen_after_theme(where)

    def visit(app=app, target=target):
        try:
            app.go("World")
            app.after(700, lambda: app.go("Rules"))
            app.after(1400, lambda: app.go("Theme"))
            if target is None:
                app.after(2100, lambda: (setattr(app, "theme_rebuild", None), app.destroy()))
            else:
                app.after(2100, lambda: theme.controls(app).set_theme(target))
        except Exception:
            errors.append(traceback.format_exc())
            app.destroy()

    app.after(600, visit)
    app.mainloop()
    where = getattr(app, "theme_rebuild", None)
    if target is not None:
        if not where:
            errors.append(f"switching to {target} did not make a new window")
            break
        gui.wear_new_theme()
        done.append(target)
print(f"switched {len(done)} times: {', '.join(done)}")
for line in errors[:5]:
    print("ERROR", line)
if errors:
    sys.exit(1)
print("OK: every live theme switch made a new window, with WORLD and RULES open before it, and nothing crashed")
