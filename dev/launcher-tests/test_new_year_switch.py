"""The New Year's launcher switch (2026-12-18): on by default, has a place under Seasonal events, is written to
events_config.lua as new_year (where modules/custom/lua/new_year.lua reads it), is kept from a saved rates.json, and a
rate preset keeps the player's choice. No screen needed. Run:  python dev\\launcher-tests\\test_new_year_switch.py"""
import json
import os
import sys
import tempfile

KIT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, KIT)
import launcher_core as core
import launcher_settings as st

count = 0


def check(condition, what):
    global count
    assert condition, what
    count += 1


check(core.RATE_DEFAULTS.get("event_new_year") is True, "on by default")
entry = next((e for e in st.SETTINGS if "event_new_year" in e["keys"]), None)
check(entry is not None, "the switch has a place in the settings")
check(entry is not None and entry.get("section") == "Seasonal events", "under Seasonal events")


def events_config(rates):
    root = tempfile.mkdtemp()
    os.makedirs(os.path.join(root, "modules", "custom", "lua"))
    core.write_crowds_config(root, rates)
    with open(os.path.join(root, "modules", "custom", "lua", "events_config.lua"), encoding="utf-8") as f:
        return f.read()


on = events_config(dict(core.RATE_DEFAULTS))
check("new_year = true" in on, "written as on by default")
check("doll_festival = true" in on and "mode = 'date'" in on, "the other events are still written")
off = events_config(dict(core.RATE_DEFAULTS, event_new_year=False))
check("new_year = false" in off, "written as off when switched off")
check("doll_festival = true" in off, "switching it off leaves the Doll Festival alone")

check(core.apply_preset({"event_new_year": False}, "Era+")["event_new_year"] is False, "a preset keeps it off")
check(core.apply_preset({}, "Era+")["event_new_year"] is True, "a preset defaults it on")

here = tempfile.mkdtemp()
with open(os.path.join(here, "rates.json"), "w", encoding="utf-8") as f:
    json.dump({"event_new_year": False}, f)
check(core.load_rates(here).get("event_new_year") is False, "a saved off is kept")

print("test_new_year_switch: %d checks OK" % count)
