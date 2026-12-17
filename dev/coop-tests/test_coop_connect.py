"""(2026-11-30, the user: co-op friends got "URL errors" connecting to each other; "how can we fix this for future
players") Plain reasons for a failed connection, the host's self-check when hosting starts, and the game loader's
firewall rule. No database or network needed.
    python dev/coop-tests/test_coop_connect.py"""
import os
import socket
import sys
import unittest
import urllib.error
from unittest import mock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")))
import launcher_coop as co  # noqa: E402


def U(reason):
    return urllib.error.URLError(reason)


class WhyUnreachable(unittest.TestCase):
    def test_tailscale_off_on_this_pc(self):
        text = co.why_unreachable("100.80.1.2", U(socket.timeout("timed out")), tailscale="", mine=[])
        self.assertIn("Tailscale is not running on this PC", text)

    def test_home_network_invite_from_elsewhere(self):
        text = co.why_unreachable("192.168.1.20", U(socket.timeout("timed out")), tailscale="", mine=["10.0.0.5"])
        self.assertIn("home network", text)
        self.assertIn("Over the internet with Tailscale", text)

    def test_refused_means_not_hosting(self):
        text = co.why_unreachable("100.80.1.2", U(ConnectionRefusedError(10061, "refused")), tailscale="100.70.0.9")
        self.assertIn("not taking visitors", text)

    def test_timeout_over_tailscale_lists_the_checks(self):
        text = co.why_unreachable("100.80.1.2", U(socket.timeout("timed out")), tailscale="100.70.0.9")
        for part in ("hosting on", "shared with you", "administrator"):
            self.assertIn(part, text)

    def test_same_home_network_timeout(self):
        text = co.why_unreachable("192.168.1.20", U(socket.timeout("timed out")), mine=["192.168.1.7"])
        self.assertIn("No answer", text)

    def test_never_just_urlerror(self):
        text = co.why_unreachable("example.org", U(OSError("odd")), tailscale="", mine=[])
        self.assertNotEqual(text.strip().endswith("(URLError)."), True)

    def test_call_uses_the_plain_reason(self):
        def post(*_a):
            raise U(ConnectionRefusedError(10061, "refused"))
        where = {"address": "100.80.1.2", "port": 54100}
        with mock.patch.object(co, "tailscale_address", lambda: "100.70.0.9"):
            with self.assertRaises(co.Unreachable) as caught:
                co.call(where, "invite", b"k" * 16, {"op": "hello"}, post=post)
        self.assertIn("not taking visitors", str(caught.exception))


def status(state="running", me="100.70.0.9", peers=None):
    return {"state": state, "self": me, "name": "hpc", "peers": peers or {}}


class TailscaleReach(unittest.TestCase):
    """(2026-11-30) a visitor is told which Tailscale step is missing before anything times out"""

    def test_not_a_tailscale_invite(self):
        self.assertIsNone(co.tailscale_reach("192.168.1.20", status("missing")))

    def test_states(self):
        self.assertIn("not installed", co.tailscale_reach("100.80.1.2", status("missing")))
        self.assertIn("logged out", co.tailscale_reach("100.80.1.2", status("login")))
        self.assertIn("switched off", co.tailscale_reach("100.80.1.2", status("off")))
        self.assertIsNone(co.tailscale_reach("100.80.1.2", status("unknown")))     # cannot tell: try anyway

    def test_not_shared_yet(self):
        text = co.tailscale_reach("100.80.1.2", status(peers={"100.99.0.1": {"name": "other", "online": True}}))
        self.assertIn("not in your Tailscale yet", text)
        self.assertIn("SHARE MY PC", text)

    def test_offline_and_fine(self):
        peers = {"100.80.1.2": {"name": "her-pc", "online": False}}
        self.assertIn("offline", co.tailscale_reach("100.80.1.2", status(peers=peers)))
        peers["100.80.1.2"]["online"] = True
        self.assertIsNone(co.tailscale_reach("100.80.1.2", status(peers=peers)))

    def test_own_address(self):
        self.assertIn("own address", co.tailscale_reach("100.70.0.9", status()))
        # (2026-12-16) hosting with a port on the router: the address the internet sees, and what to forward
        self.assertEqual(co.public_address(lambda url: b"203.0.113.9\n" if "ipify" in url else b""), "")         # (not a global one)
        self.assertEqual(co.public_address(lambda url: b"93.184.216.34\n"), "93.184.216.34")
        self.assertEqual(co.public_address(lambda url: (_ for _ in ()).throw(OSError("offline"))), "")
        self.assertFalse(co.share_link_ok("https://evil.com\\.tailscale.com/x"))        # (a browser reads \\ as /)
        self.assertFalse(co.share_link_ok("https://login.tailscale.com/admin/%2e%2e/x"))
        self.assertTrue(co.share_link_ok("https://login.tailscale.com/admin/invite/AbC123"))
        for bad in ("1.2", "1.2.x", "300.1.1.1", "8.8.8.8.8", "192.168.1.5", "100.101.102.103", ""):
            self.assertFalse(co.internet_address_ok(bad), bad)
        self.assertTrue(co.internet_address_ok("93.184.216.34"))
        one = co.make_invite("100.101.102.103", 54100, "ab" * 16, "W", share="https://login.tailscale.com/admin/invite/A1")
        self.assertTrue(co.same_world_code(one, co.make_invite("100.101.102.103", 54100, "ab" * 16, "W")))
        self.assertFalse(co.same_world_code(one, co.make_invite("100.101.102.103", 54100, "cd" * 16, "W")))
        self.assertFalse(co.same_world_code("", one))
        forwarded = co.ports_to_forward(54100)
        self.assertIn(("UDP", 54230, "the game world"), forwarded)
        self.assertIn(("TCP", 54100, "the launcher's co-op door"), forwarded)
        self.assertEqual([(proto, number) for proto, number, _what in forwarded],
                         [("TCP", 54230), ("TCP", 54231), ("TCP", 54001), ("TCP", 54002), ("TCP", 51220), ("TCP", 54100),
                          ("TCP", 51240), ("UDP", 54230)])
        self.assertEqual({p for _w, p in co.GAME_PORTS}, {n for proto, n, _w in forwarded if proto == "TCP"} - {54100})
        # (2026-12-16) a share link in the code: the visitor is told to open it, and the launcher offers it
        link = "https://login.tailscale.com/admin/invite/AbCd1234"
        self.assertIn("has their share link", co.tailscale_reach("100.80.1.2", status(), share=link))
        self.assertTrue(co.tailscale_unshared("100.80.1.2", status()))
        self.assertFalse(co.tailscale_unshared("100.80.1.2", status("missing")))
        self.assertFalse(co.tailscale_unshared("192.168.1.20", status()))

    def test_status_parsing(self):
        import json
        sample = {"BackendState": "Running", "Self": {"HostName": "hpc", "TailscaleIPs": ["100.124.185.76", "fd7a::1"]},
                  "Peer": {"k1": {"HostName": "her-pc", "TailscaleIPs": ["100.80.1.2"], "Online": True},
                           "k2": {"DNSName": "laptop.tail1234.ts.net.", "TailscaleIPs": ["100.81.0.3"], "Online": False}}}
        run = lambda *a, **k: type("R", (), {"stdout": json.dumps(sample)})()
        with mock.patch.object(co, "tailscale_program", lambda: "tailscale"):
            st = co.tailscale_status(run=run)
        self.assertEqual((st["state"], st["self"], st["name"]), ("running", "100.124.185.76", "hpc"))
        self.assertEqual(st["peers"]["100.80.1.2"], {"name": "her-pc", "online": True})
        self.assertEqual(st["peers"]["100.81.0.3"], {"name": "laptop", "online": False})
        logged_out = lambda *a, **k: type("R", (), {"stdout": json.dumps({"BackendState": "NeedsLogin"})})()
        with mock.patch.object(co, "tailscale_program", lambda: "tailscale"):
            self.assertEqual(co.tailscale_status(run=logged_out)["state"], "login")
        with mock.patch.object(co, "tailscale_program", lambda: None):
            self.assertEqual(co.tailscale_status()["state"], "missing")


class HostSelfCheck(unittest.TestCase):
    ok = staticmethod(lambda a, timeout=0: type("S", (), {"close": lambda s: None})())

    @staticmethod
    def dead(a, timeout=0):
        raise OSError("nothing listening")

    def test_all_well(self):
        self.assertEqual(co.host_selfcheck(54100, "tailscale", "100.1.2.3", connect=self.ok, tailscale="100.1.2.3"), [])
        self.assertEqual(co.host_selfcheck(54100, "lan", "192.168.1.7", connect=self.ok), [])

    def test_not_listening_and_tailscale_logged_out(self):
        warnings = co.host_selfcheck(54100, "tailscale", "100.1.2.3", connect=self.dead, tailscale="")
        self.assertEqual(len(warnings), 2)
        self.assertIn("not answering on port 54100", warnings[0])
        self.assertIn("not logged in", warnings[1])

    def test_tailscale_address_changed(self):
        warnings = co.host_selfcheck(54100, "tailscale", "100.1.2.3", connect=self.ok, tailscale="100.9.9.9")
        self.assertIn("press START HOSTING again", warnings[0])


class LoaderFirewall(unittest.TestCase):
    def test_script(self):
        script = co.loader_firewall_script(r"C:\Ashita\bootloader\xiloader.exe")
        self.assertIn("-Program $p -Profile Any", script)
        self.assertIn(r"$p = 'C:\Ashita\bootloader\xiloader.exe'", script)
        self.assertIn("$_.Action -eq 'Block' -and $_.Direction -eq 'Inbound'", script)
        self.assertIn("O''Brien", co.loader_firewall_script(r"C:\O'Brien\xiloader.exe"))

    def test_open(self):
        calls = []

        def fake(cmd, **kw):
            calls.append(cmd)
            return type("R", (), {"returncode": 0, "stdout": "1\n", "stderr": ""})()
        with mock.patch.object(co.os, "name", "nt"), mock.patch.object(co.os.path, "isfile", lambda p: True), \
                mock.patch.object(co, "NO_WINDOW", 0, create=True):
            ok, text = co.loader_firewall_open(r"C:\Ashita", run=fake)
        self.assertTrue(ok, text)
        self.assertEqual(calls[0][0], "powershell")
        with mock.patch.object(co.os, "name", "nt"), mock.patch.object(co.os.path, "isfile", lambda p: False):
            ok, text = co.loader_firewall_open(r"C:\Ashita", run=fake)
        self.assertFalse(ok)
        self.assertIn("both networks", text)


if __name__ == "__main__":
    unittest.main()
