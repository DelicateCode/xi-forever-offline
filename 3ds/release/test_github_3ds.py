"""Exercise the release CLI with local test bytes and a fake gh process only."""
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import bundles_3ds as bundles
import github_3ds as gh
import pack_catalog as catalog


TAG = "3ds-30261204_0-r1"
ROOT = "repos/Hurami89/xi-forever-gamefiles/"


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        # No test can invoke an installed gh, even if an assertion fails.
        run = patch.object(gh.subprocess, "run", side_effect=self.fake_run)
        self.run_gh = run.start()
        self.addCleanup(run.stop)
        popen = patch.object(gh.subprocess, "Popen", side_effect=self.fake_download)
        self.popen = popen.start()
        self.addCleanup(popen.stop)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.source, self.out = self.base / "source #1", self.base / "fetch"
        self.stage = self.base / "stage"
        for name, size in catalog.MINIMUM.items():
            f = self.stage / name
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(b"X" * size)
        self.digest = bundles.pack(self.stage, self.source, TAG, confirm_distribution_rights=True, limit=4000)
        self.assets, self.data = [], {}
        for i, f in enumerate(sorted(self.source.iterdir()), 1):
            data = self.data[i] = f.read_bytes()
            self.assets.append(dict(id=i, name=f.name, state="uploaded", size=len(data),
                                    digest="sha256:" + hashlib.sha256(data).hexdigest()))
        self.latest = dict(id=100, tag_name="android", prerelease=False, draft=False,
                           assets=[dict(id=101, name="gamefiles.json", state="uploaded", size=111)])
        self.release = dict(id=102, tag_name=TAG, prerelease=True, draft=False)
        self.refs, self.drafts, self.created, self.downloads = [], b"", [], []
        self.latest_reads = 0
        self.changed = self.fail_create = False

    def api_path(self, args, options):
        self.assertEqual(args[:6], ["gh", "api", "--hostname", "github.com", "--method", "GET"])
        self.assertTrue(args[6].startswith(ROOT))
        self.assertFalse(options["shell"])
        self.assertEqual(options["env"]["GH_HOST"], "github.com")
        return args[6][len(ROOT):]

    def fake_run(self, args, **options):
        if args[:3] == ["gh", "release", "create"]:
            self.assertFalse(options["shell"])
            self.assertEqual(args[3:8], ["--repo", gh.REPO, "--draft", "--prerelease", "--latest=false"])
            self.assertNotIn("--clobber", args)
            self.assertIn(TAG, args)
            names = args[args.index(TAG)+1:]
            self.assertEqual(sorted(names), sorted(a["name"] for a in self.assets))
            self.assertNotEqual(options["cwd"], self.source)
            for name in names:
                self.assertEqual((options["cwd"] / name).read_bytes(), (self.source / name).read_bytes())
            self.created.append(TAG)
            self.drafts, self.release["draft"] = b"102\n", True
            return MagicMock(returncode=int(self.fail_create), stdout=b"")
        path = self.api_path(args, options)
        if path == "releases/latest":
            self.latest_reads += 1
            if self.changed and self.latest_reads > 1:
                self.latest["assets"][0]["id"] += 1
            data = self.latest
        elif path == f"git/matching-refs/tags/{TAG}":
            data = self.refs
        elif path == "releases?per_page=100":
            self.assertIn("--paginate", args)
            self.assertIn(TAG, args[-1])
            return MagicMock(returncode=0, stdout=self.drafts)
        elif path in ("releases/tags/" + TAG, "releases/102"):
            data = self.release
        elif path.startswith("releases/102/assets?per_page=100&page="):
            page = int(path.split("=")[-1])
            data = self.assets[(page-1)*100:page*100]
        else:
            self.fail(path)
        return MagicMock(returncode=0, stdout=json.dumps(data).encode())

    def fake_download(self, args, **options):
        path = self.api_path(args, options)
        self.assertTrue(path.startswith("releases/assets/"))
        self.assertEqual(args[-2:], ["-H", "Accept: application/octet-stream"])
        aid = int(path.split("/")[-1])
        self.downloads.append(aid)
        proc = MagicMock()
        proc.__enter__.return_value = proc
        proc.stdout = io.BytesIO(self.data[aid])
        proc.wait.return_value = 0
        return proc

    def draft(self):
        return gh.draft(self.source, TAG, self.digest, execute=True, confirm_distribution_rights=True)

    def fetch(self):
        return gh.fetch(self.out, TAG, self.digest, execute=True)

    def offline(self):
        self.run_gh.assert_not_called()
        self.popen.assert_not_called()

    def test_plans_and_permissions(self):
        flags = ["--tag", TAG, "--manifest-sha256", self.digest]
        with patch("builtins.print") as output:
            gh.main(["draft", "--source", str(self.source), *flags])
            gh.main(["fetch", "--out", str(self.out), *flags])
            self.assertEqual(output.call_count, 2)
        with self.assertRaises(ValueError):
            gh.draft(self.source, TAG, self.digest, execute=True)
        self.assertFalse(self.out.exists())
        self.offline()

    def test_reject_synthetic_only_on_draft_execution(self):
        (self.stage / "xinet/ui.pak").write_bytes(b"XIFO-SYNTHETIC-TEST-ONLY\n" * 8)
        self.source = self.base / "marked"
        self.digest = bundles.pack(self.stage, self.source, TAG, confirm_distribution_rights=True)
        self.assertIn("Offline", gh.draft(self.source, TAG, self.digest))
        with self.assertRaisesRegex(ValueError, "Synthetic"):
            self.draft()
        self.offline()

    def test_invalid_tag_sha_or_source(self):
        for tag, digest in [("android", self.digest), (TAG + "/../", self.digest), (TAG, "A"*64)]:
            with self.assertRaises(ValueError):
                gh.fetch(self.out, tag, digest, execute=True)
            with self.assertRaises(ValueError):
                gh.draft(self.source, tag, digest, execute=True, confirm_distribution_rights=True)
        extra = self.source / "extra.zip"
        extra.write_bytes(b"x")
        with self.assertRaises(ValueError):
            self.draft()
        extra.unlink()
        zipped = self.source / "data-01.zip"
        zipped.write_bytes(b"x" * zipped.stat().st_size)
        with self.assertRaises(ValueError):
            self.draft()
        self.offline()

    def test_draft_only(self):
        self.refs = [{"ref": "refs/tags/" + TAG + "0"}]
        self.draft()
        self.assertEqual(self.created, [TAG])
        self.assertEqual(self.latest_reads, 2)
        self.popen.assert_not_called()

    def test_existing_ref_or_draft(self):
        for self.refs, self.drafts in [([{"ref": "refs/tags/" + TAG}], b""), ([], b"103\n")]:
            with self.assertRaises(ValueError):
                self.draft()
        self.assertFalse(self.created)

    def test_failed_creation_rechecks_latest_and_does_not_retry(self):
        self.fail_create = True
        with self.assertRaises(ValueError):
            self.draft()
        self.assertEqual(self.created, [TAG])
        self.assertEqual(self.latest_reads, 2)

    def test_android_must_remain_latest(self):
        self.latest["assets"] = []
        with self.assertRaises(ValueError):
            self.draft()
        self.assertFalse(self.created)

    def test_fetch_and_verify(self):
        self.fetch()
        self.assertEqual(self.latest_reads, 2)
        self.assertEqual(len(self.downloads), len(self.data))
        for f in self.source.iterdir():
            self.assertEqual((self.out / f.name).read_bytes(), f.read_bytes())
        self.assertFalse(self.created)

    def test_no_clobber(self):
        self.out.mkdir()
        saved = self.out / "keep"
        saved.write_bytes(b"unchanged")
        with self.assertRaises(ValueError):
            self.fetch()
        self.assertEqual(saved.read_bytes(), b"unchanged")
        self.offline()

    def test_wrong_release(self):
        for key, bad in [("tag_name", "android"), ("draft", True), ("prerelease", False)]:
            with patch.dict(self.release, {key: bad}), self.assertRaises(ValueError):
                self.fetch()
        self.popen.assert_not_called()
        self.assertFalse(self.out.exists())

    def test_bad_assets_stop_before_download(self):
        for change in [{"name": "../x"}, {"id": 0}, {"state": "new"}, {"size": bundles.BUNDLE_LIMIT + 1},
                       {"name": "index.txt"}, {"id": self.assets[1]["id"]}]:
            with patch.dict(self.assets[0], change), self.assertRaises(ValueError):
                self.fetch()
        self.popen.assert_not_called()

    def test_do_not_download_unlisted_or_mismatched_assets(self):
        with patch.dict(self.assets[0], size=1), self.assertRaises(ValueError):
            self.fetch()
        self.assertEqual(len(self.downloads), 1)
        self.assertFalse(self.out.exists())

    def test_reject_corrupt_or_oversize_stream(self):
        for asset in self.assets:
            aid = asset["id"]
            data = self.data[aid]
            for bad in [data[:-1], data + b"!", b"!" + data[1:]]:
                with patch.dict(self.data, {aid: bad}), self.assertRaises(ValueError):
                    self.fetch()
                self.assertFalse(self.out.exists())
                self.assertFalse(list(self.base.glob(".3ds-fetch-*")))

    def test_independent_manifest_pin(self):
        self.digest = "0" * 64
        with self.assertRaises(ValueError):
            self.fetch()
        self.assertEqual(len(self.downloads), 1)
        self.assertFalse(self.out.exists())

    def test_changed_android_aborts_before_final_destination(self):
        self.changed = True
        with self.assertRaisesRegex(ValueError, "Android latest"):
            self.fetch()
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
