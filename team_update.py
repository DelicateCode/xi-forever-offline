#!/usr/bin/env python3
"""Adds your team's waiting updates (pull requests on GitHub) to the build on this PC, the same safe way as a Phoenix update.

  python team_update.py check     what is waiting (changes nothing)
  python team_update.py update    add every waiting update to this PC: merge, rebuild if needed, copy new add-ons to Ashita
  python team_update.py undo      go back to how both folders were before the last "update"
  python team_update.py push      send what is on this PC to GitHub (your own commits and the merged updates)

How it stays safe (the same rules as server_update.py):
  * Your own uncommitted edits are saved as ONE local commit first, in each folder that gets an update.
  * Each update is merged in. If anything clashes, everything is cancelled and both folders are put back exactly as they
    were, so a failed run changes nothing. The server update goes first: an add-on never arrives without its server side.
  * The versions from before are written to team-update-state.json, which "undo" uses.
  * Nothing is sent to GitHub by "update". Test in game first, then "push" (or publish): GitHub then marks the pull
    requests as merged by itself.

What a pull request asks for (2026-12-17): its description may have a section "## Merge requirements". Its lines are shown
by "check" and "update", so whoever merges (or the Claude that reads this output) sees them without opening GitHub. A line
"Needs: #12, Hurami89/xi-forever-offline#34" in it is checked: an update whose needed ones are neither merged nor part of
this run is left out, with the reason, and the others go in. Two that must arrive together name each other. A description
without the section changes nothing.
"""
import json
import os
import re
import shutil
import sys
import urllib.request

import server_update as su

HERE = os.path.dirname(os.path.abspath(__file__))
STATE_PATH = os.path.join(HERE, "team-update-state.json")
API = "https://api.github.com/repos/"
say = su.say


def repos(cfg):
    """The two folders updates can arrive for. The server's branch on this PC is 'beta'; on GitHub it is 'dev'."""
    return [
        {"key": "server", "label": "Server", "root": cfg["server_dir"], "remote": "xiforever",
         "repo": "Hurami89/xi-forever-offline-server", "branch": "dev", "push": ["push", "xiforever", "HEAD:dev"]},
        {"key": "kit", "label": "Launcher and add-ons", "root": HERE, "remote": "origin",
         "repo": "Hurami89/xi-forever-offline", "branch": "main", "push": ["push", "origin", "HEAD:main"]},
    ]


def fetch_json(url):
    try:
        import launcher_thirdparty as tp
        return json.loads(tp._get(url))
    except ImportError:
        request = urllib.request.Request(url, headers={"User-Agent": "XI-Forever-Offline", "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))


def waiting(repo, fetch=fetch_json):
    """[{number, title, who, url}] of the open pull requests of one repo that are ready, oldest first.
    (2026-12-07, SprinklesAK) a draft pull request is work still in progress: GitHub itself won't merge one until it is
    marked "Ready for review", so neither does "Add to my build"; it waits until its author marks it ready."""
    pulls = fetch(f"{API}{repo['repo']}/pulls?state=open&per_page=50&sort=created&direction=asc")
    drafts = [p for p in pulls if p.get("draft")]
    if drafts:
        say(f"{repo.get('label', repo['repo'])}: skipping {len(drafts)} draft pull request(s) still in progress: "
            + ", ".join(f"#{p['number']}" for p in drafts))
    return [{"number": p["number"], "title": p["title"], "who": (p.get("user") or {}).get("login", "?"), "url": p["html_url"],
             "asks": merge_section(p.get("body")), **head_of(p)}
            for p in pulls if not p.get("draft")]


def head_of(pull):
    """Where the pull request's own commit lives: the contributor's copy on GitHub, its branch and the commit itself."""
    head = pull.get("head") or {}
    return {"head_url": (head.get("repo") or {}).get("clone_url"), "head_ref": head.get("ref"), "head_sha": head.get("sha")}


def fork_allowed(url):
    """Only a copy of a repository on GitHub itself is fetched from."""
    return isinstance(url, str) and url.startswith("https://github.com/") and url.endswith(".git")


def fetch_from_fork(g, repo, pull):
    """(2026-12-20, #176) GitHub can fail to make a pull request's pull/<n>/head link. Then the pull request is fetched from
    the contributor's own copy, and taken only when that branch is at exactly the commit the pull request names.
    -> (0, "") when FETCH_HEAD is that commit, else (1, why)."""
    url, ref, sha = pull.get("head_url"), pull.get("head_ref"), pull.get("head_sha")
    if not (fork_allowed(url) and ref and sha):
        return 1, "GitHub has no pull/" + str(pull["number"]) + "/head link and no other copy to use"
    say(f"{repo['label']}: GitHub has no link for #{pull['number']}; getting it from {url} ({ref}) instead...")
    rc, _, err = g.run("fetch", "--quiet", url, ref)
    if rc != 0:
        return rc, err
    got = g.out("rev-parse", "FETCH_HEAD")
    if got != sha:
        return 1, f"that branch is at {got[:10]}, but the pull request names {sha[:10]}"
    return 0, ""


SECTION_LINES, LINE_LENGTH = 12, 300       # what is shown of one section


def merge_section(body):
    """The lines of a description's "## Merge requirements" section: plain text, no comments, nothing unprintable."""
    text = re.sub(r"<!--.*?-->", "", body or "", flags=re.S)
    found = re.search(r"^##\s*Merge requirements\s*$(.*?)(?=^#{1,2}\s|\Z)", text, re.S | re.M | re.I)
    lines = [re.sub(r"[^\x20-\x7e]", "", line).strip() for line in (found.group(1) if found else "").splitlines()]
    return [line[:LINE_LENGTH] for line in lines if line]


def needed(repo, pull):
    """{(GitHub repo, number)} named on the section's "Needs:" lines; "#12" is one of the same repo."""
    out = set()
    for line in pull.get("asks") or []:
        found = re.match(r"[-*\s]*Needs\s*:?[*\s:]*(.*)", line, re.I)
        for where, number in re.findall(r"([\w.-]+/[\w.-]+)?#(\d+)", found.group(1) if found else ""):
            out.add((where or repo["repo"], int(number)))
    return out - {(repo["repo"], pull["number"])}


def already_merged(where, number, fetch):
    """True when that pull request is merged, else why it can't be counted on."""
    try:
        pull = fetch(f"{API}{where}/pulls/{number}")
    except Exception as e:
        return f"could not be looked up ({str(e)[:80]})"
    if pull.get("merged_at"):
        return True
    return "is still a draft" if pull.get("draft") else f"is {pull.get('state', 'unknown')}, not merged"


def sort_out(plan, fetch=fetch_json):
    """Leaves out what cannot go in yet. plan: [(repo, pulls)] -> (plan, [(repo, pull, reason)]). In each folder an update
    comes after the ones it needs there; everything else keeps its order (oldest first)."""
    here = {repo["repo"].lower() for repo in repos({"server_dir": ""})}
    held, looked_up, changed = [], {}, True
    while changed:                            # (leaving one out can leave out the one that needs it)
        changed = False
        coming = {(repo["repo"].lower(), pull["number"]) for repo, pulls in plan for pull in pulls}
        for repo, pulls in plan:
            for pull in list(pulls):
                for where, number in sorted(needed(repo, pull)):
                    key = (where.lower(), number)
                    if key in coming:
                        pull.setdefault("needs", {})[f"{where}#{number}"] = "also in this run"
                        continue
                    if key not in looked_up:
                        looked_up[key] = already_merged(where, number, fetch) if key[0] in here else "is not in one of our repos"
                    if looked_up[key] is not True:
                        held.append((repo, pull, f"it needs {where}#{number}, which {looked_up[key]}"))
                        pulls.remove(pull)
                        changed = True
                        break
                    pull.setdefault("needs", {})[f"{where}#{number}"] = "already merged"
                if changed:
                    break
            if changed:
                break
    for repo, pulls in plan:
        rest, order = list(pulls), []
        while rest:
            numbers = {(repo["repo"].lower(), p["number"]) for p in rest}
            free = [p for p in rest if not {(w.lower(), n) for w, n in needed(repo, p)} & numbers]
            order.append((free or rest)[0])    # (two that need each other: the older one first)
            rest.remove(order[-1])
        pulls[:] = order
    return [(repo, pulls) for repo, pulls in plan if pulls], held


def show_asks(pull):
    for name, state in (pull.get("needs") or {}).items():
        say(f"   needs {name}: {state}")
    if pull.get("asks"):
        say(f"   Merge requirements (written by {pull['who']}):")
        for line in pull["asks"][:SECTION_LINES]:
            say("   | " + line)
        if len(pull["asks"]) > SECTION_LINES:
            say(f"   | ... {len(pull['asks']) - SECTION_LINES} more line(s): {pull['url']}")


def show_held(held):
    for repo, pull, reason in held:
        say(f"{repo['label']}: #{pull['number']} {pull['title']} is LEFT OUT for now: {reason}.")


def check(cfg, fetch=fetch_json):
    total = 0
    plan, held = sort_out([(repo, waiting(repo, fetch)) for repo in repos(cfg)], fetch)
    for repo, pulls in plan:
        for pull in pulls:
            total += 1
            say(f"{repo['label']}: #{pull['number']} {pull['title']}  (from {pull['who']})  {pull['url']}")
            show_asks(pull)
    show_held(held)
    say("No updates are waiting." if total == 0 else f"{total} update(s) waiting. 'Add to my build' brings them onto this PC.")
    return total


def save_state(state):
    with open(STATE_PATH, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(state, handle, indent=2)


def load_state():
    if not os.path.exists(STATE_PATH):
        return None
    with open(STATE_PATH, "r", encoding="utf-8-sig") as handle:
        return json.load(handle)


def copy_addons(cfg, files, tag):
    """A merged update that changed addons-src/<name>: copy that add-on into Ashita so it can be tried in game.
    The Ashita copy from before is kept in backups/addons-before-team-<tag>/<name>."""
    ashita = cfg.get("ashita_dir") or ""
    names = sorted({f.split("/")[1] for f in files if f.startswith("addons-src/") and f.count("/") >= 2})
    copied = []
    for name in names:
        src, dest = os.path.join(HERE, "addons-src", name), os.path.join(ashita, "addons", name)
        if not ashita or not os.path.isdir(src) or not os.path.isdir(os.path.join(ashita, "addons")):
            continue
        if os.path.isdir(dest):
            shutil.copytree(dest, os.path.join(su.BACKUPS, f"addons-before-team-{tag}", name), dirs_exist_ok=True)
        shutil.copytree(src, dest, dirs_exist_ok=True, ignore=shutil.ignore_patterns("*.before-*", "*.bak"))
        copied.append(name)
    return copied


def update(cfg, hooks=None, fetch=fetch_json, force_running=False):
    hooks = {**su.HOOKS, **(hooks or {})}
    plan = []
    for repo in repos(cfg):
        pulls = waiting(repo, fetch)
        if pulls:
            plan.append((repo, pulls))
    plan, held = sort_out(plan, fetch)
    show_held(held)
    if not plan:
        say("No updates are waiting. Nothing to do.")
        return 2
    if not force_running and hooks["servers_running"]():
        say("The server is running. Close the game first, then try again.")
        return 1
    for repo, _ in plan:
        g = su.Git(repo["root"])
        if not os.path.exists(os.path.join(repo["root"], ".git")):
            say(f"{repo['label']}: this folder is not a git checkout.")
            return 1
        if g.run("rev-parse", "-q", "--verify", "MERGE_HEAD")[0] == 0:
            say(f"{repo['label']}: a merge is already in progress there. Nothing was changed. Tell Claude.")
            return 1

    tag = su.stamp()
    os.makedirs(su.BACKUPS, exist_ok=True)
    state = {"time": tag, "stage": "started", "repos": {}}
    done = []                 # (repo, g, before, ours_commit) of every folder touched so far, for a clean cancel

    def cancel(reason, conflicts=()):
        for repo, g, before, ours_commit in done:
            su.put_back(g, before, ours_commit)
        state["stage"] = "cancelled"
        save_state(state)
        say()
        say("CANCELLED: both folders are exactly as they were.")
        say(reason)
        for name in conflicts:
            say("   " + name)
        say("Tell Claude and paste this.")
        return 1

    changed = {}
    for repo, pulls in plan:
        g = su.Git(repo["root"])
        before = g.out("rev-parse", "HEAD")
        patch = os.path.join(su.BACKUPS, repo["key"] + "-edits-before-team-" + tag + ".patch")
        g.run("diff", "HEAD", "--output=" + patch)
        ours_commit = None
        # (2026-12-27) not a file changed inside a submodule (Besieged's Al_Zahbi.nav in navmeshes): it cannot be committed
        # from here, so "saving your edits" failed with nothing to save and stopped every update
        if g.run("diff", "--quiet", "--ignore-submodules=dirty", "HEAD")[0] != 0:
            say(f"{repo['label']}: saving your own edits as a local commit...")
            g.run("add", "-u")
            rc, _, err = g.run("commit", "-m", f"XI: Forever Offline: local edits before team update {tag}", ident=True)
            if rc != 0:
                g.run("reset", "--mixed", before)
                return cancel(f"{repo['label']}: could not save your edits ({err[:200]}).")
            ours_commit = g.out("rev-parse", "HEAD")
        done.append((repo, g, before, ours_commit))
        state["repos"][repo["key"]] = {"before": before, "ours_commit": ours_commit}
        save_state(state)

        files = []
        for pull in pulls:
            say(f"{repo['label']}: getting #{pull['number']} {pull['title']} (from {pull['who']})...")
            show_asks(pull)
            rc, _, err = g.run("fetch", "--quiet", repo["remote"], f"pull/{pull['number']}/head")
            if rc != 0:
                rc, err = fetch_from_fork(g, repo, pull)
            if rc != 0:
                return cancel(f"{repo['label']}: could not download #{pull['number']} ({err[:200]}).")
            theirs = g.out("rev-parse", "FETCH_HEAD")
            base = g.out("merge-base", "HEAD", theirs)
            files += g.lines("diff", "--name-only", base, theirs) if base else []
            rc, _, err = g.run("merge", "--no-edit", "-m", f"Team update #{pull['number']}: {pull['title']} (from {pull['who']})",
                               theirs, ident=True)
            if rc != 0:
                conflicts = g.lines("diff", "--name-only", "--diff-filter=U")
                if conflicts:
                    return cancel(f"{repo['label']}: #{pull['number']} clashes with what is on this PC in these files:", conflicts)
                return cancel(f"{repo['label']}: #{pull['number']} could not be merged ({(err or 'unknown reason')[:300]}).")
            say(f"{repo['label']}: #{pull['number']} added.")
        changed[repo["key"]] = files
        state["repos"][repo["key"]]["after"] = g.out("rev-parse", "HEAD")
        save_state(state)

    state["stage"] = "merged"
    server_files = changed.get("server", [])
    state["rebuild"] = su.needs_rebuild(server_files)
    save_state(state)

    if su.needs_database(server_files):
        say("Note: this update changes the server's sql folder. Run the Phoenix 'Update now' database step or tell Claude.")
    if state["rebuild"]:
        say("Rebuilding the server (this can take a while)...")
        reconfigure = any(f.endswith((".cpp", ".c", "CMakeLists.txt", ".cmake")) for f in server_files)
        if not hooks["rebuild"](cfg, reconfigure):
            state["stage"] = "build-failed"
            save_state(state)
            say("!! The build FAILED (see above). Use Undo to go back to the version that worked.")
            return 1
    copied = copy_addons(cfg, changed.get("kit", []), tag)
    if copied:
        say("Copied into Ashita so you can try it in game: " + ", ".join(copied))
    state["stage"] = "done"
    save_state(state)
    say()
    show_held(held)
    say("DONE. The updates are on this PC. Try them in game. They go to players with your next Publish;")
    say("press 'Send to GitHub' first (Publish asks for that), which also marks them as merged there.")
    return 0


def undo(cfg, hooks=None, force_running=False):
    hooks = {**su.HOOKS, **(hooks or {})}
    state = load_state()
    if not state or not state.get("repos") or state.get("stage") in ("undone", "cancelled"):
        say("There is no team update to undo.")
        return 1
    if not force_running and hooks["servers_running"]():
        say("The server is running. Close the game first.")
        return 1
    by_key = {repo["key"]: repo for repo in repos(cfg)}
    for key, saved in state["repos"].items():
        repo = by_key[key]
        g = su.Git(repo["root"])
        if saved.get("after") and g.out("rev-parse", "HEAD") != saved["after"]:
            say(f"{repo['label']}: this folder has changed since the team update (new commits), so it is left alone.")
            continue
        pushed = g.run("merge-base", "--is-ancestor", "HEAD", repo["remote"] + "/" + repo["branch"])[0] == 0
        if saved.get("after") and pushed:
            say(f"{repo['label']}: the update was already sent to GitHub, so it is left alone (undoing it here would not undo it there).")
            continue
        say(f"{repo['label']}: going back to version {su.short(saved['before'])}...")
        if g.run("rev-parse", "-q", "--verify", "MERGE_HEAD")[0] == 0:
            g.run("merge", "--abort")
        if saved.get("ours_commit"):
            g.run("reset", "--hard", saved["ours_commit"])
            g.run("reset", "--mixed", saved["before"])
        else:
            g.run("reset", "--hard", saved["before"])
    if state.get("rebuild"):
        say("The code changed back, so the server is being rebuilt...")
        if not hooks["rebuild"](cfg, True):
            say("!! The rebuild failed. Run 'Rebuild server.bat' yourself and send Claude the last lines.")
            return 1
    state["stage"] = "undone"
    save_state(state)
    say("DONE. Add-ons copied into Ashita were left there; their old copies are in backups (addons-before-team-...).")
    return 0


def push(cfg):
    """Sends this PC's commits to GitHub: the kit to main, the server to dev (never to Phoenix)."""
    worst = 0
    for repo in repos(cfg):
        g = su.Git(repo["root"])
        dirty = [line for line in g.lines("status", "--porcelain", "--untracked-files=no")]
        if dirty:
            say(f"{repo['label']}: {len(dirty)} changed file(s) are not committed yet; only what is committed is sent.")
        rc, out, err = g.run(*repo["push"])
        text = (err or out or "").strip().splitlines()
        if rc == 0:
            say(f"{repo['label']}: sent to GitHub." + (" (" + text[-1].strip() + ")" if text else ""))
        else:
            worst = 1
            say(f"{repo['label']}: NOT sent: " + " ".join(text)[-300:])
    return worst


def main(argv):
    mode = argv[1] if len(argv) > 1 else "check"
    cfg = su.load_config()
    if mode == "check":
        check(cfg)
        return 0
    if mode == "update":
        return update(cfg)
    if mode == "undo":
        return undo(cfg)
    if mode == "push":
        return push(cfg)
    raise SystemExit(__doc__)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
