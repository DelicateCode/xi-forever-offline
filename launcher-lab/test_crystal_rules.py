"""LAB launcher: the crystal RULES page (and WORLD again), in a real window kept off the screen, in the themes given (all
when none). Every rule of launcher_settings' Rules page must have its control on the page, in exactly one category; no
label may run into its control; nothing may be wider than the sheet; the rule sets must show; no Tk error may happen.
Nothing is written to config.json, nothing is started.
Run with the kit's build Python:   build\\venv\\Scripts\\python.exe launcher-lab\\test_crystal_rules.py [theme ...]"""
import importlib.machinery
import importlib.util
import os
import sys
import time
import traceback
from collections import Counter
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


def check_page(key, app, page, want):
    seen = Counter()
    for index in range(len(page.categories)):
        page.pick(index)
        pump(app, 0.45)
        s = page.sheet
        rows = {}
        for item in s.find_withtag("content"):
            for tag in s.gettags(item):
                if tag.startswith("row:"):
                    rows.setdefault(tag, []).append(item)
        for tag, items in rows.items():
            if not tag.startswith("row:@"):
                seen[tag[4:]] += 1
            texts = [i for i in items if s.type(i) == "text"]
            label = texts[0] if texts else None
            others = [i for i in items if i != label and s.type(i) in ("text", "image", "window", "polygon")
                      and s.bbox(i) and s.bbox(i)[0] > 40]
            if label is not None and others and tag != "row:@builds":
                lab_right = s.bbox(label)[2]
                ctl_left = min(s.bbox(i)[0] for i in others)
                if lab_right > ctl_left + 2:
                    fails.append(f"{key}: {page.TITLE}/{page.categories[index][0]}: '{s.itemcget(label, 'text')[:40]}' runs into its control")
        box = s.bbox("content")
        if box and box[2] > page.L["sheet_w"] + 2:
            fails.append(f"{key}: {page.TITLE}/{page.categories[index][0]} is wider than the sheet ({box[2]} > {page.L['sheet_w']})")
    missing = sorted(want - set(seen))
    twice = sorted(k for k, n in seen.items() if n > 1)
    if missing:
        fails.append(f"{key}: {page.TITLE}: rules with no control: {missing}")
    if twice:
        fails.append(f"{key}: {page.TITLE}: rules shown twice: {twice}")
    return len(seen)


only = sys.argv[1:]
keys = [theme.DEFAULT] + [t["key"] for t in theme.looks()]
if only:
    keys = [k for k in keys if k in only]
for key in keys:
    PICK.clear()
    PICK["theme"] = key
    gui.wear_new_theme()
    app = gui.App()
    app.report_callback_exception = lambda *exc: errors.append(f"{key}: " + "".join(traceback.format_exception(*exc))[-500:])
    app.geometry("+20000+20000")
    pump(app, 0.4)
    app.go("Rules")
    pump(app, 0.8)
    page = app.rules_page
    if not isinstance(page, crystal.CrystalRulesPage):
        fails.append(f"{key}: the RULES page is {type(page).__name__}")
        app.destroy()
        continue
    player = crystal.pages.player_install(app)
    want = {e["key"] for col in st.sections("rules", player, crystal.pages.preview_flags(app)) for _n, es in col for e in es}
    page.pick(0)
    pump(app, 0.4)
    tags = {t for item in page.sheet.find_all() for t in page.sheet.gettags(item)}
    if not any(t.startswith("preset:") for t in tags):
        fails.append(f"{key}: no rule set cards")
    n = check_page(key, app, page, want)
    names = [c[0] for c in page.categories]
    bottom = page.L["cats_y"] + len(names) * (page.slab_h + page.SLAB_GAP)
    if bottom > page.L["bottom"]:
        fails.append(f"{key}: the categories run past the frame ({bottom} > {page.L['bottom']})")
    app.go("World")
    pump(app, 0.6)
    wpage = app.world_page
    wwant = {e["key"] for entries in wpage.sections.values() for e in entries
             if not (e["key"] == "bots_head_start" and getattr(wpage.tab, "head_start_done", False))}
    wn = check_page(key, app, wpage, wwant)
    print(f"{key:16} RULES {n}/{len(want)} rules in {len(names)} categories (slabs {page.slab_h}px), WORLD {wn}/{len(wwant)}")
    app.theme_rebuild = None
    app.destroy()

if only == [] and keys:
    print("categories:", ", ".join(names))
for line in errors[:5]:
    print("TK ERROR", line)
if fails or errors:
    print(f"{len(fails)} problems, {len(errors)} Tk errors:")
    for line in fails[:40]:
        print("  " + line)
    sys.exit(1)
print(f"OK: every rule and world setting has one control, nothing overlaps, in {len(keys)} theme(s)")
