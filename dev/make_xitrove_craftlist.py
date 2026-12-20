"""Makes addons-src/XITrove/craftlist.lua: which items are crafting materials, and of which crafts.

  python dev/make_xitrove_craftlist.py <server checkout>

Read from the server's own tables (sql/synth_recipes.sql, sql/item_basic.sql), by the rules of the server's craft storage
(modules/custom/cpp/xitrove.cpp, craftable): the crystals and ingredients of every recipe that is not a desynthesis,
without equipment, weapons and furnishings, and without what cannot be stored at all (Exclusive, linkshells, not
deliverable). The list only sorts and filters in the window; the server decides every transfer itself.

An item belongs to the craft with the highest skill in each recipe that uses it, and to the craft whose shelf of the
auction house it stands on. So a material can belong to several crafts.
"""
import collections
import os
import re
import sys

CRAFTS = ["wood", "smith", "gold", "cloth", "leather", "bone", "alchemy", "cook"]  # (the column order of synth_recipes)
BIT = {"crystal": 1, **{c: 2 << i for i, c in enumerate(CRAFTS)}}
SHELF = {"CRYSTALS": "crystal", "SMITHING": "smith", "GOLDSMITHING": "gold", "CLOTHCRAFT": "cloth", "LEATHERCRAFT": "leather",
         "BONECRAFT": "bone", "WOODWORKING": "wood", "ALCHEMY": "alchemy", "ALCHEMY_2": "alchemy", "INGREDIENTS": "cook"}


def fields(line):
    body = line[line.index("VALUES (") + 8:line.rindex(")")]
    return [x.strip() for x in re.findall(r"'(?:[^'\\]|\\.|'')*'|[^,]+", body)]


def main():
    sql = os.path.join(sys.argv[1], "sql")
    items = {}
    with open(os.path.join(sql, "item_basic.sql"), encoding="utf-8") as f:
        for line in f:
            if line.startswith("INSERT INTO `item_basic`"):
                row = fields(line)
                items[int(row[0])] = {"name": row[2].strip("'"), "type": row[5].lstrip("@"), "flags": row[7], "shelf": row[8].lstrip("@")}

    use, recipes = collections.defaultdict(int), 0
    with open(os.path.join(sql, "synth_recipes.sql"), encoding="utf-8") as f:
        for line in f:
            if not line.startswith("INSERT INTO `synth_recipes`"):
                continue

            row = fields(line)
            if len(row) < 31:  # (more: a name with a quote in it; everything read here stands before the names)
                raise SystemExit("a recipe line with %d fields: %s" % (len(row), line[:120]))

            if int(row[1]):  # (a desynthesis takes finished things apart: no material)
                continue

            recipes += 1
            levels = [int(x) for x in row[3:11]]
            for crystal in row[11:13]:
                if int(crystal):
                    use[int(crystal)] |= BIT["crystal"]

            for item in row[13:21]:
                if int(item):
                    use[int(item)] |= BIT[CRAFTS[levels.index(max(levels))]] if max(levels) else 0

    # Match loadCraftItems in xitrove.cpp. Gargouille Arrowheads have no consuming recipe yet.
    # Their auction shelf supplies the Woodworking category.
    use.setdefault(3505, 0)

    out, left = {}, collections.Counter()
    for item, mask in use.items():
        d = items.get(item)
        if d is None:
            left["unknown"] += 1
        elif d["type"] in ("EQUIPMENT_TYPE", "WEAPON_TYPE", "FURNISHING_TYPE", "FLOWERPOT_TYPE", "LINKSHELL_TYPE", "TRUST_EQUIPMENT_TYPE"):
            left[d["type"]] += 1
        elif re.search(r"@FLAG_(EX|NODELIVERY|LINKSHELL)\b", d["flags"]):
            left["cannot be stored"] += 1
        else:
            out[item] = mask | BIT.get(SHELF.get(d["shelf"], ""), 0)

    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "addons-src", "XITrove", "craftlist.lua")
    lines = ["-- Made by dev/make_xitrove_craftlist.py from the server's recipes (%d recipes, %d materials). Do not edit by hand." % (recipes, len(out)),
             "-- item id = the crafts it belongs to: " + ", ".join("%d %s" % (b, c) for c, b in BIT.items()) + " (a sum; 0: none of them)",
             "return {"]
    ids = sorted(out)
    for i in range(0, len(ids), 12):
        lines.append("    " + " ".join("[%d]=%d," % (n, out[n]) for n in ids[i:i + 12]))

    lines.append("}")
    with open(path, "w", encoding="ascii", newline="\n") as f:
        f.write("\n".join(lines) + "\n")

    print("recipes", recipes, "materials", len(out), "left out", dict(left))
    for craft, bit in BIT.items():
        print("  %-8s %d" % (craft, sum(1 for m in out.values() if m & bit)))
    print("  in none ", [items[i]["name"] for i, m in out.items() if m == 0][:10])


main()
