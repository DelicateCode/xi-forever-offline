"""Squadmates: New | Classic (2026-12-16; rates key main.SQUAD_BODIES -> settings/main.lua SQUAD_BODIES, read by the server's
modules/custom/lua/squad_recruits.lua R.bodyMode). The option, its default, a new install, an older rates.json under both
answers of launcher_core.BODIES_FOR_EXISTING_INSTALLS, saved builds and presets that leave it alone, the file for the
server, and its place on the Rules page. Needs a screen (real Tk) for the Rates tab at the end.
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
        body = "    SQUAD_BODIES                 = 2,     -- 2 = New\n" if has_key else ""
        for name, text in (("main.lua", "xi = xi or {}\nxi.settings = xi.settings or {}\nxi.settings.main = {\n" + body + "}\n"),
                           ("login.lua", "xi.settings.login = {\n}\n"), ("map.lua", "xi.settings.map = {\n}\n")):
            with open(os.path.join(default, name), "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
        messages = core.apply_rates(root, rates)
        with open(os.path.join(root, "settings", "main.lua"), encoding="utf-8") as f:
            return f.read(), messages
    finally:
        shutil.rmtree(root, ignore_errors=True)


# the option and its default
field = [f for f in core.RATE_FIELDS if f[0] == KEY]
ok(len(field) == 1 and field[0][1:3] == ("main.lua", "SQUAD_BODIES") and field[0][4:8] == (2, 0, 2, "int"), "one field: main.lua SQUAD_BODIES, 2 by default, 0-2")
ok(core.RATE_DEFAULTS[KEY] == 2 and core.RATE_DEFAULTS["defaults_version"] == 6, "New by default; defaults v6")
ok(core.BODIES_FOR_EXISTING_INSTALLS in ("new", "keep"), "the one switch has one of its two answers")
ok(core.BODIES_FOR_EXISTING_INSTALLS == "new", "shipped with (a): everyone becomes New at the update")

# a new install, a saved choice
ok(loaded(None)[KEY] == 2, "a new install (no rates.json): New")
ok(loaded(dict(core.RATE_DEFAULTS, **{KEY: 1}))[KEY] == 1, "rates.json keeps Classic")
ok(loaded(dict(core.RATE_DEFAULTS, **{KEY: 2}))[KEY] == 2, "rates.json keeps New")
ok(loaded(dict(core.RATE_DEFAULTS, **{KEY: 7}))[KEY] == 2, "a value out of range is clamped")

# an install from before the option: rates.json of v5, without the key
older = {k: v for k, v in core.RATE_DEFAULTS.items() if k != KEY}
older["defaults_version"] = 5
switch = core.BODIES_FOR_EXISTING_INSTALLS
try:
    core.BODIES_FOR_EXISTING_INSTALLS = "new"
    got = loaded(older)
    ok(got[KEY] == 2 and got["defaults_version"] == 6, "(a) an older world becomes New at the update")
    ok(loaded(dict(older, **{KEY: 1}))[KEY] == 1, "(a) ... a Classic already saved stays Classic")
    # (2026-12-17) every older rates.json, as it is at the next PLAY: what it saved is kept, the option is New, and saving
    # writes both, so a Classic picked afterwards stays
    for version in (None, 1, 2, 3, 4, 5):
        saved = {"map.EXP_RATE": 3.0, "main.SQUAD_ALLIANCES": 1, "squad_aggro": True}
        if version is not None:
            saved["defaults_version"] = version
        got = loaded(saved)
        ok(got[KEY] == 2 and got["defaults_version"] == 6, f"(a) a rates.json of defaults {version}: New")
        ok(got["map.EXP_RATE"] == 3.0 and got["main.SQUAD_ALLIANCES"] == 1 and got["squad_aggro"] is True, "(a) ... what it saved is kept")
        ok(loaded(dict(got, **{KEY: 1}))[KEY] == 1, "(a) ... Classic picked afterwards stays")
        ok(loaded(dict(saved, **{KEY: 1}))[KEY] == 1 and loaded(dict(saved, **{KEY: 0}))[KEY] == 0, "(a) ... an explicit choice is kept")
    ok(loaded({k: v for k, v in older.items() if k != "main.SQUAD_ALLIANCES"})["main.SQUAD_ALLIANCES"] == 0, "alliances stay off where they were never set")
    core.BODIES_FOR_EXISTING_INSTALLS = "keep"
    got = loaded(older)
    ok(got[KEY] == 0, "(b) an older world keeps each character's own choice (0)")
    ok(loaded(dict(older, defaults_version=6))[KEY] == 2, "(b) ... a v6 rates.json without the key is New")
    ok(loaded(dict(older, **{KEY: 1}))[KEY] == 1, "(b) ... a saved value is kept")
    ok(loaded(None)[KEY] == 2, "(b) ... a new install is New")
    here = tempfile.mkdtemp(prefix="squad-bodies-twice-")
    try:
        with open(core.rates_path(here), "w", encoding="utf-8") as f:
            json.dump(older, f)
        core.save_rates(here, core.load_rates(here))
        again = core.load_rates(here)
        ok(again[KEY] == 0 and again["defaults_version"] == 6, "(b) saved once: still 0 at the next start, not New")
    finally:
        shutil.rmtree(here, ignore_errors=True)
finally:
    core.BODIES_FOR_EXISTING_INSTALLS = switch

# the file for the server
for value in (2, 1, 0):
    text, messages = main_lua(dict(core.RATE_DEFAULTS, **{KEY: value}))
    ok(re.search(r"(?m)^\s*SQUAD_BODIES\s*=\s*%d," % value, text) is not None, f"main.lua gets SQUAD_BODIES = {value}: {text!r}")
text, messages = main_lua(dict(core.RATE_DEFAULTS), has_key=False)
ok("SQUAD_BODIES" not in text, "an older server without the key: nothing is added")
ok(not any("SQUAD_BODIES" in m for m in messages), f"... and no message about it: {messages}")

# saved builds and presets never change how the squad comes
classic = dict(core.RATE_DEFAULTS, **{KEY: 1})
ok(KEY not in core.parse_profile(core.profile_text("Mine", classic))[1], "a saved build does not carry it")
ok(KEY not in core.parse_profile(json.dumps({"name": "X", "rates": {KEY: 1}}))[1], "an imported build cannot set it")
for name in core.RATE_PRESETS:
    ok(core.apply_preset(classic, name)[KEY] == 1, f"the preset {name} keeps Classic")
    ok(KEY not in core.RATE_PRESETS[name], f"the preset {name} has no value for it")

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

# its place: first in Rules > Squad, a choice of New and Classic with a line under it
entry = [e for e in st.SETTINGS if e["key"] == KEY]
ok(len(entry) == 1 and entry[0]["kind"] == st.CHOICE and entry[0]["page"] == "rules" and entry[0]["section"] == "Squadmates", "one line: a choice on the Rules page")
ok(entry[0]["options"] == (("2", "New"), ("1", "Classic")), "New first, then Classic")
ok("cannot join an alliance" in entry[0]["note"] and "no plans" in entry[0]["note"] and "PLAY" in entry[0]["note"], "the line under it: what Classic lacks, and PLAY")
ok("Release" not in entry[0]["note"] and "keeps its new name" in entry[0]["tip"], "a recruited bot can be released in Classic too; a renamed bot keeps its new name")
allies = [e for e in st.SETTINGS if e["key"] == "main.SQUAD_ALLIANCES"][0]
ok("need Squadmates set to New; with Classic you can form one with bot players only" in allies["tip"] and "Plan tab" in allies["tip"] and "Friends tab" in allies["tip"] and "Alliance tab" not in allies["tip"],
   "Alliances: names the tabs there are, and that it needs New")
squad = [groups for title, _blurb, groups in crystal.RULES if title == "Squad"][0]
ok(squad[0][0] == "Squadmates" and squad[0][1] == [KEY], "the first section of Rules > Squad")
placed = [key for _n, _b, groups in crystal.RULES for g in groups if g != "@presets" for key in g[1]]
ok(placed.count(KEY) == 1, "shown once")
cols = [c for c in st.LAYOUT["rules"] if "Squad" in c][0]
ok(cols.index("Squadmates") == cols.index("Squad") - 1, "the classic pages: Squadmates just before Squad")

if len(sys.argv) > 1:
    with open(os.path.join(sys.argv[1], "settings", "default", "main.lua"), encoding="utf-8") as f:
        ok("    SQUAD_BODIES                 = 2," in f.read(), "the server's default main.lua has SQUAD_BODIES = 2")

# the Rates tab and the pages: the choice is the tab's own value
loader = importlib.machinery.SourceFileLoader("launcher_gui_under_test", os.path.join(KIT, "launcher_gui.pyw"))
gui = importlib.util.module_from_spec(importlib.util.spec_from_loader("launcher_gui_under_test", loader))
loader.exec_module(gui)
import launcher_pages as pages
root = tk.Tk()
root.withdraw()
pages.prepare(None, vars(gui))
tab = gui.RatesTab(root, dict(core.RATE_DEFAULTS))
var = pages.variable_of(tab, entry[0])
ok(var is tab.vars[KEY] and var.get() == "2", "the choice shows the tab's value: New")
var.set("1")
ok(tab.collect()[KEY] == 1, "Classic picked: saved as 1")
var.set("2")
ok(tab.collect()[KEY] == 2, "New picked: saved as 2")
tab.apply_values(dict(core.RATE_DEFAULTS, **{KEY: 0}))
ok(pages.variable_of(tab, entry[0]).get() == "0" and tab.collect()[KEY] == 0, "an older world's 0 is kept until a choice is made")
ok(st.SQUAD_BODIES_OWN_NOTE and "own choice" in st.SQUAD_BODIES_OWN_NOTE, "0 has its own line")
# the tab itself: a preset card picked, then an older build loaded, with alliances on and Squadmates Classic
world = dict(core.RATE_DEFAULTS, **{ALLIES: 1, KEY: 1})
for name in st_names:
    tab.apply_values(world)
    tab.preset.set(name)
    tab.fill_preset()
    got = tab.collect()
    ok(got[ALLIES] == 1 and got[KEY] == 1, f"{name} picked: alliances stay on, Squadmates stays Classic")
    ok(st.preset_now(core, got, st_names) == name, f"... and {name} is shown as the one in use")
for value in (1, 0):
    tab.apply_values(dict(world, **{ALLIES: value}))
    tab.apply_values(core.parse_profile(json.dumps({"name": "Old", "rates": {ALLIES: 1 - value, "map.EXP_RATE": 2.0}}))[1])
    ok(tab.collect()[ALLIES] == value and tab.collect()["map.EXP_RATE"] == 2.0, f"an older build loaded: alliances stay {value}")

# Alliances on with Squadmates Classic: a gold line under Alliances (the crystal Rules page's own row)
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
for on, bodies, said in ((1, 1, True), (1, 2, False), (1, 0, False), (0, 1, False)):
    tab.apply_values(dict(core.RATE_DEFAULTS, **{KEY: bodies, "main.SQUAD_ALLIANCES": on}))
    page = Page()
    row(page, allies, 600, True)
    ok((st.SQUAD_ALLIANCES_CLASSIC_NOTE in page.sheet.words) == said, f"alliances {on}, Squadmates {bodies}: the line is {'shown' if said else 'not shown'}")
root.destroy()
print(f"test_squad_bodies: {checks} checks passed")
