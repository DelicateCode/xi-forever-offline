"""(2026-12-18, Discord Khiyo) char_import.story: a nation mission under way is not brought over (its step inside the
mission is the other server's own counter and cannot be read), the finished missions are.
Run: python dev/launcher-tests/test_char_import_missions.py"""
import os
import struct
import sys

KIT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, KIT)
import char_import as ci  # noqa: E402

passed = 0


def check(ok, what):
    global passed
    if not ok:
        raise SystemExit("FAIL: " + what)
    passed += 1
    print("ok ", what)


def snap(nation, mission, done_bits=()):
    main = struct.pack("<IIIII", nation, mission, 0, 0, 0) + struct.pack("<HH", 0, 0)
    done = bytearray(32)
    for bit in done_bits:
        done[bit // 8] |= 1 << (bit % 8)
    return {"quest_mission_packets": {"FFFF": main.hex(), "D0": bytes(done).hex()}}


def log(blob, index):
    current, upper, lower = struct.unpack_from("<HHH", blob, index * ci.MISSION_SIZE)
    done = blob[index * ci.MISSION_SIZE + 6:(index + 1) * ci.MISSION_SIZE]
    return current, upper, lower, done


# Bastok (log 1), mission 14 under way, missions 0-13 finished (bits 64..77 of the "finished" packet)
story = ci.story(snap(1, 14, range(64, 78)))
current, upper, lower, done = log(story["missions"], 1)
check(current == 0xFFFF and upper == 0 and lower == 0, "the Bastok mission under way is not brought over: none, step 0")
check(sum(done) == 14 and done[13] == 1 and done[14] == 0, "the 14 finished Bastok missions are")
check(story["missions_restart"] == ["Bastok"], "and the report names the nation to accept it again in")
check(log(story["missions"], 0)[0] == 0xFFFF and log(story["missions"], 2)[0] == 0xFFFF, "the other nations: none, as before")
# no mission under way: nothing to say
story = ci.story(snap(2, 0xFFFF))
check(story["missions_restart"] == [] and log(story["missions"], 2)[0] == 0xFFFF, "no mission under way: nothing changes, nothing said")
print(f"{passed} checks passed")
