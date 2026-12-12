"""Live theme switching (launcher-lab): after switching, every launcher file must hold exactly what a fresh start in that
theme gives it, whatever theme it wore before. No window is made: the launcher's files are loaded, the theme pick is given
to launcher_theme without writing config.json, and wear_new_theme() (what main() runs between two windows) is called.
Run with the kit's build Python:   build\\venv\\Scripts\\python.exe launcher-lab\\test_live_theme.py"""
import importlib.machinery
import importlib.util
import os
import sys
import tkinter as tk

TEST_DIR = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(TEST_DIR)

# load the lab launcher's launcher_gui.pyw as a module: its header puts launcher-lab's copies first
loader = importlib.machinery.SourceFileLoader("launcher_gui_live", os.path.join(TEST_DIR, "launcher_gui.pyw"))
spec = importlib.util.spec_from_loader("launcher_gui_live", loader)
gui = importlib.util.module_from_spec(spec)
sys.modules["launcher_gui_live"] = gui
loader.exec_module(gui)
import launcher_theme as theme      # noqa: E402  (launcher-lab's copy)
import launcher_widgets as widgets  # noqa: E402
import launcher_pages as pages      # noqa: E402
import launcher_core as core        # noqa: E402
try:
    import launcher_coop_gui as coop  # noqa: E402
except Exception:
    coop = None

assert theme.__file__.startswith(TEST_DIR) and widgets.__file__.startswith(TEST_DIR), "the test copies must be the ones loaded"
theme.save_all = lambda changes: None        # nothing is written to config.json
PICK = {}
theme.config = lambda: dict(PICK)            # the pick each switch reads

FILES = {"launcher_gui_live": gui, "launcher_widgets": widgets}
if coop is not None:
    FILES["launcher_coop_gui"] = coop
fails = []


def expect(key):
    """What a fresh start in this theme gives each file: its own values with the theme's colours laid over them."""
    look = next((t for t in theme.looks() if t["key"] == key), None) if key != theme.DEFAULT else None
    out = {}
    for name, module in FILES.items():
        values = dict(theme.ORIGINAL[name])
        if look is not None:
            values.update({k: v for k, v in look["colours"].items() if k in values})
        out[name] = values
    return look, out


def check(key):
    look, want = expect(key)
    label = key
    if (look or {}).get("key", theme.DEFAULT) != (theme.LOOK or {}).get("key", theme.DEFAULT):
        fails.append(f"{label}: wears {theme.worn() or 'own'}")
    for name, values in want.items():
        module = FILES[name]
        for k, v in values.items():
            if k in theme.FONT_NAMES:
                continue
            if getattr(module, k) != v:
                fails.append(f"{label}: {name}.{k} = {getattr(module, k)} (want {v})")
    for k in ("BG", "BORDER", "DIM", "FG", "GOLD", "GOLD_LIT", "PANEL", "PANEL2", "UI_FONT"):
        if getattr(pages, k) != getattr(widgets, k):
            fails.append(f"{label}: launcher_pages.{k} = {getattr(pages, k)} (widgets {getattr(widgets, k)})")
    if pages.LINE_COLOUR != widgets.LINE:
        fails.append(f"{label}: launcher_pages.LINE_COLOUR = {pages.LINE_COLOUR} (widgets {widgets.LINE})")
    # font: the theme's own, else each file's own again, and launcher_core.ui_fonts unwrapped
    has_font = bool(theme.FONT)
    if has_font and widgets.UI_FONT != theme.FONT:
        fails.append(f"{label}: widgets.UI_FONT = {widgets.UI_FONT} (want the theme font {theme.FONT})")
    if not has_font:
        if widgets.UI_FONT != theme.ORIGINAL["launcher_widgets"]["UI_FONT"]:
            fails.append(f"{label}: widgets.UI_FONT = {widgets.UI_FONT} (want its own again)")
        if getattr(core.ui_fonts, "themed", False):
            fails.append(f"{label}: launcher_core.ui_fonts still wears the last theme's font")
    if coop is not None and coop._UI_FONT != core.ui_fonts()[0]:
        fails.append(f"{label}: launcher_coop_gui._UI_FONT = {coop._UI_FONT} (want {core.ui_fonts()[0]})")
    # button pictures: the theme's loader only while a theme with art is worn
    wants_loader = bool(look and isinstance(look.get("art"), dict))
    if (tk.PhotoImage is theme.TintedPhotoImage) != wants_loader:
        fails.append(f"{label}: picture loader {'missing' if wants_loader else 'left on'}")
    # what launcher_gui works out again between windows
    if gui.CheckList.TAG_COLORS.get("XI: Forever Offline") != gui.GOLD:
        fails.append(f"{label}: CheckList.TAG_COLORS still has the old gold")
    if pages.BANNER != (800, 320):
        fails.append(f"{label}: launcher_pages.BANNER = {pages.BANNER}")


keys = [theme.DEFAULT] + [t["key"] for t in theme.looks()]
order = keys + list(reversed(keys)) + ["8bit", theme.DEFAULT, "8bit", "aero", theme.DEFAULT]
order = [k for k in order if k in keys]
gui._face_cache["old"] = object()
for key in order:
    PICK.clear()
    PICK["theme"] = key
    gui.pages_banner_before = pages.BANNER
    pages.BANNER = (660, 264)                 # as prepare() leaves it for PlayOffline
    gui.wear_new_theme()
    if gui._face_cache:
        fails.append(f"{key}: faces from the old window kept")
    check(key)

print(f"switched {len(order)} times through {len(keys)} looks: {', '.join(keys)}")
if fails:
    print(f"{len(fails)} problems:")
    for line in fails[:40]:
        print("  " + line)
    sys.exit(1)
print("OK: after every switch each launcher file holds what a fresh start in that theme gives it")
