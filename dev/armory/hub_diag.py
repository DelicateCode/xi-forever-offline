"""XI: Forever Offline hub check (2026-12-16, Hasuko: the app's sends time out and today's progress is gone).

Run on the hub:  python3 /tmp/hub_diag.py <character name> [more names]
Reads only. Prints: which armory_service.py is running, how fast the armory answers, and for the named characters'
owner: the phone reports waiting for the launcher and the ones the launcher already took in today.
"""
import hashlib
import json
import os
import sys
import time
import urllib.request

DATA = "/var/lib/xifo-armory"
CODE = "/opt/xifo-armory/armory_service.py"


def ago(t):
    return time.strftime("%m-%d %H:%M UTC", time.gmtime(t)) if t else "?"


with open(CODE, "rb") as handle:
    print("armory_service.py md5", hashlib.md5(handle.read()).hexdigest(), "changed", ago(os.path.getmtime(CODE)))

for path in ("/armory/health", "/armory/api/list"):
    start = time.time()
    try:
        with urllib.request.urlopen("http://127.0.0.1:54302" + path, timeout=30) as res:
            res.read()
            print(f"{path}: {res.status} in {time.time() - start:.1f} s")
    except Exception as e:                      # a timeout here means the armory's lock is held
        print(f"{path}: FAILED after {time.time() - start:.1f} s ({e})")

state_path = os.path.join(DATA, "state.json")
print("state.json", os.path.getsize(state_path) // 1024, "KB, changed", ago(os.path.getmtime(state_path)))
market = os.path.join(DATA, "market")
if os.path.isdir(market):
    sizes = sorted((os.path.getsize(os.path.join(market, n)) for n in os.listdir(market)), reverse=True)
    print("markets:", len(sizes), "files, biggest", [s // 1024 for s in sizes[:5]], "KB")

with open(state_path, encoding="utf-8") as handle:
    state = json.load(handle)

owners = set()
for name in sys.argv[1:]:
    owner = state.get("names", {}).get(name.lower())
    print(f"{name}: {'found' if owner else 'NOT FOUND'}")
    if owner:
        owners.add(owner)

for owner in owners:
    mine = sorted(n for n, o in state.get("names", {}).items() if o == owner)
    print("\ncharacters of this owner:", ", ".join(mine))
    queue = state.get("queue", {}).get(owner, [])
    print("reports waiting for the launcher:", len(queue))
    for r in queue[-40:]:
        craft = r.get("craft") or {}
        made = sum(int(c.get("count", 0)) for c in craft.get("made", []) if isinstance(c, dict))
        print(f"  {ago(r.get('made'))} {r.get('char')}: {sum(c['count'] for c in r.get('catches', []))} catches, "
              f"fishing +{r.get('skill', 0)}, {made} crafts, craft keys {sorted(craft)[:8]}")
    done = state.get("done", {}).get(owner, [])
    print("report ids the launcher has taken in (kept):", len(done), "last:", done[-5:])
