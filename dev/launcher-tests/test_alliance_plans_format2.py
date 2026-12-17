"""launcher_plans with the game's plan format 2 (2026-12-16, plans): the plan in use is read only while the game runs, and
what the game keeps that the launcher does not show is never dropped when the launcher writes the plan file.

The game (alliance_plans.lua, plan format 2) keeps per member and job the gambit and the settings (gambits, s, getup,
proles in a place), a tactic's pin, the camp, the plan's version and whether it is General, Defaults rows of its own, and
the plan in use as a pointer ("#working" -> {inUse = <name>}). Both the game and the launcher write the same file.
    py dev\\launcher-tests\\test_alliance_plans_format2.py
"""
import os
import sys
import tempfile
import unittest

KIT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, KIT)
import launcher_plans as lp   # noqa: E402

V2 = {
    "version": 2, "name": "kirin", "lineup": {1: ["oriel", "mira"]}, "partyNames": {},
    "slots": {1: {2: {"name": "oriel", "job": "PLD", "sub": "WAR", "auto": True,
                      "gambits": {"PLD": {"num": 4, "hash": 77, "job": "PLD", "name": "Tank set"}, "WAR": "auto"},
                      "s": {"PLD": {"range": 1, "attack": 0, "pos": 0, "rest": 0, "wait": -1}}, "getup": "call",
                      "proles": {"PLD": "T"}},
                  3: {"name": "mira", "job": "WHM", "auto": True, "gambits": {"WHM": "alliance"}, "proles": {"WHM": "A"}}},
              2: {}, 3: {}},
    "roles": {}, "zones": {105: {"marks": {"camp": {"x": 1.5, "y": 0, "z": -3}}}}, "watchlists": {},
    "tactics": {"burn": {"about": "two-hours", "on": ["2hr"], "pin": True}},
    "defaultCalls": ["follow", "join engage", "defend on", "sleep adds", "getup safe", "rest on", "pt2 to ledge"],
    "camp": {"range": 60, "fight": 20, "rest": True},
    "macros": [], "cautions": [],
}
GENERAL = {"version": 2, "name": "general", "general": True, "lineup": {1: ["oriel"]}, "slots": {1: {}, 2: {}, 3: {}},
           "defaultCalls": ["follow", "join engage", "defend on", "sleep adds", "getup safe", "rest on"]}


def store_text(in_use=None, owner=4):
    lines = [lp.HEADER]
    for name, plan in (("general", GENERAL), ("kirin", V2)):
        lines.append(lp.value_text({"owner": owner, "name": name, "saved": 1765900000, "plan": plan}) + ",")
    if in_use:
        lines.append(lp.value_text({"owner": owner, "name": lp.WORKING, "saved": 1765900000, "plan": {"inUse": in_use}}) + ",")
    lines.append("}\n")
    return "\n".join(lines)


def server_with(text):
    folder = tempfile.mkdtemp(prefix="xifo-plans2-")
    path = lp.data_path(folder)
    os.makedirs(os.path.dirname(path))
    with open(path, "wb") as f:
        f.write(text.encode("latin-1"))
    return folder


def raw(folder):
    with open(lp.data_path(folder), "rb") as f:
        return f.read()


def written(folder, name, owner=4):
    """The plan of that name as the file has it now (the raw table, not the launcher's reading)."""
    with open(lp.data_path(folder), "rb") as f:
        for line in f.read().decode("latin-1").splitlines():
            line = line.strip().rstrip(",")
            if line.startswith("{"):
                entry = lp.read_value(line)
                if entry.get("name") == name and entry.get("owner") == owner:
                    return entry["plan"]
    return None


class UnknownFieldsKept(unittest.TestCase):
    def check_kept(self, plan):
        oriel = plan["slots"][1][2]
        self.assertEqual(oriel["gambits"]["PLD"]["num"], 4)
        self.assertEqual(oriel["gambits"]["WAR"], "auto")
        self.assertEqual(oriel["s"]["PLD"]["wait"], -1)
        self.assertEqual(oriel["getup"], "call")
        self.assertEqual(oriel["proles"]["PLD"], "T")
        self.assertEqual(plan["slots"][1][3]["gambits"]["WHM"], "alliance")
        self.assertIs(plan["tactics"]["burn"]["pin"], True)
        self.assertEqual(plan["camp"]["range"], 60)
        self.assertEqual(plan["version"], 2)
        self.assertEqual(list(lp._list(plan["defaultCalls"])), V2["defaultCalls"], "the game's Defaults rows, unchanged")

    def test_another_plan_saved_keeps_this_one(self):
        folder = server_with(store_text())
        plan, _ = lp.clean({"name": "other"}, True)
        lp.keep(folder, 4, "other", plan, now=1765900001)
        self.check_kept(written(folder, "kirin"))
        self.assertIs(written(folder, "general")["general"], True)

    def test_this_plan_saved_by_the_launcher_keeps_what_it_does_not_show(self):
        folder = server_with(store_text())
        entry = lp.saved(lp.read_store(folder), 4, "kirin")
        plan = entry["plan"]
        plan["partyNames"][1] = "front"
        lp.keep(folder, 4, "kirin", plan, now=1765900001)
        back = written(folder, "kirin")
        self.check_kept(back)
        self.assertEqual(back["partyNames"][1], "front", "the launcher's own change is there too")

    def test_clean_and_as_table_round_trip(self):
        plan, left = lp.clean(V2, True)
        self.assertEqual(left, [])
        self.check_kept(lp.as_table(plan))
        again, _ = lp.clean(lp.as_table(plan), True)
        self.assertEqual(again["slots"], plan["slots"])
        self.assertEqual(again["tactics"], plan["tactics"])

    def test_a_share_carries_none_of_it(self):
        plan, _ = lp.clean(V2, True)
        share = lp.to_share(plan)
        self.assertNotIn("gambits", share["slots"][1][2])
        self.assertNotIn("pin", share["tactics"]["burn"])

    def test_an_old_plan_keeps_its_defaults_as_before(self):
        plan, _ = lp.clean({"defaultCalls": ["follow", "join engage"]}, True)
        # (F17) the launcher's two base rows; "join engage" is that row's newer word (as "assist on")
        self.assertEqual(plan["defaultCalls"], ["follow", "join engage"], "format 1: the launcher's base rows")


class InUseReadOnly(unittest.TestCase):
    def test_the_pointer_names_the_plan_in_use(self):
        self.assertEqual(lp.in_use(lp.read_store(server_with(store_text("kirin"))), 4), "kirin")
        self.assertIsNone(lp.in_use(lp.read_store(server_with(store_text("kirin"))), 5), "another character's")
        self.assertIsNone(lp.in_use(lp.read_store(server_with(store_text())), 4))

    def test_read_only_while_the_game_runs(self):
        folder = server_with(store_text("kirin"))
        plan = lp.saved(lp.read_store(folder), 4, "kirin")["plan"]
        with self.assertRaises(lp.PlanError) as refused:
            lp.keep(folder, 4, "kirin", plan, running=True)
        self.assertIn("in use", str(refused.exception))
        with self.assertRaises(lp.PlanError):
            lp.keep(folder, 4, "kirin", None, running=True)
        self.check_unchanged(folder)
        other, _ = lp.clean({"name": "other"}, True)
        lp.keep(folder, 4, "other", other, running=True)
        self.assertIsNotNone(lp.saved(lp.read_store(folder), 4, "other"), "another plan can be saved while the game runs")
        lp.keep(folder, 4, "kirin", plan, running=False)
        self.assertIsNotNone(lp.saved(lp.read_store(folder), 4, "kirin"), "with the game closed the plan in use can be changed")

    def check_unchanged(self, folder):
        self.assertEqual(written(folder, "kirin")["slots"][1][2]["getup"], "call")

    def test_general_is_not_deleted_and_reserved_names_are_refused(self):
        folder = server_with(store_text())
        with self.assertRaises(lp.PlanError):
            lp.keep(folder, 4, "general", None)
        plan, _ = lp.clean({}, True)
        for name in ("copy", "rename", "members"):
            with self.assertRaises(lp.PlanError):
                lp.keep(folder, 4, name, plan)


class RenameOneWrite(unittest.TestCase):
    """(fix pass, 2026-12-16) a rename never leaves a copy behind: everything that refuses is checked before the write."""

    def names(self, folder):
        return [e["name"] for e in lp.saved(lp.read_store(folder), 4)]

    def test_general_keeps_its_name(self):
        folder = server_with(store_text())
        plan = lp.saved(lp.read_store(folder), 4, "general")["plan"]
        before = raw(folder)
        with self.assertRaises(lp.PlanError):
            lp.rename(folder, 4, "general", "farm", plan)
        self.assertEqual(raw(folder), before, "nothing written: no copy called farm")

    def test_the_plan_in_use_while_the_game_runs(self):
        folder = server_with(store_text("kirin"))
        plan = lp.saved(lp.read_store(folder), 4, "kirin")["plan"]
        before = raw(folder)
        with self.assertRaises(lp.PlanError):
            lp.rename(folder, 4, "kirin", "tiamat", plan, running=True)
        self.assertEqual(raw(folder), before)

    def test_a_rename_is_one_plan_under_the_new_name(self):
        folder = server_with(store_text())
        plan = lp.saved(lp.read_store(folder), 4, "kirin")["plan"]
        lp.rename(folder, 4, "kirin", "tiamat", plan)
        self.assertEqual(self.names(folder), ["general", "tiamat"])
        self.assertIs(written(folder, "tiamat")["tactics"]["burn"]["pin"], True, "what the launcher does not show is kept")
        with self.assertRaises(lp.PlanError):
            lp.rename(folder, 4, "tiamat", "general", plan)
        self.assertEqual(self.names(folder), ["general", "tiamat"], "a taken name: nothing written")


class GameCheckCached(unittest.TestCase):
    """(fix pass) the plans window asks whether the game runs once in a few seconds, and counts only this install's xi_map."""

    def test_cached_and_matched_to_the_folder(self):
        folder = tempfile.mkdtemp(prefix="xifo-gc-")
        t, calls, paths = [0.0], [0], [[os.path.join(folder, "xi_map.exe")]]

        def lister():
            calls[0] += 1
            return paths[0]

        check = lp.GameCheck(folder, clock=lambda: t[0], lister=lister)
        self.assertTrue(check())
        self.assertTrue(check())
        self.assertEqual(calls[0], 1, "asked once in a few seconds")
        paths[0] = [os.path.join(tempfile.gettempdir(), "another install", "xi_map.exe")]
        t[0] = 5.0
        self.assertFalse(check(), "another install's xi_map does not count")
        paths[0] = None
        t[0] = 10.0
        self.assertTrue(lp.GameCheck(folder, fallback=lambda: True, clock=lambda: t[0], lister=lambda: None)(),
                        "a system that cannot say where a program runs from: any xi_map counts, as before")

    def test_unexamined_counts_and_real_paths(self):
        """(fix round 2) an xi_map that could not be examined may be this game (fail closed, saying why); a path through a
        junction is this install's when it really is."""
        folder = tempfile.mkdtemp(prefix="xifo-gc-")
        check = lp.GameCheck(folder, lister=lambda: [""])
        self.assertTrue(check(), "an xi_map whose program file could not be read counts")
        self.assertIn("could not be examined", check.why or "")
        if os.name == "nt":
            import subprocess
            link = folder + "-link"
            subprocess.run(["cmd", "/c", "mklink", "/J", link, folder], capture_output=True)
            if os.path.isdir(link):
                try:
                    self.assertTrue(lp.GameCheck(folder, lister=lambda: [os.path.join(link, "xi_map.exe")])(),
                                    "this install's xi_map through a junction counts")
                finally:
                    os.rmdir(link)

    def test_this_system_can_list(self):
        self.assertIsInstance(lp.map_programs() if os.name == "nt" else [], list)


class Window(unittest.TestCase):
    def test_general_cannot_be_renamed_in_the_window(self):
        try:
            import tkinter as tk
            root = tk.Tk()
        except Exception as problem:   # no display
            self.skipTest("no Tk here: %s" % problem)
        root.withdraw()
        import launcher_plans_gui as gui
        folder = server_with(store_text())
        theme = dict(BG="#101010", PANEL="#202020", PANEL2="#303030", FG="#ffffff", DIM="#909090", GOLD="#d0b060", ACCENT="#8a2030", UI_FONT="Segoe UI")
        try:
            win = gui.open_dialog(root, theme, folder, 4, "Tester", running=lambda: False)
            names = [e["name"] for e in win.entries]
            win.listbox.selection_clear(0, "end")
            win.show(win.entries[names.index("general")])
            win.name_box.delete(0, "end")
            win.name_box.insert(0, "farm")
            win.save_changes()
            self.assertEqual([e["name"] for e in lp.saved(lp.read_store(folder), 4)], ["general", "kirin"], "no copy called farm")
            self.assertIn("General", win.status.cget("text"))
        finally:
            root.destroy()

    def test_the_window_keeps_unknown_fields_and_the_plan_in_use(self):
        try:
            import tkinter as tk
            root = tk.Tk()
        except Exception as problem:   # no display
            self.skipTest("no Tk here: %s" % problem)
        root.withdraw()
        import launcher_plans_gui as gui
        folder = server_with(store_text("kirin"))
        theme = dict(BG="#101010", PANEL="#202020", PANEL2="#303030", FG="#ffffff", DIM="#909090", GOLD="#d0b060", ACCENT="#8a2030", UI_FONT="Segoe UI")
        running = [True]
        try:
            win = gui.open_dialog(root, theme, folder, 4, "Tester", running=lambda: running[0])
            self.assertIn("kirin   (in use)", win.listbox.get(0, "end"))
            names = [e["name"] for e in win.entries]
            win.listbox.selection_clear(0, "end")
            win.show(win.entries[names.index("kirin")])
            self.assertIn("read only", win.status.cget("text"))
            before = raw(folder)
            win.save_changes()
            self.assertIn("in use", win.status.cget("text"))
            self.assertEqual(raw(folder), before, "nothing written while the game runs")
            running[0] = False
            win.need_boxes[(1, 3)].set("WHM/BLM")
            win.text_boxes["tactics"].insert("end", "\nnewone: something")
            win.save_changes()
            back = written(folder, "kirin")
            self.assertEqual(back["slots"][1][3]["sub"], "BLM")
            self.assertEqual(back["slots"][1][3]["gambits"]["WHM"], "alliance", "a changed place keeps its member's gambit")
            self.assertEqual(back["slots"][1][2]["gambits"]["PLD"]["num"], 4)
            self.assertIs(back["tactics"]["burn"]["pin"], True, "a tactic keeps its pin")
            self.assertEqual(back["camp"]["range"], 60)
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
