"""Exercise squad chat across roster changes, with local stand-ins for HTTP and player data."""
import copy
import importlib.util
import io
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch


CHAT = Path(__file__).resolve().parents[2] / "squad-chat"
EXAMPLE = "The tide looks good today."


class Delivery(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for filename in ("squad_chat.py", "talekeeper.py"):
            shutil.copyfile(CHAT / filename, root / filename)
        self.enterContext(patch.object(sys, "path", list(sys.path)))
        self.enterContext(patch.dict(sys.modules))
        sys.modules.pop("talekeeper", None)
        spec = importlib.util.spec_from_file_location("isolated_chat", root / "squad_chat.py")
        self.chat = c = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(c)
        c.CONFIG = copy.deepcopy(c.DEFAULT_CONFIG)
        c.CONFIG["reply"]["min_seconds_between_lines"] = 0
        c.CONFIG["crosstalk"]["enabled"] = False
        c.PROFILES = {name: {"name": name, "job": "SMN", "level": 27, "chat_examples": [EXAMPLE]}
                      for name in ("Mira", "Taro")}
        self.logs = []
        c.log = self.logs.append
        c.hood = lambda *args: None
        c.wiki_lookup = lambda text: None
        self.replies = []
        self.sent = []
        self.enterContext(patch("urllib.request.urlopen", side_effect=self.provider))
        self.party("Mira")

    def provider(self, request, **kwargs):
        if isinstance(request, str) and request.endswith("/api/tags"):
            return io.BytesIO(b'{"models": []}')
        self.assertTrue(request.full_url.endswith("/api/chat"))
        self.sent.append(json.loads(request.data))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return io.BytesIO(json.dumps({"message": {"content": reply}}).encode())

    def party(self, name):
        self.chat.handle_line(f"CTX\tWindurst_Walls\t27\t0\t{name}\tLeader\t1\tMira,Taro")

    def test_same_question_goes_to_the_current_party(self):
        self.replies = ["Wait for me at the gate.", "I will meet you by the fountain."]
        for mate in ("Mira", "Taro"):
            self.party(mate)
            self.chat.handle_line("CHAT\tLeader\tWhere shall we meet?")
        self.assertEqual(len(self.sent), 2)
        self.assertEqual(self.chat.OUT_FILE.read_text().splitlines(),
                         ["SAY\tMira\tWait for me at the gate.", "SAY\tTaro\tI will meet you by the fountain."])
        self.assertEqual(sum("source=generated" in entry for entry in self.logs), 2)

    def test_profile_copy_retries_once(self):
        self.replies = [EXAMPLE, "Let's wait for high tide."]
        self.chat.handle_line("CHAT\tLeader\tMira, shall we sail?")
        self.assertEqual(len(self.sent), 2)
        self.assertEqual(self.chat.OUT_FILE.read_text().strip(), "SAY\tMira\tLet's wait for high tide.")
        self.assertTrue(any("retry=profile-copy" in entry for entry in self.logs))

    def test_timeout_reports_example_then_recovers(self):
        self.replies = [TimeoutError("stand-in"), "I see the ship now."]
        self.chat.handle_line("CHAT\tLeader\tMira, shall we sail?")
        self.assertEqual(len(self.sent), 1)
        self.assertTrue(any("source=example reason=unavailable" in entry for entry in self.logs))
        self.chat.handle_line("CHAT\tLeader\tMira, shall we sail?")
        self.assertEqual(self.chat.OUT_FILE.read_text().splitlines(),
                         ["SAY\tMira\t" + EXAMPLE, "SAY\tMira\tI see the ship now."])

    def test_written_mode_never_asks_the_provider(self):
        self.chat.CONFIG["stub"] = True
        self.chat.handle_line("CHAT\tLeader\tMira, shall we sail?")
        self.assertEqual(self.sent, [])
        self.assertTrue(any("source=written" in entry for entry in self.logs))

    def test_discarded_event_does_not_suppress_a_later_reply(self):
        self.party("Taro")
        self.replies = ["I see the ship now."] * 2
        self.assertIsNone(self.chat.respond("Mira", "narrator", "", event="Ship arriving"))
        self.assertNotIn("Mira", self.chat.LAST_REPLY)
        self.party("Mira")
        self.chat.handle_line("CHAT\tLeader\tMira, shall we sail?")
        self.assertEqual(len(self.sent), 2)
        self.assertEqual(self.chat.OUT_FILE.read_text().strip(), "SAY\tMira\tI see the ship now.")


if __name__ == "__main__":
    unittest.main()
