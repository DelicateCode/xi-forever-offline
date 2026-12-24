"""ah_sim.py: a crystal cluster costs a stack of its crystals and 200 gil more (2026-12-23, Kiko and Hurami: gathering can
bring clusters now, main.HELM_SKILLS, and the market's own cluster prices made that easy gil).
Reads the kit's real price file; the database is a stand-in (sqlite in memory).
  python test_ah_clusters.py
"""
import json
import os
import random
import sqlite3
import sys

KIT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, KIT)
import ah_sim  # noqa: E402

passed = failed = 0


def check(ok, label):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print("FAIL:", label)


def run_sql(conn, sql, params=()):
    cur = conn.cursor()
    cur.execute(sql.replace("%s", "?"), params)
    return cur.fetchall()


ah_sim.query = run_sql
ah_sim.out_of_era_scrolls = lambda conn, era: set()
RATE = [1.0]
ah_sim.price_rate = lambda here=None: RATE[0]
NAMES = ("fire", "ice", "wind", "earth", "lightning", "water", "light", "dark")


def world(stack):
    conn = sqlite3.connect(":memory:")
    conn.executescript("""
        CREATE TABLE item_basic (itemid INT, name TEXT, stackSize INT, BaseSell INT, aH INT);
        CREATE TABLE item_equipment (itemId INT, level INT, ilevel INT, su_level INT);
    """)
    for i, name in enumerate(NAMES):
        conn.execute("INSERT INTO item_basic VALUES (?, ?, ?, 1, 35)", (4096 + i, name + "_crystal", stack))
        conn.execute("INSERT INTO item_basic VALUES (?, ?, ?, 1, 35)", (4104 + i, name + "_cluster", stack))
    return conn


settings = json.loads(json.dumps(ah_sim.DEFAULTS))
settings["era"]["stock_all_visible"] = True
with open(os.path.join(KIT, "ah_prices.json"), encoding="utf-8-sig") as f:
    market = {int(k): v for k, v in json.load(f)["items"].items()}

items = ah_sim.eligible_items(world(12), settings, {"items": market})
for i, name in enumerate(NAMES):
    crystal, cluster = items[4096 + i], items[4104 + i]
    check(cluster.fair == crystal.stack_fair + 200, f"{name}: {cluster.fair} is the crystal stack ({crystal.stack_fair}) + 200")
    check(cluster.stack_fair == 12 * cluster.fair and cluster.source == "crystals", f"{name}: twelve of them cost twelve times that")
check(items[4104].fair == 3800, f"a Fire Cluster is 3,800 at the market's prices of today (got {items[4104].fair})")

big = ah_sim.eligible_items(world(99), settings, {"items": market})
check(all(abs(big[4104 + i].fair - (big[4096 + i].stack_fair * 12 // 99 + 200)) <= 1 for i in range(8)), "with stacks of 99 it is still twelve crystals")

RATE[0] = 2.0
double = ah_sim.eligible_items(world(12), settings, {"items": market})
check(double[4104].fair == double[4096].stack_fair + 200 and double[4096].stack_fair == 2 * items[4096].stack_fair, "the auction price rate counts once, through the crystals")
RATE[0] = 1.0

bare = ah_sim.eligible_items(world(12), settings, {"items": {k: v for k, v in market.items() if k != 4096}})
check(bare[4104].source != "crystals" and bare[4105].source == "crystals", "without a crystal stack price a cluster keeps its own")

rng = random.Random(7)
prices = [ah_sim.listing_price(items[4104], False, settings, rng) for _ in range(200)]
check(3200 < min(prices) and max(prices) < 4400, f"listings stay around it ({min(prices)} to {max(prices)})")
check("+clusters" in ah_sim.PRICE_RULES and ah_sim.PRICE_RULES in ah_sim.price_stamp({"source": "x", "fetched": 1}), "the price stamp changed, so the bots restock at the new prices")
check("crystals" in ah_sim.WHY and "crystals" in ah_sim.report(items, settings), "the report knows the rule")

if "-v" in sys.argv:
    print([(n, items[4096 + i].stack_fair, items[4104 + i].fair, items[4104 + i].stack_fair) for i, n in enumerate(NAMES)])
print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
