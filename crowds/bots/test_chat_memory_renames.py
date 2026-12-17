"""A renamed bot player keeps its chat memory (2026-12-16; the server's squad_recruits.lua R.giveWay writes
modules/custom/lua/bots_renames.txt, bots_chat_ai.py move_renamed moves chat_memory/<old>.json to <new>.json once).
Run:  python -I test_chat_memory_renames.py"""
import importlib.util
import json
import os
import shutil
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("bots_chat_ai", os.path.join(HERE, "bots_chat_ai.py"))
ai = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ai)
checks = 0


def ok(condition, what):
    global checks
    checks += 1
    if not condition:
        raise AssertionError(what)


work = tempfile.mkdtemp(prefix="chat-renames-")
try:
    ai.MEMORY = os.path.join(work, "mem")
    ai.log = lambda m: None
    lua = os.path.join(work, "server", "modules", "custom", "lua")
    os.makedirs(lua)
    os.makedirs(ai.MEMORY)
    server = os.path.join(work, "server")
    record = os.path.join(lua, "bots_renames.txt")

    ok(ai.move_renamed(server) == 0, "no record: nothing")
    ai.save_memory("Ayame", {"diary": [{"day": "Dec 01", "text": "hit level 30"}]})
    ai.save_memory("Ayamea", {"diary": [{"day": "Jan 01", "text": "a bot long gone"}]})
    with open(record, "w", encoding="utf-8", newline="\r\n") as f:      # (the server writes text mode on Windows)
        f.write("1765900000\t16000001\tAyame\tAyamea\n")
    ok(ai.move_renamed(server) == 1, "one memory moved")
    ok(ai.load_memory("Ayamea")["diary"][0]["text"] == "hit level 30", "Ayamea remembers what Ayame did")
    ok(ai.load_memory("Ayame") == {}, "the old name has no memory left (the squad mate's character starts fresh)")

    ai.save_memory("Ayame", {"diary": [{"day": "Dec 16", "text": "the squad mate's own"}]})
    ok(ai.move_renamed(server) == 0, "the same line again: nothing (done once)")
    ok(ai.load_memory("Ayame")["diary"][0]["text"] == "the squad mate's own", "the squad mate's character keeps its own memory")

    with open(record, "a", encoding="utf-8") as f:
        f.write("1765900100\t16000002\tNever\tNevera\nbroken line\n")
    ok(ai.move_renamed(server) == 0 and not os.path.exists(os.path.join(ai.MEMORY, "Nevera.json")), "a bot that never chatted: nothing to move")
    with open(os.path.join(ai.MEMORY, "_renames_done.txt"), encoding="utf-8") as f:
        done = f.read().splitlines()
    ok(len(done) == 2, f"two lines done, the broken one passed over: {done}")

    # (L4) a last line the server is still writing (no newline yet) is left for the next look
    with open(record, "a", encoding="utf-8", newline="") as f:
        f.write("1765900200\t16000003\tHalf\tHalfli")
    ai.save_memory("Half", {"diary": [{"day": "Dec 02", "text": "kept"}]})
    ok(ai.move_renamed(server) == 0 and ai.load_memory("Half")["diary"][0]["text"] == "kept", "a half-written line: nothing moved")
    with open(record, "a", encoding="utf-8", newline="") as f:
        f.write("ng\n")
    ok(ai.move_renamed(server) == 1 and ai.load_memory("Halfling")["diary"][0]["text"] == "kept", "the line finished: Half's memory is Halfling's")
    ok(not os.path.exists(os.path.join(ai.MEMORY, "Halfli.json")), "never under the cut name")

    # (L5) a rename, its undo and the same rename again in one second: numbered lines, each done once
    ai.save_memory("Twice", {"diary": [{"day": "Dec 03", "text": "mine"}]})
    with open(record, "a", encoding="utf-8", newline="") as f:
        f.write("1765900400\t16000004\tTwice\tTwicea\t7\n1765900400\t16000004\tTwicea\tTwice\t8\n1765900400\t16000004\tTwice\tTwicea\t9\n")
    ok(ai.move_renamed(server) == 3, "three numbered lines: three moves")
    ok(ai.load_memory("Twicea")["diary"][0]["text"] == "mine" and ai.load_memory("Twice") == {}, "it ends as Twicea, with its memory")

    # (L4) a request asked under the old name, answered after the move, reads and keeps the memory under the new name
    lines = ai.rename_lines(server)
    ok(ai.renamed_bot({"bot": "Ayame", "botId": 16000001, "t": 1765899990}, lines) == "Ayamea", "by its id: Ayamea")
    ok(ai.renamed_bot({"bot": "Ayame", "botId": 16000900, "t": 1765899990}, lines) == "Ayame", "another character named Ayame (the squad mate's): Ayame")
    ok(ai.renamed_bot({"bot": "Ayame", "t": 1765899990}, lines) == "Ayamea", "no id, asked before the rename: Ayamea")
    ok(ai.renamed_bot({"bot": "Ayame", "t": 1765900050}, lines) == "Ayame", "no id, asked after the rename: Ayame")
    with open(record, "a", encoding="utf-8", newline="") as f:
        f.write("1765900300\t16000001\tAyamea\tAyame\n")
    ok(ai.renamed_bot({"bot": "Ayame", "botId": 16000001, "t": 1765899990}, ai.rename_lines(server)) == "Ayame", "an undone rename: back to Ayame")
finally:
    shutil.rmtree(work, ignore_errors=True)
print(f"test_chat_memory_renames: {checks} checks passed")
