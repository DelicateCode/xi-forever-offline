"""Is an installed download up to date? (launcher_thirdparty.update_state; 2026-12-23, Discord Grim: "the update button
doesn't always tell me if I actually NEED to update".) Offline: a stand-in GitHub, a temporary folder.
  python test_update_state.py
The Addons and Plugins pages say "Up to date" and offer Reinstall when what is installed is what the launcher would
install; "newer: ..." and Update when it would bring something newer; plain Update when it cannot tell."""
import json
import os
import sys
import tempfile
import unittest

KIT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, KIT)
import launcher_thirdparty as tp  # noqa: E402

COMMIT, OTHER = "24bf06c9c77b60a50568a2feb4e6ae1f747ad951", "260718ea1b9212d667180cee9e3f2786de39d440"
PINNED = {"id": "xiui", "name": "XIUI", "source": {"type": "github_release", "repo": "x/xiui", "tag": "v1.8.5"}}
FOLLOWS = {"id": "journal", "name": "Journal", "source": {"type": "github_release", "repo": "x/journal", "tag": "latest"}}
WORD = {"id": "butterfeet", "name": "ButterFeet", "source": {"type": "github_release", "repo": "x/bf", "tag": "Stable"}}
AT_COMMIT = {"id": "find", "name": "Find", "source": {"type": "github_archive", "repo": "x/find", "ref": COMMIT}}
BRANCH = {"id": "autobot", "name": "AutoBot", "source": {"type": "github_archive", "repo": "x/autobot", "ref": "main"}}
IN_KIT = {"id": "nameplate", "name": "Nameplate", "source": {"type": "kit", "path": "thirdparty-bundled/nameplate", "version": "0.60"}}
SETUP = {"id": "ollama", "name": "Ollama", "source": {"type": "installer", "url": "https://example.invalid/setup.exe"}}


class State(unittest.TestCase):
    def test_pinned_to_a_tested_release(self):
        self.assertEqual(tp.update_state(PINNED, "v1.8.5"), ("current", "v1.8.5"))
        self.assertEqual(tp.update_state(PINNED, "1.8.5"), ("current", "v1.8.5"))     # the add-on's own number, no "v"
        self.assertEqual(tp.update_state(PINNED, "1.8.4"), ("newer", "v1.8.5"))
        self.assertEqual(tp.update_state(PINNED, "v1.10.0"), ("current", "v1.8.5"))   # ahead of the pin: nothing to offer
        self.assertEqual(tp.update_state(PINNED, "installed"), ("unknown", None))     # an install with no number to read
        self.assertEqual(tp.update_state(PINNED, ""), ("unknown", None))
        self.assertEqual(tp.update_state(PINNED, None), ("unknown", None))

    def test_following_the_newest_release_needs_a_check(self):
        self.assertEqual(tp.update_state(FOLLOWS, "v2.0"), ("unknown", None))                       # never checked
        self.assertEqual(tp.update_state(FOLLOWS, "v2.0", {}), ("unknown", None))
        self.assertEqual(tp.update_state(FOLLOWS, "v2.0", {"other": "v9"}), ("unknown", None))      # GitHub gave no answer for it
        self.assertEqual(tp.update_state(FOLLOWS, "v2.0", {"journal": "v2.1"}), ("newer", "v2.1"))
        self.assertEqual(tp.update_state(FOLLOWS, "v2.1.0", {"journal": "v2.1"}), ("current", "v2.1"))
        self.assertEqual(tp.update_state(FOLLOWS, "v2.1", {"journal": "v2.1-beta.2"}), ("current", "v2.1-beta.2"))
        self.assertEqual(tp.update_state(PINNED, "v1.8.5", {"xiui": "v9.9"}), ("current", "v1.8.5"))  # a pin is never moved by a check

    def test_a_commit_does_not_sort(self):
        self.assertEqual(tp.update_state(AT_COMMIT, COMMIT), ("current", COMMIT))
        self.assertEqual(tp.update_state(AT_COMMIT, OTHER), ("newer", COMMIT))        # the kit moved to another commit since
        self.assertEqual(tp.update_state(AT_COMMIT, "0.9"), ("unknown", None))        # put in by hand: its own number says nothing
        for have in ("main", COMMIT, "1.0"):
            self.assertEqual(tp.update_state(BRANCH, have), ("unknown", None))        # a branch moves: nothing to hold it against

    def test_shipped_in_the_kit_and_tags_that_are_words(self):
        self.assertEqual(tp.update_state(IN_KIT, "0.60"), ("current", "0.60"))
        self.assertEqual(tp.update_state(IN_KIT, "0.50"), ("newer", "0.60"))
        self.assertEqual(tp.update_state(IN_KIT, "installed"), ("unknown", None))
        self.assertEqual(tp.update_state(WORD, "Stable"), ("current", "Stable"))
        self.assertEqual(tp.update_state(WORD, "1.2"), ("unknown", None))
        self.assertEqual(tp.update_state(SETUP, "2026-12-01"), ("unknown", None))

    def test_how_a_version_is_shown(self):
        self.assertEqual(tp.short_version(COMMIT), "24bf06c")
        self.assertEqual(tp.short_version("v1.8.5"), "v1.8.5")
        self.assertEqual(tp.short_version(None), "")

    def test_every_download_of_the_kit_has_a_state(self):
        """thirdparty.json as it ships: nothing raises, and what is pinned reads as up to date when that version is there."""
        items = tp.load_manifest(KIT)
        self.assertGreater(len(items), 20)
        for item in items:
            wanted = tp.wanted_version(item)
            self.assertIn(tp.update_state(item, "installed")[0], ("unknown",), item["id"])
            if wanted:
                self.assertEqual(tp.update_state(item, wanted), ("current", wanted), item["id"])


class Check(unittest.TestCase):
    """The check for newer versions keeps the newest release of each item it could ask about (thirdparty-check.json)."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.kit = self.folder.name
        self.asked = []

    def fetch(self, answers):
        def fetch(url, timeout=60):
            self.asked.append(url)
            repo = next(r for r in answers if r in url)
            if isinstance(answers[repo], Exception):
                raise answers[repo]
            return json.dumps({"tag_name": answers[repo]}).encode()
        return fetch

    def test_nothing_known_before_the_first_check(self):
        self.assertEqual(tp.known_latest(self.kit), {})
        for text in ("{not json", "[]", '{"at": 5, "newer": {}}', '{"at": 5, "latest": 7}'):
            with open(os.path.join(self.kit, tp.CHECK_FILE), "w") as f:
                f.write(text)
            self.assertEqual(tp.known_latest(self.kit), {}, text)

    def test_the_check_keeps_the_newest_of_each(self):
        twin = dict(FOLLOWS, id="twin", source=dict(FOLLOWS["source"], repo="x/twin"))
        items, versions = [FOLLOWS, twin, PINNED], {"journal": "v2.0", "twin": "v3.0", "xiui": "v1.8.5"}
        newer, problems, asked = tp.check_downloads(self.kit, items, versions, self.fetch({"x/journal": "v2.1", "x/twin": "v3.0"}),
                                                    force=True, now=1000.0)
        self.assertEqual((newer, problems, asked), ({"journal": "v2.1"}, [], True))
        self.assertEqual(len(self.asked), 2)                                    # the pinned one is not asked about
        latest = tp.known_latest(self.kit)
        self.assertEqual(latest, {"journal": "v2.1", "twin": "v3.0"})
        self.assertEqual(tp.update_state(FOLLOWS, "v2.0", latest), ("newer", "v2.1"))
        self.assertEqual(tp.update_state(twin, "v3.0", latest), ("current", "v3.0"))
        # Journal is updated: the next start (inside the six hours, GitHub is not asked) reads it as up to date
        del self.asked[:]
        newer, _problems, asked = tp.check_downloads(self.kit, items, dict(versions, journal="v2.1"), self.fetch({}), now=1100.0)
        self.assertEqual((newer, asked, self.asked), ({}, False, []))
        self.assertEqual(tp.update_state(FOLLOWS, "v2.1", tp.known_latest(self.kit)), ("current", "v2.1"))

    def test_an_item_github_gave_no_answer_for_stays_unknown(self):
        twin = dict(FOLLOWS, id="twin", source=dict(FOLLOWS["source"], repo="x/twin"))
        newer, problems, _asked = tp.check_downloads(self.kit, [FOLLOWS, twin], {"journal": "v2.0", "twin": "v3.0"},
                                                     self.fetch({"x/journal": OSError("no network"), "x/twin": "v3.1"}),
                                                     force=True, now=1000.0)
        self.assertEqual(newer, {"twin": "v3.1"})
        self.assertEqual(len(problems), 1)
        latest = tp.known_latest(self.kit)
        self.assertEqual(latest, {"twin": "v3.1"})
        self.assertEqual(tp.update_state(FOLLOWS, "v2.0", latest), ("unknown", None))

    def test_check_updates_still_answers_as_before(self):
        newer, problems = tp.check_updates([FOLLOWS], {"journal": "v2.0"}, self.fetch({"x/journal": "v2.1"}))
        self.assertEqual((newer, problems), ({"journal": "v2.1"}, []))


if __name__ == "__main__":
    unittest.main(verbosity=1)
