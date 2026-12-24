"""With "Out of era items" off, gear the era never stocks is not in the auction house menus either (2026-12-18,
FlairBot: Circe's Hat, a Wings of the Goddess drop, stood in the menu). Switching it on puts it back, the later gear of
LATER_GEAR_IDS included. sqlite in place of MariaDB.   python test_ah_era_menus.py"""
import copy, os, sqlite3, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", ".."))
import ah_sim as a

passed = failed = 0
def check(cond, label):
    global passed, failed
    if cond: passed += 1
    else: failed += 1; print("FAIL:", label)

db = sqlite3.connect(":memory:")
db.execute("CREATE TABLE item_basic (itemid INT, subid INT, name TEXT, stackSize INT, BaseSell INT, aH INT)")
db.execute("CREATE TABLE item_equipment (itemId INT, level INT, ilevel INT, su_level INT)")
db.execute("CREATE TABLE spell_list (spellid INT, name TEXT, jobs BLOB, content_tag TEXT)")
items = [  # id, name, aH, level, ilevel (None = not gear)
    (11494, "circes_hat", 18, 30, 0),            # Wings of the Goddess, outside the era's armor range
    (11289, "ixion_cloak", 17, 74, 0),           # the same
    (12505, "bronze_cap", 18, 1, 0),             # the era's armor range
    (16535, "bronze_sword", 3, 1, 0),            # the era's weapon range
    (18235, "corsair_bullet", 15, 72, 0),        # Aht Urhgan, named one by one
    (18300, "later_sword", 3, 70, 0),            # above the weapon range and not named: later
    (19012, "bronze_grip", 16, 9, 0),            # grips came with Aht Urhgan
    (16275, "ancient_torque", 20, 60, 0),        # inside the armor range, came later (LATER_GEAR_IDS)
    (16296, "armigers_lace", 20, 9, 0),          # (2026-12-18, Xen Light) only from Tococo, a Wings of the Goddess monster
    (16019, "forte_earring", 23, 40, 0),         # the same kind: Elusive Edwin's
    (15817, "ecphoria_ring", 21, 49, 0),         # (2026-12-23, SynfulWrath) only from a monster of East Ronfaure [S]
    (2521, "gnole_claw", 42, None, None),        # a material only the [S] areas and Abyssea drop
    (11800, "level_80_hat", 18, 80, 0),          # above the cap: hidden either way
    (26000, "item_level_ring", 21, 99, 119),     # item-level gear: hidden either way
    (2413, "coiler", 62, None, None),            # a later automaton attachment
    (4096, "fire_crystal", 35, None, None),
    (0, "no_auction", 0, 30, 0),
]
for itemid, name, ah, level, ilevel in items:
    db.execute("INSERT INTO item_basic VALUES (?,?,?,?,?,?)", (itemid, 0, name, 1, 100, ah))
    if level is not None:
        db.execute("INSERT INTO item_equipment VALUES (?,?,?,?)", (itemid, level, ilevel, 0))
db.commit()
cat = lambda i: db.execute("SELECT aH FROM item_basic WHERE itemid = ?", (i,)).fetchone()[0]

def settings(on):
    made = copy.deepcopy(a.merge(a.DEFAULTS, {}))      # (its own copy: the tests below change era.allow_ids and deny_ids)
    made["era"]["stock_all_visible"] = on
    return made

# ---- the switch off: the era ----
off = settings(False)
hide = dict(a.items_to_hide(db, off))
check(11494 in hide and hide[11494] == 18, "Circe's Hat leaves the menu, its category remembered")
check(11289 in hide and 18300 in hide, "other gear outside the era's ranges leaves the menu")
check(16275 in hide and 2413 in hide, "the later gear and attachments named one by one still leave it")
check(11800 in hide and 26000 in hide, "gear above the cap and item-level gear, as before")
check(not ({12505, 16535, 18235, 19012, 4096} & set(hide)), "the era's armor, weapons, Aht Urhgan ammo, grips and crystals stay")
check(len(hide) == len(set(hide)) == 11, "each item once: " + str(sorted(hide)))
check(16296 in hide and 16019 in hide, "(2026-12-18) gear that only later notorious monsters drop leaves it too (Armiger's Lace, Forte Earring)")
for itemid in hide:
    check(not a.in_era(itemid, True, 30, 0, 0, off["era"]) or itemid in (11800, 26000), f"{itemid}: hidden only if it is never stocked")
a.hide_above_level(db, off)
check(cat(11494) == 0 and cat(11289) == 0 and cat(18300) == 0 and cat(16275) == 0 and cat(2413) == 0, "hidden in the database")
check(cat(12505) == 18 and cat(18235) == 15 and cat(19012) == 16 and cat(4096) == 35, "the era's own items keep their category")
check(cat(15817) == 0 and cat(2521) == 0, "hidden too: what only the [S] areas and Abyssea drop")
a.hide_above_level(db, off)            # (it runs at every start)
check(cat(11494) == 0 and db.execute("SELECT ah FROM ah_sim_hidden WHERE itemid = 11494").fetchone()[0] == 18, "a second start keeps the remembered category")

# ---- an item named in allow_ids stays ----
allow = settings(False)
allow["era"]["allow_ids"] = [11494]
check(11494 not in dict(a.items_to_hide(db, allow)), "era.allow_ids lets one stay (it is hidden already here, so nothing to hide)")

# ---- the switch on: everything the menus can show ----
on = settings(True)
a.hide_above_level(db, on)
check(cat(11494) == 18 and cat(11289) == 17 and cat(18300) == 3, "switched on: the later gear is back in the menus")
check(cat(16275) == 20, "... also the gear of LATER_GEAR_IDS (it used to stay hidden)")
check(cat(16296) == 20 and cat(16019) == 23, "... and what only later notorious monsters drop (Armiger's Lace, Forte Earring)")
check(cat(15817) == 21 and cat(2521) == 42, "... and what only the [S] areas and Abyssea drop (Ecphoria Ring, Gnole Claw)")
check(cat(2413) == 62, "... and the later attachments")
check(cat(11800) == 0 and cat(26000) == 0, "above the cap and item-level gear stay hidden with the switch on")
left = {r[0] for r in db.execute("SELECT itemid FROM ah_sim_hidden")}
check(left == {11800, 26000}, "only those two are still remembered as hidden: " + str(sorted(left)))

# ---- off again, then everything back by hand ----
a.hide_above_level(db, off)
check(cat(11494) == 0, "off again: hidden again")
a.unhide(db)
check(cat(11494) == 18 and cat(11800) == 18 and cat(26000) == 21, "unhide puts everything back")

# ---- an item you named in deny_ids is never brought back by the switch ----
deny = settings(False)
deny["era"]["deny_ids"] = [12505]
a.hide_above_level(db, deny)
check(cat(12505) == 0, "a denied item is hidden")
deny["era"]["stock_all_visible"] = True
a.hide_above_level(db, deny)
check(cat(12505) == 0 and cat(11494) == 18, "switched on: the denied item stays hidden, the later gear comes back")

print(f"\npassed {passed}, failed {failed}")
sys.exit(1 if failed else 0)
