"""Simulate the two publishers, including delayed, partial and conflicting releases."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from attach_3ds import attach
from package_3ds import SUMS, digest, package
from test_package import fixture


class Publisher:
    def __init__(self, root, game=True):
        product = "game" if game else "companion"
        self.tag, self.repo, prefix = (("v0.5.5", "Hurami89/xi-forever-offline", "XIFO-Hub-3DS")
                                       if game else ("v2.2.9", "Hurami89/xifo-app", "XIFO-3DS"))
        self.commit = "a" * 40
        self.annotated = game
        fixture(root, product)
        package(root, product, self.tag, self.repo, self.commit)
        self.files = root / "3ds-out"
        self.env = {"GITHUB_EVENT_NAME": "push", "GITHUB_REF_NAME": self.tag, "GITHUB_SHA": self.commit,
                    "GITHUB_REF": f"refs/tags/{self.tag}", "PREFIX": prefix, "GITHUB_REPOSITORY": self.repo,
                    "CHECKSUM": digest((self.files / SUMS).read_bytes())}
        self.names = [f"{prefix}-{self.tag}.zip", f"{prefix}.zip", SUMS, f"{prefix}.json"]
        primary = "xi-forever-offline-v0.5.5-win64.zip" if game else "XIFO-2.2.9.apk"
        self.assets = [{"name": primary, "state": "uploaded", "size": 500}]
        self.release = {"id": 123, "draft": False, "tag_name": self.tag, "assets": self.assets}
        self.uploads = []
        self.interrupt = None
        self.delay = 0

    def asset(self, name):
        data = (self.files / name).read_bytes()
        return {"name": name, "size": len(data), "state": "uploaded", "digest": "sha256:" + digest(data)}

    def gh(self, *args):
        if args == ("api", f"repos/{self.repo}/releases/tags/{self.tag}"):
            if self.delay:
                self.delay -= 1
                raise subprocess.CalledProcessError(1, "gh")
            return json.dumps(self.release)
        if args == ("api", f"repos/{self.repo}/git/ref/tags/{self.tag}"):
            if self.annotated:
                return json.dumps({"object": {"type": "tag", "sha": "b" * 40}})
            return json.dumps({"object": {"type": "commit", "sha": self.commit}})
        if self.annotated and args == ("api", f"repos/{self.repo}/git/tags/" + "b" * 40):
            return json.dumps({"object": {"type": "commit", "sha": self.commit}})
        if args[:5] == ("release", "download", self.tag, "--repo", self.repo):
            assert args[5:] == ("-p", args[6], "-O", "-")
            return (self.files / args[6]).read_bytes()
        if len(args) != 6 or args[:5] != ("release", "upload", self.tag, "--repo", self.repo):
            raise AssertionError(f"Unexpected GitHub operation {args!r}")
        path = Path(args[-1])
        name, _, label = path.name.partition("#")
        assert path.parent == self.files and name in self.names
        assert not name.endswith(".zip") or "3DS TEST" in label
        assert all(a["name"] != name for a in self.assets)
        if name == self.interrupt:
            raise subprocess.CalledProcessError(1, "gh")
        self.uploads.append(name)
        self.assets.append(self.asset(name))

    def run(self, attempts=1, wait=None, **changes):
        attach(self.files, {**self.env, **changes}, run=self.gh, wait=wait, attempts=attempts)


class AttachTest(unittest.TestCase):
    def publisher(self, game=True):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        return Publisher(Path(folder.name), game)

    def test_both_publishers_wait_then_attach_once(self):
        for game in (True, False):
            with self.subTest(game=game):
                p = self.publisher(game)
                p.delay = 2
                p.release["prerelease"] = game
                waits = []
                p.run(attempts=3, wait=waits.append)
                self.assertEqual(waits, [30, 30])
                self.assertEqual(p.uploads, p.names)
                p.assets[1].pop("digest")
                p.run()
                self.assertEqual(p.uploads, p.names)

    def test_only_enabled_tag_push_may_attach(self):
        p = self.publisher()
        for changes in ({"GITHUB_EVENT_NAME": "workflow_dispatch"}, {"GITHUB_REF": "refs/heads/v0.5.5"},
                        {"GITHUB_REF_NAME": "v0.5.6"}, {"XIFO_3DS_RELEASES": "false"},
                        {"GITHUB_REPOSITORY": "Fork/xi-forever-offline"}, {"PREFIX": "XIFO-3DS"},
                        {"CHECKSUM": "0" * 64}, {"GITHUB_SHA": "e" * 40}):
            with self.assertRaises(ValueError):
                p.run(**changes)
        (p.files / p.names[1]).write_bytes(b"different ZIP")
        with self.assertRaises(ValueError):
            p.run()
        self.assertFalse(p.uploads)

    def test_no_upload_until_correct_publisher_is_ready(self):
        p = self.publisher()
        for field, value in (("draft", True), ("tag_name", "v0.5.4"), ("assets", [])):
            before = p.release[field]
            p.release[field] = value
            with self.assertRaises(TimeoutError):
                p.run()
            p.release[field] = before
        for field, value in (("name", "XIFO.apk"), ("state", "starter"), ("size", 0)):
            before = p.assets[0][field]
            p.assets[0][field] = value
            with self.assertRaises(TimeoutError):
                p.run()
            p.assets[0][field] = before
        p.release["immutable"] = True
        with self.assertRaises(ValueError):
            p.run()
        p.release["immutable"] = False
        p.commit = "c" * 40
        with self.assertRaises(ValueError):
            p.run()
        self.assertFalse(p.uploads)

    def test_check_conflicts_before_uploading(self):
        p = self.publisher(False)
        p.assets.append(p.asset(p.names[-1]))
        p.assets[-1]["state"] = "starter"
        with self.assertRaises(ValueError):
            p.run()
        p.assets[-1].update(state="uploaded", digest="sha256:wrong")
        with self.assertRaises(ValueError):
            p.run()
        self.assertFalse(p.uploads)

    def test_interruption_and_resume(self):
        p = self.publisher(False)
        p.interrupt = SUMS
        with self.assertRaises(subprocess.CalledProcessError):
            p.run()
        self.assertEqual(p.uploads, p.names[:2])
        p.interrupt = None
        p.run(XIFO_3DS_RELEASES="true")
        self.assertEqual(p.uploads, p.names)

    def test_moved_tag_during_upload_stops_manifest(self):
        p = self.publisher()
        original = p.gh

        def change(*args):
            result = original(*args)
            if p.uploads:
                p.commit = "f" * 40
            return result

        p.gh = change
        with self.assertRaises(ValueError):
            p.run()
        self.assertEqual(p.uploads, p.names[:1])


if __name__ == "__main__":
    unittest.main()
