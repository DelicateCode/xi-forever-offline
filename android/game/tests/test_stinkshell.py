"""Stinkshell on the phone (Stink.java) against the real chat room program, both on this machine.

  python3 android/game/tests/test_stinkshell.py

Needs a JDK. Stink.java is started as the game starts it; this test plays the add-on (the three files) and a
second player on the relay (dev/stinkshell/stinkshell_relay.py). Nothing real is contacted.
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIT = HERE.parents[2]
JAVA = HERE.parent / "java/com/xiforever/game"
RUN = """package com.xiforever.game;
import java.io.File;
public class StinkRun {
    public static void main(String[] a) throws Exception {
        Stink.KEEP = Long.parseLong(a[3]);
        Stink.LOOK = 50;
        Stink.begin(new File(a[0]), new File(a[1]), new String[] {"--server", "x"});        // no add-on host: nothing starts
        if (new File(a[0], "config").exists()) throw new IllegalStateException("started without add-ons");
        try { new Stink(new File(a[0], "bad"), new File(a[1] + "2"), "http://example.com"); } catch (Exception e) { }
        Stink s = new Stink(new File(a[0]), new File(a[1]), a[2]);
        s.start();
        System.in.read();
        s.stop();
    }
}
"""
checks = 0


def ok(value, what):
    global checks
    checks += 1
    if not value:
        raise SystemExit("FAILED: " + what)


def until(test, what, seconds=12):
    end = time.time() + seconds
    while time.time() < end:
        value = test()
        if value:
            return ok(True, what) or value
        time.sleep(0.05)
    ok(False, what)


def tool(name):
    home = os.environ.get("JAVA_HOME")
    return str(Path(home) / "bin" / name) if home else name


def main():
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        (t / "StinkRun.java").write_text(RUN)
        subprocess.run([tool("javac"), "-source", "8", "-target", "8", "-Xlint:-options", "-d", t / "out", t / "StinkRun.java",
                        JAVA / "Stink.java", JAVA / "Json.java", JAVA / "Fetch.java"], check=True)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        url = f"http://127.0.0.1:{port}"

        def relay():
            p = subprocess.Popen([sys.executable, KIT / "dev/stinkshell/stinkshell_relay.py", "--port", str(port), "--data",
                                  t / "relay"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            for _ in range(100):
                try:
                    socket.create_connection(("127.0.0.1", port), 1).close()
                    return p
                except OSError:
                    time.sleep(0.05)
            raise SystemExit("the relay did not start")

        def other(path, body=None, key="b" * 32):
            r = urllib.request.Request(url + path, data=json.dumps(body).encode() if body is not None else None,
                                       headers={"X-Stink-Key": key, "Content-Type": "application/json"})
            with urllib.request.urlopen(r, timeout=40) as a:
                return json.loads(a.read())

        room = relay()
        folder = t / "ashita/config/addons/stinkshell"
        phone = subprocess.Popen([tool("java"), "-cp", t / "out", "com.xiforever.game.StinkRun", t / "ashita", t / "key", url,
                                  "3000"], stdin=subprocess.PIPE)

        def write(line):
            with open(folder / "out.txt", "a") as f:
                f.write(line + "\n")

        def inbox():
            return (folder / "in.txt").read_text() if (folder / "in.txt").exists() else ""

        def say(name, text):
            write(f"keep|{name}|\nsay|{name}|{text}")
        try:
            other("/hello", {"name": "Tester"})
            until(lambda: (folder / "in.txt").exists(), "it makes the add-on's folder")
            other("/say", {"name": "Tester", "text": "before"})
            write("say|Hurami|no pearl")
            time.sleep(0.6)
            ok(not (t / "key").exists() and inbox() == "", "without the pearl nothing is sent and nothing is asked")
            write("keep|Hurami|")
            until(lambda: "|say|Tester|before|" in inbox(), "the room's last lines arrive")
            until(lambda: (folder / "people.txt").exists() and (folder / "people.txt").read_text().startswith("#me|Hurami\n"),
                  "its own name in the room")
            say("Hurami", "hello \"room\" 100% \\ ok")
            until(lambda: "|say|Hurami|hello \"room\" 100% \\ ok|" in inbox(), "what the player says comes back from the room")
            ok(inbox().count("|say|Tester|before|") == 1, "no line twice")
            ok("no pearl" not in inbox(), "what was said without the pearl was not sent")
            write("keep|Hurami|")
            other("/say", {"name": "Tester", "text": "for the phone"})
            until(lambda: "|say|Tester|for the phone|" in inbox(), "another player's line arrives")
            ok("Hurami" in (folder / "people.txt").read_text().split("\n")[1:], "the list of who is there")
            key = (t / "key").read_text()
            ok(len(key) == 32 and key not in inbox(), "a key of its own, which it shows nobody")
            # the room is started again
            room.kill()
            room.wait()
            until(lambda: "can't reach the chat room" in inbox() or write("keep|Hurami|"), "it says that the room is gone")
            room = relay()

            def again():
                write("keep|Hurami|")
                time.sleep(0.4)
                return "Connected to Stinkshell again." in inbox()
            until(again, "and that it is back", 60)      # the room answers a quiet question after 25 s
            other("/hello", {"name": "Tester"})

            def heard():
                say("Hurami", "still here")
                time.sleep(2.2)
                return "|say|Hurami|still here|" in inbox()
            until(heard, "talking works after that", 60)
            # the pearl comes off
            write("leave|Hurami|")
            time.sleep(0.5)
            other("/say", {"name": "Tester", "text": "nobody listens"})
            time.sleep(1.5)
            ok("nobody listens" not in inbox(), "after the pearl comes off nothing more arrives")
            # an add-on that falls silent has left too
            write("keep|Hurami|")
            until(lambda: "|say|Tester|nobody listens|" in inbox(), "back in the room")
            time.sleep(4)
            size = len(inbox())
            other("/say", {"name": "Tester", "text": "too late"})
            time.sleep(1.5)
            ok(len(inbox()) == size, "an add-on that is silent has left")
        finally:
            phone.stdin.close()
            try:
                phone.wait(10)
            except subprocess.TimeoutExpired:
                phone.kill()
            room.kill()
        ok(phone.returncode == 0, "it ends with the game")
    print(f"stinkshell on the phone: {checks} checks pass")


if __name__ == "__main__":
    main()
