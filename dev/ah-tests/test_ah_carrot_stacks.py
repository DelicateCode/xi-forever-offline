"""ah_sim.py: the auction house always has a stack of Vomp Carrots and of Zegham Carrots (2026-12-23, Discord Hexblood:
"stacks of Vomp Carrots & Zegham Carrots"; Hurami: "yeah lets do it"). Chocobo feed is used by the dozen, but one carrot
costs a little more than the price up to which a stackable item gets a full stack (stock.max_stack_unit_price), so
only singles were for sale. A stand-in database (sqlite in memory); the kit's real price file is read, nothing is written.
  python test_ah_carrot_stacks.py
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


class Conn:
    """sqlite behind the two calls ah_sim makes on a connection."""

    def __init__(self):
        self.db = sqlite3.connect(":memory:")
        self.db.executescript("""
            CREATE TABLE item_basic (itemid INT, name TEXT, stackSize INT, BaseSell INT, aH INT);
            CREATE TABLE item_equipment (itemId INT, level INT, ilevel INT, su_level INT);
            CREATE TABLE auction_house (id INTEGER PRIMARY KEY, itemid INT, stack INT, seller INT, seller_name TEXT,
                date INT, price INT, buyer_name TEXT, sale INT, sell_date INT);
        """)

    def cursor(self):
        return self.db.cursor()

    def commit(self):
        self.db.commit()


def run_sql(conn, sql, params=()):
    cur = conn.db.cursor()
    cur.execute(sql.replace("%s", "?"), params)
    return cur.fetchall()


ah_sim.query = run_sql
ah_sim.out_of_era_scrolls = lambda conn, era: set()
ah_sim.price_rate = lambda here=None: 1.0
ah_sim.unsold_buyer = lambda conn: None

VOMP, ZEGHAM, PRICEY, CHEAP, ONE = 5607, 5608, 5609, 5610, 5611
conn = Conn()
# the two carrots as the server has them (stack of 12, what an NPC pays), and three stand-ins beside them: something else
# that costs as much, something cheap, and something that does not stack
for row in ((VOMP, "vomp_carrot", 12, 441), (ZEGHAM, "zegham_carrot", 12, 437), (PRICEY, "pricey_thing", 12, 441),
            (CHEAP, "cheap_thing", 12, 20), (ONE, "single_thing", 1, 441)):
    conn.db.execute("INSERT INTO item_basic VALUES (?, ?, ?, ?, 46)", row)

settings = json.loads(json.dumps(ah_sim.DEFAULTS))
with open(os.path.join(KIT, "ah_prices.json"), encoding="utf-8-sig") as f:
    data = json.load(f)
market = {int(k): v for k, v in data["items"].items()}
items = ah_sim.eligible_items(conn, settings, {"items": market})

print("== which items get a full stack")
check(ah_sim.ALWAYS_STACK_IDS == frozenset({VOMP, ZEGHAM}), "the two carrots, and only they, are always stocked by the stack")
# with the server's real items (2026-12-23) one carrot comes to 3,352 and 3,321 gil: over the 3,000 of the kit's settings
usual = json.loads(json.dumps(ah_sim.DEFAULTS))
check(usual["stock"]["max_stack_unit_price"] == 3000, "the kit's own limit for a full stack is 3,000 gil a piece")
for item_id, name, real in ((VOMP, "Vomp Carrot", 3352), (ZEGHAM, "Zegham Carrot", 3321)):
    as_played = ah_sim.Item(item_id, name, 12, 441, 0, False, real)
    check(ah_sim.stocks_stacks(as_played, usual), f"{name} at its real price ({real}): a stack is stocked")
check(not ah_sim.stocks_stacks(ah_sim.Item(PRICEY, "pricey_thing", 12, 441, 0, False, 3352), usual),
      "anything else at that price: no stack, as before")
# the stand-in world prices from its own few items, so its limit is set under what a carrot costs there
limit = settings["stock"]["max_stack_unit_price"] = min(items[VOMP].fair, items[ZEGHAM].fair) - 1
for item_id, name in ((VOMP, "Vomp Carrot"), (ZEGHAM, "Zegham Carrot")):
    item = items[item_id]
    check(item.stack_size == 12 and not item.stack_fair, f"{name}: a stack of 12 with no market price for the stack")
    check(item.fair > limit, f"{name}: one costs {item.fair}, more than the {limit} up to which stacks are stocked here")
    check(ah_sim.stocks_stacks(item, settings), f"{name}: a stack is stocked all the same")
check(not ah_sim.stocks_stacks(items[PRICEY], settings), "another item at that price: no stack, as before")
check(ah_sim.stocks_stacks(items[CHEAP], settings), "a cheap item: a stack, as before")
check(not ah_sim.stocks_stacks(items[ONE], settings), "an item that does not stack: never")
check(not ah_sim.stocks_stacks(ah_sim.Item(VOMP, "vomp_carrot", 1, 441, 0, False, 3000), settings),
      "a carrot in a world where it did not stack: no stack")

print("== what the simulator lists")
rng = random.Random(7)
added = ah_sim.stock(conn, settings, items, 1_700_000_000, rng=rng)
rows = run_sql(conn, "SELECT itemid, stack, price, seller, sale FROM auction_house")
by = {}
for item_id, stack, price, seller, sale in rows:
    by.setdefault((item_id, stack), []).append(price)
check(added == len(rows) and all(seller == 0 and sale == 0 for *_x, seller, sale in rows), "only the simulator's own unsold listings")
jitter = settings["stock"]["price_jitter"]
for item_id, name in ((VOMP, "Vomp Carrot"), (ZEGHAM, "Zegham Carrot")):
    item = items[item_id]
    stacks, singles = by.get((item_id, 1), []), by.get((item_id, 0), [])
    check(len(stacks) == 1, f"{name}: one stack listed ({stacks})")
    check(len(singles) == ah_sim.target_depth(item, settings["stock"]), f"{name}: its singles as before ({len(singles)})")
    low, high = item.fair * 12 * 0.9 * (1 - jitter) - 12, item.fair * 12 * 0.9 * (1 + jitter) + 12
    check(stacks and low <= stacks[0] <= high, f"{name}: the stack costs 12 carrots less a tenth, give or take ({stacks})")
    check(stacks and stacks[0] > item.basesell * 12, f"{name}: never under what an NPC pays for twelve")
check((PRICEY, 1) not in by and (CHEAP, 1) in by and (ONE, 1) not in by, "the stand-ins: stacks as before")
again = ah_sim.stock(conn, settings, items, 1_700_000_060, rng=rng)
check(again == 0, f"a second cycle adds nothing: the stacks are there ({again})")
# a carrot stack sells: the next cycle puts one up again
conn.db.execute("UPDATE auction_house SET sale = price, buyer_name = 'Someone' WHERE itemid = ? AND stack = 1", (VOMP,))
check(ah_sim.stock(conn, settings, items, 1_700_000_120, rng=rng) == 1, "a sold stack is put up again")

print("== the player's own stack is bought at the stack's price")
conn.db.execute("INSERT INTO auction_house (itemid, stack, seller, seller_name, date, price, buyer_name, sale, sell_date) "
                "VALUES (?, 1, 21828, 'Hexblood', 0, ?, NULL, 0, 0)", (VOMP, items[VOMP].fair * 12 // 2))
bought = ah_sim.buy_player_listings(conn, settings, items, 1_700_009_999, rng=random.Random(1))
check(bought == 1, "a player's stack of carrots listed at half price finds a buyer")

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
