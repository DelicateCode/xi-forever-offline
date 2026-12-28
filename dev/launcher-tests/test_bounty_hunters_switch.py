"""The "Goblin Bounty Hunters" switch (2026-12-27): on by default (the era), on the Rules page under Notorious monsters >
Regular monsters. It writes main.BOUNTY_HUNTERS (1 / 0); an older server without the key gets no message. A preset keeps
the player's choice.
No screen needed. Run:  python dev\\launcher-tests\\test_bounty_hunters_switch.py"""
import os
import re
import sys
import tempfile

KIT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, KIT)
import launcher_core as core
import launcher_settings as st

KEY = "main.BOUNTY_HUNTERS"
count = 0


def check(condition, what):
    global count
    assert condition, what
    count += 1


def applied(value, main_text):
    """What settings/main.lua says after a PLAY with the switch at value, and the messages about it."""
    with tempfile.TemporaryDirectory() as root:
        os.makedirs(os.path.join(root, "settings", "default"))
        with open(os.path.join(root, "settings", "default", "main.lua"), "w", encoding="utf-8") as f:
            f.write(main_text)
        rates = dict(core.RATE_DEFAULTS)
        rates[KEY] = value
        messages = [m for m in core.apply_rates(root, rates) if "BOUNTY_HUNTERS" in m]
        with open(os.path.join(root, "settings", "main.lua"), encoding="utf-8") as f:
            found = re.search(r"(?m)^\s*BOUNTY_HUNTERS\s*=\s*(\S+?),", f.read())
        return found and found.group(1), messages


MAIN = "xi.settings.main =\n{\n    BOUNTY_HUNTERS = 1, -- note\n}\n"
check(core.RATE_DEFAULTS.get(KEY) == 1, "on by default")
entry = [e for e in st.SETTINGS if e["key"] == KEY]
check(len(entry) == 1 and entry[0]["page"] == "rules" and entry[0]["kind"] == st.FLAG, "one switch on the Rules page")
check(applied(0, MAIN) == ("0", []), "off: written as 0")
check(applied(1, MAIN) == ("1", []), "on: written as 1")
check(applied(0, "xi.settings.main =\n{\n}\n") == (None, []), "an older server without the key: no message")
for name in core.PLAYER_RATE_PRESETS:
    check(core.apply_preset({KEY: 0}, name)[KEY] == 0, f"{name}: keeps the player's choice")
    check(core.apply_preset({}, name)[KEY] == 1, f"{name}: on when never chosen")
print(f"test_bounty_hunters_switch: {count} checks passed")
