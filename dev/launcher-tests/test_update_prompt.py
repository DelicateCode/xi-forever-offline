"""The update question (2026-12-17, Kupo Nut, Lexo; the user: "make sure there a prompt that says start update yes or
no"). Runs offer_update / update_after_stop from launcher_gui.pyw on a stand-in window, without tkinter:
- it always asks, in the crystal box, with Yes and No;
- with the servers running, Yes stops them first and updates once they have stopped;
- No is remembered for that version, so the check every few hours does not ask again.
python dev/launcher-tests/test_update_prompt.py"""
import ast
import os
import sys
import types
import unittest

KIT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
with open(os.path.join(KIT, "launcher_gui.pyw"), encoding="utf-8") as handle:
    TREE = ast.parse(handle.read())
WANTED = ("offer_update", "update_after_stop", "player_recheck")
FUNCS = [n for c in ast.walk(TREE) if isinstance(c, ast.ClassDef) for n in c.body
         if isinstance(n, ast.FunctionDef) and n.name in WANTED]


class Box:
    def __init__(self, answer):
        self.answer, self.asked = answer, []

    def ask(self, title, message, buttons, **more):
        self.asked.append((title, message, buttons, more))
        return self.answer


def window(answer, running):
    box = Box(answer)
    space = {"dialogs": box, "linux": None, "messagebox": None, "tk": types.SimpleNamespace(TclError=RuntimeError),
             "__builtins__": __builtins__}
    sys.modules["launcher_update"] = types.SimpleNamespace(size_text=lambda n: "12 MB", download_size=lambda info: 1)
    exec(compile(ast.Module(body=FUNCS, type_ignores=[]), "launcher_gui.pyw", "exec"), space)
    me = types.SimpleNamespace(done=[], later=[], said=[], busy=False, RECHECK_MS=5)
    me.app = types.SimpleNamespace(running=running, stops=0)
    me.app.stop = lambda: setattr(me.app, "stops", me.app.stops + 1)
    me.update_info = {"kit": {"newer": True, "newest": "v0.4.31", "notes": "## New\n- a thing"},
                      "server": {"newer": False, "newest": "v0.4.31", "notes": ""}}
    me.player_update = lambda: me.done.append("update")
    me.player_check = lambda silent: me.done.append("check")
    me.write = me.said.append
    me.after = lambda ms, what: me.later.append(what)
    for name in WANTED:
        setattr(me, name, types.MethodType(space[name], me))
    return me, box


class Prompt(unittest.TestCase):
    def tearDown(self):
        sys.modules.pop("launcher_update", None)

    def test_it_asks_yes_or_no_and_yes_updates(self):
        me, box = window(True, running=False)
        me.offer_update()
        title, message, buttons, more = box.asked[0]
        self.assertEqual(title, "Start the update?")
        self.assertEqual(buttons, [("No", False), ("Yes", True)])
        self.assertIn("Start the update?", message)
        self.assertNotIn("servers are running", message)
        self.assertEqual(more["heading"], "XI: Forever Offline v0.4.31 is out")
        self.assertEqual(me.done, ["update"])

    def test_no_is_remembered_for_that_version(self):
        me, box = window(False, running=False)
        me.offer_update()
        me.offer_update()
        self.assertEqual(len(box.asked), 1)
        self.assertEqual(me.done, [])
        me.update_info["kit"]["newest"] = "v0.4.32"       # a newer one is asked about again
        me.offer_update()
        self.assertEqual(len(box.asked), 2)

    def test_with_the_servers_running_yes_stops_them_first(self):
        me, box = window(True, running=True)
        me.offer_update()
        self.assertIn("servers are running", box.asked[0][1])
        self.assertEqual(me.app.stops, 1)
        self.assertEqual(me.done, [], "nothing is installed while the servers run")
        me.later.pop()()                                  # still stopping
        self.assertEqual(me.done, [])
        me.app.running = False
        me.later.pop()()
        self.assertEqual(me.done, ["update"])

    def test_with_the_servers_running_no_leaves_them_alone(self):
        me, box = window(False, running=True)
        me.offer_update()
        self.assertEqual((me.app.stops, me.done), (0, []))

    def test_servers_that_never_stop_are_given_up_on(self):
        me, _box = window(True, running=True)
        me.update_after_stop(tries=120)
        self.assertEqual((me.done, me.later), ([], []))
        self.assertIn("still stopping", me.said[0])

    def test_it_looks_again_while_open_but_not_during_an_update(self):
        me, _box = window(True, running=False)
        me.player_recheck()
        self.assertEqual(me.done, ["check"])
        self.assertEqual(len(me.later), 1)
        me.busy = True
        me.player_recheck()
        self.assertEqual(me.done, ["check"])
        self.assertEqual(len(me.later), 2)


if __name__ == "__main__":
    unittest.main()
