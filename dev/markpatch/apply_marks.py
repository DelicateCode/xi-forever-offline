"""Dev only: runs the launcher's "mode marks" step on this PC's game by hand (the dev PC's game is in Program Files,
so this needs an administrator PowerShell, and the game closed).

    python C:\\FFXISOLO\\dev\\markpatch\\apply_marks.py            paints the marks and adds their letters
    python C:\\FFXISOLO\\dev\\markpatch\\apply_marks.py --look     only says what the game files hold; changes nothing
    python C:\\FFXISOLO\\dev\\markpatch\\apply_marks.py --undo     puts the two files back as they were before the first run

Before its first change it copies the two files that get letters to dev\\markpatch\\out\\before (the launcher's own
backups in backups\\mode-marks-dat can be from an older game version, so they are not used here).
"""
import json
import os
import shutil
import sys

KIT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, KIT)
import launcher_client as lc  # noqa: E402


def look(game):
    for parts in lc.MARK_FONT_FILES:
        path = os.path.join(game, *parts)
        if not os.path.exists(path):
            print("  %s: not there" % "\\".join(parts))
            continue
        with open(path, "rb") as handle:
            found = lc._font_table(handle.read())
        print("  %s: %s" % ("\\".join(parts), "letter table not readable" if found is None else
                             "%d letters%s" % (found[3], " (the 22 added ones are in)" if found[3] == lc.MARK_FONT_STOCK + len(lc.MARK_LETTER_CELLS) else "")))


BEFORE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "before")


def kept(parts):
    return os.path.join(BEFORE, "-".join(parts))


def main():
    with open(os.path.join(KIT, "config.json"), encoding="utf-8") as handle:
        game = json.load(handle).get("ffxi_client_dir") or ""
    if not os.path.isdir(game):
        print("The game folder in config.json was not found: %r" % game)
        return 1
    print("Game: " + game)
    print("Before:")
    look(game)
    if "--look" in sys.argv:
        return 0
    try:
        if "--undo" in sys.argv:
            for parts in lc.MARK_FONT_FILES:
                if os.path.exists(kept(parts)):
                    shutil.copy2(kept(parts), os.path.join(game, *parts))
                    print("Put back: " + "\\".join(parts))
                else:
                    print("No copy from before for " + "\\".join(parts))
            print("After:")
            look(game)
            return 0
        os.makedirs(BEFORE, exist_ok=True)
        for parts in lc.MARK_FONT_FILES:
            path = os.path.join(game, *parts)
            if os.path.exists(path) and not os.path.exists(kept(parts)):
                shutil.copy2(path, kept(parts))
        result = lc.mode_marks(KIT, game)
    except PermissionError as problem:
        print("Could not write the game files (%s). Close the game, and use an administrator PowerShell." % problem)
        return 1
    print(result or "Mode marks: nothing to do, everything is in already.")
    print("After:")
    look(game)
    return 0


if __name__ == "__main__":
    sys.exit(main())
