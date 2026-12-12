"""LAB launcher: the crystal OPTIONS page, in a real window off the screen, in the themes given (all when none).
  - every setting of the old Display / Controller / Shaders / Theme pages is on its category (checked by name),
  - every control of the pages read live (DLSS 5, Addons, Plugins, Downloads) has its crystal control,
  - nothing is wider than the sheet; in every row the label ends before its controls start,
  - clicks work like a person's (a toggle, a dropdown and its list, an add-on switch), and everything is put back,
  - app.go("Addons") opens Options > Addons; the OPTIONS button opens Options; no MORE button; no Tk error.
Nothing is written to config.json, nothing is started, no button with side effects is pressed.
Run with the kit's build Python:   build\\venv\\Scripts\\python.exe launcher-lab\\test_crystal_options.py [theme ...]"""
import importlib.machinery
import importlib.util
import os
import sys
import time
import traceback
import tkinter as tk
from tkinter import messagebox, ttk

HERE_DIR = os.path.dirname(os.path.abspath(__file__))
loader = importlib.machinery.SourceFileLoader("launcher_gui_lab", os.path.join(HERE_DIR, "launcher_gui.pyw"))
spec = importlib.util.spec_from_loader("launcher_gui_lab", loader)
gui = importlib.util.module_from_spec(spec)
sys.modules["launcher_gui_lab"] = gui
loader.exec_module(gui)
import launcher_theme as theme  # noqa: E402
import launcher_crystal_options as opt  # noqa: E402
import launcher_gamepad as gp  # noqa: E402

for name in ("askyesno", "askokcancel", "askyesnocancel", "showinfo", "showwarning", "showerror"):
    setattr(messagebox, name, lambda *a, **k: None)
real_config = theme.config
PICK = {}
theme.config = lambda: dict(real_config(), **PICK)
theme.save_all = lambda changes: None
theme.PLAYER.play = lambda *a, **k: False
fails, errors = [], []

# what each hand-laid category must show (the old page's settings, by the words on the crystal page)
MUST = {
    "Display": ["Preset", "Fill in preset", "Window", "Screen resolution", "Menu resolution", "Match screen", "3D (background) resolution",
                "Mip mapping", "Textures", "Fonts", "Bump mapping", "Graphics stabilization", "Scenery", "Characters",
                "Keep playing sound when the window is in the background", "Check", "Restore original settings"],
    "Second window": ["Window", "Screen", "Menu", "Match screen"],
    "Controller": ["Set up my controller here"],
    "Shaders": ["Status", "dgVoodoo folder", "ReShade folder", "Loader folder", "Browse...", "Install / update", "Turn ON", "Turn OFF",
                "Reset settings", "Uninstall", "Add shaders...", "Check shaders", "Fix search paths", "dgVoodoo settings", "Open folder"],
    "Theme": ["Play it when the launcher opens", "Volume", "Play it now", "Stop"],
}
CONTROLLER_ON = ["Controller", "Use a controller", "PlayStation pad through Steam Input or DS4Windows", "Vibration",
                 "Confirm with the right face button (Nintendo's A, Japanese style)", "Controller works while the game is in the background",
                 "Invert camera up / down", "Reset buttons", "FFXI's own gamepad tool"] + [name for _s, name in gp.ACTIONS]
READ = {"DLSS 5": "DLSS 5", "Addons": "Addons", "Plugins": "Plugins", "Downloads": "Other"}


def pump(app, seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.update()
        time.sleep(0.005)


def words_on(page):
    s = page.sheet
    out = set()
    for item in s.find_withtag("content"):
        if s.type(item) == "text":
            out.add(" ".join(s.itemcget(item, "text").split()))
    return out


def real_controls(page):
    out = set()
    for widget in opt.descendants(page):
        if isinstance(widget, (opt.CHECKS + opt.RADIOS + opt.BUTTONS + (ttk.Combobox, tk.Entry, ttk.Entry, tk.Spinbox, ttk.Spinbox))) \
                or opt.is_link(widget):
            out.add(str(widget))
    return out


def alignment(key, name, page):
    s = page.sheet
    rows = {}
    for item in s.find_withtag("content"):
        for tag in s.gettags(item):
            if tag.startswith("row:o"):
                rows.setdefault(tag, []).append(item)
    for tag, items in rows.items():
        def is_link(i):
            return s.type(i) == "text" and "underline" in str(s.itemcget(i, "font"))

        # a row's words (label, hint, name, version line, description) against its controls: pictures (toggles, buttons,
        # dropdowns, sliders), typing boxes and links. Words drawn on a control's own picture belong to the control.
        pictures = [i for i in items if s.type(i) in ("image", "window") and s.bbox(i) and s.bbox(i)[0] > 40]

        def on_picture(i):
            return any(s.bbox(p)[0] - 1 <= s.bbox(i)[0] and s.bbox(i)[2] <= s.bbox(p)[2] + 1 for p in pictures)

        controls = pictures + [i for i in items if is_link(i)]
        start = min((s.bbox(i)[0] for i in controls), default=10 ** 6)
        texts = [i for i in items if s.type(i) == "text" and s.bbox(i) and not is_link(i) and not on_picture(i)
                 and s.bbox(i)[0] < start]
        if texts and controls:
            label_right = max(s.bbox(i)[2] for i in texts)
            first = min(s.bbox(i)[0] for i in controls)
            if label_right > first + 2:
                fails.append(f"{key}: {name}: '{s.itemcget(texts[0], 'text')[:40]}' runs into its controls ({label_right} > {first})")
    box = s.bbox("content")
    if box and box[2] > page.L["sheet_w"] + 2:
        fails.append(f"{key}: {name} is wider than the sheet ({box[2]} > {page.L['sheet_w']})")


def click(page, item_text):
    """Clicks the crystal control in the row whose label is item_text, like the mouse: on the control's own picture."""
    s = page.sheet
    label = next((i for i in s.find_withtag("content") if s.type(i) == "text" and " ".join(s.itemcget(i, "text").split()) == item_text), None)
    if label is None:
        return False
    row = next(t for t in s.gettags(label) if t.startswith("row:"))
    controls = [i for i in s.find_withtag(row) if s.type(i) == "image" and s.bbox(i)[0] > 40]
    target = max(controls, key=lambda i: s.bbox(i)[0])
    x0, y0, x1, y1 = s.bbox(target)
    s.yview_moveto(0)
    top = s.canvasy(0)
    s.event_generate("<Motion>", x=(x0 + x1) // 2, y=int((y0 + y1) // 2 - top))
    s.event_generate("<Button-1>", x=(x0 + x1) // 2, y=int((y0 + y1) // 2 - top))
    return True


only = sys.argv[1:]
keys = [theme.DEFAULT] + [t["key"] for t in theme.looks()]
if only:
    keys = [k for k in keys if k in only]
for key in keys:
    PICK.clear()
    PICK["theme"] = key
    gui.wear_new_theme()
    app = gui.App()
    app.report_callback_exception = lambda *exc: errors.append(f"{key}: " + "".join(traceback.format_exception(*exc))[-700:])
    app.geometry("+20000+20000")
    pump(app, 0.4)
    app.go("Options")
    pump(app, 0.8)
    page = getattr(app, "options_page", None)
    if not isinstance(page, opt.CrystalOptionsPage):
        fails.append(f"{key}: no crystal Options page ({type(page).__name__})")
        app.destroy()
        continue
    group = next((g for g in app.nav_groups if g["title"] == "OPTIONS"), None)
    if group is None or app.tabs.tab(group["last"], "text").strip() != "Options":
        fails.append(f"{key}: the OPTIONS button does not open the Options page")
    if any(g["title"] == "MORE" for g in app.nav_groups):
        fails.append(f"{key}: a MORE button appeared")
    real = page.real_pages()
    summary = []
    for index, (name, _blurb, parts) in enumerate(page.categories):
        page.pick(index)
        pump(app, 0.45)
        words = words_on(page)
        must = MUST.get(name, [])
        if name == "Controller" and app.pad_tab.managed.get():
            must = must + CONTROLLER_ON
        missing = [m for m in must if m not in words]
        if missing:
            fails.append(f"{key}: {name}: missing {missing}")
        if name in READ:
            want = real_controls(real[READ[name]])
            lost = want - page.drawn
            if lost:
                names = sorted({f"{type(app.nametowidget(m)).__name__}:{opt.label_words(app.nametowidget(m))[:28]}" for m in lost})
                fails.append(f"{key}: {name}: {len(lost)} real controls not drawn: {names[:8]}")
            summary.append(f"{name} {len(want & page.drawn)}/{len(want)}")
        else:
            summary.append(f"{name} {len(must) - len(missing)}/{len(must)}")
        alignment(key, name, page)
    # clicks like a person: a toggle, a dropdown and its list, an add-on switch; all put back
    page.show_page("Graphics")
    pump(app, 0.4)
    g = app.graphics_tab
    before = g.bump.get()
    click(page, "Bump mapping")
    pump(app, 0.3)
    if g.bump.get() == before:
        fails.append(f"{key}: clicking the Bump mapping toggle did nothing")
    g.bump.set(before)
    pump(app, 0.3)
    old = g.textures.get()
    click(page, "Textures")
    pump(app, 0.3)
    menu = [i for i in page.sheet.find_withtag("menu") if page.sheet.type(i) == "text"]
    other = next((i for i in menu if page.sheet.itemcget(i, "text") != old), None)
    if other is None:
        fails.append(f"{key}: the Textures list did not open")
    else:
        want_value = page.sheet.itemcget(other, "text")
        tag = next(t for t in page.sheet.gettags(other) if t.startswith("menu:"))
        x0, y0, x1, y1 = page.sheet.bbox(other)
        top = page.sheet.canvasy(0)
        page.sheet.event_generate("<Button-1>", x=(x0 + x1) // 2, y=int((y0 + y1) // 2 - top))
        pump(app, 0.4)
        if g.textures.get() != want_value:
            fails.append(f"{key}: picking '{want_value}' in the Textures list did not set it (it is '{g.textures.get()}')")
        g.textures.set(old)
        pump(app, 0.3)
    page.show_page("Addons")
    pump(app, 0.6)
    lists = [cl for cl in getattr(app, "lists", []) if getattr(cl, "kind", "") == "addon"]
    rows = opt.find_blocks(real["Addons"])
    items = [b for b in rows if b["type"] == "item"]
    if items:
        # the real list rebuilds its rows after a click: the row is found again by its name each time, and the switch
        # is always put back (the add-on list is the player's real Ashita script)
        def addon_row(name):
            return next((b for b in opt.find_blocks(real["Addons"]) if b["type"] == "item" and b["name"] == name), None)

        first = items[0]
        state = opt.checked(first["check"])
        page.act(first["check"].invoke)
        pump(app, 0.5)
        again = addon_row(first["name"])
        if again is None or opt.checked(again["check"]) == state:
            fails.append(f"{key}: the add-on switch for {first['name']} did not work")
        if again is not None and opt.checked(again["check"]) != state:
            page.act(again["check"].invoke)
            pump(app, 0.5)
        back = addon_row(first["name"])
        if back is None or opt.checked(back["check"]) != state:
            fails.append(f"{key}: {first['name']} could not be put back: CHECK IT BY HAND")
    app.go("Addons")
    pump(app, 0.4)
    if page.categories[page.cat][0] != "Addons" or app.tabs.tab(app.tabs.select(), "text").strip() != "Options":
        fails.append(f"{key}: app.go('Addons') did not open Options > Addons")
    print(f"{key:16} " + ", ".join(summary))
    app.theme_rebuild = None
    app.destroy()

for line in errors[:5]:
    print("TK ERROR", line)
if fails or errors:
    print(f"{len(fails)} problems, {len(errors)} Tk errors:")
    for line in fails[:40]:
        print("  " + line)
    sys.exit(1)
print(f"OK: every OPTIONS setting is on the crystal page, aligned, and the clicks work, in {len(keys)} theme(s)")
