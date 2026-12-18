"""The game server a new install downloads is the newest FULL release, never a test build (2026-12-17: thirdparty.json
had "prereleases": true on the server since November, when every release was a pre-release. With v0.4.30 out as a test
build, every new install, reinstall and repair got the v0.4.30 server next to the v0.4.29 launcher and game files:
"No abilities available", squad mates without job abilities, and the Add-ons page saying a newer server was out).
Test builds of the server reach testers only through Check for updates, which moves launcher and server together.
python dev/launcher-tests/test_server_full_release.py"""
import json
import os
import shutil
import sys
import tempfile
import unittest

KIT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, KIT)
import launcher_thirdparty as tp  # noqa: E402

NAMES = {"windows": "xi-forever-offline-server-%s-win64.zip", "linux": "xi-forever-offline-server-%s-linux-x64.tar.gz"}


def release(tag, test):
    files = [{"name": name % tag, "browser_download_url": f"https://dl/{tag}/{system}", "size": 5}
             for system, name in NAMES.items()]
    for sums in ("SHA256SUMS.txt", "SHA256SUMS-linux.txt"):
        files.append({"name": sums, "browser_download_url": f"https://dl/{tag}/sums", "size": 1})
    return {"tag_name": tag, "prerelease": test, "draft": False, "assets": files}


FULL, TEST = release("v0.4.29", False), release("v0.4.30", True)


class Web:
    """GitHub with a full release and a newer test build."""

    def __init__(self):
        self.asked = []

    def __call__(self, url, timeout=60):
        self.asked.append(url)
        if url.endswith("/releases/latest"):
            return json.dumps(FULL).encode()
        if "/releases?per_page=" in url:
            return json.dumps([TEST, FULL]).encode()
        if url.endswith("/sums"):
            tag = url.split("/")[-2]
            return "".join("ab" * 32 + "  " + name % tag + "\n" for name in NAMES.values()).encode()
        raise AssertionError("not expected: " + url)


class ServerItem(unittest.TestCase):
    def setUp(self):
        self.kit = tempfile.mkdtemp()
        shutil.copy(os.path.join(KIT, "thirdparty.json"), self.kit)

    def tearDown(self):
        shutil.rmtree(self.kit, ignore_errors=True)

    def server(self, platform, test_builds):
        return next(i for i in tp.load_manifest(self.kit, platform, test_builds) if i["id"] == "server")

    def test_the_manifest_asks_for_no_test_builds(self):
        with open(os.path.join(KIT, "thirdparty.json"), encoding="utf-8-sig") as handle:
            item = next(i for i in json.load(handle)["items"] if i["id"] == "server")
        self.assertNotIn("prereleases", item["source"])
        self.assertEqual(item["source"]["tag"], "latest")
        self.assertNotEqual(item.get("channel"), "beta")

    def test_a_new_install_gets_the_full_release(self):
        for platform in ("windows", "linux"):
            for test_builds in (False, True):
                web = Web()
                found = tp.resolve(self.server(platform, test_builds), fetch=web)
                self.assertEqual(found["version"], "v0.4.29", (platform, test_builds))
                self.assertEqual(found["url"], "https://dl/v0.4.29/" + platform)
                self.assertFalse([u for u in web.asked if "per_page" in u], web.asked)

    def test_the_addons_page_offers_no_test_server(self):
        for platform in ("windows", "linux"):
            web = Web()
            self.assertEqual(tp.latest_version(self.server(platform, False), fetch=web), "v0.4.29")
            self.assertFalse([u for u in web.asked if "per_page" in u], web.asked)


if __name__ == "__main__":
    unittest.main()
