"""Offline bundle and setup regressions. Run python -B dev/game-tests/test_bundle_download.py."""
import hashlib
import io
import sys
import tempfile
import unittest
import urllib.error
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import launcher_game as lg
import launcher_gamefiles as gf
import launcher_setup as ls


class Response(io.BytesIO):
    def __init__(self, data, length=None, content_range=None):
        super().__init__(data)
        self.status, self.headers = 200, {}
        if length is not None:
            self.headers["Content-Length"] = str(length)
        if content_range:
            self.status = 206
            self.headers["Content-Range"] = content_range


class BundleDownload(unittest.TestCase):
    def setUp(self):
        self.kit = self.enterContext(tempfile.TemporaryDirectory())
        self.ffxi = Path(self.kit) / "ffxi"
        self.ffxi.mkdir()
        self.main = self.ffxi / "FFXiMain.dll"
        self.main.write_bytes(b"old")
        self.lines = []
        data = io.BytesIO()
        with zipfile.ZipFile(data, "w") as archive:
            archive.writestr("ffxi/FFXiMain.dll", b"new")
        self.body = data.getvalue()
        self.size = len(self.body)
        self.bundle = dict(name="gamefiles-08.zip", size=self.size, sha256=hashlib.sha256(self.body).hexdigest())
        entry = dict(path="ffxi/FFXiMain.dll", size=3, sha256=hashlib.sha256(b"new").hexdigest(), bundle=self.bundle["name"])
        self.manifest = dict(format=1, tag="game-test", bundles=[self.bundle], files=[entry])
        self.path = Path(self.kit) / "downloads/gamefiles/game-test/gamefiles-08.zip"
        self.path.parent.mkdir(parents=True)
        self.part = self.path.with_suffix(".zip.part")
        self.http = self.enterContext(mock.patch("urllib.request.urlopen"))
        self.http.side_effect = AssertionError("Unexpected HTTP request")
        self.enterContext(mock.patch.object(gf, "fetch_manifest", return_value=self.manifest))

    def update(self):
        return gf.update(self.kit, str(self.ffxi), None, log=self.lines.append, free=lambda _: 10**12)

    def ranges(self):
        return [call.args[0].get_header("Range") for call in self.http.call_args_list]

    def test_short_eof_with_or_without_length_resumes_only_missing_bytes(self):
        for length in (None, self.size):
            with self.subTest(length=length):
                self.main.write_bytes(b"old")
                self.http.reset_mock()
                self.http.side_effect = [Response(self.body[:31], length),
                                         Response(self.body[31:], self.size - 31, f"bytes 31-{self.size-1}/{self.size}")]
                self.assertEqual(self.update(), 1)
                self.assertEqual(self.ranges(), [None, "bytes=31-"])
                self.assertEqual(self.main.read_bytes(), b"new")

    def test_short_twice_keeps_progress_and_reports_bytes(self):
        self.http.side_effect = [Response(self.body[:31], self.size),
                                 Response(self.body[31:41], self.size - 31, f"bytes 31-{self.size-1}/{self.size}")]
        with self.assertRaisesRegex(RuntimeError, f"gamefiles-08.zip.*41.*{self.size}"):
            self.update()
        self.assertEqual(self.ranges(), [None, "bytes=31-"])
        self.assertEqual(self.part.read_bytes(), self.body[:41])
        self.assertFalse(self.path.exists())
        self.assertEqual(self.main.read_bytes(), b"old")

    def test_completed_partial_is_verified_without_a_range_past_eof(self):
        self.part.write_bytes(self.body)
        self.assertEqual(self.update(), 1)
        self.http.assert_not_called()

    def test_bad_resume_is_discarded_and_retried_from_zero(self):
        for answer in (urllib.error.HTTPError("https://invalid", 416, "range", {}, None),
                       Response(self.body[1:], self.size - 1, f"bytes 1-{self.size-1}/{self.size}")):
            with self.subTest(status=answer.status):
                self.path.parent.mkdir(parents=True, exist_ok=True)
                self.main.write_bytes(b"old")
                self.part.write_bytes(self.body[:31])
                self.http.reset_mock()
                self.http.side_effect = [answer, Response(self.body)]
                self.assertEqual(self.update(), 1)
                self.assertEqual(self.ranges(), ["bytes=31-", None])

    def test_segment_cannot_overrun_its_declared_end(self):
        self.part.write_bytes(b"abc")
        self.http.side_effect = [Response(b"defgh", content_range="bytes 3-4/8")]
        with self.assertRaisesRegex(lg.DownloadInterrupted, "segment"):
            lg.download_to("https://fixture.invalid", str(self.path), chunk=2, log=self.lines.append)
        self.assertEqual(self.part.read_bytes(), b"abc")
        self.assertFalse(self.path.exists())

    def test_no_content_response_leaves_progress_intact(self):
        self.part.write_bytes(b"abc")
        response = Response(b"", 0)
        response.status = 204
        self.http.side_effect = [response]
        with self.assertRaisesRegex(lg.DownloadInterrupted, "HTTP 204"):
            lg.download_to("https://fixture.invalid", str(self.path), log=self.lines.append)
        self.assertEqual(self.part.read_bytes(), b"abc")
        self.assertFalse(self.path.exists())

    def test_ignored_range_replaces_the_prefix(self):
        self.part.write_bytes(self.body[:31])
        self.http.side_effect = [Response(self.body, self.size)]
        self.assertEqual(self.update(), 1)
        self.assertEqual(self.ranges(), ["bytes=31-"])

    def test_bad_cached_or_oversized_file_gets_one_clean_attempt(self):
        for filename in (self.path, self.part):
            with self.subTest(filename=filename.name):
                filename.parent.mkdir(parents=True, exist_ok=True)
                self.main.write_bytes(b"old")
                filename.write_bytes(self.body + b"extra")
                self.http.reset_mock()
                self.http.side_effect = [Response(self.body)]
                self.assertEqual(self.update(), 1)
                self.assertEqual(self.ranges(), [None])

    def test_bad_digest_twice_stops_without_installing_or_losing_pending_marker(self):
        (self.ffxi / gf.UPDATE_MARKER).touch()
        bad = b"!" + self.body[1:]
        self.http.side_effect = [Response(bad), Response(bad)]
        with self.assertRaisesRegex(RuntimeError, "gamefiles-08.zip.*SHA-256") as error:
            self.update()
        self.assertIn(self.bundle["sha256"][:12], str(error.exception))
        self.assertIn(hashlib.sha256(bad).hexdigest()[:12], str(error.exception))
        self.assertLess(len(str(error.exception)), 400)
        self.assertEqual(self.ranges(), [None, None])
        self.assertFalse(self.path.exists())
        self.assertFalse(self.part.exists())
        self.assertTrue(gf.update_pending(str(self.ffxi)))
        self.assertEqual(self.main.read_bytes(), b"old")

    def test_manifest_size_near_two_gib_stays_an_integer(self):
        for expected in (2**31 - 1, 2**31, 2**31 + 1):
            with self.subTest(expected=expected):
                self.bundle["size"] = expected
                self.http.side_effect = [Response(b"abc", expected), Response(b"abc", expected)]
                with self.assertRaisesRegex(RuntimeError, f"3.*{expected}"):
                    self.update()
                self.assertFalse(self.path.exists())

    def test_verified_but_unreadable_zip_is_a_release_error(self):
        self.bundle.update(size=3, sha256=hashlib.sha256(b"bad").hexdigest())
        self.http.side_effect = [Response(b"bad")]
        with self.assertRaisesRegex(RuntimeError, "gamefiles-08.zip.*ZIP cannot be opened"):
            self.update()
        self.assertEqual(self.ranges(), [None])
        self.assertEqual(self.main.read_bytes(), b"old")

    def test_verified_zip_still_requires_file_hash_and_crc(self):
        for crc in (False, True):
            with self.subTest(crc=crc):
                original = self.body.replace(b"new", b"bad") if crc else self.body
                self.path.write_bytes(original)
                self.bundle["sha256"] = hashlib.sha256(original).hexdigest()
                self.manifest["files"][0]["sha256"] = hashlib.sha256(b"bad").hexdigest()
                with self.assertRaisesRegex(RuntimeError, "gamefiles-08.zip.*ZIP verified.*FFXiMain"):
                    self.update()
                self.http.assert_not_called()
                self.assertEqual(self.main.read_bytes(), b"old")
                self.assertFalse(Path(str(self.main) + ".xifo-new").exists())

    def test_short_read_exception_keeps_the_valid_prefix(self):
        response = Response(b"")
        response.read = mock.Mock(side_effect=[self.body[:31], TimeoutError("private URL")])
        self.http.side_effect = [response, Response(self.body[31:], self.size - 31, f"bytes 31-{self.size-1}/{self.size}")]
        self.assertEqual(self.update(), 1)
        self.assertEqual(self.ranges(), [None, "bytes=31-"])
        self.assertNotIn("private URL", " ".join(self.lines))

    def setup_attempt(self, problem):
        choices = dict(game="official", ffxi_dir="", ashita_dir="", server_dir="", mariadb_dir="")
        tp = mock.Mock()
        tp.load_manifest.return_value = []
        with mock.patch.dict(sys.modules, launcher_core=mock.Mock()), \
                mock.patch.object(ls, "IS_WINDOWS", True), mock.patch.object(ls, "IS_MAC", False), \
                mock.patch.object(ls, "find_ffxi", return_value=None), \
                mock.patch.object(lg, "install_from_release", side_effect=problem), \
                mock.patch.object(lg, "download_official", side_effect=RuntimeError("official fallback")):
            ls.run_setup(self.kit, choices, tp, log=self.lines.append)

    def test_fresh_install_validation_failure_does_not_start_a_second_installer(self):
        bad = b"!" + self.body[1:]
        self.http.side_effect = [Response(bad), Response(bad)]
        with self.assertRaises(RuntimeError) as error:
            self.update()
        with self.assertRaisesRegex(RuntimeError, "gamefiles-08.zip"):
            self.setup_attempt(error.exception)

    def test_absent_release_still_allows_official_installer_and_playonline(self):
        with self.assertRaisesRegex(RuntimeError, "official fallback"):
            self.setup_attempt(OSError("offline"))
        with mock.patch.object(lg, "detect_lang", return_value="US"), \
                mock.patch.object(lg, "find_viewer", return_value="viewer"):
            self.assertFalse(ls.update_game_files(self.kit, str(self.ffxi), log=self.lines.append,
                                                  update=mock.Mock(side_effect=OSError("offline"))))
        self.assertIn("PlayOnline can update", self.lines[-1])


if __name__ == "__main__":
    unittest.main()
