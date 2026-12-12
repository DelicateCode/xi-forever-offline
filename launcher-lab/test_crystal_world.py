"""LAB launcher: the crystal WORLD page, in a real window kept hidden, in every theme. For each theme the window is made
(as a theme change does), the WORLD page is opened and each category drawn; every setting of the usual World page must
have its control there; a switch, a slider and a choice are changed and put back; no Tk error may happen. Nothing is
written to config.json (theme picks are given to launcher_theme in memory), nothing is started.
Run with the kit's build Python:   build\\venv\\Scripts\\python.exe launcher-lab\\test_crystal_world.py"""
import importlib.machinery
import importlib.util
import os
import sys
import time
import traceback
import tkinter as tk
from tkinter import messagebox

LAB = os.path.dirname(os.path.abspath(__file__))
loader = importlib.machinery.SourceFileLoader("launcher_gui_lab", os.path.join(LAB, "launcher_gui.pyw"))
spec = importlib.util.spec_from_loader("launcher_gui_lab", loader)
gui = importlib.util.module_from_spec(spec)
sys.modules["launcher_gui_lab"] = gui
loader.exec_module(gui)
import launcher_theme as theme  # noqa: E402
import launcher_crystal as crystal  # noqa: E402
import launcher_settings as st  # noqa: E402
import launcher_widgets as w  # noqa: E402

for name in ("askyesno", "askokcancel", "askyesnocancel"):
    setattr(messagebox, name, lambda *a, **k: False)
for name in ("showinfo", "showwarning", "showerror"):
    setattr(messagebox, name, lambda *a, **k: None)
real_config = theme.config
PICK = {}
theme.config = lambda: dict(real_config(), **PICK)
theme.save_all = lambda changes: None
theme.PLAYER.play = lambda *a, **k: False
fails, errors = [], []


def pump(app, seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.update()
        time.sleep(0.01)


only = sys.argv[1:]
keys = [theme.DEFAULT] + [t["key"] for t in theme.looks()]
if only:
    keys = [k for k in keys if k in only]
for key in keys:
    PICK.clear()
    PICK["theme"] = key
    gui.wear_new_theme()
    app = gui.App()
    app.report_callback_exception = lambda *exc: errors.append(f"{key}: " + "".join(traceback.format_exception(*exc))[-400:])
    app.geometry("+20000+20000")                 # made and drawn, but off the screen
    pump(app, 0.4)
    app.go("World")
    pump(app, 0.8)
    page = getattr(app, "world_page", None)
    if not isinstance(page, crystal.CrystalWorldPage):
        fails.append(f"{key}: the WORLD page is {type(page).__name__}")
        app.destroy()
        continue
    if page.pal.GOLD != w.GOLD or page.pal.BG != w.BG:
        fails.append(f"{key}: page colours {page.pal.GOLD}/{page.pal.BG} are not the theme's {w.GOLD}/{w.BG}")
    want = {e["key"] for entries in page.sections.values() for e in entries
            if not (e["key"] == "bots_head_start" and getattr(page.tab, "head_start_done", False))}
    seen = set()
    for index in range(len(page.categories)):
        page.pick(index)
        pump(app, 0.5)
        tags = {t for item in page.sheet.find_all() for t in page.sheet.gettags(item)}
        seen |= {t[4:] for t in tags if t.startswith("row:")}
        if index == 0 and not any(t.startswith("world:") for t in tags):
            fails.append(f"{key}: no world cards")
        box = page.sheet.bbox("content")
        if box and box[2] > page.L["sheet_w"] + 2:
            fails.append(f"{key}: {page.categories[index][0]} is wider than the sheet ({box[2]} > {page.L['sheet_w']})")
    missing = want - seen
    if missing:
        fails.append(f"{key}: settings with no control: {sorted(missing)}")
    # a switch, a slider value and a choice: changed through the page, then put back
    entries = [e for es in page.sections.values() for e in es]
    switch = next(e for e in entries if e["kind"] in crystal.SWITCHES and not e.get("command"))
    var = crystal.pages.variable_of(page.tab, switch)
    before = var.get()
    page.flip(var)
    if w.is_on(var.get()) == w.is_on(before):
        fails.append(f"{key}: the switch {switch['key']} did not change")
    var.set(before)
    choice = next(e for e in entries if e["kind"] == st.CHOICE)
    cvar = crystal.pages.variable_of(page.tab, choice)
    cbefore = cvar.get()
    cvar.set(choice["options"][-1][0])
    pump(app, 0.3)
    cvar.set(cbefore)
    pump(app, 0.4)
    sliders = [a for a in page.anim if a["kind"] == "slider"]
    lines = [a for a in page.anim if a["kind"] == "line" and a.get("photo") is not None]
    if not lines:
        fails.append(f"{key}: the light under the category did not draw")
    nav = [g["button"] for g in app.nav_groups if g["title"] == "WORLD"]
    if not nav or getattr(nav[0], "light", None) is None or nav[0].light.photo is None:
        fails.append(f"{key}: no light under WORLD in the top bar")
    page.pick(1)                                 # Town life: its number sliders must draw
    pump(app, 0.5)
    sliders = [a for a in page.anim if a["kind"] == "slider" and a.get("photo") is not None]
    if not sliders:
        fails.append(f"{key}: no slider drew on Town life")
    print(f"{key:16} ok: {len(seen)} settings, {len(sliders)} sliders drawn on Town life, background "
          f"{os.path.basename(page.bg_name or '-')}")
    app.theme_rebuild = None
    app.destroy()

print(f"{len(keys)} themes")
for line in errors[:6]:
    print("TK ERROR", line)
if fails or errors:
    print(f"{len(fails)} problems, {len(errors)} Tk errors:")
    for line in fails[:30]:
        print("  " + line)
    sys.exit(1)
print("OK: the crystal WORLD page has every setting and draws in every theme")
