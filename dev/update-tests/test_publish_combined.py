"""Prove ordering and recovery boundaries without real builds, credentials or remote access."""
from contextlib import ExitStack
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import launcher_publish as lp
import launcher_xifo_publish as xifo


class CombinedTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.plan = SimpleNamespace(tag="v2.2.10", head="a" * 40)
        self.events = []
        for name in ("stream", "git", "prune_dist", "make_release", "make_public", "github_token"):
            setattr(self, name, stack.enter_context(patch.object(lp, name)))
        self.github_token.side_effect = AssertionError("Unexpected credential lookup")
        self.stream.side_effect = lambda *args: self.events.append("build")
        self.make_release.side_effect = lambda repo, *args, **more: self.events.append(repo)
        self.make_public.side_effect = lambda repo, *args: self.events.append("public " + repo)
        self.verify = stack.enter_context(patch.object(xifo, "verify"))
        self.verify.side_effect = lambda *args: self.events.append("preflight")
        self.queue = stack.enter_context(patch.object(xifo, "queue_release"))
        self.queue.side_effect = lambda *args: self.events.append("app")

    def publish(self, plan=None, test=False, steps=None):
        lp.publish("kit", "server", "v0.5.6", "notes", test, log=lambda _: None, token="dummy",
                   steps=steps, app_plan=plan)

    def test_app_checks_first_and_queues_last(self):
        self.publish(self.plan)
        self.assertEqual(self.events, ["preflight", "build", "build", "build", lp.SERVER_REPO, lp.KIT_REPO,
                                       "public " + lp.SERVER_REPO, "public " + lp.KIT_REPO, "app"])
        self.assertTrue(all(call.kwargs.get("hold") for call in self.make_release.call_args_list))
        self.verify.assert_called_once_with(self.plan, "dummy")
        self.assertEqual(self.queue.call_args.args[:2], (self.plan, "dummy"))

    def test_no_app_activity_on_kit_only_or_test(self):
        for test in (True, False):
            self.publish(test=test)
        self.assertEqual(self.make_release.call_count, 4)
        self.verify.assert_not_called()
        self.queue.assert_not_called()

    def test_reject_accidental_test_partial_and_empty_tag(self):
        for args in ((self.plan, True), (self.plan, False, ["release"]), (SimpleNamespace(tag=""),)):
            with self.assertRaises(ValueError):
                self.publish(*args)
        self.assertFalse(self.events)
        self.git.assert_not_called()

    def test_preflight_blocks_all_builds_and_pushes(self):
        self.verify.side_effect = RuntimeError("stale app")
        with self.assertRaisesRegex(RuntimeError, "stale app"):
            self.publish(self.plan)
        self.assertFalse(self.events)
        self.git.assert_not_called()

    def test_no_app_push_when_either_upload_fails(self):
        for result in ([RuntimeError("server")], [None, RuntimeError("kit")]):
            self.make_release.side_effect = result
            with self.assertRaises(RuntimeError):
                self.publish(self.plan)
            self.queue.assert_not_called()
            self.make_public.assert_not_called()                 # (2026-12-27) players see neither half

    def test_app_failure_does_not_repeat_kit_publish(self):
        self.queue.side_effect = RuntimeError("app changed")
        with self.assertRaisesRegex(lp.AppPublishError, "already published.*app changed"):
            self.publish(self.plan)
        self.assertEqual(self.make_release.call_count, 2)
        self.queue.assert_called_once()


class PushRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.check_origin = xifo._check_origin
        self.plan = xifo.Plan("app", "source", "v2.2.9", "old", "v2.2.10", 38)
        self.main, self.tag = "refs/heads/main", "refs/tags/v2.2.10"
        stack = ExitStack()
        self.addCleanup(stack.close)
        for name in ("verify", "_check_origin", "_clean_main"):
            stack.enter_context(patch.object(xifo, name))
        stack.enter_context(patch.object(xifo, "_version_commit", return_value="new"))
        self.refs = stack.enter_context(patch.object(xifo, "_remote_refs"))
        self.git = stack.enter_context(patch.object(xifo, "_git"))
        self.logs = []

    def test_split_or_unconfirmed_refs_never_trigger_a_second_push(self):
        for refs, message in (({self.main: "new"}, "Do not bump"),
                              ({self.tag: "new"}, "without retagging"), ({}, "Cannot confirm")):
            self.git.reset_mock()
            self.git.side_effect = RuntimeError("lost reply")
            self.refs.return_value = refs
            with self.assertRaisesRegex(RuntimeError, message):
                xifo.queue_release(self.plan, "dummy", self.logs.append)
            self.git.assert_called_once_with("app", "push", "--atomic", "--no-follow-tags", "origin",
                                             "new:refs/heads/main", "new:refs/tags/v2.2.10")

    def test_lost_reply_after_success_and_local_sync_error(self):
        self.git.side_effect = [RuntimeError("lost reply"), RuntimeError("local tag exists")]
        self.refs.return_value = {self.main: "new", self.tag: "new"}
        xifo.queue_release(self.plan, "dummy", self.logs.append)
        self.assertEqual([call.args[1] for call in self.git.call_args_list], ["push", "tag"])
        self.assertIn("Do not republish", self.logs[-1])

    def test_origin_must_be_the_expected_repo_for_fetch_and_push(self):
        valid = "https://github.com/Hurami89/xifo-app.git"
        wrong = "https://example.invalid/unexpected"
        for urls in ((valid, wrong), (wrong, valid), (valid, valid + "\n" + wrong)):
            with patch.object(xifo, "_git", side_effect=urls), self.assertRaises(RuntimeError):
                self.check_origin("app")


if __name__ == "__main__":
    unittest.main()
