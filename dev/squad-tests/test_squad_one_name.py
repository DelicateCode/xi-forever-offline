"""(2026-12-17, the owner) a player never has two squadmates of the same name: New and Apply name on the Squads page refuse
one, whatever the case; a squad that comes from a file with a double (a squad backup, a character file, a visit) keeps every
mate, the later one with a letter at its end. SQLite in memory stands in for the world database; no window is opened.
Run from the kit:  python dev/squad-tests/test_squad_one_name.py"""
import os
import sqlite3
import sys
import tempfile
import unittest

KIT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, KIT)
import launcher_passport as pp          # noqa: E402
import launcher_squad as sq             # noqa: E402
import launcher_squad_backup as sb      # noqa: E402

MATE = ["id", "slot", "name", "race", "face", "nation", "mjob", "sjob", "template"]
LAYOUT = {"squad_mate": MATE, "squad_job": ["squad_id", "job", "level", "exp"], "squad_equip": ["squad_id", "job", "slot", "itemid"],
          "squad_unlock": ["itemid"]}


def world():
    db = sqlite3.connect(":memory:")
    db.executescript("""
        CREATE TABLE chars (charid INTEGER, charname TEXT, nation INTEGER);
        CREATE TABLE char_jobs (charid INTEGER, unlocked INTEGER);
        CREATE TABLE char_vars (charid INTEGER, varname TEXT, value INTEGER);
        CREATE TABLE squad_mate (id INTEGER PRIMARY KEY, charid INTEGER, slot INTEGER, name TEXT, race INTEGER, face INTEGER,
                                 nation INTEGER, mjob INTEGER, sjob INTEGER, template INTEGER, UNIQUE (charid, slot));
        CREATE TABLE squad_job (squad_id INTEGER, job INTEGER, level INTEGER, exp INTEGER, PRIMARY KEY (squad_id, job));
        CREATE TABLE squad_equip (squad_id INTEGER, job INTEGER, slot INTEGER, itemid INTEGER);
        CREATE TABLE squad_unlock (charid INTEGER, itemid INTEGER);
        INSERT INTO chars VALUES (1, 'Tester', 0), (2, 'Other', 0);
        INSERT INTO char_jobs VALUES (1, 0), (2, 0);
    """)
    return db


def names(db, charid=1):
    return [r[0] for r in db.execute("SELECT name FROM squad_mate WHERE charid = ? ORDER BY slot", (charid,))]


def block(*mates):
    """A squad as a file holds it: (id, slot, name), each with a WAR of its own level (its id)."""
    return {"squad_mate": {"cols": MATE, "rows": [[i, s, n, 1, 0, 0, 1, 0, 0] for i, s, n in mates]},
            "squad_job": {"cols": LAYOUT["squad_job"], "rows": [[i, 1, i, 0] for i, _s, _n in mates]},
            "squad_equip": {"cols": LAYOUT["squad_equip"], "rows": []}, "squad_unlock": {"cols": ["itemid"], "rows": []}}


def levels(db, charid=1):
    return dict(db.execute("SELECT m.name, j.level FROM squad_mate m JOIN squad_job j ON j.squad_id = m.id WHERE m.charid = ?", (charid,)))


class OnThePage(unittest.TestCase):
    def setUp(self):
        self.db = world()
        self.mira = sq.create_mate(self.db, 1, "Mira", 1, 1)
        self.koten = sq.create_mate(self.db, 1, "Koten", 1, 1)

    def refused(self, call, *args):
        with self.assertRaises(ValueError) as caught:
            call(self.db, *args)
        self.assertEqual(str(caught.exception), "You already have a squadmate named Mira. Pick another name.")
        self.assertEqual(names(self.db), ["Mira", "Koten"])

    def test_new(self):
        self.refused(sq.create_mate, 1, "Mira", 1, 1)
        self.refused(sq.create_mate, 1, "mIRA", 1, 1)

    def test_rename(self):
        self.refused(sq.rename_mate, self.koten, "Mira")
        self.refused(sq.rename_mate, self.koten, "MIRA")
        sq.rename_mate(self.db, self.koten, "Arias")
        self.assertEqual(names(self.db), ["Mira", "Arias"])

    def test_its_own_name_in_another_case(self):
        sq.rename_mate(self.db, self.mira, "MirA")
        self.assertEqual(names(self.db), ["MirA", "Koten"])

    def test_another_character_may_have_the_name(self):
        sq.create_mate(self.db, 2, "Mira", 1, 1)
        self.assertEqual((names(self.db), names(self.db, 2)), (["Mira", "Koten"], ["Mira"]))

    def test_a_double_from_before_the_rule_can_be_renamed_away(self):
        self.db.execute("UPDATE squad_mate SET name = 'Mira' WHERE id = ?", (self.koten,))
        sq.rename_mate(self.db, self.koten, "Mira")          # (Apply name with nothing changed)
        sq.rename_mate(self.db, self.koten, "Koten")
        self.assertEqual(names(self.db), ["Mira", "Koten"])


class FromAFile(unittest.TestCase):
    def setUp(self):
        self.saved = (pp.in_game, pp.squad_layout, pp.table_columns, sb.pers.save_sheet)
        pp.in_game = lambda cur, charid: False
        pp.squad_layout = lambda cur: LAYOUT
        pp.table_columns = lambda cur, table: LAYOUT[table] + ["charid"]
        self.sheets = []
        sb.pers.save_sheet = lambda kit, sheet: self.sheets.append(sheet["name"])

    def tearDown(self):
        pp.in_game, pp.squad_layout, pp.table_columns, sb.pers.save_sheet = self.saved

    def test_the_letters(self):
        self.assertEqual(sq.single_names(["Mira", "Koten"]), ["Mira", "Koten"])
        self.assertEqual(sq.single_names(["Mira", "mira", "Miraa", "MIRA"]), ["Mira", "mirao", "Miraa", "MIRAe"])
        self.assertEqual(sq.single_names(["Abcdefghijklmno"] * 2), ["Abcdefghijklmno", "Abcdefghijklmna"])
        many = sq.single_names(["Mira"] * 18)
        self.assertEqual(len({n.lower() for n in many}), 18)
        self.assertTrue(all(n.isalpha() and len(n) <= 15 for n in many))

    def test_a_visit_and_the_way_home(self):
        for keep in (False, True):
            db, notes = world(), []
            if keep:
                db.execute("INSERT INTO squad_mate VALUES (70, 1, 1, 'Mira', 1, 0, 0, 1, 0, 0), (71, 1, 3, 'mira', 1, 0, 0, 1, 0, 0)")
            mapping = pp._put_squad(db.cursor(), LAYOUT, 1, block((12, 3, "mira"), (11, 1, "Mira"), (13, 4, "Koten")), keep, notes)
            self.assertEqual(names(db), ["Mira", "miraa", "Koten"])
            self.assertEqual(levels(db), {"Mira": 11, "miraa": 12, "Koten": 13})        # each keeps its own levels
            self.assertEqual(len(mapping), 3)
            self.assertEqual(notes, ["Two squadmates were named mira: the one in slot 3 is called miraa now."])

    def test_no_double_changes_nothing(self):
        squad = block((11, 1, "Mira"), (12, 2, "Koten"))
        self.assertEqual(pp.single_squad_names(squad), (squad, []))

    def test_a_squad_backup(self):
        db, report = world(), {}
        sq.create_mate(db, 1, "Lyra", 1, 1)
        with tempfile.TemporaryDirectory() as folder:
            greeting = os.path.join(folder, "greetings.json")
            got = sb.restore(db, KIT, 1, {
                "character": "Gone", "squad": block((11, 1, "Mira"), (12, 2, "Mira")), "vars": [["SQUAD_AI_11", 1], ["SQUAD_AI_12", 2]],
                "summary": [{"name": "Mira"}, {"name": "Mira"}], "personalities": {"Mira": {"name": "Mira"}},
                "greetings": {"Mira": {"call": "Hi"}}}, greeting, report)
            self.assertEqual(sq.load_json(greeting), {"Mira": {"call": "Hi"}, "Miraa": {"call": "Hi"}})
        self.assertEqual((got, names(db)), (["Mira", "Miraa"], ["Mira", "Miraa"]))
        self.assertEqual(levels(db), {"Mira": 11, "Miraa": 12})
        self.assertEqual(sorted(self.sheets), ["Mira", "Miraa"])
        self.assertEqual(report["renamed"], ["Two squadmates were named Mira: the one in slot 2 is called Miraa now."])
        own = dict(db.execute("SELECT m.name, v.value FROM squad_mate m JOIN char_vars v ON v.varname = 'SQUAD_AI_' || m.id"))
        self.assertEqual(own, {"Mira": 1, "Miraa": 2})


if __name__ == "__main__":
    unittest.main()
