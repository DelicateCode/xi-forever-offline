"""XI: Forever Offline hub: faster state saves (2026-12-18: /armory/api/list took 5-7 s again, launcher syncs timed out).

Every save used json.dump(data, file). Python writes that in many small pieces with its slow encoder; for the armory's
state (5 MB and growing) that is several times slower than json.dumps(data) and one write, and the save runs under the
armory's one lock. This changes those lines, and nothing else, in the hub's own files. The bytes written are the same.

Run on the hub:  python3 /root/hub_fastsave.py [folder]        (default /opt/xifo-armory)
Each changed file keeps a copy as <name>.before-fastsave; a file that does not compile afterwards is put back.
Then: systemctl restart xifo-armory
"""
import os
import py_compile
import re
import shutil
import sys

FILES = ("armory_service.py", "ventures_hub.py", "app_gear_hub.py", "recruit_merits_hub.py", "tackle_hub.py",
         "tetra_hub.py", "crystalboy_hub.py", "app_gambits_hub.py")
# <indent>json.dump(<what>, <handle>[, separators=(",", ":")])   ->   <indent><handle>.write(json.dumps(<what>[, ...]))
LINE = re.compile(r'^(?P<indent>[ \t]+)json\.dump\((?P<what>.+), (?P<handle>f|handle)(?P<sep>, separators=\(",", ":"\))?\)[ \t]*$')


def change(text):
    out, changed = [], 0
    for line in text.split("\n"):
        m = LINE.match(line)
        if m:
            line = f'{m["indent"]}{m["handle"]}.write(json.dumps({m["what"]}{m["sep"] or ""}))'
            changed += 1
        out.append(line)
    return "\n".join(out), changed


def main(folder):
    total = 0
    for name in FILES:
        path = os.path.join(folder, name)
        if not os.path.isfile(path):
            continue
        with open(path, encoding="utf-8", newline="") as handle:
            text = handle.read()
        new, changed = change(text)
        if not changed:
            print(f"{name}: nothing to change")
            continue
        backup = path + ".before-fastsave"
        if not os.path.exists(backup):
            shutil.copy2(path, backup)
        with open(path, "w", encoding="utf-8", newline="") as handle:
            handle.write(new)
        try:
            py_compile.compile(path, doraise=True)
        except Exception as e:
            shutil.copy2(backup, path)
            print(f"{name}: put back, it did not compile ({e})")
            continue
        total += changed
        print(f"{name}: {changed} save(s) changed")
    print(f"{total} in all." + (" Now: systemctl restart xifo-armory" if total else ""))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "/opt/xifo-armory")
