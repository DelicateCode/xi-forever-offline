"""Offline release tests. Real Git, disposable local remotes and stand-in GitHub reads."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import launcher_xifo_publish as xifo


class XifoPublishTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="xifo offline ")
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        self.app, self.remote = root / "app", root / "origin.git"
        empty = root / "empty"
        empty.mkdir()
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
        env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_ALLOW_PROTOCOL="file",
                   GIT_TEMPLATE_DIR=str(empty), GIT_TERMINAL_PROMPT="0", HOME=str(root))
        self.enterContext(patch.dict(os.environ, env, clear=True))
        self.app.mkdir()
        self.git("init", "-b", "main")
        self.git("config", "user.name", "Offline Test")
        self.git("config", "user.email", "test@example.invalid")
        version = {"version": "2.2.9"}
        metadata = ({"expo": {**version, "android": {"versionCode": 37}}}, version,
                    {**version, "packages": {"": version, "node_modules/keep": version}})
        for name, obj in zip(xifo.FILES, metadata):
            (self.app / name).write_bytes((json.dumps(obj, indent=2) + "\n").encode())
        self.git("add", "--", *xifo.FILES)
        self.git("commit", "-m", "previous release")
        self.git("tag", "v2.2.9")
        (self.app / "feature.txt").write_bytes(b"ready\n")
        self.git("add", "feature.txt")
        self.git("commit", "-m", "new feature")
        shutil.copytree(self.app / ".git", self.remote)
        self.git("config", "core.bare", "true", remote=True)
        self.git("remote", "add", "origin", str(self.remote))
        self.enterContext(patch.object(xifo, "_check_origin", self.assert_local))
        self.assets = ["xifo-web.tar.gz", "xifo-web.tar.gz.sha256", "XIFO.apk", "XIFO-Setup.exe", "XIFO.AppImage"]
        self.enterContext(patch.object(xifo.lp, "api", self.github_read))
        self.plan = xifo.preview(self.app)

    def git(self, *args, remote=False):
        folder = self.remote if remote else self.app
        result = subprocess.run(["git", "-C", str(folder), *args], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def assert_local(self, folder):
        self.assertEqual(Path(folder), self.app)
        for options in ((), ("--push",)):
            self.assertEqual(Path(self.git("remote", "get-url", "--all", *options, "origin")), self.remote)

    def github_read(self, method, url, token):
        self.assertEqual((method, token), ("GET", "dummy"))
        base = xifo.lp.API + xifo.REPO
        if url == base + "/actions/workflows/release.yml":
            return {"state": "active"}
        self.assertEqual(url, base + "/releases/latest")
        return {"tag_name": "v2.2.9", "assets": [{"name": a} for a in self.assets]}

    def test_atomic_release_only_bumps_metadata_and_skips_repeat(self):
        self.assertEqual((self.plan.tag, self.plan.code), ("v2.2.10", 38))
        backup = self.app / "private.bak"
        backup.write_bytes(b"untracked")
        logs = []
        xifo.queue_release(self.plan, "dummy", logs.append)
        commit = self.git("rev-parse", "v2.2.10", remote=True)
        self.assertEqual(self.git("rev-parse", "main", remote=True), commit)
        self.assertEqual(self.git("rev-parse", "HEAD"), commit, logs)
        self.assertEqual(self.git("rev-parse", "HEAD^"), self.plan.head)
        self.assertEqual(set(self.git("diff", "--name-only", "HEAD^", "HEAD").splitlines()), set(xifo.FILES))
        app, package, lock = [json.loads(self.git("show", "HEAD:" + p)) for p in xifo.FILES]
        self.assertEqual(app["expo"]["android"]["versionCode"], 38)
        for item in (app["expo"], package, lock, lock["packages"][""]):
            self.assertEqual(item["version"], "2.2.10")
        self.assertEqual(lock["packages"]["node_modules/keep"]["version"], "2.2.9")
        self.assertEqual(self.git("status", "--porcelain"), "?? private.bak")
        self.assertEqual(backup.read_bytes(), b"untracked")
        self.assertFalse(xifo.preview(self.app).tag)
        with self.assertRaises(RuntimeError):
            xifo.queue_release(self.plan, "dummy", logs.append)

    def assert_rejection_unchanged(self):
        refs = self.git("show-ref", remote=True)
        with self.assertRaisesRegex(RuntimeError, "Cannot confirm"):
            xifo.queue_release(self.plan, "dummy", lambda line: None)
        self.assertEqual(self.git("show-ref", remote=True), refs)
        self.assertEqual(self.git("rev-parse", "main"), self.plan.head)
        self.assertEqual(self.git("tag", "--list"), "v2.2.9")
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_server_without_atomic_support_keeps_refs_unchanged(self):
        self.git("config", "receive.advertiseAtomic", "false", remote=True)
        self.assert_rejection_unchanged()

    def test_rejected_tag_keeps_both_branches_and_local_index_untouched(self):
        # A pre-existing nested ref makes refs/tags/v2.2.10 impossible to create.
        self.git("tag", "v2.2.10/block", "main", remote=True)
        self.assert_rejection_unchanged()

    def test_dirty_staged_and_changed_commit_are_rejected(self):
        (self.app / "feature.txt").write_bytes(b"new work\n")
        with self.assertRaisesRegex(RuntimeError, "uncommitted"):
            xifo.preview(self.app)
        self.git("add", "feature.txt")
        with self.assertRaisesRegex(RuntimeError, "uncommitted"):
            xifo.preview(self.app)
        self.git("commit", "-m", "after preview")
        with self.assertRaisesRegex(RuntimeError, "preview changed"):
            xifo.verify(self.plan, "dummy")
        with self.assertRaisesRegex(RuntimeError, "differ"):
            xifo.verify(xifo.preview(self.app), "dummy")

    def test_missing_release_asset_and_concurrent_remote_tag_block_publish(self):
        missing = self.assets.pop()
        with self.assertRaisesRegex(RuntimeError, "complete public release"):
            xifo.verify(self.plan, "dummy")
        self.assets.append(missing)
        self.git("tag", "v2.2.10", "main", remote=True)
        with self.assertRaisesRegex(RuntimeError, "differ"):
            xifo.verify(self.plan, "dummy")

    def test_manual_version_bump_is_never_overwritten(self):
        (self.app / "package.json").write_bytes(b'{"version": "2.3.0"}\n')
        self.git("commit", "-am", "manual bump")
        with self.assertRaisesRegex(RuntimeError, "mismatched"):
            xifo.preview(self.app)


if __name__ == "__main__":
    unittest.main()
