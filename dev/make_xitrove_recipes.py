"""Makes addons-src/XITrove/recipelist.lua: every recipe of the game, for the window's Recipes view.

  python dev/make_xitrove_recipes.py <server checkout>

Read from the server's own tables (sql/synth_recipes.sql, sql/item_basic.sql) and, in the order of modules/init.txt, from
every module that changes a recipe (the era's, the wedding's, the automaton's): what the server's database holds after an
update. The recipe numbers must be the server's: make the file again whenever one of these changes. The list only shows; the server looks every recipe up in its own
table, checks the skill and rolls the craft itself.
"""
import os
import re
import sqlite3
import sys

TAGS = ["ROTZ", "COP", "TOAU", "WOTG", "ABYSSEA", "SOA", "ROV", "TVR"]  # (the order of xitrove_synth.lua's M.TAGS)
GEAR = ("EQUIPMENT_TYPE", "WEAPON_TYPE", "FURNISHING_TYPE")


def fields(line):
    body = line[line.index("VALUES (") + 8:line.rindex(")")]
    return [x.strip() for x in re.findall(r"'(?:[^'\\]|\\.|'')*'|[^,]+", body)]


def statements(path):
    """the statements of an SQL file that are about recipes"""
    with open(path, encoding="utf-8") as f:
        text = re.sub(r"(?m)--[^\n]*$", "", f.read())

    for one in re.split(r";[ \t]*(?:\n|$)", text):
        if re.match(r"\s*(INSERT|REPLACE|UPDATE|DELETE)\b[^(]*?`?synth_recipes`?", one, re.I):
            yield one.strip()


def module_files(modules):
    with open(os.path.join(modules, "init.txt"), encoding="utf-8") as f:
        for line in f:
            name = line.strip()
            path = os.path.join(modules, name)
            if not name or name.startswith("#"):
                continue

            if name.endswith(".sql"):
                yield path
            elif os.path.isdir(path):
                for folder, folders, files in os.walk(path):
                    folders.sort()
                    for file in sorted(files):
                        if file.endswith(".sql"):
                            yield os.path.join(folder, file)


def recipes(server):
    """every row of synth_recipes as the server's database has it"""
    db = sqlite3.connect(":memory:")
    levels = "Wood Smith Gold Cloth Leather Bone Alchemy Cook".split()
    names = ["Desynth", "KeyItem"] + levels + ["Crystal", "HQCrystal"] + ["Ingredient%d" % i for i in range(1, 9)]
    names += ["Result", "ResultHQ1", "ResultHQ2", "ResultHQ3", "ResultQty", "ResultHQ1Qty", "ResultHQ2Qty", "ResultHQ3Qty", "ResultName", "content_tag"]
    db.execute("CREATE TABLE synth_recipes (ID INTEGER PRIMARY KEY, %s)" % ", ".join(names))
    with open(os.path.join(server, "sql", "synth_recipes.sql"), encoding="utf-8") as f:
        for line in f:
            if line.startswith("INSERT INTO `synth_recipes`"):
                db.execute(line.replace("\\'", "''"))

    changes = 0
    for path in module_files(os.path.join(server, "modules")):
        for one in statements(path):
            changes += db.execute(one).rowcount

    print("recipes changed or added by modules:", changes)
    return db.execute("SELECT * FROM synth_recipes ORDER BY ID").fetchall()


def main():
    sql = os.path.join(sys.argv[1], "sql")
    types = {}
    with open(os.path.join(sql, "item_basic.sql"), encoding="utf-8") as f:
        for line in f:
            if line.startswith("INSERT INTO `item_basic`"):
                row = fields(line)
                types[int(row[0])] = row[5].lstrip("@")

    out, gear, count = [], set(), [0, 0]
    for row in recipes(sys.argv[1]):
        number, desynth, key = row[:3]
        levels = row[3:11]
        crystal, hq = row[11], row[12]
        parts = [x for x in row[13:21] if x]
        results, amounts, tag = row[21:25], row[25:29], row[30] or ""
        if tag and tag not in TAGS:
            raise SystemExit("unknown content tag %s in recipe %d" % (tag, number))

        if hq != crystal + 142:
            raise SystemExit("recipe %d has another HQ crystal than its crystal's: %d, %d" % (number, crystal, hq))

        # (as the server: a quality without an item or a number gives the normal one's)
        results = [r or results[0] for r in results]
        amounts = [a or max(1, amounts[0]) for a in amounts]
        for item in parts + results:
            if item not in types:
                raise SystemExit("recipe %d names an item that does not exist: %d" % (number, item))

        gear.update(i for i in parts if types[i] in GEAR)
        count[1 if desynth else 0] += 1
        skills = ",".join("%d:%d" % (i, v) for i, v in enumerate(levels) if v)
        same = len(set(results)) == 1
        out.append((number, "%d %d %d %d %s %d %s %s %s" % (
            number, desynth, TAGS.index(tag) + 1 if tag else 0, key, skills or "-", crystal - 4096,
            ",".join(map(str, parts)), results[0] if same else ",".join(map(str, results)),
            amounts[0] if len(set(amounts)) == 1 else ",".join(map(str, amounts)))))

    out.sort()
    if len({n for n, _ in out}) != len(out):
        raise SystemExit("a recipe number is there twice")

    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "addons-src", "XITrove", "recipelist.lua")
    text = ["-- Made by dev/make_xitrove_recipes.py from the server's recipes (%d syntheses, %d desyntheses). Do not edit by hand." % tuple(count),
        "-- One recipe a line (recipes.lua reads it): number, desynthesis 0/1, content tag (0 none, 1-8 " + " ".join(TAGS) + "),",
        "-- key item, craft:level, crystal (0 fire .. 7 dark), ingredients, results (normal, HQ1-HQ3; one: all alike), amounts.",
        "return {", "gear = {"]
    ids = sorted(gear)
    for i in range(0, len(ids), 20):
        text.append("    " + "".join("[%d]=1," % n for n in ids[i:i + 20]))

    text += ["},", "text = [[", *(line for _, line in out), "]],", "}"]
    with open(path, "w", encoding="ascii", newline="\n") as f:
        f.write("\n".join(text) + "\n")

    print("syntheses %d, desyntheses %d, equipment and furnishings used up %d, %d bytes" % (*count, len(gear), os.path.getsize(path)))


main()
