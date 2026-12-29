"""The leader's /tell to one squadmate (2026-12-23, Discord Crimson: "they act like complete strangers").

The server sends "TALK <mate> <text>" for a tell from its own player to a squadmate's character
(modules/custom/lua/squad_tell.lua). The sidecar answers it in private: the line goes out as TOLD (the server
sends it back by tell), in pieces a tell can hold, and no other mate chimes in on it.

Run with: python test_squad_chat_tell.py
Nothing here touches the real squad-chat files; every path points at a temp folder.
"""

import copy
import importlib.util
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("squad_chat", ROOT / "squad-chat" / "squad_chat.py")
sc = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(sc)

PROFILES = {
    "Kasumi": {"name": "Kasumi", "race": "Mithra", "job": "WAR", "level": 5, "personality": "Stoic and watchful.",
               "voice": "Few words.", "chat_examples": ["Aye."]},
    "Gio": {"name": "Gio", "race": "Galka", "job": "MNK", "level": 5, "personality": "Loud and hungry.",
            "voice": "Big.", "chat_examples": ["Ha!"]},
}


class TellTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        sc.BASE = base
        sc.MATES = base / "mates"
        sc.MEMORY = base / "memory"
        sc.LOG_DIR = base / "logs"
        sc.ARCHIVE = base / "archive"
        sc.IN_FILE = base / "in.txt"
        sc.OUT_FILE = base / "out.txt"
        sc.STATE_FILE = base / "state.json"
        sc.PLAYER_FILE = base / "player.json"
        sc.LORE_FILE = base / "lore.md"
        for directory in (sc.MATES, sc.MEMORY, sc.LOG_DIR, sc.ARCHIVE):
            directory.mkdir(parents=True, exist_ok=True)
        sc.OUT_FILE.write_text("", encoding="utf-8")

        sc.CONFIG = copy.deepcopy(sc.DEFAULT_CONFIG)
        sc.CONFIG["stub"] = True
        sc.CONFIG["reply"]["min_seconds_between_lines"] = 0
        sc.CONFIG["reply"]["max_lines_per_minute"] = 50
        # every party line would get a second mate's comeback: a tell must get none
        sc.CONFIG["crosstalk"].update(
            {"chance": 1.0, "max_chain": 1, "delay_min_seconds": 0, "delay_max_seconds": 0, "max_per_minute": 10}
        )
        sc.CONFIG["memory"]["summary_every"] = 0
        sc.LORE = "Vana'diel, 75-era."
        sc.PROFILES = copy.deepcopy(PROFILES)
        sc.CONTEXT = {"zone": "West Ronfaure", "level": 5, "engaged": 0, "party": ["Kasumi", "Gio"], "updated_at": time.time()}
        sc.LAST_SAY = 0.0
        sc.SAY_TIMES.clear()
        sc.CROSSTALK_TIMES.clear()
        sc.CROSSTALK_QUEUE.clear()
        sc.RECENT_LINES.clear()
        sc.RECENT_SPEAKERS.clear()
        sc.LAST_REPLY.clear()
        sc.NEXT_IDLE = time.time() + 9999
        sc.NEXT_RECALL = 0.0
        sc.RECENT_RECALLS.clear()
        sc.PAUSED = False
        sc.wait_for_slot = lambda priority=False: None
        self.prompts = []
        self.reply = "Sometimes. Do not tell Gio."
        sc.call_ollama = self.fake_ollama

    def tearDown(self):
        self.tmp.cleanup()

    def fake_ollama(self, messages, num_predict=None, json_mode=False, temperature=None):
        self.prompts.append(messages[-1]["content"])
        if "You are Gio" in messages[0]["content"]:
            return "Ha! I heard that."
        return self.reply

    def lines(self):
        return [line.split("\t") for line in sc.OUT_FILE.read_text(encoding="utf-8").splitlines() if line]

    def test_a_tell_is_answered_in_private(self):
        sc.handle_line("TALK\tKasumi\tdo you ever miss home?")
        lines = self.lines()
        self.assertEqual(lines, [["TOLD", "Kasumi", "Sometimes. Do not tell Gio."]])
        self.assertNotIn(b"\r", sc.OUT_FILE.read_bytes())

    def test_ai_recovers_empty_and_profile_echo_without_stock_reply(self):
        sc.CONFIG["stub"] = False
        example = "The first watch is mine."
        sc.PROFILES["Kasumi"]["chat_examples"] = [example]
        for raw, cause, fresh in [("*nods*", "empty", "I will watch the bridge."),
                                  (example, "profile-copy", "Wait by the gate.")]:
            with self.subTest(cause=cause):
                calls = []
                answers = iter([raw, fresh])
                def generate(messages):
                    calls.append(messages)
                    return next(answers)
                sc.call_ollama = generate
                sc.handle_line("TALK\tKasumi\tWhere should I stand?")
                self.assertEqual(self.lines()[-1], ["TOLD", "Kasumi", fresh])
                self.assertEqual(len(calls), 2)
                self.assertIn("retry=" + cause, (sc.LOG_DIR / "sidecar.log").read_text(encoding="utf-8"))

    def test_two_rejected_ai_echoes_do_not_return_as_examples(self):
        sc.CONFIG["stub"] = False
        sc.PROFILES["Kasumi"]["chat_examples"] = ["The first watch is mine.", "I guard the gate."]
        answers = iter(["The first watch, is mine!", "Kasumi: I guard the gate."])
        sc.call_ollama = lambda messages: next(answers)
        sc.handle_line("TALK\tKasumi\tWhere should I stand?")
        self.assertEqual(self.lines(), [])
        self.assertNotIn("Kasumi", sc.LAST_REPLY)
        self.assertIn("source=none reason=profile-copy", (sc.LOG_DIR / "sidecar.log").read_text(encoding="utf-8"))

    def test_failed_retry_cannot_revive_the_rejected_line(self):
        sc.CONFIG["stub"] = False
        example = "The first watch is mine."
        sc.PROFILES["Kasumi"]["chat_examples"] = [example]
        answers = iter([example, None])
        sc.call_ollama = lambda messages: next(answers)
        sc.handle_chat("Leader", "Kasumi, where should I stand?")
        self.assertEqual(self.lines(), [])

    def test_other_fallback_survives_and_written_mode_can_reuse_lines(self):
        sc.CONFIG["stub"] = False
        sample = "The first watch is mine."
        sc.PROFILES["Kasumi"]["chat_examples"] = [sample, "Aye."]
        self.reply = sample
        sc.handle_line("TALK\tKasumi\tWhere should I stand?")
        self.assertEqual(self.lines(), [["TOLD", "Kasumi", "Aye."]])
        sc.CONFIG["stub"] = True
        sc.PROFILES["Kasumi"]["chat_examples"] = [sample]
        for _ in range(2):
            sc.handle_line("TALK\tKasumi\tWho is on watch?")
        self.assertEqual(self.lines()[1:], [["TOLD", "Kasumi", sample]] * 2)

    def test_offline_fallback_is_identifiable_without_logging_chat(self):
        sc.CONFIG["stub"] = False
        calls = []
        sc.call_ollama = lambda messages: calls.append(messages)
        sc.handle_chat("Leader", "Kasumi, private-marker-932")
        self.assertEqual(len(calls), 1)
        self.assertEqual(self.lines()[-1], ["SAY", "Kasumi", "Aye."])
        log = (sc.LOG_DIR / "sidecar.log").read_text(encoding="utf-8")
        self.assertIn("source=example reason=unavailable", log)
        self.assertIn("actor=1 active=2", log)
        self.assertNotIn("private-marker", log)
        self.assertNotIn("Aye.", log)

    def test_dropped_line_does_not_replace_generated_reply(self):
        sc.CONFIG["stub"] = False
        self.reply = "Let us leave at sunrise."
        sc.CONTEXT["party"] = ["Gio"]
        self.assertIsNone(sc.respond("Kasumi", "narrator", "", event="A greeting", allow_crosstalk=False))
        self.assertNotIn("Kasumi", sc.LAST_REPLY)
        sc.CONTEXT["party"] = ["Kasumi", "Gio"]
        sc.handle_line("TALK\tKasumi\tWhen do we leave?")
        self.assertEqual(self.lines(), [["TOLD", "Kasumi", self.reply]])
        self.assertEqual(sc.LAST_REPLY["Kasumi"], self.reply)

    def test_written_mode_remains_explicit(self):
        sc.CONFIG["stub"] = True
        sc.handle_line("TALK\tKasumi\tprivate-marker-932")
        log = (sc.LOG_DIR / "sidecar.log").read_text(encoding="utf-8")
        self.assertIn("source=written", log)
        self.assertNotIn("private-marker", log)
        self.assertNotIn(self.lines()[0][-1], log)

    def test_nobody_chimes_in_on_a_tell(self):
        sc.handle_line("TALK\tKasumi\tdo you ever miss home?")
        self.assertFalse(sc.CROSSTALK_QUEUE, "a private answer starts no crosstalk")
        sc.maybe_run_crosstalk()
        self.assertEqual(len(self.lines()), 1, self.lines())
        # ... while the same words in party chat do (this test's crosstalk chance is 1)
        sc.handle_chat("Hurami", "Kasumi, do you ever miss home?")
        self.assertEqual(len(sc.CROSSTALK_QUEUE), 1)
        sc.maybe_run_crosstalk()
        kinds = [(line[0], line[1]) for line in self.lines()]
        self.assertEqual(kinds, [("TOLD", "Kasumi"), ("SAY", "Kasumi"), ("SAY", "Gio")])

    def test_the_model_is_told_it_is_a_tell(self):
        sc.handle_line("TALK\tKasumi\tdo you ever miss home?")
        self.assertIn("in private", self.prompts[-1])
        self.assertIn("/tell", self.prompts[-1])
        self.assertNotIn("party chat:", self.prompts[-1])
        sc.handle_chat("Hurami", "Kasumi, do you ever miss home?")
        self.assertIn("says this in party chat", self.prompts[-1])

    def test_a_long_answer_fits_in_tells(self):
        self.reply = ("I think about the docks at dawn, and the smell of the fish market, and my mother calling us in. "
                      "Then I look at the road ahead, and I know why I left. Do not worry about me.")
        sc.CONFIG["reply"]["max_reply_chars"] = 400
        sc.handle_line("TALK\tKasumi\tdo you ever miss home?")
        lines = self.lines()
        self.assertGreater(len(lines), 1, lines)
        for line in lines:
            self.assertEqual((line[0], line[1]), ("TOLD", "Kasumi"))
            self.assertLessEqual(len(line[2]), 120, "a tell's packet holds 127 characters")

    def test_she_remembers_it_and_keeps_her_turn(self):
        sc.handle_line("TALK\tKasumi\tdo you ever miss home?")
        recent = sc.load_memory("Kasumi")["recent"]
        self.assertTrue(any(item["text"] == "do you ever miss home?" for item in recent), recent)
        self.assertTrue(any(item["who"] == "Kasumi" and "Sometimes" in item["text"] for item in recent), recent)
        self.assertFalse(any("miss home" in item["text"] for item in sc.load_memory("Gio")["recent"]), "Gio never heard it")
        self.assertNotIn("Kasumi", sc.RECENT_SPEAKERS, "a private answer is not her turn in party chat")

    def test_no_such_mate_or_paused(self):
        sc.handle_line("TALK\tNobody\thello?")
        self.assertEqual(self.lines(), [])
        sc.PAUSED = True
        sc.handle_line("TALK\tKasumi\thello?")
        self.assertEqual(self.lines(), [])

    def test_party_chat_is_unchanged(self):
        sc.CONFIG["crosstalk"]["chance"] = 0.0
        sc.handle_chat("Hurami", "Kasumi, what do you see out there?")
        lines = self.lines()
        self.assertEqual(len(lines), 1, lines)
        self.assertEqual((lines[0][0], lines[0][1]), ("SAY", "Kasumi"))
        self.assertIn("Kasumi", sc.RECENT_SPEAKERS)


if __name__ == "__main__":
    unittest.main()
