"""ah_sim.py (2026-12-19, Hurami: "i want them to match pheonix/horizon"): PSXI's token, PhoenixXI's prices beside
HorizonXI's (prices.follow), the craft file leaving PUP attachments at their market price, and "python ah_sim.py audit".
The database is a stand-in (sqlite in memory); the price files are made up here.
  python test_ah_phoenix_audit.py
"""
import csv
import io
import json
import os
import sqlite3
import sys
import tempfile
import urllib.error
import urllib.request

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
    def __init__(self):
        self.db = sqlite3.connect(":memory:")
        self.db.executescript("""
            CREATE TABLE item_basic (itemid INT, name TEXT, stackSize INT, BaseSell INT, aH INT);
            CREATE TABLE item_equipment (itemId INT, level INT, ilevel INT, su_level INT);
        """)


def run_sql(conn, sql, params=()):
    cur = conn.db.cursor()
    cur.execute(sql.replace("%s", "?"), params)
    return cur.fetchall()


ah_sim.query = run_sql
ah_sim.out_of_era_scrolls = lambda conn, era: set()
ah_sim.price_rate = lambda here=None: 1.0
tmp = tempfile.mkdtemp()
real_load = ah_sim.load_id_prices
ah_sim.load_id_prices = lambda name, here=None: real_load(name, tmp)
os.environ.pop("PSXI_TOKEN", None)


def write(name, data):
    with open(os.path.join(tmp, name), "w", encoding="utf-8") as f:
        json.dump(data, f)


print("== the token")
check(ah_sim.psxi_token(tmp) == "", "no config.json: no token")
write("config.json", {"db_user": "x", "psxi_token": " psxi_abc "})
check(ah_sim.psxi_token(tmp) == "psxi_abc", "config.json's psxi_token, trimmed")
os.environ["PSXI_TOKEN"] = "psxi_env"
check(ah_sim.psxi_token(tmp) == "psxi_env", "the PSXI_TOKEN environment variable wins")
os.environ.pop("PSXI_TOKEN")


class Answer(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def snapshot(rows):
    return {"data": [{"itemId": i, "ah": {"single": {"median": s, "volume": v} if s else None,
                                          "stack": {"median": st, "volume": 1} if st else None}} for i, s, st, v in rows]}


answers = {"horizonxi": snapshot([(1, 100, None, 4), (2, 5000, None, 0), (2238, 33000, None, 2)]),
           "phoenixxi": snapshot([(1, 150, None, 3), (2, 20000, None, 1), (3, 777, None, 2), (2299, 9000, None, 1)])}
seen = []
seen_context = []


def fake_open(request, timeout=0, **kw):
    seen_context.append(kw.get("context"))
    seen.append((request.full_url, request.get_header("Authorization")))
    return Answer(json.dumps(answers[request.full_url.rsplit("/", 1)[1]]).encode("utf-8"))


real_open = urllib.request.urlopen
urllib.request.urlopen = fake_open
settings = json.loads(json.dumps(ah_sim.DEFAULTS))
try:
    horizon, phoenix = ah_sim.fetch_all_prices(settings, tmp)
finally:
    urllib.request.urlopen = real_open
check([a for _u, a in seen] == ["Bearer psxi_abc", "Bearer psxi_abc"], f"both requests carry the token ({seen})")
import ssl  # noqa: E402
check(all(isinstance(c, ssl.SSLContext) for c in seen_context), "each request checks certificates with certifi's list (or pip's copy)")
check(seen[0][0].endswith("/horizonxi") and seen[1][0].endswith("/phoenixxi"), "Horizon into ah_prices.json, Phoenix beside it")
on_disk = json.load(open(os.path.join(tmp, "ah_prices_phoenix.json")))
check(on_disk["items"]["3"] == [777, None] and on_disk["volume"]["2"] == [1, 0], "Phoenix's file: prices and 7-day sales")
check(os.path.exists(os.path.join(tmp, "ah_prices_phoenix_raw.json")), "its raw answer kept as well")


def refuse(request, timeout=0, **kw):
    raise urllib.error.HTTPError(request.full_url, 401, "Unauthorized", {}, None)


urllib.request.urlopen = refuse
try:
    try:
        ah_sim.fetch_prices(settings, tmp)
        check(False, "a 401 stops")
    except SystemExit as stop:
        check("psxi_token" in str(stop) and "Nothing was changed" in str(stop), "a 401 says how to get a token")
finally:
    urllib.request.urlopen = real_open
check(json.load(open(os.path.join(tmp, "ah_prices.json")))["items"]["1"] == [100, None], "and the old price file stays as it was")
write("config.json", {"db_user": "x", "psxi_token": "\x16"})
try:
    ah_sim.fetch_all_prices(settings, tmp)
    check(False, "a pasted Ctrl+V is no token")
except SystemExit as stop:
    check("does not look like one" in str(stop), "a token that is a pasted Ctrl+V: asks for it again, asks PSXI nothing")


def bad_request(request, timeout=0, **kw):
    body = io.BytesIO(b'{"error": {"code": "bad_request", "message": "Malformed header"}}')
    raise urllib.error.HTTPError(request.full_url, 400, "Bad Request", {}, body)


write("config.json", {"db_user": "x", "psxi_token": "psxi_abc"})
urllib.request.urlopen = bad_request
try:
    try:
        ah_sim.fetch_all_prices(settings, tmp)
    except SystemExit as stop:
        check("bad_request: Malformed header" in str(stop), f"another refusal shows PSXI's own reason ({stop})")
finally:
    urllib.request.urlopen = real_open
write("config.json", {"db_user": "x"})
try:
    ah_sim.fetch_all_prices(settings, tmp)
    check(False, "no token: stops before asking")
except SystemExit as stop:
    check("Settings > Account > API Access" in str(stop), "no token: says where to get one, asks PSXI nothing")

def unreachable(request, timeout=0, **kw):
    raise urllib.error.URLError("[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: certificate has expired")


write("config.json", {"db_user": "x", "psxi_token": "psxi_abc"})
urllib.request.urlopen = unreachable
try:
    try:
        ah_sim.fetch_all_prices(settings, tmp)
        check(False, "an SSL failure stops")
    except SystemExit as stop:
        check("date and time" in str(stop) and "Nothing was changed" in str(stop), "an SSL failure: a short message, not a traceback")
finally:
    urllib.request.urlopen = real_open

print("== a refused PhoenixXI download, an item the new download leaves out")
answers["horizonxi"] = snapshot([(1, 120, None, 4), (2238, 34000, None, 2)])


def no_phoenix(request, timeout=0, **kw):
    if request.full_url.endswith("/phoenixxi"):
        body = io.BytesIO(b'{"error": {"code": "scanning_disabled", "message": "disabled at the request of Phoenix staff"}}')
        raise urllib.error.HTTPError(request.full_url, 410, "Gone", {}, body)
    return fake_open(request, timeout)


urllib.request.urlopen = no_phoenix
try:
    horizon2, phoenix2 = ah_sim.fetch_all_prices(settings, tmp)
finally:
    urllib.request.urlopen = real_open
check(phoenix2 is None and horizon2["items"]["1"] == [120, None], "Phoenix refused (410): Horizon's prices are saved anyway")
check(horizon2["items"]["2"] == [5000, None] and horizon2["carried"] == {"2": [5000, None]}, "thing two, left out this time: keeps its last price")
check(json.load(open(os.path.join(tmp, "ah_prices_phoenix.json")))["items"]["3"] == [777, None], "the old Phoenix file is left as it was")
answers["horizonxi"] = snapshot([(1, 100, None, 4), (2, 5000, None, 0), (2238, 33000, None, 2)])
urllib.request.urlopen = fake_open
try:
    ah_sim.fetch_market(settings["prices"]["psxi_url"], "ah_prices.json", tmp, "t")   # (back as it was, for below)
finally:
    urllib.request.urlopen = real_open

print("== prices.follow")
conn = Conn()
for r in [(1, "thing_one", 1, 10, 1), (2, "thing_two", 1, 10, 1), (3, "thing_three", 1, 10, 1), (4, "thing_four", 1, 10, 1),
          (2238, "strobe", 1, 585, 61), (2299, "odd_attachment", 1, 585, 61)]:
    conn.db.execute("INSERT INTO item_basic VALUES (?, ?, ?, ?, ?)", r)
conn.db.commit()
write(ah_sim.CRAFT_PRICE_FILE, {"items": {"2238": 4488, "4": 900}})
settings["era"]["stock_all_visible"] = True


def priced(follow):
    s = json.loads(json.dumps(settings))
    s["prices"]["follow"] = follow
    data = ah_sim.load_price_file(s, tmp)
    return data, ah_sim.eligible_items(conn, s, data)


data, items = priced("horizon")
check(items[1].fair == 100 and items[1].source == "horizon" and items[3].source == "estimate", "horizon: as before, Horizon's alone")
check("origin" not in data, "horizon: the price file is read as it always was")
check(items[2238].fair == 33000 and items[2238].source == "horizon", f"a PUP attachment keeps Horizon's 33000 over the craft file's 4488 ({items[2238].fair})")
check(items[4].fair == 900 and items[4].source == "craft", "the craft file still prices other items")
data, items = priced("phoenix")
check(items[1].fair == 150 and items[1].source == "phoenix" and items[2].fair == 20000, "phoenix: Phoenix's prices")
check(items[2299].fair == 9000 and items[2299].source == "phoenix", "a PUP attachment at Phoenix's price")
data, items = priced("horizon+phoenix")
check(items[1].fair == 100 and items[1].source == "horizon", "horizon+phoenix: Horizon's where it has one")
check(items[3].fair == 777 and items[3].source == "phoenix", "and Phoenix's where Horizon has none")
check(data["source"].startswith("horizon:") and "+phoenix:" in data["source"], "the price stamp names both files")
data, items = priced("phoenix+horizon")
check(items[1].fair == 150 and items[2238].fair == 33000 and items[2238].source == "horizon", "phoenix+horizon: the other way round")
_data, items = priced("nonsense")
check(items[1].fair == 100, "an unknown follow: Horizon")
os.remove(os.path.join(tmp, "ah_prices_phoenix.json"))
_data, items = priced("horizon+phoenix")
check(items[1].fair == 100 and items[3].source == "estimate", "no Phoenix file yet: Horizon's alone")

print("== audit")
urllib.request.urlopen = fake_open
try:
    ah_sim.fetch_market(settings["prices"]["phoenix_psxi_url"], "ah_prices_phoenix.json", tmp, "t")
finally:
    urllib.request.urlopen = real_open
_data, items = priced("horizon")
text = ah_sim.audit(items, settings, tmp)
rows = {int(r["item_id"]): r for r in csv.DictReader(open(os.path.join(tmp, ah_sim.AUDIT_FILE), encoding="utf-8"))}
check(len(rows) == len(items), "one row per item on the auction house")
check(rows[1]["vs_horizon"] == "match" and rows[1]["vs_phoenix"] == "lower" and rows[1]["vs_phoenix_pct"] == "-33.3", f"thing one: Horizon's price, a third under Phoenix's ({rows[1]})")
check("disagree" in rows[2]["note"], "thing two: 5,000 on Horizon, 20,000 on Phoenix: they disagree")
check("no sales in the last 7 days" in rows[2]["note"], "thing two: Horizon's price is an old last sale")
check(rows[3]["horizon"] == "" and rows[3]["phoenix"] == "777" and rows[3]["vs_phoenix"] != "match", "thing three: only Phoenix has it")
check("Biggest gaps" in text and "match: " in text, "a summary to read")

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
