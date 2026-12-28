"""Offline protocol and lifecycle tests. No sockets or game processes."""
from pathlib import Path
import os
import queue
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

import ps2_stinkshell as bridge


FIRST = ("101", "17999999990000000001")
SECOND = ("102", "17999999990000000002")
REJOIN = ("101", "17999999990000000003")


def line(seq, text, screen="Alice2", kind="say"):
    return dict(seq=seq, kind=kind, screen=screen, text=text)


class Relay:
    def __init__(self):
        self.calls = []
        self.answers = {}
        self.says = []
        self.lock = threading.Lock()
        self.deny = False
        self.block = False
        self.post = {"ok": True}
        self.stopped = False

    def __call__(self, key, path, body=None):
        with self.lock:
            self.calls.append((key, path, body))
            if path == "/hello":
                if self.deny:
                    return {"error": "You are banned from this room."}
                self.answers[key] = queue.Queue()
                return {"screen": body["name"] + "2", "seq": 2}
            if path == "/say":
                self.says.append((key, body["name"], body["text"]))
                if self.post is None:
                    raise TimeoutError()
                return self.post
            q = self.answers[key]
            if not self.block and path == "/poll?since=2":
                return {"seq": 42, "people": ["Alice2", "Bob2"],
                        "lines": [line(42, "old private response", "", "system")]}
            if self.stopped:
                raise OSError()
        return q.get(timeout=5)

    def answer(self, key, seq, *lines, **kwargs):
        self.answers[key].put(dict(seq=seq, lines=list(lines), people=["Alice2", "Bob2"], **kwargs))

    def stop(self):
        with self.lock:
            self.stopped = True
            for q in self.answers.values():
                q.put({"seq": 42, "lines": []})


class Protocol(unittest.TestCase):
    def setUp(self):
        network = patch("http.client.HTTPSConnection", side_effect=AssertionError("unexpected HTTP"))
        self.blocked = network.start()
        self.addCleanup(network.stop)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.relay = Relay()
        self.elapsed = 0
        self.worker = bridge.Worker(self.folder, self.relay, lambda: self.elapsed)

    def tearDown(self):
        self.worker.shutdown()
        self.relay.stop()
        self.blocked.assert_not_called()

    def write(self, seq, verb, text="", address=FIRST, age=0, name=None, generation="123456"):
        name = name or ("Bob" if address == SECOND else "Alice")
        req = self.folder / ("req-%s-%s-%d.txt" % (*address, seq))
        bridge.atomic(req, f"{int(time.time()) - age}|{verb}|{name}|{generation}|{text}")
        return req

    def wait(self, condition):
        end = time.monotonic() + 2
        while time.monotonic() < end:
            self.worker.tick()
            if condition():
                return
            time.sleep(0.005)
        self.fail("timed out waiting for fake relay")

    def read(self, address=FIRST):
        path = self.worker.response(address)
        self.wait(path.exists)
        data = path.read_text(encoding="ascii").splitlines()
        path.unlink()
        self.assertTrue(1 <= len(data) <= 4)
        for item in data:
            self.assertEqual(item.count("|"), 1)
            self.assertTrue(1 <= len(item.split("|")[1]) <= 120)
        return data

    def join(self, address=FIRST):
        self.write(1, "join", address=address)
        self.assertEqual(self.read(address), ["ready|" + ("Bob2" if address == SECOND else "Alice2")])
        return self.worker.active[address].key

    def test_no_implicit_joins_or_stale_files(self):
        self.write(1, "say", "do not send")
        self.write(2, "keep")
        self.write(1, "join", address=SECOND, age=48)
        self.write(1, "join", address=REJOIN)
        self.write(2, "leave", address=REJOIN)
        self.assertEqual(self.read(), ["closed|" + bridge.REJOIN])
        self.assertFalse(self.relay.calls)
        self.assertTrue(self.worker.ready.exists())
        self.worker.shutdown()
        self.assertFalse(self.worker.ready.exists())

    def test_history_echo_deduplication_and_who(self):
        key = self.join()
        self.assertEqual(self.relay.calls[1], (key, "/poll?since=2", None))
        self.write(2, "say", "hello")
        self.wait(lambda: len(self.relay.says) == 1)
        self.assertEqual(self.relay.says, [(key, "Alice", "hello")])
        self.assertFalse(self.worker.response(FIRST).exists())
        self.relay.answer(key, 43, line(42, "stale"), line(43, "hello"), line(43, "duplicate"))
        self.assertEqual(self.read(), ["line|Alice2: hello"])
        self.write(3, "who")
        self.assertEqual(self.read(), ["note|Online: Alice2, Bob2"])
        self.assertEqual(len(self.relay.says), 1)

    def test_numeric_order_and_command_rejection(self):
        key = self.join()
        for n, text in [(2, "  /login code"), (3, " #test"), (4, "!help"), (5, "x|say"),
                        (6, "ok\nfake"), (10, "ten"), (9, "nine")]:
            self.write(n, "say", text)
        self.wait(lambda: len(self.relay.says) == 2)
        self.write(9, "say", "replay")
        self.write(11, "say", "last")
        self.wait(lambda: len(self.relay.says) == 3)
        self.assertEqual(self.relay.says, [(key, "Alice", text) for text in ["nine", "ten", "last"]])

    def test_split_and_backpressure(self):
        key = self.join()
        self.relay.answer(key, 43, line(43, "one|line\n100%" + "x" * 170, "discord: Sam"))
        path = self.worker.response(FIRST)
        self.wait(path.exists)
        first = path.read_bytes()
        self.relay.answer(key, 49, *(line(n, "next") for n in range(44, 50)))
        self.wait(lambda: len(self.worker.active[FIRST].incoming) == 6)
        self.assertEqual(path.read_bytes(), first)
        entries = self.read()
        self.assertEqual(len(entries), 2)
        self.assertIn("one line 100%", entries[0])
        self.assertEqual(len(self.read()), 4)
        self.assertEqual(len(self.read()), 2)

    def test_keys_isolation_leave_rejoin_and_late_polls(self):
        key = self.join()
        other = self.join(SECOND)
        self.assertNotEqual(key, other)
        self.assertRegex(key, r"^[a-f0-9]{32}$")
        self.wait(lambda: any(c[:2] == (key, "/poll?since=42") for c in self.relay.calls))
        self.write(2, "leave")
        self.worker.tick()
        self.relay.answer(key, 43, line(43, "late response"))
        self.relay.answer(other, 43, line(43, "private", "", "system"))
        self.assertEqual(self.read(SECOND), ["note|private"])
        self.assertFalse(self.worker.response(FIRST).exists())
        self.assertEqual(self.join(REJOIN), key)
        self.write(3, "say", "orphan")
        self.write(2, "say", "live", address=REJOIN)
        self.wait(lambda: len(self.relay.says) == 1)
        self.assertEqual(self.relay.says, [(key, "Alice", "live")])

    def test_lease_and_unknown_session_after_restart(self):
        self.join()
        self.elapsed = 30
        self.write(2, "keep")
        self.worker.tick()
        self.elapsed = 61
        self.worker.tick()
        self.assertIn(FIRST, self.worker.active)
        self.elapsed = 76
        self.assertEqual(self.read(), ["closed|" + bridge.REJOIN])
        self.worker.shutdown()
        self.worker = bridge.Worker(self.folder, self.relay)
        self.write(3, "keep")
        self.assertEqual(self.read(), ["closed|" + bridge.REJOIN])
        self.assertEqual(sum(c[1] == "/hello" for c in self.relay.calls), 1)

    def test_ban_mute_timeout_and_no_retry(self):
        self.relay.deny = True
        self.write(1, "join")
        self.assertEqual(self.read(), ["closed|You are banned from this room."])
        self.relay.deny = False
        key = self.join(SECOND)
        self.relay.post = {"error": "You are muted for now."}
        self.write(2, "say", "ignored", address=SECOND)
        self.assertEqual(self.read(SECOND), ["note|You are muted for now."])
        self.relay.post = None
        self.write(3, "say", "timeout", address=SECOND)
        self.assertIn("will not be retried", self.read(SECOND)[0])
        self.relay.answer(key, 42, error="You are banned from this room.")
        self.assertEqual(self.read(SECOND), ["closed|You are banned from this room."])
        self.assertEqual(len(self.relay.says), 2)

    def test_pending_join_does_not_send(self):
        self.relay.block = True
        self.write(1, "join")
        self.wait(lambda: len(self.relay.calls) == 2)
        self.write(2, "say", "not ready")
        self.worker.tick()
        self.elapsed = 39
        self.assertIn("timed out", self.read()[0])
        self.assertFalse(self.relay.says)

    def test_relay_restart_no_history(self):
        key = self.join()
        self.relay.answer(key, 1, line(1, "old"))
        self.assertEqual(self.read(), ["closed|The relay restarted. Please rejoin."])

    def test_corrupt_identity_does_not_change(self):
        path = self.folder / "keys" / "101-123456-Alice.key"
        path.write_bytes(b"bad")
        self.write(1, "join")
        self.assertIn("closed|Identity unavailable", self.read()[0])
        self.assertEqual(path.read_bytes(), b"bad")
        self.assertFalse(self.relay.calls)

    def test_recycled_id_and_generation_are_separate(self):
        first_key = self.join()
        old_path = self.folder / "keys" / "101-123456-Alice.key"
        self.assertEqual(old_path.read_text(), first_key)
        os.utime(old_path, (1, 1))
        self.write(2, "say", "wrong owner", generation="999999999")
        self.assertEqual(self.read(), ["closed|" + bridge.REJOIN])
        self.assertFalse(self.relay.says)
        self.write(1, "join", address=REJOIN, generation="999999999")
        self.assertEqual(self.read(REJOIN), ["ready|Alice2"])
        second_key = self.worker.active[REJOIN].key
        self.assertNotEqual(second_key, first_key)
        named = ("101", "17999999990000000004")
        self.write(1, "join", address=named, generation="999999999", name="Other")
        self.assertEqual(self.read(named), ["ready|Other2"])
        self.assertNotIn(self.worker.active[named].key, (first_key, second_key))
        self.worker.cleaned = None
        self.worker.heartbeat = None
        self.worker.tick()
        self.assertEqual(old_path.read_text(), first_key)

    def test_no_legacy_or_invalid_generation(self):
        for value in ("", "0", "00001", "-1", "word", "1000000000"):
            self.write(1, "join", generation=value)
            self.worker.tick()
        req = self.write(1, "join")
        bridge.atomic(req, f"{int(time.time())}|join|Alice|")
        self.worker.tick()
        self.assertFalse(self.relay.calls)
        self.assertFalse(self.worker.active)
        self.assertFalse(list(self.worker.keys.iterdir()))

    def test_busy_request_preserves_order_and_single_send(self):
        key = self.join()
        first = self.write(2, "say", "one")
        second = self.write(3, "say", "two")
        original = Path.unlink

        def blocked(path, *args, **kwargs):
            if path == first:
                raise PermissionError("file in use")
            return original(path, *args, **kwargs)

        with patch.object(Path, "unlink", blocked):
            self.worker.tick()
            self.worker.tick()
            self.assertTrue(first.exists() and second.exists())
            self.assertFalse(self.relay.says)
        self.wait(lambda: len(self.relay.says) == 2)
        self.assertEqual(self.relay.says, [(key, "Alice", "one"), (key, "Alice", "two")])

    def test_busy_response_retry_on_publish_and_leave(self):
        key = self.join()
        reply = self.worker.response(FIRST)
        room = self.worker.active[FIRST]
        self.relay.answer(key, 43, line(43, "once"))
        original = Path.replace

        def blocked(path, target):
            if target == reply:
                raise PermissionError("temporarily locked")
            return original(path, target)

        with patch.object(Path, "replace", blocked):
            self.wait(lambda: len(room.incoming) == 1)
            self.worker.tick()
            self.assertFalse(reply.exists())
        self.assertEqual(self.read(), ["line|Alice2: once"])
        self.assertFalse(room.incoming)
        self.relay.answer(key, 44, line(44, "pending"))
        self.wait(reply.exists)
        self.write(2, "leave")
        unlink = Path.unlink

        def busy_leave(path, *args, **kwargs):
            if path == reply:
                raise PermissionError("held by reader")
            return unlink(path, *args, **kwargs)

        with patch.object(Path, "unlink", busy_leave):
            self.worker.tick()
            self.assertTrue(reply.exists())
            self.assertFalse(self.worker.active)
        self.worker.tick()
        self.assertFalse(reply.exists())

    def test_stale_heartbeat_cannot_send(self):
        self.join()
        start = self.worker.heartbeat
        original = Path.replace

        def busy_ready(path, target):
            if target == self.worker.ready:
                raise PermissionError("held by reader")
            return original(path, target)

        with patch.object(Path, "replace", busy_ready):
            with patch.object(time, "time", return_value=start + 5):
                self.worker.tick()
                self.assertEqual(self.worker.heartbeat, start)
                self.assertIn(FIRST, self.worker.active)
            self.write(2, "say", "obsolete")
            with patch.object(time, "time", return_value=start + 16):
                self.worker.tick()
                self.assertFalse(self.worker.active)
        with patch.object(time, "time", return_value=start + 17):
            self.worker.tick()
            self.assertEqual(int(self.worker.ready.read_text()), start + 17)
            self.assertFalse(self.relay.says)

    def test_burst_keeps_ready_and_shows_one_notice(self):
        self.write(1, "join")
        self.worker.tick()
        room = self.worker.active[FIRST]
        self.assertTrue(room.ready.wait(timeout=2))
        for n in range(70):
            room.emit("line", f"Message {n}")
        self.assertEqual(len(room.incoming), 64)
        self.assertEqual(self.read(), ["ready|Alice2", "note|Chat busy. Some lines skipped.",
                                       "line|Message 7", "line|Message 8"])
        self.assertEqual(self.read(), [f"line|Message {i}" for i in range(9, 13)])

    def test_pending_file_then_closed(self):
        key = self.join()
        self.relay.answer(key, 43, line(43, "pending"))
        self.wait(self.worker.response(FIRST).exists)
        self.relay.answer(key, 43, error="You are banned from this room.")
        self.wait(lambda: FIRST not in self.worker.active)
        self.assertEqual(self.read(), ["line|Alice2: pending"])
        self.assertEqual(self.read(), ["closed|You are banned from this room."])

    def test_cleanup_and_private_spool(self):
        self.assertEqual((self.folder / ".gitignore").read_text().strip(), "*")
        orphan = self.worker.response(FIRST)
        temp = self.folder / "req-101-191919191919191-1.tmp"
        other = self.folder / "unrelated.txt"
        for path in (orphan, temp, other):
            path.write_bytes(b"old")
            os.utime(path, (1, 1))
        self.worker.tick()
        self.assertFalse(orphan.exists())
        self.assertFalse(temp.exists())
        self.assertTrue(other.exists())
        with bridge.singleton(self.folder):
            with self.assertRaises(OSError):
                with bridge.singleton(self.folder):
                    self.fail("a second worker acquired the same spool")


if __name__ == "__main__":
    unittest.main()
