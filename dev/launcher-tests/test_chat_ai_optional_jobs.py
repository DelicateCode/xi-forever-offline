"""The AI chat helpers follow the WORLD's optional-job switches (2026-12-28): the server's settings/main.lua, which the
launcher writes for every session, not the player's saved rules. In an Era or Era+ session the jobs are off there, so
neither the town chatter nor a bot player's answer may name them, and lines kept from an earlier session are taken
out. No screen, no AI model needed. Run:  python dev\\launcher-tests\\test_chat_ai_optional_jobs.py"""
import os
import sys
import tempfile

KIT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(KIT, "crowds"))
sys.path.insert(0, os.path.join(KIT, "crowds", "bots"))
import crowd_chat_ai as crowd
import bots_chat_ai as bots

count = 0


def check(condition, what):
    global count
    assert condition, what
    count += 1


def world(sch_dnc, geo_run, default_only=False):
    """A server folder whose settings say this."""
    here = tempfile.mkdtemp()
    os.makedirs(os.path.join(here, "settings", "default"))
    text = "xi = xi or {}\nxi.settings.main =\n{\n    MAX_LEVEL = 75,\n    ENABLE_SCH_DNC = %d,\n    ENABLE_GEO_RUN = %d,\n}\n" % (sch_dnc, geo_run)
    with open(os.path.join(here, "settings", "default", "main.lua"), "w", encoding="utf-8") as f:
        f.write(text if default_only else text.replace("= %d,\n    ENABLE_GEO" % sch_dnc, "= 0,\n    ENABLE_GEO").replace("ENABLE_GEO_RUN = %d" % geo_run, "ENABLE_GEO_RUN = 0"))
    if not default_only:
        with open(os.path.join(here, "settings", "main.lua"), "w", encoding="utf-8") as f:
            f.write(text)
    return here


JOB_LINES = ["lfp dancer 40", "any sch around?", "geo 30 lfg", "rune fencer is fun", "DNC LF tank"]
ERA_LINES = ["lfp whm 40", "anyone seen the tarutaru at the ah", "brb food"]

# ---- before any world is known, and in a world with the switches off: as upstream
check(crowd.OPTIONAL_ON == (False, False) and "@OPTIONAL_JOBS@" not in crowd.SYSTEM, "town chat starts with the jobs off")
check("PUP. Real places" in crowd.SYSTEM, "the prompt names the 18 jobs")
off = world(0, 0)
crowd.set_world(off)
for line in JOB_LINES:
    check(crowd.ERA_DENY.search(line), "switches off: town chat may not say: " + line)
for line in ERA_LINES:
    check(not crowd.ERA_DENY.search(line), "an era line is fine: " + line)
check(crowd.optional_jobs_on(None) == (False, False) and crowd.optional_jobs_on(os.path.join(off, "missing")) == (False, False),
      "no server folder: off")

# ---- the world's own file decides, the default file only when the world has none
check(crowd.optional_jobs_on(world(1, 0)) == (True, False), "Scholar and Dancer on in the world's settings")
check(crowd.optional_jobs_on(world(0, 1)) == (False, True), "Geomancer and Rune Fencer on in the world's settings")
check(crowd.optional_jobs_on(world(1, 1, default_only=True)) == (True, True), "only the default file: its values")

# ---- on: the words are allowed and the prompt names the jobs; the rest of the era list still holds
on = world(1, 1)
check(crowd.set_world(on) is True, "set_world says that it changed")
for line in JOB_LINES:
    check(not crowd.ERA_DENY.search(line), "switches on: town chat may say: " + line)
check(crowd.ERA_DENY.search("abyssea tonight?") and crowd.ERA_DENY.search("level 99 soon"), "the era's other words stay refused")
check("PUP DNC SCH GEO RUN. Real places" in crowd.SYSTEM, "the prompt names the four jobs")
check(crowd.set_world(on) is False, "asked again: no change")

# ---- an Era session after one with the jobs on: the kept lines go
pool = {"say": JOB_LINES + ERA_LINES, "pairs": [["dancer here", "nice"], ["hi", "hello"]], "ls": list(ERA_LINES)}
crowd.set_world(off)
gone = crowd.clean_pool(pool)
check(gone == len(JOB_LINES) + 1, "the kept lines that name the jobs are taken out (%d)" % gone)
check(pool["say"] == ERA_LINES and pool["pairs"] == [["hi", "hello"]] and pool["ls"] == ERA_LINES, "the era's lines stay")
check(crowd.clean_pool(pool) == 0, "a second pass finds nothing")
check("PUP. Real places" in crowd.SYSTEM, "and the prompt is the era's again")

# ---- the bot players' answers
check(bots.OPTIONAL_ON == (False, False) and bots.OPTIONAL_NOTE == "", "bot answers start with the jobs off")
bots.set_world(off, every=0)
check(bots.ERA_DENY.search("i am a geomancer") and bots.ERA_DENY.search("rune fencer looks fun"), "switches off: a bot may not say Geomancer or Rune Fencer")
check("@OPTIONAL_NOTE@" in bots.SYSTEM and bots.OPTIONAL_NOTE == "", "no note about the jobs")
prompt = bots.SYSTEM.replace("@OPTIONAL_NOTE@", bots.OPTIONAL_NOTE + " " if bots.OPTIONAL_NOTE else "")
check("nothing newer exists). You are chatting" in prompt, "the prompt reads as upstream's")
bots.set_world(on, every=0)
check(not bots.ERA_DENY.search("i am a geomancer") and bots.ERA_DENY.search("abyssea"), "switches on: Geomancer may be said, Abyssea not")
check("Dancer and Scholar" in bots.OPTIONAL_NOTE and "Geomancer and Rune Fencer" in bots.OPTIONAL_NOTE, "the note names both pairs")
bots.set_world(world(1, 0), every=0)
check(bots.ERA_DENY.search("geomancer") and "Dancer and Scholar" in bots.OPTIONAL_NOTE and "Geomancer" not in bots.OPTIONAL_NOTE, "only Scholar and Dancer on")
bots.set_world(off, every=0)
state = bots.set_world(on)   # (within the 30 seconds: not read again)
check(state == (False, False), "serve() asks every second: the file is read again only after 30 seconds")
bots.set_world(off, every=0)

print("chat ai optional jobs: %d checks passed" % count)
