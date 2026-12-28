"""Offline tests for the static site, credential isolation and the release rehearsal."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import bundles_3ds as b
import github_3ds
import pack_catalog as catalog
import probe_3ds as probe
import rehearse_3ds as r
import service_3ds
import site_3ds as site


class Site(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)
        self.assets, self.root = self.tmp/"a", self.tmp/"r"
        self.sha = r.fixture(self.tmp/"stage", self.assets)
        self.dest = b.ingest(self.assets, self.root, r.TAG1, self.sha)
        self.releases = [(r.TAG1, self.sha)]

    def test_test_data_cannot_go_public(self):
        with self.assertRaisesRegex(ValueError, "loopback"):
            site.render(self.root, self.releases, public=True)
        with patch.object(github_3ds, "_run", side_effect=AssertionError("unexpected network")):
            with self.assertRaisesRegex(ValueError, "Synthetic"):
                github_3ds.draft(self.assets, r.TAG1, self.sha, execute=True, confirm_distribution_rights=True)

    def test_catalog_matches_probe(self):
        self.assertEqual(set(catalog.PATTERNS), set(probe.PATTERNS))
        self.assertEqual(set(catalog.EXACT), probe.EXACT)
        self.assertEqual(catalog.MINIMUM, probe.MINIMUM)
        self.assertEqual(len(probe.catalog((self.dest/"index.txt").read_bytes(), r.BUILD)), 7)

    def test_active_site(self):
        text = site.render(self.root, self.releases)
        self.assertIn("bind 127.0.0.1", text)
        self.assertIn("admin off", text)
        self.assertIn("try_files /" + r.TAG1 + "/blobs/{re.blob.1} =404", text)
        self.assertNotIn("0.0.0.0", text)
        self.assertNotIn("release.json", text)

    def test_changed_blob(self):
        p = next((self.dest/"blobs").iterdir())
        p.write_bytes(b"*" * p.stat().st_size)
        with self.assertRaisesRegex(ValueError, "changed"):
            site.render(self.root, self.releases)

    def test_extra_files(self):
        (self.dest/"blobs"/("a"*64)).write_bytes(b"unlisted")
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            site.render(self.root, self.releases)

    def test_bad_selection(self):
        for items in [[], [(r.TAG1, "f"*64)], self.releases*2, [("../other", self.sha)]]:
            with self.assertRaises(ValueError):
                site.render(self.root, items)
        for port in (0, 54100, 65536):
            with self.assertRaises(ValueError):
                site.render(self.root, self.releases, port=port)
        for bad in ('"escape', '{$ENV}', 'bad\npath', '../other'):
            with self.assertRaises(ValueError):
                site.safe_path(self.root/bad)

    def test_reproducible_archives(self):
        self.assertEqual(r.fixture(self.tmp/"copy", self.tmp/"other"), self.sha)
        r.compare(self.tmp/"other", self.assets)
        self.assertEqual(2, len(list(self.assets.glob("data-*.zip"))))
        self.assertEqual(6, len(list((self.dest/"blobs").iterdir())))

    def test_service(self):
        _, key, pin = r.test_cert(self.tmp)
        with self.assertRaisesRegex(ValueError, "pin"):
            service_3ds.unit(self.tmp, pin+"X", self.tmp/"caddy")
        result = service_3ds.unit(self.tmp, pin, self.tmp/"caddy")
        self.assertIn("DynamicUser=yes", result)
        self.assertIn("LoadCredential=login.key:" + key.as_posix(), result)
        self.assertNotIn("PRIVATE KEY", result)
        self.assertNotIn("xifo-world.service", result)


if __name__ == "__main__":
    unittest.main()
