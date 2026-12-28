"""team_update.py: the "## Merge requirements" section of a pull request (2026-12-17). Real git repositories in a temporary
folder, GitHub's answers made up: no network, no build, nothing of this PC's checkouts is touched.
Run from the kit:  python dev/contrib-tests/test_team_requirements.py"""
import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest

KIT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, KIT)
import server_update as su      # noqa: E402
import team_update as tu        # noqa: E402

SERVER, LAUNCHER = "Hurami89/xi-forever-offline-server", "Hurami89/xi-forever-offline"
NAME = ["-c", "user.name=t", "-c", "user.email=t@example.invalid"]


def git(root, *args):
    done = subprocess.run(["git", "-C", root, *NAME, *args], capture_output=True, text=True)
    if done.returncode:
        raise AssertionError(done.stderr)
    return done.stdout.strip()


def section(*lines):
    return "## Merge requirements\n" + "".join(f"- {line}\n" for line in lines) + "\n## Summary\nNeeds: #999 (not in the section)\n"


class Requirements(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.temp.cleanup)
        self.pulls = {SERVER: {}, LAUNCHER: {}}
        self.offline = False
        self.dirs = {}
        for repo, key in ((SERVER, "server"), (LAUNCHER, "kit")):
            hub, here = (os.path.join(self.temp.name, key + end) for end in ("-hub", ""))
            for folder in (hub, here):
                os.makedirs(folder)
            git(hub, "init", "-q", "-b", "main")
            self.write(hub, "base.txt", "base")
            git(here, "init", "-q", "-b", "main")
            remote = "xiforever" if key == "server" else "origin"
            git(here, "remote", "add", remote, hub)
            git(here, "fetch", "-q", remote, "main")
            git(here, "reset", "-q", "--hard", "FETCH_HEAD")
            self.dirs[repo] = (hub, here)
        saved = tu.HERE, tu.STATE_PATH, su.BACKUPS
        self.addCleanup(lambda: (setattr(tu, "HERE", saved[0]), setattr(tu, "STATE_PATH", saved[1]), setattr(su, "BACKUPS", saved[2])))
        tu.HERE = self.dirs[LAUNCHER][1]
        tu.STATE_PATH = os.path.join(self.temp.name, "state.json")
        su.BACKUPS = os.path.join(self.temp.name, "backups")
        self.cfg = {"server_dir": self.dirs[SERVER][1], "ashita_dir": ""}

    def write(self, root, name, text):
        with open(os.path.join(root, name), "w", encoding="utf-8") as handle:
            handle.write(text)
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", name)

    def pull(self, repo, number, body="", draft=False, state="open", merged=False, text=None):
        hub = self.dirs[repo][0]
        git(hub, "checkout", "-q", "--detach", "main")
        self.write(hub, "shared.txt" if text else f"pr{number}.txt", text or str(number))
        git(hub, "update-ref", f"refs/pull/{number}/head", "HEAD")
        git(hub, "checkout", "-q", "main")
        self.pulls[repo][number] = {"number": number, "title": f"Change {number}", "user": {"login": "dev"}, "html_url": f"u/{number}",
                                    "draft": draft, "body": body, "state": state, "merged_at": "2026-12-17" if merged else None}

    def fetch(self, url):
        path = url[len(tu.API):]
        repo = "/".join(path.split("/")[:2])
        if "/pulls?" in path:
            return [p for _n, p in sorted(self.pulls[repo].items()) if p["state"] == "open"]
        if self.offline:
            raise OSError("no answer")
        return self.pulls[repo][int(path.rsplit("/", 1)[1])]

    def run_update(self):
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            code = tu.update(self.cfg, hooks={"servers_running": lambda: False, "rebuild": lambda *_a: True}, fetch=self.fetch)
        return code, said.getvalue()

    def run_check(self):
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            tu.check(self.cfg, self.fetch)
        return said.getvalue()

    def has(self, repo, number):
        return os.path.exists(os.path.join(self.dirs[repo][1], f"pr{number}.txt"))

    def fork_pull(self, number, sha_ok=True):
        """A pull request whose pull/<n>/head link GitHub never made (#176): its commit is only on the contributor's copy."""
        hub = self.dirs[SERVER][0]
        fork = os.path.join(self.temp.name, "fork")
        git(self.temp.name, "clone", "-q", hub, fork)
        self.write(fork, f"pr{number}.txt", str(number))
        git(fork, "branch", "-q", "-f", "fix/branch", "HEAD")
        sha = git(fork, "rev-parse", "HEAD") if sha_ok else "0" * 40
        self.pulls[SERVER][number] = {"number": number, "title": f"Change {number}", "user": {"login": "dev"}, "html_url": f"u/{number}",
                                      "draft": False, "body": "", "state": "open", "merged_at": None,
                                      "head": {"repo": {"clone_url": fork}, "ref": "fix/branch", "sha": sha}}
        saved = tu.fork_allowed
        self.addCleanup(lambda: setattr(tu, "fork_allowed", saved))
        tu.fork_allowed = lambda url: url == fork

    def test_a_missing_pull_link_is_fetched_from_the_contributors_copy(self):
        self.fork_pull(176)
        self.pull(SERVER, 177)
        code, said = self.run_update()
        self.assertEqual(code, 0, said)
        self.assertTrue(self.has(SERVER, 176) and self.has(SERVER, 177), said)
        self.assertIn("GitHub has no link for #176", said)

    def test_a_copy_at_another_commit_is_not_taken(self):
        self.fork_pull(176, sha_ok=False)
        code, said = self.run_update()
        self.assertEqual(code, 1, said)
        self.assertIn("CANCELLED", said)
        self.assertFalse(self.has(SERVER, 176))

    def test_only_github_copies_are_fetched_from(self):
        self.assertTrue(tu.fork_allowed("https://github.com/wildcabbagepatch/xi-forever-offline-server.git"))
        for url in ("http://github.com/a/b.git", "https://github.com.evil/a/b.git", "file:///c/x.git", "C:/x", None,
                    "https://example.com/a/b.git"):
            self.assertFalse(tu.fork_allowed(url), url)

    def test_a_file_changed_inside_a_submodule_does_not_stop_the_update(self):
        # (2026-12-27) Besieged's Al_Zahbi.nav in navmeshes: "Server: could not save your edits ()."
        hub, here = self.dirs[SERVER]
        meshes = os.path.join(self.temp.name, "meshes")
        os.makedirs(meshes)
        git(meshes, "init", "-q", "-b", "main")
        self.write(meshes, "Al_Zahbi.nav", "theirs")
        git(hub, "-c", "protocol.file.allow=always", "submodule", "--quiet", "add", meshes, "navmeshes")
        git(hub, "commit", "-q", "-m", "submodule")
        git(here, "fetch", "-q", "xiforever", "main")
        git(here, "reset", "-q", "--hard", "FETCH_HEAD")
        git(here, "-c", "protocol.file.allow=always", "submodule", "--quiet", "update", "--init")
        nav = os.path.join(here, "navmeshes", "Al_Zahbi.nav")
        with open(nav, "w", encoding="utf-8") as handle:
            handle.write("ours")
        self.pull(SERVER, 2)
        code, said = self.run_update()
        self.assertEqual((code, self.has(SERVER, 2)), (0, True), said)
        self.assertNotIn("saving your own edits", said)
        with open(nav, encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "ours")
        # an edit of our own beside it is still saved as a commit first
        with open(os.path.join(here, "base.txt"), "w", encoding="utf-8") as handle:
            handle.write("edited")
        self.pull(SERVER, 3)
        code, said = self.run_update()
        self.assertEqual((code, self.has(SERVER, 3)), (0, True), said)
        self.assertIn("saving your own edits", said)
        self.assertEqual(git(here, "show", "HEAD:base.txt"), "edited")

    def test_without_the_section_nothing_changes(self):
        self.pull(SERVER, 2, "It needs #77, says the text."), self.pull(LAUNCHER, 5, None)
        code, said = self.run_update()
        self.assertEqual((code, self.has(SERVER, 2), self.has(LAUNCHER, 5)), (0, True, True))
        self.assertNotIn("LEFT OUT", said)
        self.assertNotIn("Merge requirements", said)

    def test_the_section_is_shown_before_and_at_the_merge(self):
        self.pull(SERVER, 2, section("Server rebuild: yes", "<!-- hidden -->Order: any"))
        for said in (self.run_check(), self.run_update()[1]):
            self.assertIn("Merge requirements (written by dev):", said)
            self.assertIn("   | - Server rebuild: yes", said)
            self.assertNotIn("hidden", said)
            self.assertNotIn("not in the section", said)

    def test_two_halves_go_in_together(self):
        self.pull(SERVER, 2, section(f"Needs: {LAUNCHER}#5")), self.pull(LAUNCHER, 5, section(f"**Needs:** {SERVER}#2"))
        self.assertIn(f"needs {LAUNCHER}#5: also in this run", self.run_check())
        code, _said = self.run_update()
        self.assertEqual((code, self.has(SERVER, 2), self.has(LAUNCHER, 5)), (0, True, True))

    def test_a_half_waits_for_a_draft_and_the_others_go_in(self):
        self.pull(SERVER, 2, section(f"Needs: {LAUNCHER}#5")), self.pull(SERVER, 3), self.pull(LAUNCHER, 5, draft=True)
        self.assertIn("#2 Change 2 is LEFT OUT", self.run_check())
        code, said = self.run_update()
        self.assertEqual((code, self.has(SERVER, 2), self.has(SERVER, 3)), (0, False, True))
        self.assertIn(f"it needs {LAUNCHER}#5, which is still a draft", said)

    def test_leaving_one_out_leaves_out_what_needs_it(self):
        self.pull(SERVER, 2, section("Needs: #9")), self.pull(SERVER, 3, section("Needs: #2")), self.pull(SERVER, 9, state="closed")
        code, said = self.run_update()
        self.assertEqual((code, self.has(SERVER, 2), self.has(SERVER, 3)), (2, False, False))
        self.assertIn("#9, which is closed, not merged", said)

    def test_already_merged_counts(self):
        self.pull(SERVER, 1, state="closed", merged=True), self.pull(SERVER, 2, section("Needs: #1"))
        self.assertIn(f"needs {SERVER}#1: already merged", self.run_check())
        self.assertEqual((self.run_update()[0], self.has(SERVER, 2)), (0, True))

    def test_the_needed_one_goes_first(self):
        self.pull(SERVER, 2, section("Needs: #4")), self.pull(SERVER, 3), self.pull(SERVER, 4)
        said = self.run_update()[1]
        self.assertLess(said.index("#4 added"), said.index("#2 added"))

    def test_no_answer_or_a_strange_repo_leaves_it_out(self):
        self.pull(SERVER, 2, section("Needs: #1")), self.pull(SERVER, 3, section("Needs: someone/else#1"))
        self.offline = True
        code, said = self.run_update()
        self.assertEqual((code, self.has(SERVER, 2), self.has(SERVER, 3)), (2, False, False))
        self.assertIn("could not be looked up", said)
        self.assertIn("is not in one of our repos", said)

    def test_a_clash_still_puts_everything_back(self):
        self.pull(SERVER, 2, section("Order: any"), text="one"), self.pull(SERVER, 3, text="two")
        before = git(self.dirs[SERVER][1], "rev-parse", "HEAD")
        code, said = self.run_update()
        self.assertEqual((code, git(self.dirs[SERVER][1], "rev-parse", "HEAD")), (1, before))
        self.assertIn("CANCELLED", said)

    def test_a_long_or_odd_section_stays_short_and_plain(self):
        self.pull(SERVER, 2, section(*[f"line {n} \x1b[31m" + "x" * 500 for n in range(30)]))
        shown = [line for line in self.run_check().splitlines() if line.startswith("   |")]
        self.assertEqual(len(shown), tu.SECTION_LINES + 1)
        self.assertTrue(all(len(line) <= tu.LINE_LENGTH + 5 and "\x1b" not in line for line in shown))


if __name__ == "__main__":
    unittest.main()
