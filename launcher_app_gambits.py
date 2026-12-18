"""Gambits in the XIFO app (2026-12-18): the launcher's part.

The app shows the Gambits add-on's own window as a page. What the add-on would type into the game's chat comes from the
hub to this file, which appends it to the game's asks file; the game (modules/custom/lua/app_gambits.lua) hands each
line to the same code a typed line reaches and writes its answers to the answers file, which this file sends back.
The launcher decides nothing and changes no line.

  <server>/modules/custom/lua/app_gambits_asks.txt      appended here:   <ask id> TAB <character> TAB <line>
  <server>/modules/custom/lua/app_gambits_answers.txt   read here:       <ask id> TAB <character> TAB <answer>

While a page is open the hub says "active" and the launcher talks to it about once a second (Fast below); otherwise the
30 second look of launcher_ventures.py is all there is, so an idle launcher costs the hub nothing more.
"""
import os
import threading
import time

ASKS_NAME = "app_gambits_asks.txt"
ANSWERS_NAME = "app_gambits_answers.txt"
MAX_SEND = 2000                 # answer lines in one talk with the hub (what the hub takes in one go is 512 KB)
ASKS_RESTART = 256 * 1024       # the asks file is started again past this size, only while the game is not running
GAME_QUIET = 90                 # seconds without a line from the game = it is not running
FAST_EVERY = 1.0                # seconds between two talks while a page is open
FAST_FOR = 45                   # seconds the fast talks go on after the hub last said a page is open


def folder(server_dir):
    return os.path.join(server_dir, "modules", "custom", "lua")


def asks_path(server_dir):
    return os.path.join(folder(server_dir), ASKS_NAME)


def answers_path(server_dir):
    return os.path.join(folder(server_dir), ANSWERS_NAME)


class Relay:
    """Remembers how far the answers file was read and which asks were written."""

    def __init__(self, now=time.time):
        self.now = now
        self.at = None          # bytes of the answers file already sent (None: not looked at yet)
        self.carry = b""
        self.taken = 0
        self.lock = threading.Lock()

    def read_answers(self, server_dir):
        """The answer lines the game wrote since the last look (whole lines only), at most MAX_SEND."""
        path = answers_path(server_dir)
        try:
            size = os.path.getsize(path)
        except OSError:
            self.at, self.carry = 0, b""
            return []
        if self.at is None:
            # what was answered before this launcher started belongs to nobody any more; the newest "who is in game"
            # line is worth sending
            self.at, self.carry = size, b""
            return self._last_who(path, size)
        if size < self.at:
            self.at, self.carry = 0, b""          # (the game started the file again)
        if size == self.at:
            return []
        with open(path, "rb") as f:
            f.seek(self.at)
            data = f.read(4 * 1024 * 1024)
        self.at += len(data)
        data = self.carry + data
        cut = data.rfind(b"\n")
        if cut < 0:
            self.carry = data
            return []
        self.carry = data[cut + 1:]
        rows = []
        for raw in data[:cut].split(b"\n"):
            parts = raw.decode("utf-8", "replace").rstrip("\r").split("\t", 2)
            if len(parts) == 3 and parts[0].isdigit():
                rows.append([int(parts[0]), parts[1], parts[2]])
        if len(rows) > MAX_SEND:
            # more than one talk carries: the rest is read at the next talk (the file is read again from where these end)
            keep, size_back = rows[:MAX_SEND], 0
            for raw in data[:cut].split(b"\n")[::-1]:
                if len(rows) <= MAX_SEND:
                    break
                parts = raw.decode("utf-8", "replace").rstrip("\r").split("\t", 2)
                size_back += len(raw) + 1
                if len(parts) == 3 and parts[0].isdigit():
                    rows.pop()
            self.at -= size_back + len(self.carry)
            self.carry = b""
            rows = keep
        return rows

    @staticmethod
    def _last_who(path, size):
        try:
            if time.time() - os.path.getmtime(path) > GAME_QUIET:
                return []
            with open(path, "rb") as f:
                f.seek(max(0, size - 4096))
                tail = f.read().decode("utf-8", "replace").splitlines()
        except OSError:
            return []
        for line in reversed(tail):
            parts = line.split("\t", 2)
            if len(parts) == 3 and parts[0] == "0" and parts[2].startswith("!who "):
                return [[0, "*", parts[2]]]
        return []

    def write_asks(self, server_dir, asks):
        """Appends the asks (ids that were not written yet, in their order). -> the highest id written."""
        new = [a for a in asks if isinstance(a, list) and len(a) == 3 and isinstance(a[0], int) and a[0] > self.taken]
        if not new:
            return self.taken
        new.sort(key=lambda a: a[0])
        path = asks_path(server_dir)
        mode = "ab"
        try:
            quiet = self.now() - os.path.getmtime(answers_path(server_dir)) > GAME_QUIET
        except OSError:
            quiet = True
        try:
            if quiet and os.path.getsize(path) > ASKS_RESTART:
                mode = "wb"
        except OSError:
            pass
        text = "".join(f"{a[0]}\t{str(a[1]).replace(chr(9), ' ')}\t{' '.join(str(a[2]).split())}\n" for a in new)
        with open(path, mode) as f:
            f.write(text.encode("utf-8"))
        self.taken = new[-1][0]
        return self.taken

    def once(self, server_dir, call):
        """One talk with the hub. call(path, body) -> its answer as a dict, or None when it cannot be reached.
        -> (asks passed on, answer lines sent, a page is open), or None when the hub did not answer or has no such page."""
        if not server_dir or not os.path.isdir(folder(server_dir)):
            return 0, 0, False
        with self.lock:
            rows = self.read_answers(server_dir)
            out = call("/armory/api/gambits/relay", {"answers": rows, "taken": self.taken})
            if not isinstance(out, dict) or out.get("error") or not out.get("ok"):
                return None
            before = self.taken
            asks = out.get("asks") or []
            try:
                self.write_asks(server_dir, asks)
            except OSError:
                return 0, len(rows), bool(out.get("active"))
            return sum(1 for a in asks if isinstance(a, list) and a and isinstance(a[0], int) and a[0] > before), len(rows), bool(out.get("active"))


class Fast:
    """While a page is open: a talk with the hub about once a second, on its own thread, until the hub has said for
    FAST_FOR seconds that no page is open. Started by the 30 second look when the hub says a page is open."""

    def __init__(self, relay, now=time.time, sleep=time.sleep):
        self.relay, self.now, self.sleep = relay, now, sleep
        self.thread = None
        self.until = 0

    def running(self):
        return self.thread is not None and self.thread.is_alive()

    def wake(self, server_dir, call, stop=None):
        self.until = self.now() + FAST_FOR
        if self.running():
            return False
        self.thread = threading.Thread(target=self.run, args=(server_dir, call, stop), daemon=True, name="app-gambits")
        self.thread.start()
        return True

    def run(self, server_dir, call, stop=None):
        while self.now() < self.until and not (stop is not None and stop.is_set()):
            try:
                out = self.relay.once(server_dir, call)
            except Exception:
                out = None
            if out is None:
                self.sleep(5)
                continue
            if out[2]:
                self.until = self.now() + FAST_FOR
            # asks were just handed to the game: its answer comes within a tick, so look again sooner
            self.sleep(0.4 if out[0] else FAST_EVERY)
