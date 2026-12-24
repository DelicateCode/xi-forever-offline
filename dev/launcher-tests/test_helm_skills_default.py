"""Gathering skills (main.HELM_SKILLS, 2026-12-23): on by default for a new install and for one that was already there,
on in Era+ and Easy mode, off in Era Classic and in every Hardcore session. An install that plays Era Classic (classic
bags, classic stacks, no Home Point teleports) and never saved the key keeps it off; a saved choice always counts.
No screen needed. Run:  python dev\\launcher-tests\\test_helm_skills_default.py"""
import json
import os
import sys
import tempfile

KIT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, KIT)
import launcher_core as core
import launcher_hardcore as hardcore
import launcher_presets as presets

KEY = "main.HELM_SKILLS"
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


field = next(f for f in core.RATE_FIELDS if f[0] == KEY)
check(field[4] == 1, "the field's own default is on")
check(core.RATE_DEFAULTS[KEY] == 1, "on by default")
check(presets.ERA_PLUS[KEY] == 1 and presets.EASY_MODE[KEY] == 1, "on in Era+ and Easy mode")
check(presets.ERA_CLASSIC[KEY] == 0, "off in Era Classic, the game as it was")
check(KEY not in core.V4_DEFAULTS, "an install from before Era+ gets it too")
check(hardcore.SESSION_EXTRAS["all"][KEY] == 0, "off in every Hardcore session")

check(loaded(None)[KEY] == 1, "a new install: on")
check(loaded({"defaults_version": 6})[KEY] == 1, "an install that never saved the key: on")
check(loaded({"defaults_version": 1})[KEY] == 1, "the oldest installs: on")
check(loaded(saved_build("Era+"))[KEY] == 1, "an Era+ install: on")
check(loaded(saved_build("Easy mode"))[KEY] == 1, "an Easy mode install: on")
check(loaded(saved_build("Era Classic"))[KEY] == 0, "an Era Classic install: stays off")
check(loaded(saved_build("Era Classic", **{"map.EXP_RATE": 2.0}))[KEY] == 0, "Era Classic with its own rates: stays off")
check(loaded(saved_build("Era Classic", full_bags=True))[KEY] == 1, "full bags turned on: no longer Era Classic")
check(loaded(saved_build("Era Classic", **{KEY: 1}))[KEY] == 1, "an Era Classic player who turned it on keeps it on")
check(loaded(saved_build("Era+", **{KEY: 0}))[KEY] == 0, "an Era+ player who turned it off keeps it off")

check(core.apply_preset(loaded(None), "Era Classic")[KEY] == 0, "picking Era Classic turns it off")
check(core.apply_preset(loaded(saved_build("Era Classic")), "Era+")[KEY] == 1, "picking Era+ turns it on")

print("helm skills default: %d checks passed" % count)
