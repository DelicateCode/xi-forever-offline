"""ah_sim.py: a stack and its pieces always agree (2026-12-04; peachy_lili, Meli: 99 Gysahl Greens for less than a few of
them fetch one by one). HorizonXI's single and stack price are separate numbers; the market here buys whatever is listed
at its price, so a gap between the two was free gil. A stand-in database (sqlite in memory); nothing is written outside
a temporary folder, nothing is downloaded.
  python test_ah_stack_prices.py
"""
import io
import json
import os
import random
import sqlite3
import sys
import tempfile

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


LOW, HIGH = ah_sim.STACK_LOW, ah_sim.STACK_HIGH


def in_band(single, stack, size):
    return LOW * single * size <= stack <= HIGH * single * size


print("== market_pair: the two prices of one item")
pair = ah_sim.market_pair
check(pair(4096, 300, 3000, 12) == (300, 3000), "a stack at 83% of its pieces is left alone")
check(pair(1, 100, 1200, 12) == (100, 1200) and pair(1, 100, 900, 12) == (100, 900), "the edges of the range (100% and 75%) are inside it")
s, k = pair(17001, 6000, 420, 12)
check(s == 6000 and in_band(s, k, 12) and k < 6000 * 12 * 0.76, f"a stale stack price (420 for 12 x 6,000) comes up to 75% of the pieces ({k})")
s, k = pair(1243, 26500, 22000, 99, {1243})
check(k == 22000 and in_band(s, k, 99) and s < 300, f"an odd single price (26,500; 99 go for 22,000) comes down to the stack ({s})")
s, k = pair(1718, 790000, 102080081, 12)
check((s, k) == (790000, 790000 * 12), f"a stack 'sold' for 102 million is worth its 12 pieces ({k})")
s, k = pair(4358, 100, 4900, 12, {4358})
check(k == 4900 and in_band(s, k, 12) and 408 <= s <= 410, f"singles far under a well-sold stack come up to it ({s})")
check(pair(5, 1000, None, 12) == (1000, None) and pair(5, None, None, 12) == (None, None), "no stack price: nothing to do")
check(pair(5, None, 5000, 99) == (None, 5000), "a stack price alone stays (the single price is worked out from it)")
check(pair(5, 300, 600, 1) == (300, 600), "an item that does not stack here: left as it is")
check(pair(5, 1, 5000, 99, {5})[0] >= 50, "a single price of 1 gil against a well-sold stack is lifted")
check(all(pair(9, s1, k1, n, t)[0] >= 1 and in_band(*pair(9, s1, k1, n, t), n)
          for s1 in (1, 7, 58, 300, 26500, 790000) for k1 in (13, 420, 5000, 600000, 102080081) for n in (12, 99) for t in ((), {9})),
      "any two prices, either one giving way: always back in the range")

print("== stacks of 12 on HorizonXI that are stacks of 99 here (Modern item stacks)")
check(pair(4545, None, 600, 99) == (None, 600 * 99 // 12), "Gysahl Greens: the price of 12 becomes the price of 99")
check(pair(4545, None, 600, 12) == (None, 600), "with the era's stacks (12) it is left alone")
check(pair(16998, None, 2700, 99) == (None, 2700), "bait is a stack of 99 on HorizonXI too: not scaled")
check({605, 1020, 1021, 1657, 4545} == set(ah_sim.MARKET_STACK_OF_12), "the five items: Pickaxe, Sickle, Hatchet, Bundling Twine, Gysahl Greens")


class Conn:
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


def run_sql(conn, sql, params=()):
    cur = conn.db.cursor()
    cur.execute(sql.replace("%s", "?"), params)
    return cur.fetchall()


ah_sim.query = run_sql
ah_sim.execute = lambda conn, sql, params=(): (run_sql(conn, sql, params), conn.db.commit())
ah_sim.out_of_era_scrolls = lambda conn, era: set()
tmp = tempfile.mkdtemp()
real_load = ah_sim.load_id_prices
ah_sim.load_id_prices = lambda name, here=None: real_load(name, tmp)
rate = [1.0]
ah_sim.price_rate = lambda here=None: rate[0]
with open(os.path.join(tmp, ah_sim.NPC_PRICE_FILE), "w") as f:
    json.dump({"items": {"4545": 67, "605": 200, "17319": 5}}, f)
with open(os.path.join(tmp, ah_sim.FAMOUS_PRICE_FILE), "w") as f:
    json.dump({"items": {"1457": 57000000}}, f)

ROWS = [
    (4545, "bunch_of_gysahl_greens", 99, 17),     # an NPC sells them for 67; Horizon: 300 each, 600 for 12
    (605, "pickaxe", 99, 50),                     # an NPC sells it for 200; Horizon: 200 each, 2,500 for 12
    (1243, "handful_of_acid_bolt_heads", 99, 40),
    (1718, "megalobugard_tusk", 12, 1485),
    (17001, "giant_shell_bug", 12, 3),
    (4096, "fire_crystal", 12, 25),
    (4358, "slice_of_hare_meat", 12, 7),
    (16998, "ball_of_insect_paste", 99, 5),       # only a stack price
    (17319, "bone_arrow", 99, 1),                 # an NPC sells them for 5
    (1455, "one_byne_bill", 99, 0),
    (1457, "ten_thousand_byne_bill", 99, 0),      # a famous price, and a stack price from the market
    (640, "chunk_of_copper_ore", 12, 2),          # tiny prices: the vendor floor
    (880, "bone_chip", 12, 20),                   # no market price at all
]
MARKET = {4545: [300, 600], 605: [200, 2500], 1243: [26500, 22000], 1718: [790000, 102080081], 17001: [6000, 420],
          4096: [300, 3000], 4358: [100, 4900], 16998: [None, 2700], 17319: [1300, 9900], 1455: [5800, 570000],
          1457: [None, 900000000], 640: [3, 20]}
THIN = {"single": [1243, 4358, 605], "stack": [4545, 1718, 17001, 4096, 17319, 1455, 640]}


def table(stack_of=None, thin=THIN, rate_now=1.0):
    conn = Conn()
    for itemid, name, size, sell in ROWS:
        conn.db.execute("INSERT INTO item_basic VALUES (?, ?, ?, ?, 1)", (itemid, name, (stack_of or {}).get(itemid, size), sell))
    conn.db.commit()
    settings = json.loads(json.dumps(ah_sim.DEFAULTS))
    settings["era"]["stock_all_visible"] = True
    data = {"source": "test", "fetched": 1, "items": {k: list(v) for k, v in MARKET.items()}}
    if thin is not None:
        data["thin"] = thin
    rate[0] = rate_now
    try:
        return conn, settings, ah_sim.eligible_items(conn, settings, data)
    finally:
        rate[0] = 1.0


print("== the price table")
conn, settings, items = table()
greens, pick, heads, tusk, bug, crystal, hare, paste, arrow, byne, byne10k, ore, chip = (items[r[0]] for r in ROWS)
check(greens.fair == 67 and greens.stack_fair == 67 * 99, f"Gysahl Greens: 67 each (the shop), 99 for 6,633 - not 1,684 ({greens.fair}, {greens.stack_fair})")
check(pick.fair == 200 and pick.stack_fair == 200 * 99, f"Pickaxes: 200 each, 99 for 19,800 - not 4,951 ({pick.fair}, {pick.stack_fair})")
check(heads.stack_fair == 22000 and heads.fair < 300, f"Acid Bolt Heads: 99 for 22,000, one for under 300 - not 26,500 ({heads.fair})")
check(tusk.fair == 790000 and tusk.stack_fair == 790000 * 12, f"Megalobugard Tusks: 12 for 9,480,000 ({tusk.stack_fair})")
check(bug.fair == 6000 and bug.stack_fair == 54000, f"Giant Shell Bugs: 12 for 54,000 - not 420 ({bug.stack_fair})")
check((crystal.fair, crystal.stack_fair) == (300, 3000), "Fire Crystals (already in step): untouched")
check(hare.stack_fair == 4900 and 408 <= hare.fair <= 410, f"Hare Meat: one for about 409 - not 100 ({hare.fair})")
check(paste.fair == 27 and paste.stack_fair == 27 * 99, f"a stack price alone: 27 each, the stack never above its pieces ({paste.fair}, {paste.stack_fair})")
check(arrow.fair == 5 and arrow.stack_fair == 495, "Bone Arrows: still the shop's 5 each, 495 a stack")
check((byne.fair, byne.stack_fair) == (5800, 570000), "One Byne Bills (99 = one 100 piece): untouched")
check(byne10k.source == "famous" and in_band(byne10k.fair, byne10k.stack_fair, 99), "a famous single price with an odd market stack price: the stack follows the famous price")
check(ore.fair == 3 and ore.stack_fair == 27, f"tiny prices: 12 ore for at least 75% of 12 x 3 ({ore.fair}, {ore.stack_fair})")
check(chip.stack_fair is None and chip.source == "estimate", "no market price: as before (the stack is listed from the single price)")


def all_in_step(items):
    return all(it.fair > it.basesell and it.stack_fair > it.basesell * it.stack_size and in_band(it.fair, it.stack_fair, it.stack_size)
               for it in items.values() if it.stack_fair)


check(all_in_step(items), "every stack is worth 75% to 100% of its pieces, and more than an NPC pays")
for r in (0.1, 0.5, 0.8, 2.0, 3.0, 10.0):
    check(all_in_step(table(rate_now=r)[2]), f"the same at the price rate {r}")
check(table(rate_now=10.0)[2][4545].stack_fair == 67 * 99, "at 10x the Gysahl Greens stay at the shop's price")

print("== the era's stacks (Modern item stacks off)")
_c, _s, era = table(stack_of={4545: 12, 605: 12})
check(era[4545].fair == 67 and era[4545].stack_fair == 67 * 12, f"12 Gysahl Greens: 804 ({era[4545].stack_fair})")
check(era[605].fair == 200 and 2400 >= era[605].stack_fair >= 1800, f"12 Pickaxes: about the market's 2,500, capped by the shop ({era[605].stack_fair})")
check(all_in_step(era), "in step as well")

print("== a price file without the thin list (fetched before this)")
_c, _s, plain = table(thin=None)
check(plain[1243].fair == 26500 and in_band(26500, plain[1243].stack_fair, 99), "the stack price gives way to the single price")
check(all_in_step(plain), "still in step")
_c, _s, odd = table(thin={"single": ["1243", 4358]})
check(odd[1243].fair < 300 and all_in_step(odd), "item numbers as text, and only one of the two lists: fine")
check(all_in_step(table(thin="nonsense")[2]), "a broken thin list is ignored")

print("== what a player can make from it")
rng = random.Random(7)
worst_break = worst_build = 0.0
for it in items.values():
    if not it.stack_fair:
        continue
    for _ in range(300):
        stack_ask = ah_sim.listing_price(it, True, settings, rng)
        single_ask = ah_sim.listing_price(it, False, settings, rng)
        if it.fair < 100:
            continue                                # (a few gil each: whole-gil rounding is most of the price)
        worst_break = max(worst_break, it.fair * it.stack_size / stack_ask)       # buy the stack, list the pieces at their value
        worst_build = max(worst_build, it.stack_fair / (single_ask * it.stack_size))  # buy pieces, list the stack at its value
check(1.0 < worst_break <= 1.0 / (LOW * 0.85) + 0.01, f"breaking a stack up: at most {1.0 / (LOW * 0.85):.2f} x, from the price spread ({worst_break:.2f}; it was 170 x)")
check(1.0 < worst_build <= 1.0 / 0.85 + 0.01, f"making a stack from pieces: at most {1.0 / 0.85:.2f} x ({worst_build:.2f}; it was 10 x)")

now = 10_000_000


def listing(itemid, price, stack=0):
    cur = conn.db.execute("INSERT INTO auction_house (itemid, stack, seller, seller_name, date, price, buyer_name, sale, sell_date) "
                          "VALUES (?, ?, 1, 'Me', ?, ?, NULL, 0, 0)", (itemid, stack, now - 99999, price))
    conn.db.commit()
    return cur.lastrowid


old_single, new_single = listing(1243, 26500), listing(1243, heads.fair)
old_stack, new_stack = listing(1718, 102080081, 1), listing(1718, tusk.stack_fair, 1)
for _ in range(5):
    ah_sim.buy_player_listings(conn, settings, items, now, random.Random(1))
sold = {r[0]: r[1] for r in conn.db.execute("SELECT id, sale FROM auction_house")}
check(sold[old_single] == 0 and sold[new_single] == heads.fair, "one Acid Bolt Head at 26,500: never bought; at its new price: bought")
check(sold[old_stack] == 0 and sold[new_stack] == tusk.stack_fair, "12 tusks at 102 million: never bought; at 9,480,000: bought")

print("== thin_sides: which of the two prices has fewer sales behind it")


def row(itemid, single, stack):
    def block(b):
        return None if b is None else {"median": b[0], "volume": b[1], "lastSaleDate": b[2], "lastSale": b[0], "avg": None}
    return {"itemId": itemid, "ah": {"single": block(single), "stack": block(stack)}}


payload = {"data": [
    row(1, (100, 0, "2026-08-19"), (900, 8, "2026-10-26")),      # no single sold lately
    row(2, (6000, 27, "2026-10-26"), (420, 0, "2026-07-23")),    # no stack sold lately
    row(3, (790000, 0, "2026-09-25"), (9, 0, "2026-06-17")),     # neither: the older sale is the thin one
    row(4, (50, 5, "2026-10-26"), (500, 5, "2026-10-26")),       # a tie: the stack
    row(5, (50, 5, "2026-10-26"), None),                         # only one price: not listed
    row(6, None, (500, 5, "2026-10-26")),
    {"itemId": None}, "junk",
]}
thin = ah_sim.thin_sides(payload)
check(thin == {"single": [1], "stack": [2, 3, 4]}, f"sales in the last 7 days, then the newer last sale, then the single price ({thin})")
check(ah_sim.thin_sides({"data": "x"}) == {"single": [], "stack": []} and ah_sim.thin_sides([]) == {"single": [], "stack": []}, "an answer with no rows: empty lists")

print("== 'python ah_sim.py prices' writes the list into the price file")


class Answer(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


import urllib.request  # noqa: E402
real_open = urllib.request.urlopen
urllib.request.urlopen = lambda request, timeout=0, **kw: Answer(json.dumps(payload).encode("utf-8"))
try:
    s2 = json.loads(json.dumps(ah_sim.DEFAULTS))
    s2["prices"]["psxi_url"] = "https://example.invalid/market"
    s2["prices"]["price_file"] = "ah_prices.json"
    made = ah_sim.fetch_prices(s2, tmp)
finally:
    urllib.request.urlopen = real_open
on_disk = json.load(open(os.path.join(tmp, "ah_prices.json")))
check(on_disk.get("thin") == thin and made["thin"] == thin, "the thin list is saved beside the prices")
check(on_disk["items"] == {"1": [100, 900], "2": [6000, 420], "3": [790000, 9], "4": [50, 500], "5": [50, None], "6": [None, 500]}, "the prices themselves are as before")
s2["prices"]["use_price_file"] = True
loaded = ah_sim.load_price_file(s2, tmp)
check(loaded["items"][2] == [6000, 420] and loaded["thin"]["stack"] == [2, 3, 4], "and read back")

print("== the kit's own files")
price_path = os.path.join(KIT, "ah_prices.json")
if os.path.exists(price_path):
    data = json.load(open(price_path, encoding="utf-8-sig"))
    t = data.get("thin") or {}
    both = {int(i) for i, v in data["items"].items() if v[0] and v[1]}
    check(isinstance(t.get("single"), list) and isinstance(t.get("stack"), list), "ah_prices.json has the thin list")
    check(not set(t.get("single", [])) & set(t.get("stack", [])) and set(t.get("single", [])) | set(t.get("stack", [])) == both,
          "every item with both prices is in exactly one of its two lists")
    check(1243 in t.get("single", []) and 17001 in t.get("stack", []) and 1718 in t.get("stack", []), "Acid Bolt Heads, Giant Shell Bug, Megalobugard Tusk: on the right lists")
    famous = real_load(ah_sim.FAMOUS_PRICE_FILE, KIT)
    rod = (data["items"].get("17386") or [None])[0]
    check(rod and 0.8 * rod <= famous.get(489, 0) < rod, f"a Broken Lu Shang's Rod is priced just under the rod it is repaired into ({famous.get(489)}, {rod})")
else:
    print("   (no ah_prices.json in this kit: skipped)")

print("== a new set of rules restocks")
check("+stacks" in ah_sim.PRICE_RULES and ah_sim.PRICE_RULES in ah_sim.price_stamp({"source": "x", "fetched": 1}), "the price stamp carries the new rule")

print(f"\npassed {passed}, failed {failed}")
sys.exit(1 if failed else 0)
