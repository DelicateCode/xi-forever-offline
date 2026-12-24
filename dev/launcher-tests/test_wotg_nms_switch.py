"""The "WotG-era NMs in older areas" switch (2026-12-20): off by default. On uncomments the custom/data/wotg_nms line of
modules/init.txt (the server ships it commented out) and writes main.ENABLE_WOTG_NMS = 1; off comments the line out
again and writes 0 (or 1 while Wings of the Goddess itself is on, as its recipes were open under WOTG). An off switch
never adds the line; an init.txt without it gets it when on. While the patch names a template the server data no
longer has, the line stays off (the map server would stop at start). A preset keeps the player's choice.
No screen needed. Run:  python dev\\launcher-tests\\test_wotg_nms_switch.py"""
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


SHIPPED = ("era/data\r\nphoenix/data\r\n\r\n# WotG-era notorious monsters in older areas (Nov 2009): a data patch\r\n"
           "# custom/data/wotg_nms\r\n\r\n# Sql\r\ncustom/sql/wotg_nms_recipes.sql\r\n\r\n# Loaded LAST: overrides here win\r\ncustom/late\r\n")
PATCH = "# Generated\n\ntemplates:\n\n  Tococo:\n    content: null\n"
CORE = "# core\n\ntemplates:\n\n  Tococo:\n    id: 5419\n    content: wotg\n\nspawns:\n  - id: 17215000\n    template: Tococo\n"
MAIN = "xi.settings.main =\n{\n    RESTRICT_CONTENT = 0,\n    ENABLE_WOTG      = 1,\n    ENABLE_WOTG_NMS  = 0, -- note\n}\n"


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def read(path):
    with open(path, "r", encoding="utf-8", newline="") as f:
        return f.read()


def server(init_text=SHIPPED, with_patch=True, core_zone=CORE):
    root = tempfile.mkdtemp()
    os.makedirs(os.path.join(root, "modules", "custom", "late"))
    write(os.path.join(root, "modules", "init.txt"), init_text)
    if with_patch:
        write(os.path.join(root, "modules", "custom", "data", "wotg_nms", "zones", "south_gustaberg", "mobs.yaml"), PATCH)
    write(os.path.join(root, "data", "zones", "south_gustaberg", "mobs.yaml"), core_zone)
    return root


def init(root):
    return read(os.path.join(root, "modules", "init.txt"))


check(core.RATE_DEFAULTS.get("wotg_nms") is False, "off by default")
check(any(e["key"] == "wotg_nms" and e["page"] == "rules" and e["section"] == "Notorious monsters" and e["kind"] == st.SWITCH
          for e in st.SETTINGS), "a switch on the Rules page, Notorious monsters")
check("ENABLE_WOTG_NMS" in core.MAIN_OPTIONAL_KEYS, "an older server without the key: no message")
import launcher_hardcore as hc
check(hc.ERA_PROFILE.get("wotg_nms") is False, "the Era and Era+ modes keep the 75 era's world: no WotG-era NMs")

# the shipped init.txt: off changes nothing, on uncomments only the module line, off comments it out again
root = server()
check(core.ensure_wotg_nms(root, False) is None, "off: nothing to do")
check(init(root) == SHIPPED, "off: init.txt untouched")
check(core.ensure_wotg_nms(root, True) == "custom/data/wotg_nms: switched on", "switched on")
on = init(root)
check("\r\ncustom/data/wotg_nms\r\n" in on and "# custom/data/wotg_nms" not in on, "line active, CRLF kept")
check(on.replace("\r\ncustom/data/wotg_nms\r\n", "\r\n# custom/data/wotg_nms\r\n") == SHIPPED, "nothing else changed")
check(core.ensure_wotg_nms(root, True) is None, "on again: no change")
check(core.ensure_wotg_nms(root, False) == "custom/data/wotg_nms: switched off", "switched off")
check(init(root) == SHIPPED, "back as shipped")

# an init.txt without the line: added above the Loaded LAST block when on, never when off
base = "era/data\r\n\r\n# Loaded LAST: overrides here win\r\ncustom/late\r\n"
root = server(base)
check(core.ensure_wotg_nms(root, False) is None and init(root) == base, "off and missing: nothing added")
check(core.ensure_wotg_nms(root, True) == "custom/data/wotg_nms: added to modules/init.txt", "added when on")
text = init(root)
check(text.index("\r\ncustom/data/wotg_nms\r\n") < text.index("# Loaded LAST"), "before the Loaded LAST block")
check(core.WOTG_NMS_COMMENT in text, "with its comment")

# a server without the patch folder (before the switch): nothing switched
root = server(with_patch=False)
check(core.ensure_wotg_nms(root, True) is None and init(root) == SHIPPED, "no patch folder: init.txt untouched")

# a template the server data lost: refused, and a line that was on goes off
root = server(core_zone=CORE.replace("Tococo", "Tococo_Renamed"))
check(core.wotg_nms_missing_templates(root) == ["south_gustaberg/Tococo"], "the lost template is named")
note = core.ensure_wotg_nms(root, True)
check(note is not None and note.startswith("WotG-era NMs: left off") and "south_gustaberg/Tococo" in note, note)
check(init(root) == SHIPPED, "refused: line stays commented out")
write(os.path.join(root, "modules", "init.txt"), SHIPPED.replace("# custom/data/wotg_nms", "custom/data/wotg_nms"))
note = core.ensure_wotg_nms(root, True)
check("switched off" in note and init(root) == SHIPPED, "refused: a line that was on is switched off")
check(core.wotg_nms_missing_templates(server()) == [], "nothing missing in a matching server")
check(core.wotg_nms_missing_templates(server(core_zone=CORE.replace("  Tococo:\n", "  Tococo: # Needs captures\n"))) == [],
      "a template line with a trailing comment still counts")

# settings: main.ENABLE_WOTG_NMS follows the switch, or Wings of the Goddess itself
def written_main(rates, core_zone=CORE):
    root = server(core_zone=core_zone)
    write(os.path.join(root, "settings", "default", "main.lua"), MAIN)
    for name in ("map.lua", "login.lua"):
        write(os.path.join(root, "settings", "default", name), "xi.settings.x =\n{\n}\n")
    messages = core.apply_rates(root, rates)
    return read(os.path.join(root, "settings", "main.lua")), init(root), messages


main, text, messages = written_main(dict(core.RATE_DEFAULTS))
check("ENABLE_WOTG_NMS  = 0," in main, "off: ENABLE_WOTG_NMS = 0")
check("# custom/data/wotg_nms" in text, "off: line stays commented out")
check(not any("ENABLE_WOTG_NMS" in m for m in messages), "no message about the key")
main, text, _ = written_main(dict(core.RATE_DEFAULTS, wotg_nms=True))
check("ENABLE_WOTG_NMS  = 1," in main, "on: ENABLE_WOTG_NMS = 1")
check("\r\ncustom/data/wotg_nms\r\n" in text, "on: line active after a launch")
main, _, _ = written_main(dict(core.RATE_DEFAULTS, **{"main.ENABLE_WOTG": 1}))
check("ENABLE_WOTG_NMS  = 1," in main, "Wings of the Goddess on: its recipes stay open")
main, text, messages = written_main(dict(core.RATE_DEFAULTS, wotg_nms=True), CORE.replace("Tococo", "Tococo_Renamed"))
check("ENABLE_WOTG_NMS  = 0," in main and "# custom/data/wotg_nms" in text, "refused: monsters and recipes both stay off")
check(any(m.startswith("WotG-era NMs: left off") for m in messages), "refused: the launcher says why")

# load_rates keeps the saved choice; a preset keeps the player's choice
here = tempfile.mkdtemp()
write(os.path.join(here, "rates.json"), '{"wotg_nms": true}')
check(core.load_rates(here)["wotg_nms"] is True, "saved choice loaded")
check(core.apply_preset({"wotg_nms": True}, "Era+")["wotg_nms"] is True, "a preset keeps the NMs on")
check(core.apply_preset({}, "Era+")["wotg_nms"] is False, "a preset defaults them off")

print(f"test_wotg_nms_switch: {count} checks passed")
