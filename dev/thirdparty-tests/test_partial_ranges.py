"""Only synthetic response streams are used. No downloads or network."""
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import launcher_thirdparty as tp


class Reply(io.BytesIO):
    def __init__(self, body, segment=None, length=None, status=206):
        super().__init__(body)
        self.status = status
        self.headers = {}
        if segment:
            self.headers["Content-Range"] = segment
        if length is not None:
            self.headers["Content-Length"] = str(length)


class Resume(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "test.dat"
        self.part = Path(str(self.path) + ".part")
        self.part.write_bytes(b"abc")
        self.response = self.enterContext(patch.object(tp, "_open_url"))
        self.enterContext(patch.object(tp.time, "sleep"))

    def fetch(self, responses):
        self.response.side_effect = responses
        return tp.download_file("fixture", str(self.path), log=lambda *_: None, chunk=2)

    def test_a_short_valid_range_is_not_the_whole_file(self):
        self.fetch([Reply(b"de", "bytes 3-4/8", 2), Reply(b"fgh", "bytes 5-7/8", 3)])
        self.assertEqual(self.path.read_bytes(), b"abcdefgh")
        self.assertEqual([call.args[2]["Range"] for call in self.response.call_args_list], ["bytes=3-", "bytes=5-"])

    def test_invalid_offset_or_length_is_never_appended(self):
        for header, length in (("bytes 1-2/5", 2), ("bytes 3-4/5", 1), ("bytes 3-4/4", 2), (None, 2)):
            with self.subTest(header=header):
                with self.assertRaises(tp.StoppedEarly):
                    self.fetch([Reply(b"de", header, length)])
                self.assertEqual(self.part.read_bytes(), b"abc")
                self.assertFalse(self.path.exists())

    def test_rejected_stale_offset_restarts_once(self):
        error = tp.urllib.error.HTTPError("fixture", 416, "Range", {}, None)
        self.fetch([error, Reply(b"ok", length=2, status=200)])
        self.assertEqual(self.path.read_bytes(), b"ok")
        self.assertIsNone(self.response.call_args_list[-1].args[2])

    def test_rejected_restart_retains_the_old_bytes(self):
        def failure():
            return tp.urllib.error.HTTPError("fixture", 416, "Range", {}, None)
        with self.assertRaises(tp.urllib.error.HTTPError):
            self.fetch([failure(), failure()])
        self.assertEqual(self.part.read_bytes(), b"abc")
        self.assertEqual(self.response.call_count, 2)

    def test_204_is_not_a_download(self):
        with self.assertRaises(tp.StoppedEarly):
            self.fetch([Reply(b"", status=204)])
        self.assertEqual(self.part.read_bytes(), b"abc")

    def test_a_server_restart_replaces_the_old_part(self):
        self.fetch([Reply(b"xyz", length=3, status=200)])
        self.assertEqual(self.path.read_bytes(), b"xyz")

    def test_overrun_is_discarded_without_losing_the_previous_part(self):
        with self.assertRaises(tp.StoppedEarly):
            self.fetch([Reply(b"def", "bytes 3-4/5")])
        self.assertEqual(self.part.read_bytes(), b"abc")
        self.assertFalse(self.path.exists())


if __name__ == "__main__":
    unittest.main()
