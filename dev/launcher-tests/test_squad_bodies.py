"""Automatic Squadmates V2 migration. The real Tk tab at the end needs a screen.
Run:  python -I dev\\launcher-tests\\test_squad_bodies.py [server root, to check its settings/default/main.lua]"""
import importlib.machinery
import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
import tkinter as tk

KIT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, KIT)
import launcher_core as core
import launcher_crystal as crystal
import launcher_settings as st
import launcher_hardcore as hc


checks = 0
KEY = "main.SQUAD_BODIES"
st_names = list(core._presets.NAMES)                    # the preset cards of the Rules page


def ok(condition, what):
    global checks
    checks += 1
    if not condition:
        raise AssertionError(what)


def loaded(saved):
    here = tempfile.mkdtemp(prefix="squad-bodies-rates-")
    try:
        if saved is not None:
            with open(core.rates_path(here), "w", encoding="utf-8") as f:
                json.dump(saved, f)
        return core.load_rates(here)
    finally:
        shutil.rmtree(here, ignore_errors=True)


def main_lua(rates, has_key=True):
    root = tempfile.mkdtemp(prefix="squad-bodies-server-")
    try:
        default = os.path.join(root, "settings", "default")
        os.makedirs(default)
        body = "    SQUAD_BODIES                 = 1,\n" if has_key else ""
        for name, text in (("main.lua", "xi = xi or {}\nxi.settings = xi.settings or {}\nxi.settings.main = {\n" + body + "}\n"),
                           ("login.lua", "xi.settings.login = {\n}\n"), ("map.lua", "xi.settings.map = {\n}\n")):
            with open(os.path.join(default, name), "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
        messages = core.apply_rates(root, rates)
        with open(os.path.join(root, "settings", "main.lua"), encoding="utf-8") as f:
            return f.read(), messages
    finally:
        shutil.rmtree(root, ignore_errors=True)


RAISE = "main.SQUAD_MATES_RAISABLE"
ok(KEY in st.INTERNAL and not {KEY, RAISE}.intersection(f[0] for f in core.RATE_FIELDS), "no editable Classic or Raise field")
ok(loaded(None)[KEY] == 2, "a new world uses V2")
for version in (None, 1, 2, 3, 4, 5, 6):
    saved = {"map.EXP_RATE": 3.0, "main.SQUAD_ALLIANCES": 1, "squad_aggro": True, "squad_call_cooldown": 11}
    if version is not None:
        saved["defaults_version"] = version
    for old in (None, 0, 1, 2, 7, "1", "bad"):
        rates = dict(saved)
        if old is not None:
            rates.update({KEY: old, RAISE: 0})
        got = loaded(rates)
        ok(got[KEY] == 2 and RAISE not in got, f"version {version}, saved {old}: V2")
        ok(all(got[k] == v for k, v in saved.items() if k != "defaults_version"), "the rest of the saved rules are kept")

with tempfile.TemporaryDirectory(prefix="squad-bodies-twice-") as here:
    stale = {KEY: 1, RAISE: 1, "squad_call_cooldown": 7}
    core.save_rates(here, stale)
    with open(core.rates_path(here), encoding="utf-8") as f:
        saved = json.load(f)
    ok(saved == {KEY: 2, "squad_call_cooldown": 7} and stale[KEY] == 1, "save V2 without changing the original input")
    again = core.load_rates(here)
    core.save_rates(here, again)
    ok(core.load_rates(here) == again, "a second load and save does not change the settings")

# the file for the server
for value in (2, 1, 0):
    text, messages = main_lua(dict(core.RATE_DEFAULTS, **{KEY: value}))
    ok(re.search(r"(?m)^\s*SQUAD_BODIES\s*=\s*2,", text), f"PLAY and headless server use V2 even for {value}")
text, messages = main_lua(dict(core.RATE_DEFAULTS), has_key=False)
ok("SQUAD_BODIES" not in text, "an older server without the key: nothing is added")
ok(not any("SQUAD_BODIES" in m for m in messages), f"... and no message about it: {messages}")

# saved builds and presets never change how the squad comes
classic = dict(core.RATE_DEFAULTS, **{KEY: 1})
ok(KEY not in core.parse_profile(core.profile_text("Mine", classic))[1], "a saved build does not carry it")
ok(KEY not in core.parse_profile(json.dumps({"name": "X", "rates": {KEY: 1}}))[1], "an imported build cannot set it")
for name in core.RATE_PRESETS:
    ok(core.apply_preset(classic, name)[KEY] == 2, f"the preset {name} uses V2")
    ok(KEY not in core.RATE_PRESETS[name], f"the preset {name} has no value for it")
ok(core.lock_player_rates(classic)[KEY] == 2, "the player launcher locks V2")
core.RATE_PRESETS["Legacy mod"] = {KEY: 1, "map.EXP_RATE": 2.0}
try:
    got = core.apply_preset(classic, "Legacy mod")
    ok(got[KEY] == 2 and got["map.EXP_RATE"] == 2.0, "a mod can change rates but cannot select Classic")
finally:
    del core.RATE_PRESETS["Legacy mod"]
for mode in hc.MODES:
    for perma in (False, True):
        got = hc.session_rates(KIT, dict(classic, **{RAISE: 0}), mode, perma)
        ok(got[KEY] == 2 and RAISE not in got, f"mode {mode}, perma {perma} uses V2")

# (2026-12-17) nor whether this world has alliances: a preset keeps on on and off off, a build neither carries nor changes it
ALLIES = "main.SQUAD_ALLIANCES"
for value in (1, 0):
    world = dict(core.RATE_DEFAULTS, **{ALLIES: value})
    for name in core.RATE_PRESETS:
        ok(ALLIES not in core.RATE_PRESETS[name], f"the preset {name} has no value for alliances")
        ok(core.apply_preset(world, name)[ALLIES] == value, f"the preset {name} keeps alliances {value}")
    text = core.profile_text("Mine", world)
    ok("SQUAD_ALLIANCES" not in text and ALLIES not in core.parse_profile(text)[1], "a saved build does not carry alliances")
got = core.parse_profile(json.dumps({"name": "Old", "rates": {ALLIES: 1, "map.EXP_RATE": 2.0}}))[1]
ok(ALLIES not in got and got["map.EXP_RATE"] == 2.0, "an older build that has the key: ignored for it, the rest is taken")
ok(core.RATE_DEFAULTS[ALLIES] == 0 and loaded(None)[ALLIES] == 0, "a new install: alliances off")
ok(ALLIES in st.covered_keys(), "alliances still has its place on the pages")
for name in st_names:
    for player in (False, True):
        for value in (1, 0):
            rates = core.apply_preset(dict(core.RATE_DEFAULTS, **{ALLIES: value}), name)
            rates = core.lock_player_rates(rates) if player else rates
            ok(st.preset_now(core, rates, st_names, player) == name, f"{name} is still shown as the preset in use with alliances {value}")

ok(not {KEY, RAISE}.intersection(st.covered_keys()), "neither old switch is on the Rules page")
allies = [e for e in st.SETTINGS if e["key"] == "main.SQUAD_ALLIANCES"][0]
ok("Classic" not in allies["tip"] and "Plan tab" in allies["tip"] and "Friends tab" in allies["tip"], "alliance help names the tabs")
placed = [key for _n, _b, groups in crystal.RULES for g in groups if g != "@presets" for key in g[1]]
ok(not {KEY, RAISE}.intersection(placed), "no stale switches in the crystal Rules page")
ok(all("Squadmates" not in col for col in st.LAYOUT["rules"]), "no empty group in the classic layout")

if len(sys.argv) > 1:
    with open(os.path.join(sys.argv[1], "settings", "default", "main.lua"), encoding="utf-8") as f:
        ok("    SQUAD_BODIES                 = 2," in f.read(), "the server's default main.lua has SQUAD_BODIES = 2")

# The Rates tab ignores the old choice even when an older build has it.
loader = importlib.machinery.SourceFileLoader("launcher_gui_under_test", os.path.join(KIT, "launcher_gui.pyw"))
gui = importlib.util.module_from_spec(importlib.util.spec_from_loader("launcher_gui_under_test", loader))
loader.exec_module(gui)
import launcher_pages as pages
root = tk.Tk()
root.withdraw()
pages.prepare(None, vars(gui))
tab = gui.RatesTab(root, dict(core.RATE_DEFAULTS))
ok(KEY not in tab.vars and RAISE not in tab.vars, "no old fields in the tab")
tab.apply_values({KEY: 0, RAISE: 1})
ok(tab.collect()[KEY] == 2 and RAISE not in tab.collect(), "an old build still collects V2")
world = dict(core.RATE_DEFAULTS, **{ALLIES: 1, KEY: 1})
for name in st_names:
    tab.apply_values(world)
    tab.preset.set(name)
    tab.fill_preset()
    got = tab.collect()
    ok(got[ALLIES] == 1 and got[KEY] == 2, f"{name} picked: alliances stay on and V2 stays locked")
    ok(st.preset_now(core, got, st_names) == name, f"... and {name} is shown as the one in use")
for value in (1, 0):
    tab.apply_values(dict(world, **{ALLIES: value}))
    tab.apply_values(core.parse_profile(json.dumps({"name": "Old", "rates": {ALLIES: 1 - value, "map.EXP_RATE": 2.0}}))[1])
    ok(tab.collect()[ALLIES] == value and tab.collect()["map.EXP_RATE"] == 2.0, f"an older build loaded: alliances stay {value}")

# Rendering Alliances with no bodies variable must still work.
class Sheet:
    def __init__(self): self.words = []
    def create_text(self, *_a, text="", **_k): self.words.append(text); return len(self.words)
    def bbox(self, _item): return (0, 0, 10, 10)


class Page:
    ROW_H, y, disabled, f = 30, 0, (), {9: None, 10: None}
    pal = type("Pal", (), {"DIM": "dim", "GOLD": "gold", "OFF": "off", "font": ""})
    def __init__(self): self.sheet, self.tab = Sheet(), tab
    def row_base(self, *_a): return 0, "tag"
    def label(self, *_a): pass
    def toggle(self, *_a, **_k): pass


row = next(c for c in vars(crystal).values() if isinstance(c, type) and "row_base" in vars(c) and "row" in vars(c)).row
for on, bodies in ((1, 1), (1, 2), (1, 0), (0, 1)):
    tab.apply_values(dict(core.RATE_DEFAULTS, **{KEY: bodies, "main.SQUAD_ALLIANCES": on}))
    page = Page()
    row(page, allies, 600, True)
    ok(not any("Classic" in word for word in page.sheet.words), "no Classic warning on Alliances")
root.destroy()
print(f"test_squad_bodies: {checks} checks passed")
