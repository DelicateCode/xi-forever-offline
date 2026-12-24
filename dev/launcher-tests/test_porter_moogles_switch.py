"""Porter Moogles (main.PORTER_MOOGLES, 2026-12-23; Minx and Dexee on Discord, Hurami: like the Ephemeral Moogles): a
switch on RULES > Comforts, on by default for a new install and for one that was already there, on in Era+ and Easy
mode, off in Era Classic. An install that plays Era Classic and never saved the key keeps it off; a saved choice always
counts. A Hardcore or Randomized session has it on, as those profiles have the Ephemeral Moogles. An Era session has it
off and an Era+ session on (Hurami, the same day: "off in regular era and on in era plus"); Era+'s Ephemeral Moogles stay
off. The value goes into settings/main.lua, and the line's comment stays.
No screen needed. Run:  python dev\\launcher-tests\\test_porter_moogles_switch.py"""
import json
import os
import shutil
import sys
import tempfile

KIT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, KIT)
import launcher_core as core
import launcher_hardcore as hardcore
import launcher_presets as presets
import launcher_settings as settings

KEY = "main.PORTER_MOOGLES"
SIBLING = "main.EPHEMERAL_MOOGLES"
count = 0


def check(condition, what):
    global count
    assert condition, what
    count += 1


def loaded(saved):
    """What load_rates makes of a rates.json with these values (None = no file at all)."""
    here = tempfile.mkdtemp()
    if saved is not None:
        with open(core.rates_path(here), "w", encoding="utf-8") as f:
            json.dump(saved, f)
    return core.load_rates(here)


def saved_build(name, **changes):
    """A rates.json as an install holds it after picking a preset, without the key (it is new), plus any changes."""
    saved = core.apply_preset(dict(core.RATE_DEFAULTS), name)
    saved.pop(KEY)
    saved.update(changes)
    return saved


# --- the field, the defaults and the presets -------------------------------------------------------------------
field = next(f for f in core.RATE_FIELDS if f[0] == KEY)
check(field[1:3] == ("main.lua", "PORTER_MOOGLES"), "written to settings/main.lua as PORTER_MOOGLES")
check(field[4:] == (1, 0, 1, "int"), "a switch, on by default")
check(core.RATE_DEFAULTS[KEY] == 1, "on by default")
check(KEY not in core.PLAYER_HIDDEN_RATES, "players may change it")
check(KEY not in core.V4_DEFAULTS, "an install from before Era+ gets it too")
for name, build in presets.PRESETS.items():
    check(build[KEY] == build[SIBLING], f"{name}: the same as its Ephemeral Moogles")
check(presets.ERA_PLUS[KEY] == 1 and presets.EASY_MODE[KEY] == 1, "on in Era+ and Easy mode")
check(presets.ERA_CLASSIC[KEY] == 0, "off in Era Classic, the game as it was")

# --- what an install gets ------------------------------------------------------------------------------------
check(loaded(None)[KEY] == 1, "a new install: on")
check(loaded({"defaults_version": 6})[KEY] == 1, "an install that never saved the key: on")
check(loaded({"defaults_version": 1})[KEY] == 1, "the oldest installs: on")
check(loaded(saved_build("Era+"))[KEY] == 1, "an Era+ install: on")
check(loaded(saved_build("Easy mode"))[KEY] == 1, "an Easy mode install: on")
check(loaded(saved_build("Era Classic"))[KEY] == 0, "an Era Classic install: stays off")
check(loaded(saved_build("Era Classic", full_bags=True))[KEY] == 1, "full bags turned on: no longer Era Classic")
check(loaded(saved_build("Era Classic", **{KEY: 1}))[KEY] == 1, "an Era Classic player who turned it on keeps it on")
check(loaded(saved_build("Era+", **{KEY: 0}))[KEY] == 0, "an Era+ player who turned it off keeps it off")
check(core.apply_preset(loaded(None), "Era Classic")[KEY] == 0, "picking Era Classic turns it off")
check(core.apply_preset(loaded(saved_build("Era Classic")), "Era+")[KEY] == 1, "picking Era+ turns it on")

# --- the mode sessions: as the Ephemeral Moogles -----------------------------------------------------------------
mine_off, mine_on = dict(core.RATE_DEFAULTS, **{KEY: 0}), dict(core.RATE_DEFAULTS, **{KEY: 1})
for mode, perma, label in ((1, False, "Iron"), (2, False, "Steel"), (3, False, "Silver"), (4, False, "Randomized"),
                           (4, True, "Randomized permadeath")):
    session = hardcore.session_rates(KIT, mine_off, mode, perma)
    check(session[KEY] == 1, f"{label}: on, whatever your own rules say")
    check(session[KEY] == session[SIBLING], f"{label}: the same as its Ephemeral Moogles")
era = hardcore.session_rates(KIT, mine_on, hardcore.ERA)
check(era[KEY] == 0, "Era: off, whatever your own rules say")
check(era[KEY] == era[SIBLING], "Era: the same as its Ephemeral Moogles")
for mine, label in ((mine_off, "off"), (mine_on, "on")):
    plus = hardcore.session_rates(KIT, mine, hardcore.ERA, True)
    check(plus[KEY] == 1, f"Era+: on, with your own rules {label}")
    check(plus[SIBLING] == 0, "Era+: its Ephemeral Moogles stay off")
    check(plus["main.HOMEPOINT_TELEPORT"] == 1 and plus["map.EXP_RATE"] == 2.0 and plus["main.JEUNO_OP_WARP"] == 0,
          "Era+: its fast travel, its 2x and Era's closed Jeuno warp are as they were")
check(hardcore.ERA_PROFILE[KEY] == 0 and hardcore.ERA_PLUS_RATES[KEY] == 1, "Era's value is in its profile, Era+'s in its own rates")
check(all(KEY not in hardcore.SESSION_EXTRAS[name] for name in ("all", hardcore.ERA)),
      "not among the rules every mode gets: those would put it into an Era world too")
check(hardcore.session_rates(KIT, mine_off, 0)[KEY] == 0, "a regular PLAY keeps your own choice")

# --- the Rules page ----------------------------------------------------------------------------------------------
entry = next(e for e in settings.SETTINGS if KEY in e["keys"])
check((entry["page"], entry["section"], entry["label"]) == ("rules", "Comforts", "Porter Moogles"),
      "RULES > Comforts > Porter Moogles")
check("1,000 gil" in entry["tip"] and "Storage Slip" in entry["tip"], "the help says how the slips work")

# --- written to the server's settings ------------------------------------------------------------------------------
MAIN = ("xi = xi or {}\nxi.settings = xi.settings or {}\nxi.settings.main = {\n"
        "    EPHEMERAL_MOOGLES            = 1,     -- crystals\n"
        "    PORTER_MOOGLES               = 1,     -- storage slips\n}\n")
MAIN_OLD = "xi = xi or {}\nxi.settings = xi.settings or {}\nxi.settings.main = {\n    EPHEMERAL_MOOGLES            = 1,\n}\n"


def write_server(main_text):
    root = tempfile.mkdtemp(prefix="porter-")
    default = os.path.join(root, "settings", "default")
    os.makedirs(default)
    for name, text in (("main.lua", main_text), ("login.lua", "xi.settings.login = {\n}\n"),
                       ("map.lua", "xi.settings.map = {\n}\n")):
        with open(os.path.join(default, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    return root


for value in (1, 0):
    root = write_server(MAIN)
    messages = core.apply_rates(root, dict(core.RATE_DEFAULTS, **{KEY: value}))
    with open(os.path.join(root, "settings", "main.lua"), encoding="utf-8") as f:
        text = f.read()
    check(f"    PORTER_MOOGLES               = {value},     -- storage slips\n" in text,
          f"settings/main.lua gets PORTER_MOOGLES = {value}, comment kept")
    check("    EPHEMERAL_MOOGLES            = 1,     -- crystals\n" in text, "the Ephemeral Moogles line is left alone")
    check(not any("PORTER_MOOGLES" in m for m in messages), f"no message about the key ({messages})")
    shutil.rmtree(root)

# an older server has no such key: nothing is added to its file, and the launcher says the default stays
root = write_server(MAIN_OLD)
messages = core.apply_rates(root, dict(core.RATE_DEFAULTS))
with open(os.path.join(root, "settings", "main.lua"), encoding="utf-8") as f:
    check("PORTER_MOOGLES" not in f.read(), "an older server's settings are not given the key")
check(any("PORTER_MOOGLES not found" in m for m in messages), "an older server: one line says the key is not there")
shutil.rmtree(root)

print("porter moogles switch: %d checks passed" % count)
