"""Era+ on the character pages (2026-12-19): python3 dev/armory/test_era_plus_hub.py

Era+ is an Era character ([HC]Mode 6) with [HC]Plus = 1. The launcher's card says so ("plus"), the armory keeps it and
its pages name it. Needs no database: the launcher half runs on a stand-in cursor."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, KIT)
sys.path.insert(0, HERE)
import armory_service as A  # noqa: E402
import launcher_armory as LA  # noqa: E402


class Cursor:
    """Answers the character's own row and its [HC] variables; every other question gets no rows."""

    def __init__(self, hc):
        self.hc, self.rows = hc, []

    def execute(self, sql, params=()):
        if "FROM chars WHERE charid" in sql:
            self.rows = [("Eratest", 2, 1000, b"", b"", b"", 1700000000)]
        elif "FROM char_vars" in sql and "[HC]%" in tuple(params):
            self.rows = list(self.hc.items())
        else:
            self.rows = []

    def fetchall(self):
        return self.rows

    def close(self):
        pass


class Conn:
    def __init__(self, hc):
        self.hc = hc

    def cursor(self):
        return Cursor(self.hc)

    def rollback(self):
        pass


def card(**hardcore):
    c = {"name": "Eratest", "race": 5, "face": 3, "nation": 2, "mjob": 4, "mlvl": 40, "sjob": 5, "slvl": 20, "hp": 1, "mp": 1,
         "jobs": {"BLM": 40}, "gil": 1, "quests": 0, "titles": 0, "keyitems": 0, "playtime": 10, "equip": [], "crafts": {},
         "squad": []}
    if hardcore:
        c["hardcore"] = hardcore
    return c


class Launcher(unittest.TestCase):
    def hardcore(self, **hc):
        return LA.build_card(Conn(hc), 1, "World").get("hardcore")

    def test_era_plus_is_named(self):
        self.assertEqual(self.hardcore(**{"[HC]Mode": 6, "[HC]Plus": 1}).get("plus"), True)

    def test_era_has_no_plus(self):
        self.assertEqual(self.hardcore(**{"[HC]Mode": 6})["mode"], 6)
        self.assertNotIn("plus", self.hardcore(**{"[HC]Mode": 6}))
        self.assertNotIn("plus", self.hardcore(**{"[HC]Mode": 6, "[HC]Plus": 0}))

    def test_only_era_can_be_plus(self):
        for mode in (1, 2, 3, 4):
            self.assertNotIn("plus", self.hardcore(**{"[HC]Mode": mode, "[HC]Plus": 1}), mode)

    def test_no_mode_no_hardcore(self):
        self.assertIsNone(self.hardcore(**{"[HC]Plus": 1}))


class Hub(unittest.TestCase):
    def page(self, **hardcore):
        c = A.clean_card(card(**hardcore))
        return c, A.character_page({"card": c, "synced": 0, "world": "", "owner": "x"})

    def test_keeps_plus_for_era(self):
        self.assertEqual(A.clean_card(card(mode=6, plus=True))["hardcore"].get("plus"), True)
        self.assertNotIn("plus", A.clean_card(card(mode=6))["hardcore"])
        self.assertNotIn("plus", A.clean_card(card(mode=6, plus=False))["hardcore"])

    def test_drops_plus_for_other_modes(self):
        for mode in (1, 2, 3, 4):
            self.assertNotIn("plus", A.clean_card(card(mode=mode, plus=True))["hardcore"], mode)

    def test_page_names_era_plus(self):
        _, html = self.page(mode=6, plus=True)
        self.assertIn('<span class="chip hc">Era+</span>', html)
        self.assertIn('/armory/static/hc_era_plus.png" alt="Era+"', html)
        self.assertIn(", Era+", html)
        self.assertNotIn("Era+ mode", html)

    def test_page_names_era(self):
        _, html = self.page(mode=6)
        self.assertIn('<span class="chip hc">Era</span>', html)
        self.assertIn('/armory/static/hc_era.png" alt="Era"', html)
        self.assertNotIn("Era+", html)

    def test_other_modes_as_before(self):
        _, html = self.page(mode=2, deaths=1)
        self.assertIn('<span class="chip hc">Steel hardcore</span>', html)
        self.assertIn('/armory/static/hc_steel.png" alt="Steel"', html)
        _, html = self.page()
        self.assertNotIn("chip hc", html)

    def test_list_shows_the_shield(self):
        rows = A.list_rows([{"card": A.clean_card(card(mode=6, plus=True)), "synced": 0},
                            {"card": A.clean_card(card(mode=6)), "synced": 0}])
        self.assertIn('hc_era_plus.png" alt="Era+"', rows)
        self.assertIn('hc_era.png" alt="Era"', rows)

    def test_shields_are_there(self):
        for name in ("hc_era.png", "hc_era_plus.png"):
            self.assertTrue(os.path.getsize(os.path.join(HERE, "static", name)) > 1000, name)


class Patch(unittest.TestCase):
    """hub_eraplus.py turns the file as it was into the file as it is, once."""

    def setUp(self):
        self.before = os.path.join(HERE, "armory_service.py.before-eraplushub")
        if not os.path.exists(self.before):
            self.skipTest("no .before-eraplushub copy here")
        self.tmp = tempfile.mkdtemp()
        os.mkdir(os.path.join(self.tmp, "static"))
        shutil.copyfile(self.before, os.path.join(self.tmp, "armory_service.py"))

    def run_it(self):
        return subprocess.run([sys.executable, os.path.join(HERE, "hub_eraplus.py"), self.tmp], capture_output=True, text=True)

    def read(self, name="armory_service.py"):
        with open(os.path.join(self.tmp, name), encoding="utf-8", newline="") as f:
            return f.read()

    def test_same_as_the_kit_and_only_once(self):
        r = self.run_it()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(os.path.join(HERE, "armory_service.py"), encoding="utf-8", newline="") as f:
            self.assertEqual(self.read(), f.read())
        self.assertTrue(os.path.exists(os.path.join(self.tmp, "static", "hc_era_plus.png")))
        with open(self.before, encoding="utf-8", newline="") as f:
            self.assertEqual(self.read("armory_service.py.before-eraplushub"), f.read())
        once = self.read()
        r = self.run_it()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("already", r.stdout)
        self.assertEqual(self.read(), once)

    def test_a_missing_line_changes_nothing(self):
        text = self.read().replace('"start": num(hc.get("start"), 0, 4 * 10 ** 9)}', '"start": 0}')
        with open(os.path.join(self.tmp, "armory_service.py"), "w", encoding="utf-8", newline="") as f:
            f.write(text)
        r = self.run_it()
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertEqual(self.read(), text)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "static", "hc_era.png")))
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "armory_service.py.before-eraplushub")))


if __name__ == "__main__":
    unittest.main()
