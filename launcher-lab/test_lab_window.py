"""LAB launcher: a real window, kept hidden. Builds the launcher, checks the Theme page (a card per theme, the preview for each),
runs the mock PLAY and STOP, then switches theme the way a click does and checks the new window (worn theme, Theme page). Nothing is written to config.json, nothing is started.
Run with the kit's build Python:   build\\venv\\Scripts\\python.exe launcher-lab\\test_lab_window.py"""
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

assert theme.__file__.startswith(LAB), "the lab copies must be the ones loaded"
for name in ("askyesno", "askokcancel", "askyesnocancel"):
    setattr(messagebox, name, lambda *a, **k: False)
for name in ("showinfo", "showwarning", "showerror"):
    setattr(messagebox, name, lambda *a, **k: None)
real_config = theme.config
PICK = {}
theme.config = lambda: dict(real_config(), **PICK)
theme.save_all = lambda changes: PICK.update({k: v for k, v in changes.items() if k == "theme"})
theme.PLAYER.play = lambda *a, **k: False                     # no song during the check
fails = []


def pump(seconds, app):
    end = time.time() + seconds
    while time.time() < end:
        app.update()
        time.sleep(0.02)


def make(where=None):
    app = gui.App()
    app.withdraw()
    if where:
        app.reopen_after_theme(where)
    pump(0.5, app)
    return app


app = make()
app.go("Theme")
pump(0.3, app)
page = getattr(app, "theme_page", None)
c = theme.controls(app)
if page is None:
    fails.append("no Theme page")
else:
    if len(page.cards) != len(c.themes):
        fails.append(f"{len(page.cards)} cards for {len(c.themes)} themes")
    for one in c.themes:
        try:
            page.preview(one)
        except Exception as e:
            fails.append(f"preview of {one['key']}: {e}")
    print("themes on the page:", ", ".join(f"{t['name']} [{' '.join(theme.brings(t))}]" for t in c.themes))

# mock PLAY
seen = []
app.play_pressed()
for _ in range(60):
    pump(0.1, app)
    text = app.status.get()
    if not seen or seen[-1] != text:
        seen.append(text)
print("PLAY said:", " | ".join(seen))
if not app.running or "mock-up" not in app.status.get():
    fails.append("mock PLAY did not reach 'running'")
if getattr(app, "procs", None):
    fails.append("something was started")
app.stop()
pump(1.0, app)
if app.running or app.status.get() != "Ready when you are.":
    fails.append(f"STOP left: running={app.running} status={app.status.get()!r}")

# a theme click: the window is made again in the new theme
start_key = c.worn
target = next(t["key"] for t in c.themes if t["key"] != start_key)
c.set_theme(target)
where = getattr(app, "theme_rebuild", None)
if not where:
    fails.append("no rebuild after a theme click")
else:
    gui.wear_new_theme()
    app = make(where)
    pump(0.6, app)
    c = theme.controls(app)
    if c.worn != target:
        fails.append(f"wears {c.worn}, not {target}")
    if getattr(app, "theme_page", None) is None or not app.theme_page.cards:
        fails.append("new window has no Theme page")
    if app.place_slaves():
        fails.append("a note was left over the window")
    print(f"switched {start_key} -> {c.worn}; loading animation: {type(app.progress).__name__}")
try:
    app.theme_rebuild = None
    app.destroy()
except Exception:
    pass

if fails:
    print(f"{len(fails)} problems:")
    for line in fails:
        print("  " + line)
    sys.exit(1)
print("OK: Theme page, mock PLAY / STOP and a live theme switch all work")
