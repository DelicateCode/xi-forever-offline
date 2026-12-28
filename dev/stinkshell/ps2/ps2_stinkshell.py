"""PS2 StinkShell worker for local Play or a standalone host. No HTTP before an explicit join."""
import argparse
from collections import deque
from contextlib import contextmanager
import errno
import http.client
from itertools import islice
import json
import os
from pathlib import Path
import queue
import re
import secrets
import signal
import threading
import time
import textwrap


HOST = "chat.xiforever.com"
LEASE = 45
MAX_PLAYERS = 32
POLL_SLOTS = threading.BoundedSemaphore(MAX_PLAYERS * 2)
REQUEST = re.compile(r"req-([1-9][0-9]{0,9})-([0-9]{10,32})-([1-9][0-9]{0,9})\.txt")
ORPHAN = re.compile(r"(?:resp-[0-9]+-[0-9]+\.txt|(?:req|resp)-[0-9-]+\.(?:txt\.)?tmp)")
REJOIN = "Session ended. Please rejoin."


def request(key, path, body=None):
    """One TLS connection per request, no redirects or cross-player cookies."""
    conn = http.client.HTTPSConnection(HOST, timeout=7 if body is not None else 30)
    try:
        conn.request("POST" if body is not None else "GET", path,
                     json.dumps(body).encode("ascii") if body is not None else None,
                     {"Content-Type": "application/json", "X-Stink-Key": key,
                      "User-Agent": "XI-Forever-Offline-PS2-Stinkshell"})
        reply = conn.getresponse()
        if reply.status != 200:
            raise OSError("relay unavailable")
        raw = reply.read(262145)
        if len(raw) > 262144:
            raise ValueError("relay response too large")
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError("invalid relay response")
        return data
    finally:
        conn.close()


def identity(folder, charid, generation, name):
    """Hub character IDs are recycled. Bind the secret to a single lifetime."""
    path = folder / f"{charid}-{generation}-{name}.key"
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        if path.is_symlink():
            raise ValueError("invalid key path")
        with path.open("rb") as f:
            key = f.read(33)
        if not re.fullmatch(rb"[0-9a-f]{32}", key):
            raise ValueError("invalid stored identity")
        return key.decode("ascii")
    with os.fdopen(fd, "wb") as f:
        key = secrets.token_hex(16)
        f.write(key.encode("ascii"))
    return key


def clean(value, limit=200):
    if not isinstance(value, str):
        return ""
    return re.sub(r"[^\x20-\x7b\x7d-\x7e]", " ", value).strip()[:limit]


class Session:
    """Only the spool loop handles files. HTTP threads belong to one join."""
    def __init__(self, name, generation, key, call, clock=time.monotonic):
        self.name, self.key, self.call, self.clock = name, key, call, clock
        self.generation = generation
        self.joined = self.clock()
        self.expires = self.joined + LEASE
        self.stop = threading.Event()
        self.ready = threading.Event()
        self.reason = ""
        self.people = ()
        self.outgoing = queue.Queue(maxsize=5)
        self.incoming = deque()
        self.skipped = False
        self.lock = threading.Lock()

    def alive(self):
        return not self.stop.is_set() and self.clock() < self.expires

    def close(self, reason=""):
        with self.lock:
            if not self.stop.is_set():
                self.reason = clean(reason, 120)
                self.stop.set()
                self.incoming.clear()

    def emit(self, kind, text, prefix=""):
        with self.lock:
            if not self.alive():
                return
            for part in textwrap.wrap(text, 120 - len(prefix)):
                if len(self.incoming) >= 64:
                    del self.incoming[1 if self.incoming[0].startswith("ready|") else 0]
                    self.skipped = True
                self.incoming.append(kind + "|" + prefix + part)

    def flush(self, path):
        with self.lock:
            if not self.incoming:
                return
            lines = list(islice(self.incoming, 3 if self.skipped else 4))
            count = len(lines)
            if self.skipped:
                index = 1 if lines[0].startswith("ready|") else 0
                lines.insert(index, "note|Chat busy. Some lines skipped.")
            if publish(path, "\n".join(lines)):
                self.skipped = False
                for _ in range(count):
                    self.incoming.popleft()

    def submit(self, verb, text):
        if not self.alive() or not self.ready.is_set():
            return
        if verb == "who":
            self.emit("note", "Online: " + (", ".join(self.people) or "no names available"))
        elif verb == "say" and text:
            if text.startswith(("!", "#", "/")):
                self.emit("note", "Chat commands are disabled.")
                return
            try:
                self.outgoing.put_nowait(text)
            except queue.Full:
                self.emit("note", "Please slow down. Line not sent.")

    def start(self):
        # Left sessions may still have one final HTTPS request in flight.
        if not POLL_SLOTS.acquire(blocking=False):
            return self.close("Room busy. Please retry later.")
        threading.Thread(target=self.listen, daemon=True).start()

    def listen(self):
        try:
            if not self.alive():
                return
            hello = self.call(self.key, "/hello", {"name": self.name})
            if hello.get("error"):
                return self.close(hello["error"])
            screen = hello["screen"]
            if not re.fullmatch(r"[A-Za-z][A-Za-z0-9]{1,14}", screen):
                raise ValueError("invalid screen name")
            # /hello returns a cursor *before* recent history. Discard that
            # entire first poll, including private responses from earlier joins.
            since = hello["seq"]
            if type(since) is not int or since < 0:
                raise ValueError("invalid initial cursor")
            while self.alive():
                reply = self.call(self.key, "/poll?since=" + str(since))
                if not self.alive():
                    return
                if reply.get("error"):
                    return self.close(reply["error"])
                cursor = reply["seq"]
                if type(cursor) is not int or cursor < 0:
                    raise ValueError("invalid cursor")
                self.people = tuple(clean(p, 24) for p in reply.get("people", [])[:100] if clean(p))
                if cursor < since:
                    return self.close("The relay restarted. Please rejoin.")
                if not self.ready.is_set():
                    self.emit("ready", screen)
                    self.ready.set()
                    threading.Thread(target=self.send, daemon=True).start()
                else:
                    for line in reply["lines"]:
                        seq = line["seq"]
                        if type(seq) is not int or not since < seq <= cursor:
                            continue
                        since = seq
                        text = clean(line.get("text"))
                        speaker = clean(line.get("screen"), 24)
                        if line.get("kind") == "say" and speaker:
                            self.emit("line", text, speaker + ": ")
                        elif line.get("kind") == "system":
                            self.emit("note", text)
                since = cursor
        except Exception:
            # Never log bodies, per-character keys or HTTP exceptions.
            self.close("Stinkshell connection lost. Please rejoin.")
        finally:
            POLL_SLOTS.release()

    def send(self):
        while self.alive():
            try:
                text = self.outgoing.get(timeout=0.5)
            except queue.Empty:
                continue
            if not self.alive():
                return
            try:
                result = self.call(self.key, "/say", {"name": self.name, "text": text})
                if result.get("error"):
                    error = clean(result["error"], 120)
                    if "banned" in error.lower():
                        return self.close(error)
                    self.emit("note", error or "Message refused.")
                elif result.get("ok") is not True:
                    self.emit("note", "Delivery unconfirmed.")
            except Exception:
                # A POST may have succeeded before a timeout. Never retry it.
                self.emit("note", "Delivery unconfirmed. Message will not be retried.")


def atomic(path, contents):
    temp = path.with_suffix(".tmp")
    with temp.open("w", encoding="ascii", newline="\n") as f:
        f.write(contents + "\n")
    temp.replace(path)


def busy(error):
    # Sharing/lock violations are transient when Windows holds the other
    # endpoint's file open. Do not suppress real disk or filesystem errors.
    return (isinstance(error, PermissionError) or error.errno in (errno.EBUSY, errno.EACCES, errno.EPERM)
            or getattr(error, "winerror", None) in (5, 32, 33))


def publish(path, contents, replace=False):
    """Retry next tick without dequeuing anything if the file is busy."""
    try:
        if not replace and path.exists():
            return False
        atomic(path, contents)
        return True
    except OSError as exc:
        if not busy(exc):
            raise
        return False


class Worker:
    def __init__(self, spool, call=request, clock=time.monotonic):
        self.spool, self.call, self.clock = Path(spool), call, clock
        self.spool.mkdir(mode=0o700, parents=True, exist_ok=True)
        atomic(self.spool / ".gitignore", "*")
        self.keys = self.spool / "keys"
        self.keys.mkdir(mode=0o700, exist_ok=True)
        self.active = {}
        self.seen = {}
        self.closing = {}
        self.removing = set()
        self.ready = self.spool / "ready.txt"
        self.heartbeat = None
        self.cleaned = None
        self.accept_from = 0

    def response(self, address):
        return self.spool / ("resp-%s-%s.txt" % address)

    def remove(self, path):
        try:
            path.unlink(missing_ok=True)
            self.removing.discard(path)
        except OSError as exc:
            if not busy(exc):
                raise
            self.removing.add(path)

    def finish(self, address, reason=""):
        room = self.active.pop(address, None)
        if room:
            room.close()
        path = self.response(address)
        if reason:
            self.closing[address] = (reason, self.clock() + LEASE)
        else:
            self.closing.pop(address, None)
            self.remove(path)

    def handle(self, address, seq, body, now):
        fields = body.rstrip("\r\n").split("|")
        if len(fields) != 5:
            return
        timestamp, verb, name, generation, text = fields
        if (not re.fullmatch(r"[0-9]{1,12}", timestamp) or not -5 <= now - int(timestamp) <= LEASE
                or int(timestamp) < self.accept_from
                or verb not in ("join", "keep", "say", "who", "leave")
                or not re.fullmatch(r"[A-Za-z]{2,15}", name)
                or not re.fullmatch(r"[1-9][0-9]{0,8}", generation)
                or not re.fullmatch(r"[ -~]{0,100}", text)):
            return
        if seq <= self.seen.get(address, (0, 0))[0]:
            return
        self.seen[address] = (seq, now + LEASE * 2)
        room = self.active.get(address)
        if room and (room.name != name or room.generation != generation):
            return self.finish(address, REJOIN)
        if verb == "leave":
            return self.finish(address)
        if verb == "join" and seq == 1:
            self.finish(address)
            for old in list(self.active):
                if old[0] == address[0]:
                    self.finish(old)
            if len(self.active) >= MAX_PLAYERS:
                return self.finish(address, "Room busy. Please retry later.")
            try:
                key = identity(self.keys, address[0], generation, name)
            except (OSError, ValueError):
                return self.finish(address, "Identity unavailable. Ask the host for help.")
            room = Session(name, generation, key, self.call, self.clock)
            room.expires -= max(0, now - int(timestamp))
            self.active[address] = room
        elif not room or not room.alive():
            self.finish(address, (room and room.reason) or REJOIN)
        elif verb == "keep":
            room.expires = self.clock() + LEASE - max(0, now - int(timestamp))
        else:
            room.submit(verb, text.strip())

    def tick(self):
        now = int(time.time())
        for path in tuple(self.removing):
            self.remove(path)
        # The map considers a stamp over 15 seconds old offline. Discard
        # old sessions before restoring service after a stalled heartbeat.
        if self.heartbeat is not None and not -5 <= now - self.heartbeat <= 15:
            for address in list(self.active):
                self.finish(address)
            self.accept_from = now
        if self.heartbeat is None or now - self.heartbeat >= 5 or self.heartbeat > now + 5:
            if publish(self.ready, str(now), replace=True):
                self.heartbeat = now
            elif self.heartbeat is None or not -5 <= now - self.heartbeat <= 15:
                self.accept_from = now
                return
        if self.heartbeat == now and self.cleaned != now:
            self.cleaned = now
            for address, (_, until) in list(self.seen.items()):
                if until < now and address not in self.active:
                    del self.seen[address]
            owned = {self.response(address) for address in self.active.keys() | self.closing.keys()}
            for path in self.spool.iterdir():
                if path not in owned and ORPHAN.fullmatch(path.name):
                    try:
                        if path.stat().st_mtime < now - 90:
                            self.remove(path)
                    except FileNotFoundError:
                        pass
                    except OSError as exc:
                        if not busy(exc):
                            raise

        tasks = []
        for path in self.spool.glob("req-*.txt"):
            match = REQUEST.fullmatch(path.name)
            if match:
                charid, session, seq = match.groups()
                tasks.append((charid, session, int(seq), path))
        before = set(self.active)
        blocked = set()
        for charid, session, seq, path in sorted(tasks):
            if charid in blocked:
                continue
            try:
                with path.open("rb") as f:
                    data = f.read(513)
                path.unlink()
            except FileNotFoundError:
                continue
            except OSError as exc:
                if not busy(exc):
                    raise
                # Never process a later request first or submit a request
                # twice because we couldn't acknowledge its file.
                blocked.add(charid)
                continue
            if len(data) <= 512 and data.isascii():
                self.handle((charid, session), seq, data.decode("ascii"), now)

        for address, room in list(self.active.items()):
            if not room.alive():
                self.finish(address, room.reason or REJOIN)
            elif not room.ready.is_set() and self.clock() - room.joined >= 39:
                self.finish(address, "Connection timed out. Please rejoin.")
            elif address not in before:
                room.start()
            else:
                path = self.response(address)
                if path not in self.removing:
                    room.flush(path)
        for address, (reason, until) in list(self.closing.items()):
            path = self.response(address)
            if self.clock() >= until:
                del self.closing[address]
            elif path not in self.removing and publish(path, "closed|" + reason):
                del self.closing[address]

    def shutdown(self):
        for address in list(self.active):
            self.finish(address)
        self.remove(self.ready)
        for _ in range(5):
            if not self.removing:
                return
            time.sleep(0.01)
            for path in tuple(self.removing):
                self.remove(path)


class AlreadyRunning(OSError):
    """Another worker owns this world's mailbox."""


@contextmanager
def singleton(spool):
    """Release automatically after a crash or a normal service stop."""
    with (spool / "worker.lock").open("a+b") as lock:
        try:
            if os.name == "nt":
                import msvcrt
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            if busy(exc) or exc.errno == errno.EAGAIN:
                raise AlreadyRunning("A PS2 StinkShell worker already owns this world.") from exc
            raise
        yield


def serve(spool, stopped, map_proc=None, log=None):
    """Hold the lock across initialization, polling and removal of our own heartbeat."""
    spool.mkdir(mode=0o700, parents=True, exist_ok=True)
    with singleton(spool):
        worker = Worker(spool)
        try:
            # On a quick restart the old map's pending join can still be inside
            # the normal lease. Do not replay any request from the last run.
            worker.ready.unlink(missing_ok=True)
            for path in spool.glob("req-*.txt"):
                if REQUEST.fullmatch(path.name):
                    path.unlink(missing_ok=True)
            while not stopped.is_set() and (map_proc is None or map_proc.poll() is None):
                worker.tick()
                if log and worker.heartbeat is not None:
                    log("PS2 StinkShell ready. Join public chat from !ps2 when you want to.")
                    log = None
                stopped.wait(0.25)
        finally:
            worker.shutdown()


class WorldBridge:
    """Owned by one local map. No child process, console or signal handlers."""
    def __init__(self, spool, map_proc, log):
        self.stopped = threading.Event()
        self.thread = threading.Thread(target=self._run, args=(spool, map_proc, log),
                                       name="PS2 StinkShell", daemon=True)
        self.thread.start()

    def _run(self, spool, map_proc, log):
        try:
            serve(spool, self.stopped, map_proc, log)
        except AlreadyRunning:
            log("PS2 StinkShell already has a worker for this world. Leaving it running.")
        except Exception as exc:
            log(f"PS2 StinkShell unavailable ({type(exc).__name__}). The world can still run.")

    def stop(self):
        self.stopped.set()
        self.thread.join(timeout=2)


def start_for_world(server_dir, map_proc, log):
    """Called once after the local map starts, even when the game is opened later."""
    if not server_dir or map_proc is None or map_proc.poll() is not None:
        return None
    root = Path(server_dir).resolve()
    if not (root / "modules/custom/late/ps2_menu.lua").is_file():
        return None
    return WorldBridge(root / "ps2chat", map_proc, log)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spool", type=Path, required=True)
    args = parser.parse_args()
    if not args.spool.is_absolute():
        parser.error("use an absolute --spool path")
    stopped = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stopped.set())
    serve(args.spool, stopped)


if __name__ == "__main__":
    main()
