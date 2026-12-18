"""Launcher and server update progress using in-memory responses and a disposable kit."""
import hashlib
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import launcher_thirdparty as tp
import launcher_update as up


class ReleaseProgress(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.kit = tmp.name
        self.events = []
        self.data = b"x" * ((1 << 20) + 19)
        self.asset = {"name": "release.zip", "browser_download_url": "file", "size": len(self.data)}
        self.release = {"assets": [self.asset, {"name": "SHA256SUMS.txt", "browser_download_url": "sums"}]}
        self.sums = (hashlib.sha256(self.data).hexdigest() + "  release.zip").encode()
        # Use the same fixture on all platforms. No actual game files or database are needed.
        self.enterContext(mock.patch.multiple(up, IS_WINDOWS=True, IS_MAC=False, KIT_ASSET=r"^release\.zip$",
                                              SERVER_ASSET=r"^release\.zip$"))
        self.open = self.enterContext(mock.patch.object(tp, "_open_url", side_effect=self.response))
        self.unpack = self.enterContext(mock.patch.object(up, "_unpack"))

    def response(self, url, *args):
        return io.BytesIO({"sums": self.sums, "file": self.data}[url])

    def track(self, received, total):
        self.events.append((received, total))

    def test_kit_reports_cumulative_bytes_before_install(self):
        self.unpack.side_effect = lambda *a, **kw: self.events.append("install")
        self.assertTrue(up.update_kit(self.kit, self.release, tp._get, log=mock.Mock(), progress=self.track))
        size = len(self.data)
        self.assertEqual(self.events, [(0, size), (1 << 20, size), (size, size), (None, None), "install"])

    def test_server_unknown_size_and_retry(self):
        del self.asset["size"]
        self.open.side_effect = [io.BytesIO(self.sums), TimeoutError(), io.BytesIO(self.data)]
        cfg = {"server_dir": self.kit}
        with mock.patch.object(up.time, "sleep"), mock.patch("launcher_trove.dump_database", side_effect=ValueError("end")):
            with self.assertRaisesRegex(ValueError, "end"):
                up.update_server(self.kit, cfg, self.release, tp._get, log=mock.Mock(), progress=self.track)
        self.assertEqual(self.events, [(0, 0), (0, 0), (1 << 20, 0), (len(self.data), 0), (None, None)])

    def test_rejected_file_never_announces_install(self):
        self.data = b"wrong file"
        with self.assertRaisesRegex(RuntimeError, "checksum"):
            up.update_kit(self.kit, self.release, tp._get, log=mock.Mock(), progress=self.track)
        self.assertNotIn((None, None), self.events)
        self.assertFalse(list(Path(self.kit).rglob("release.zip*")))
        self.unpack.assert_not_called()

    def test_failed_display_cannot_force_retry_or_prevent_install(self):
        bad = mock.Mock(side_effect=OSError("display closed"))
        self.assertTrue(up.update_kit(self.kit, self.release, tp._get, log=mock.Mock(), progress=bad))
        self.assertEqual(self.open.call_count, 2)
        self.unpack.assert_called_once()

    def test_old_callers_do_not_pass_extra_arguments(self):
        with mock.patch.object(up, "_download", wraps=up._download) as download, \
             mock.patch.object(tp, "stream_to_file", wraps=tp.stream_to_file) as stream:
            up.update_kit(self.kit, self.release, tp._get, log=mock.Mock())
        self.assertNotIn("progress", download.call_args.kwargs)
        self.assertNotIn("progress", stream.call_args.kwargs)


if __name__ == "__main__":
    unittest.main()
