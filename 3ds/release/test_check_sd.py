import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from check_sd import REQUIRED, check


class PreparedDataTest(unittest.TestCase):
    def test_metadata_only(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.assertEqual(set(check(root)), set(REQUIRED))
            for path, minimum in REQUIRED.items():
                target = root / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(bytes(minimum))
            with patch.object(Path, "open", side_effect=AssertionError("No file reads or writes")):
                self.assertEqual(check(root), {})
            (root / "3ds/xinet/gear.pak").write_bytes(b"")
            (root / "3ds/xinet/compress.dat").write_bytes(bytes(2047))
            (root / "3ds/xinet/ui.pak").unlink()
            problems = check(root)
            self.assertEqual(problems["3ds/xinet/gear.pak"], "empty")
            self.assertEqual(problems["3ds/xinet/ui.pak"], "missing")
            self.assertIn("too short", problems["3ds/xinet/compress.dat"])
