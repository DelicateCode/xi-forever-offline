"""Who holds a game server's busy port, for launcher.log (launcher_ports, 2026-12-18). Saved outputs only: nothing
here runs netstat, tasklist or lsof, or reads this computer's /proc.
python dev/launcher-tests/test_ports.py"""
import os
import shutil
import sys
import unittest

KIT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, KIT)
import launcher_ports as P  # noqa: E402

TMP = os.path.join(KIT, "tmp", "test_ports")       # the kit's own git-ignored tmp folder, never the system's

DECK_ERROR = ("xi_profile stopped unexpectedly.\n\nLast lines of its log:\n"
              "[12/18/26 08:52:34:922][profile][critical] The profile-server could not start: bind: Address already in use (run:344)")

# /proc/net/tcp: 127.0.0.1:51240 -> 127.0.0.1:3306 ESTABLISHED (inode 4242), 0.0.0.0:51220 TIME_WAIT (inode 0),
# and a line for another port
PROC_TCP = """  sl  local_address rem_address   st tx_queue rx_queue tr tm->when retrnsmt   uid  timeout inode
   0: 0100007F:C828 0100007F:0CEA 01 00000000:00000000 00:00000000 00000000  1000        0 4242 1 0000000000000000 20 4 30 10 -1
   1: 00000000:C814 0100007F:D2F1 06 00000000:00000000 03:00000F9C 00000000     0        0 0 3 0000000000000000
   2: 0100007F:0CEA 0100007F:C828 01 00000000:00000000 00:00000000 00000000   999        0 5151 1 0000000000000000 20 4 30 10 -1
"""
PROC_TCP6 = """  sl  local_address                         remote_address                        st tx_queue rx_queue tr tm->when retrnsmt   uid  timeout inode
   0: 00000000000000000000000001000000:C828 00000000000000000000000001000000:01BB 01 00000000:00000000 00:00000000 00000000  1000        0 777 1 0000000000000000 20 4 30 10 -1
"""

NETSTAT = """
Active Connections

  Proto  Local Address          Foreign Address        State           PID
  TCP    0.0.0.0:135            0.0.0.0:0              LISTENING       1100
  TCP    127.0.0.1:51240        127.0.0.1:3306         ESTABLISHED     6120
  TCP    127.0.0.1:3306         127.0.0.1:51240        ESTABLISHED     5004
  TCP    127.0.0.1:51220        127.0.0.1:443          TIME_WAIT       0
  TCP    [::]:51220             [::]:0                 LISTENING       7000
"""
NETSTAT_UDP = """
  Proto  Local Address          Foreign Address        State           PID
  UDP    0.0.0.0:54230          *:*                                    8000
"""
TASKLIST = '"mysqld.exe","6120","Console","1","210,112 K"\r\n'

LSOF = """COMMAND   PID  USER   FD   TYPE             DEVICE SIZE/OFF NODE NAME
Python  4321  meli   12u  IPv4 0x1234567890abcdef      0t0  TCP 127.0.0.1:51240->127.0.0.1:3306 (ESTABLISHED)
"""


class Reading(unittest.TestCase):
    def test_failed_server_only_for_a_busy_port(self):
        self.assertEqual(P.failed_server(DECK_ERROR), "xi_profile")
        self.assertEqual(P.failed_server("xi_map stopped unexpectedly.\n\nbind: Only one usage of each socket address "
                                         "(protocol/network address/port) is normally permitted."), "xi_map")
        self.assertIsNone(P.failed_server("xi_map stopped unexpectedly.\n\nSegmentation fault"))
        self.assertIsNone(P.failed_server("Missing C:\\x\\xi_map.exe - did the build finish?"))

    def test_hex_addresses(self):
        self.assertEqual(P._hex_address("0100007F:C828"), ("127.0.0.1", 51240))
        self.assertEqual(P._hex_address("00000000000000000000000001000000:C828"),
                         ("[0000:0000:0000:0000:0000:0000:0000:0001]", 51240))
        self.assertEqual(P._hex_address("0000000000000000FFFF00000100007F:C834"), ("127.0.0.1", 51252))

    def test_proc_net_rows(self):
        rows = P.parse_proc_net(PROC_TCP, "TCP", 51240)
        self.assertEqual(len(rows), 1)                       # (3306's own side of the connection is not on 51240)
        self.assertEqual(rows[0]["local"], "127.0.0.1:51240")
        self.assertEqual(rows[0]["remote"], "127.0.0.1:3306")
        self.assertEqual(rows[0]["state"], "ESTABLISHED")
        self.assertEqual((rows[0]["uid"], rows[0]["inode"]), (1000, "4242"))
        waiting = P.parse_proc_net(PROC_TCP, "TCP", 51220)
        self.assertEqual((waiting[0]["state"], waiting[0]["inode"]), ("TIME_WAIT", "0"))
        self.assertEqual(len(P.parse_proc_net(PROC_TCP6, "TCP", 51240)), 1)

    def test_netstat_and_tasklist(self):
        rows = P.parse_netstat(NETSTAT, "TCP", 51240)
        self.assertEqual([(r["local"], r["remote"], r["state"], r["pid"]) for r in rows],
                         [("127.0.0.1:51240", "127.0.0.1:3306", "ESTABLISHED", 6120)])
        self.assertEqual(len(P.parse_netstat(NETSTAT, "TCP", 51220)), 2)
        udp = P.parse_netstat(NETSTAT_UDP, "UDP", 54230)
        self.assertEqual((udp[0]["pid"], udp[0]["state"]), (8000, ""))
        self.assertEqual(P.parse_tasklist(TASKLIST), "mysqld.exe")
        self.assertIsNone(P.parse_tasklist("INFO: No tasks are running which match the specified criteria.\r\n"))

    def test_windows_names_the_program(self):
        asked = []

        def run(cmd):
            asked.append(cmd[0])
            if cmd[0] == "tasklist":
                return TASKLIST
            return NETSTAT if cmd[-1] == "TCP" else ""
        rows = P.holders_windows("TCP", 51240, run=run)
        self.assertEqual(P.describe(rows[0]), "mysqld.exe (PID 6120): 127.0.0.1:51240 -> 127.0.0.1:3306 (ESTABLISHED)")
        self.assertEqual(asked.count("tasklist"), 1)
        closed = P.holders_windows("TCP", 51220, run=run)
        self.assertTrue(any("just closed" in P.describe(r) for r in closed))

    def test_lsof(self):
        rows = P.parse_lsof(LSOF)
        self.assertEqual(P.describe(rows[0]), "Python (PID 4321): 127.0.0.1:51240 -> 127.0.0.1:3306 (ESTABLISHED)")


class Report(unittest.TestCase):
    def setUp(self):
        shutil.rmtree(TMP, ignore_errors=True)
        os.makedirs(os.path.join(TMP, "settings"))

    def tearDown(self):
        shutil.rmtree(TMP, ignore_errors=True)

    def test_the_deck_report(self):
        def find(proto, port):
            if port == 51240:
                return [{"local": "127.0.0.1:51240", "remote": "127.0.0.1:3306", "state": "ESTABLISHED",
                         "pid": 6120, "program": "xi_world"}]
            return []
        lines = P.busy_report(DECK_ERROR, TMP, find=find)
        self.assertEqual(lines, [
            "Ports of xi_profile (it could not open one of them):",
            "  TCP 51220 (profile): free now (what held it has let it go)",
            "  TCP 51240 (chat (IRC)): held by",
            "    xi_world (PID 6120): 127.0.0.1:51240 -> 127.0.0.1:3306 (ESTABLISHED)"])

    def test_nothing_for_other_errors(self):
        self.assertEqual(P.busy_report("xi_map stopped unexpectedly.\n\nlua error", TMP, find=lambda *a: 1 / 0), [])

    def test_a_failing_look_is_one_line(self):
        def find(proto, port):
            raise OSError("netstat is missing")
        lines = P.busy_report(DECK_ERROR, TMP, find=find)
        self.assertIn("could not be looked at (OSError: netstat is missing)", lines[1])

    def test_ports_the_settings_moved(self):
        with open(os.path.join(TMP, "settings", "network.lua"), "w") as f:
            f.write("xi.settings.network = {\n    PROFILE_PORT = 51300, -- moved\n    -- SEARCH_PORT = 1,\n}\n")
        ports = P.server_ports(TMP)
        self.assertIn(("TCP", 51300, "profile"), ports["xi_profile"])
        self.assertNotIn(("TCP", 51220, "profile"), ports["xi_profile"])
        self.assertIn(("TCP", 51240, "chat (IRC)"), ports["xi_profile"])
        self.assertEqual(ports["xi_search"], [("TCP", 54002, "search")])

    def test_linux_owner_from_fake_proc(self):
        """A /proc of its own: net/tcp, and process 77's socket. readlink is the fake's (no symlinks needed)."""
        proc = os.path.join(TMP, "proc")
        os.makedirs(os.path.join(proc, "net"))
        os.makedirs(os.path.join(proc, "77", "fd"))
        with open(os.path.join(proc, "net", "tcp"), "w") as f:
            f.write(PROC_TCP)
        with open(os.path.join(proc, "77", "comm"), "w") as f:
            f.write("xi_world\n")
        open(os.path.join(proc, "77", "fd", "5"), "w").close()
        real = os.readlink
        os.readlink = lambda path: "socket:[4242]" if path.endswith(os.path.join("77", "fd", "5")) else real(path)
        try:
            rows = P.holders_linux("TCP", 51240, proc=proc)
        finally:
            os.readlink = real
        self.assertEqual(P.describe(rows[0]), "xi_world (PID 77): 127.0.0.1:51240 -> 127.0.0.1:3306 (ESTABLISHED)")
        closed = P.holders_linux("TCP", 51220, proc=proc)
        self.assertIn("just closed", closed[0]["program"])


NETSH_EN = "\nProtocol tcp Dynamic Port Range\n---------------------------------\nStart Port      : 49152\nNumber of Ports : 16384\n"
NETSH_DE = "\nProtokoll tcp Dynamischer Portbereich\n---------------------------------\nStartport       : 55000\nAnzahl der Ports : 10536\n"


class PortRange(unittest.TestCase):
    """(2026-12-18) Windows lends 49152-65535 to other programs' connections; PLAY offers to move it above the game's
    ports."""
    def test_reads_netsh_in_any_language(self):
        self.assertEqual(P.parse_dynamicport(NETSH_EN), (49152, 16384))
        self.assertEqual(P.parse_dynamicport(NETSH_DE), (55000, 10536))
        self.assertIsNone(P.parse_dynamicport("The requested operation requires elevation."))

    def test_default_range_covers_the_game_ports(self):
        lent = P.lent_game_ports(run=lambda cmd: NETSH_EN)
        self.assertEqual(len(lent), 4)                         # ipv4/ipv6, tcp/udp
        tcp = [x for x in lent if x[1] == "tcp"][0]
        self.assertEqual(tcp[4], [51220, 51240, 54001, 54002, 54003, 54230, 54231])
        self.assertEqual([x for x in lent if x[1] == "udp"][0][4], [54230])

    def test_moved_range_is_fine(self):
        self.assertEqual(P.lent_game_ports(run=lambda cmd: NETSH_DE), [])
        self.assertGreater(P.SAFE_START, max(port for _, port in P.game_ports()))
        self.assertEqual(P.SAFE_START + P.SAFE_COUNT - 1, 65535)

    def test_apply_runs_every_line_then_looks_again(self):
        state = {"text": NETSH_EN}
        ran = []

        def elevate(lines):
            ran.extend(lines)
            state["text"] = NETSH_DE
        self.assertTrue(P.apply_range_fix(run=lambda cmd: state["text"], elevate=elevate))
        self.assertEqual(len(ran), 4)
        self.assertTrue(all("start=55000 num=10536" in line for line in ran))
        self.assertFalse(P.apply_range_fix(run=lambda cmd: NETSH_EN, elevate=lambda lines: None))   # refused

    def test_box_names_the_program_not_our_servers(self):
        text = ("xi_connect stopped unexpectedly.\n\nbind: An attempt was made to access a socket in a way forbidden "
                "by its access permissions.")
        rows = {54001: [{"local": "192.168.1.5:54001", "remote": "160.79.104.10:443", "state": "ESTABLISHED",
                         "pid": 30548, "program": "claude.exe"}],
                54230: [{"local": "0.0.0.0:54230", "remote": "*:*", "state": "", "pid": 900, "program": "xi_map.exe"}]}
        hint = P.box_hint(text, find=lambda proto, port: rows.get(port, []))
        self.assertIn("Port 54001 (lobby view) is held by claude.exe (PID 30548)", hint)
        self.assertNotIn("xi_map", hint)
        self.assertEqual(P.box_hint("xi_map stopped unexpectedly.\n\nSegmentation fault"), "")


if __name__ == "__main__":
    unittest.main()
