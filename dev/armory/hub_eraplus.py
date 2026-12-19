"""XI: Forever Offline hub: Era+ on the character pages (2026-12-19).

Era+ is mode 6 with [HC]Plus = 1 in the game. The launcher now sends that as "plus" in a card's "hardcore"; this lets
the hub keep it and show it: the chip and the page's description say "Era+", and Era and Era+ characters get their
shields on the portrait and in the lists (hc_era.png, hc_era_plus.png; Era had no shield on the site before).
A card without "plus" shows as before, so nothing changes for a launcher that does not send it yet.

Run on the hub:  python3 /root/xifo-hub-eraplus/hub_eraplus.py [folder]        (default /opt/xifo-armory)
The two shields must lie beside this file (or in its static folder). armory_service.py keeps a copy as
armory_service.py.before-eraplushub; every spot is checked first, and a file that does not compile is put back.
Running it again changes nothing. Then: systemctl restart xifo-armory
"""
import os
import py_compile
import shutil
import sys

ICONS = ("hc_era.png", "hc_era_plus.png")
OPS = (
    ('MODE_ICONS = {1: "hc_iron.png", 2: "hc_steel.png", 3: "hc_silver.png", 4: "hc_random.png"}\n',
     'MODE_ICONS = {1: "hc_iron.png", 2: "hc_steel.png", 3: "hc_silver.png", 4: "hc_random.png", 6: "hc_era.png"}\n'
     '\n\n'
     'def mode_name(hc):\n'
     '    """(2026-12-19) Era+ is Era (mode 6) with "plus", which the launcher sends from [HC]Plus."""\n'
     '    return "Era+" if hc.get("mode") == 6 and hc.get("plus") else MODES[hc["mode"]]\n'
     '\n\n'
     'def mode_icon(hc):\n'
     '    return "hc_era_plus.png" if hc.get("mode") == 6 and hc.get("plus") else MODE_ICONS[hc["mode"]]\n'),
    ('                            "start": num(hc.get("start"), 0, 4 * 10 ** 9)}\n',
     '                            "start": num(hc.get("start"), 0, 4 * 10 ** 9)}\n'
     '        if card["hardcore"]["mode"] == 6 and hc.get("plus"):\n'
     '            card["hardcore"]["plus"] = True   # (2026-12-19) Era+\n'),
    ('''    mode_img = f'<img class="mode" src="/armory/static/{MODE_ICONS[hc["mode"]]}" alt="{MODES[hc["mode"]]}">' if hc and hc["mode"] in MODE_ICONS else ""\n''',
     '''    mode_img = f'<img class="mode" src="/armory/static/{mode_icon(hc)}" alt="{mode_name(hc)}">' if hc and hc["mode"] in MODE_ICONS else ""\n'''),
    ('''        chips.append(f'<span class="chip hc">{MODES[hc["mode"]]}{" hardcore" if hc["mode"] in (1, 2, 3) else ""}</span>')\n''',
     '''        chips.append(f'<span class="chip hc">{mode_name(hc)}{" hardcore" if hc["mode"] in (1, 2, 3) else ""}</span>')\n'''),
    ('''(f', {MODES[hc["mode"]]}' + (" mode" if hc["mode"] != 6 else "") if hc else "")\n''',
     '''(f', {mode_name(hc)}' + (" mode" if hc["mode"] != 6 else "") if hc else "")\n'''),
    ('''                 + (f' <img class="m" src="/armory/static/{MODE_ICONS[hc["mode"]]}" alt="{MODES[hc["mode"]]}">' if hc and hc["mode"] in MODE_ICONS else "")\n''',
     '''                 + (f' <img class="m" src="/armory/static/{mode_icon(hc)}" alt="{mode_name(hc)}">' if hc and hc["mode"] in MODE_ICONS else "")\n'''),
)


def main(folder):
    here = os.path.dirname(os.path.abspath(__file__))
    target = os.path.join(folder, "armory_service.py")
    static = os.path.join(folder, "static")
    if not os.path.isfile(target) or not os.path.isdir(static):
        print(f"{folder}: no armory_service.py or no static folder here. Nothing changed.")
        return 1
    icons = {}
    for name in ICONS:
        found = [p for p in (os.path.join(here, name), os.path.join(here, "static", name)) if os.path.isfile(p)]
        if not found:
            print(f"{name} is not beside this file. Nothing changed.")
            return 1
        icons[name] = found[0]
    with open(target, encoding="utf-8", newline="") as f:
        text = f.read()
    done = "def mode_name(hc):" in text
    if not done:
        for old, _ in OPS:
            if text.count(old) != 1:
                print(f"armory_service.py: this line is there {text.count(old)} time(s), not once. Nothing changed.\n  {old.strip()[:110]}")
                return 1
    for name, src in icons.items():
        dst = os.path.join(static, name)
        if os.path.abspath(src) != os.path.abspath(dst):
            shutil.copyfile(src, dst)
            os.chmod(dst, 0o644)
    if done:
        print("armory_service.py already has Era+. The shields are in place. Nothing else changed.")
        return 0
    for old, new in OPS:
        text = text.replace(old, new)
    backup = target + ".before-eraplushub"
    if not os.path.exists(backup):
        shutil.copyfile(target, backup)
    with open(target, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    try:
        py_compile.compile(target, doraise=True)
    except py_compile.PyCompileError as e:
        shutil.copyfile(backup, target)
        print(f"armory_service.py did not compile afterwards and was put back: {e.msg.strip()[:200]}")
        return 1
    print(f"armory_service.py: {len(OPS)} spots changed, the two shields are in static. Now: systemctl restart xifo-armory")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "/opt/xifo-armory"))
