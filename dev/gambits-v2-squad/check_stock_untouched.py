"""The Stock starters block of the Gambits editor is upstream's, line for line (alliances, Gambits 0.4.46).

The Stock Alliance sets are a difference over the Stock sets (squad_editor.lua M.ALLIANCE_DELTA, applied by
M.stock_alliance), so the branch must not change the Stock sets themselves. This compares the block of
addons-src/Gambits/squad_editor.lua that defines them (from the "the Stock starters" header line to the line that marks
them stock) in the working tree with the same block at an upstream commit:

    python -I dev/gambits-v2-squad/check_stock_untouched.py <upstream commit> [<kit checkout>] [--git <git.exe>]

(--git: git's own path, for a PATH without it; run_tests.ps1 passes the git it uses itself.)

At a rebase onto a new upstream commit X: rebase, then run this with X (it must say "unchanged"), then
make_squad_default_sets.lua (without --check, then with it): a Stock Alliance step that no longer applies to X's Stock
sets stops it with the job, the step and the row named. Today's base is 87b2d24. Exit 1 when the blocks differ (the
difference is printed) or a marker line is missing; reads only.
"""
import difflib
import os
import subprocess
import sys

PATH = "addons-src/Gambits/squad_editor.lua"
START = "-- ---------------------------------------------------------------- (2026-12-06, r65) the Stock starters\n"
END = "for _, t in pairs(M.STOCK_TEMPLATES) do t.stock = true end\n"


def block(text, where):
    text = text.replace("\r\n", "\n")
    a = text.find(START)
    b = text.find(END, a + 1) if a >= 0 else -1
    if a < 0 or b < 0:
        sys.exit("%s: a marker line of the Stock starters block is missing (%s)" % (where, "start" if a < 0 else "end"))
    return text[a:b + len(END)]


def main(argv):
    git = "git"
    if "--git" in argv:
        at = argv.index("--git")
        if at + 1 >= len(argv):
            sys.exit("--git needs the path of git")
        git = argv[at + 1]
        argv = argv[:at] + argv[at + 2:]
    if not argv:
        sys.exit("usage: check_stock_untouched.py <upstream commit> [<kit checkout>] [--git <git.exe>]")
    base = argv[0]
    kit = argv[1] if len(argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
    try:
        shown = subprocess.run([git, "-C", kit, "show", "%s:%s" % (base, PATH)], capture_output=True)
    except OSError as e:
        sys.exit("git could not be started (%s): give its path with --git (run_tests.ps1 -GitExe)" % e)
    if shown.returncode != 0:
        sys.exit("git show %s:%s failed: %s" % (base, PATH, shown.stderr.decode("utf-8", "replace").strip()))
    with open(os.path.join(kit, PATH), "rb") as f:
        mine = block(f.read().decode("utf-8"), "working tree")
    theirs = block(shown.stdout.decode("utf-8"), base)
    if mine == theirs:
        print("the Stock starters block is unchanged from %s (%d lines)" % (base, mine.count("\n")))
        return 0
    sys.stdout.writelines(difflib.unified_diff(theirs.splitlines(True), mine.splitlines(True), "%s:%s" % (base, PATH), "working tree"))
    print("the Stock starters block differs from %s: the Stock sets must stay as upstream ships them" % base)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
