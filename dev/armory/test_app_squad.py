"""Armory checks for live squad requests. No network or production state."""
import unittest
from app_gambits_hub import AppGambits


class SquadAPI(unittest.TestCase):
    def setUp(self):
        self.now = 1800000000
        self.api = AppGambits(now=lambda: self.now)

    def talk(self, line=None, sid="mobile01", char="Mira", owner="one"):
        return self.api.talk(owner, char, dict(sid=sid, lines=[line] if line is not None else []))

    def online(self, owner="one", name="Mira"):
        return self.api.relay(owner, {"answers": [[0, "*", f"!who {self.now} {name}"]]})

    def test_read_can_wake_the_launcher_but_writes_require_recent_presence(self):
        self.assertEqual(self.talk("squadmates list")["waiting"], 1)
        self.assertIn("error", self.talk("squadmates new Mina WHM", "mobile02"))
        self.online()
        self.assertIn("error", self.talk("squadmates new Mina WHM", "mobile03", char="Else"))
        self.now += 15
        self.assertIn("error", self.talk("squadmates new Mina WHM", "mobile04"))

    def test_form_inputs_and_stale_edits(self):
        for n, line in enumerate(("new Mina WHM", "job 18 999 WAR", "sub 1 98 none",
                                  "sub 7 100 RDM", "rename 2 3 Lio")):
            self.online()
            result = self.talk("squadmates " + line, f"edit00{n}")
            self.assertEqual(result["refused"], [])
            self.now += 1
        self.assertEqual(len(self.online()["asks"]), 5)
        self.now += 15
        self.assertEqual(self.online()["asks"], [])

    def test_rejects_extra_words_controls_and_unapproved_verbs(self):
        self.online()
        for raw in ("new X WAR", "new Name WAR 70", "new N|ame WAR", "new Mi\nna WAR",
                    "job 0 7 WAR", "rename 19 8 Mona", "sub 1 0 RDM", "delete 1", "list all",
                    "new Mi\tra WHM", "job 2 7 WAR!"):
            self.assertTrue(self.talk("squadmates " + raw)["refused"])
        self.assertFalse(self.online()["asks"])

    def test_retransmit_and_misrouted_answers(self):
        self.online()
        line = "squadmates new Mina WHM"
        self.assertEqual(self.talk(line)["waiting"], 1)
        self.assertTrue(self.talk(line)["refused"])
        self.assertIn("error", self.talk(char="Else"))
        ask, name, command = self.online()["asks"][0]
        self.assertEqual((name, command), ("Mira", line))
        self.api.relay("one", dict(taken=ask, answers=[
            [ask, "Else", "discard"], [ask, "Mira", "MATE|1|12|Mina|WHM|NONE"],
            [ask, "Mira", "MATES|OK"], [ask, "Mira", "."]
        ]))
        self.assertEqual([v.split("\t")[1] for _, v in self.talk()["answers"]],
                         ["MATE|1|12|Mina|WHM|NONE", "MATES|OK", "."])
        self.assertEqual(self.talk(owner="two")["answers"], [])


if __name__ == "__main__":
    unittest.main()
