"""Optional jobs per mode (2026-12-27, Hurami: "include randomized and hardcore modes (if switched on in the launcher)
but keep it off for era and era +"; later that day: "lets make sure era + characters can play the new sch dnc run and geo
additions, as well"): main.ENABLE_SCH_DNC and main.ENABLE_GEO_RUN follow the player's own switch in an Iron, Steel,
Silver, Randomized (with and without permadeath) or Era+ session and are off in an Era session.
No screen needed. Run:  python dev\\launcher-tests\\test_optional_jobs_modes.py"""
import os
import sys

KIT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, KIT)
import launcher_core as core
import launcher_hardcore as hardcore
import launcher_settings as settings

KEYS = ("main.ENABLE_SCH_DNC", "main.ENABLE_GEO_RUN")
count = 0


def check(condition, what):
    global count
    assert condition, what
    count += 1


def session(mode, perma, value):
    rates = dict(core.RATE_DEFAULTS)
    for key in KEYS:
        rates[key] = value
    return hardcore.session_rates(KIT, rates, mode, perma)


for key in KEYS:
    check(core.RATE_DEFAULTS[key] == 0, key + ": off by default")
    check(key not in hardcore.SESSION_EXTRAS["all"], key + ": not decided for every mode")
    check(hardcore.SESSION_EXTRAS[hardcore.ERA][key] == 0, key + ": off for Era")
    for mode in (1, 2, 3, 4, "perma"):
        check(key not in hardcore.SESSION_EXTRAS[mode], "%s: the player's choice in mode %s" % (key, mode))
    for mode, perma, name in ((1, False, "Iron"), (2, False, "Steel"), (3, False, "Silver"), (4, False, "Randomized"),
                              (4, True, "Randomized with permadeath"), (hardcore.ERA, True, "Era+")):
        check(session(mode, perma, 1)[key] == 1, "%s: on stays on in %s" % (key, name))
        check(session(mode, perma, 0)[key] == 0, "%s: off stays off in %s" % (key, name))
    check(session(hardcore.ERA, False, 1)[key] == 0, key + ": off in Era though the switch is on")
    tip = next(entry["tip"] for entry in settings.SETTINGS if entry["key"] == key)
    check("Era characters never have them" in tip and "Era+" not in tip and "Hardcore" not in tip, key + ": the tip names Era only")

# nothing else of Era's world is loosened for Era+ by this
for key, value in hardcore.SESSION_EXTRAS[hardcore.ERA].items():
    if key not in KEYS:
        check(session(hardcore.ERA, True, 1)[key] == value, key + ": Era+ keeps Era's value")
check(session(hardcore.ERA, True, 1)["main.ENABLE_WOTG"] == 0 and session(hardcore.ERA, True, 1)["main.ENABLE_SOA"] == 0,
      "Era+ opens the jobs, not their expansions")

print("optional jobs modes: %d checks passed" % count)
