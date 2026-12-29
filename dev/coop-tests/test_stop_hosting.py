"""Regression for Stop hosting -> Turn co-op off before the next PLAY. No Tk or live worlds."""
import ast
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import launcher_coop as co


def before_servers(tab):
    # The launcher's actual preflight, without constructing a Tk window or reading any user configuration.
    source = ROOT / "launcher_coop_gui.py"
    tree = ast.parse(source.read_text(encoding="utf-8"))
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "CoopTab")
    method = next(n for n in cls.body if getattr(n, "name", "") == "before_servers")
    scope = {"co": co}
    exec(compile(ast.Module(body=[method], type_ignores=[]), str(source), "exec"), scope)
    return scope["before_servers"](tab, lambda _: None)


class StopHosting(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.kit = Path(folder.name)
        self.db = self.kit / "synthetic.sqlite"
        self.address = "192.0.2.25"
        con = sqlite3.connect(self.db)
        con.execute("CREATE TABLE zone_settings (zoneid INTEGER PRIMARY KEY, zoneip TEXT)")
        con.executemany("INSERT INTO zone_settings VALUES (?,?)", [(249, self.address), (250, self.address)])
        con.commit()
        con.close()
        st = co.load_settings(self.kit)
        st.update(enabled=False, hosting=False, zoneip_set=self.address, address=self.address)
        co.save_settings(self.kit, st)
        self.tab = SimpleNamespace(kit=self.kit, cfg={}, settings=co.load_settings(self.kit))
        replacement = patch.object(co.pp, "connect", side_effect=lambda _: sqlite3.connect(self.db))
        self.connect = replacement.start()
        self.addCleanup(replacement.stop)

    def test_disabled_restores_recorded_route_and_clears_marker_once(self):
        self.assertFalse(before_servers(self.tab))
        self.assertEqual(co.zone_address({}), "127.0.0.1")
        self.assertEqual(co.load_settings(self.kit)["zoneip_set"], "")
        self.connect.reset_mock()
        self.assertFalse(before_servers(self.tab))
        self.connect.assert_not_called()

    def test_disabled_without_marker_never_queries_database(self):
        self.tab.settings["zoneip_set"] = ""
        self.assertFalse(before_servers(self.tab))
        self.connect.assert_not_called()

    def test_changed_or_mixed_routes_are_preserved(self):
        for where in ("", " WHERE zoneid = 249"):
            with self.subTest(where=where):
                self.tab.settings["zoneip_set"] = self.address
                con = sqlite3.connect(self.db)
                try:
                    con.execute("UPDATE zone_settings SET zoneip = ?", (self.address,))
                    con.execute("UPDATE zone_settings SET zoneip = '198.51.100.6'" + where)
                    con.commit()
                    old = con.execute("SELECT * FROM zone_settings").fetchall()
                    self.assertFalse(before_servers(self.tab))
                    self.assertEqual(con.execute("SELECT * FROM zone_settings").fetchall(), old)
                finally:
                    con.close()

    def test_write_failure_leaves_marker_for_retry(self):
        with patch.object(co, "set_zone_address", side_effect=OSError("synthetic failure")):
            with self.assertRaises(OSError):
                before_servers(self.tab)
        self.assertEqual(co.load_settings(self.kit)["zoneip_set"], self.address)
        self.assertFalse(before_servers(self.tab))
        self.assertEqual(co.zone_address({}), "127.0.0.1")

    def test_interrupted_change_recovers_the_committed_address_even_after_disabling(self):
        for committed in (False, True):
            with self.subTest(committed=committed):
                co.set_zone_address({}, self.address)
                self.tab.settings.update(zoneip_set=self.address, zoneip_pending="", enabled=True, hosting=True,
                                         mode="direct", address="192.0.2.26")
                change = co.set_zone_address

                def interrupt(*args):
                    if committed:
                        change(*args)
                    raise OSError("interrupted")

                with patch.object(co, "set_zone_address", side_effect=interrupt):
                    with self.assertRaises(OSError):
                        before_servers(self.tab)
                self.tab.settings = co.load_settings(self.kit)
                self.assertEqual(self.tab.settings["zoneip_pending"], "192.0.2.26")
                self.tab.settings.update(enabled=False, hosting=False)
                self.assertFalse(before_servers(self.tab))
                self.assertEqual(co.zone_address({}), "127.0.0.1")
                self.assertEqual(co.load_settings(self.kit)["zoneip_pending"], "")

    def test_launcher_halts_when_a_recorded_route_cannot_be_checked(self):
        source = ROOT / "launcher_gui.pyw"
        tree = ast.parse(source.read_text(encoding="utf-8"))
        launch = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "launch"
                      and any(isinstance(k, ast.Attribute) and k.attr == "before_servers" for k in ast.walk(n)))
        check = next(n for n in launch.body if isinstance(n, ast.If)
                     and any(isinstance(k, ast.Attribute) and k.attr == "before_servers" for k in ast.walk(n)))

        def fail(say):
            raise OSError("blocked")

        self.tab.before_servers = fail
        app = SimpleNamespace(coop_tab=self.tab, say=lambda msg: None)
        code = compile(ast.Module(body=[check], type_ignores=[]), str(source), "exec")
        with self.assertRaisesRegex(RuntimeError, "hosting address"):
            exec(code, {"self": app})
        self.tab.settings.update(zoneip_set="", zoneip_pending="")
        exec(code, {"self": app})

    def start_without_tab(self):
        source = ROOT / "launcher_gui.pyw"
        tree = ast.parse(source.read_text(encoding="utf-8"))
        launch = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "launch"
                      and any(isinstance(k, ast.Attribute) and k.attr == "before_servers" for k in ast.walk(n)))
        check = next(n for n in launch.body if isinstance(n, ast.If)
                     and any(isinstance(k, ast.Attribute) and k.attr == "before_servers" for k in ast.walk(n)))
        app = SimpleNamespace(coop_tab=None, say=lambda _: None)
        code = compile(ast.Module(body=[check], type_ignores=[]), str(source), "exec")
        exec(code, {"self": app, "cfg": self.tab.cfg, "os": os, "HERE": self.kit})

    def test_disabled_coop_without_tab_restores_private_route_and_lua(self):
        self.tab.cfg["server_dir"] = str(self.kit)
        folder = self.kit / "modules" / "custom" / "lua"
        folder.mkdir(parents=True)
        self.start_without_tab()
        self.assertEqual(co.zone_address({}), "127.0.0.1")
        self.assertFalse(co.load_settings(self.kit)["zoneip_set"])
        self.assertIn("hosting = false", (folder / "coop_config.lua").read_text())
        self.connect.reset_mock()
        self.start_without_tab()
        self.connect.assert_not_called()

    def test_missing_tab_fails_safely_if_an_interrupted_move_cannot_be_reset(self):
        self.tab.settings.update(zoneip_set="", zoneip_pending=self.address)
        co.save_settings(self.kit, self.tab.settings)
        with patch.object(co, "set_zone_address", side_effect=OSError("blocked")):
            with self.assertRaisesRegex(RuntimeError, "private zone address"):
                self.start_without_tab()
        self.assertEqual(co.load_settings(self.kit)["zoneip_pending"], self.address)
        self.assertEqual(co.zone_address({}), self.address)

    def test_missing_tab_does_not_open_an_unattended_host(self):
        self.tab.settings.update(enabled=True, hosting=True)
        co.save_settings(self.kit, self.tab.settings)
        with self.assertRaisesRegex(RuntimeError, "Co-op page"):
            self.start_without_tab()
        self.connect.assert_not_called()

    def test_missing_tab_leaves_unrelated_manual_routes_alone(self):
        self.sql("UPDATE zone_settings SET zoneip = '198.51.100.7'")
        self.start_without_tab()
        self.assertEqual(co.zone_address({}), "198.51.100.7")

    def test_dedicated_start_stops_on_recorded_or_requested_route_failure(self):
        source = ROOT / "launcher_world.py"
        tree = ast.parse(source.read_text(encoding="utf-8"))
        start = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "start"
                     and any(isinstance(k, ast.Attribute) and k.attr == "prepare_world" for k in ast.walk(n)))
        check = next(n for n in start.body if isinstance(n, ast.Try)
                     and any(isinstance(k, ast.Attribute) and k.attr == "prepare_world" for k in ast.walk(n)))
        code = compile(ast.Module(body=[check], type_ignores=[]), str(source), "exec")
        self.tab.is_local = lambda: None
        self.tab.say = lambda _: None
        scope = {"self": self.tab, "WorldError": RuntimeError, "co": co}
        with patch.object(co, "prepare_world", side_effect=OSError("blocked")):
            for flags in ({"zoneip_set": self.address}, {"zoneip_pending": self.address},
                          {"enabled": True, "hosting": True, "address": self.address}):
                self.tab.settings = flags
                with self.assertRaisesRegex(RuntimeError, "hosting address"):
                    exec(code, scope)
            self.tab.settings = {}
            exec(code, scope)
            self.assertFalse(self.tab.hosting)

    def test_config_write_failure_preserves_marker_until_private_retry_succeeds(self):
        self.tab.cfg["server_dir"] = str(self.kit)
        with self.assertRaisesRegex(co.CoopError, "coop_config"):
            before_servers(self.tab)
        self.assertEqual(co.zone_address({}), "127.0.0.1")
        self.assertEqual(co.load_settings(self.kit)["zoneip_set"], self.address)
        folder = self.kit / "modules" / "custom" / "lua"
        folder.mkdir(parents=True)
        self.tab.settings = co.load_settings(self.kit)
        self.assertFalse(before_servers(self.tab))
        self.assertIn("hosting = false", (folder / "coop_config.lua").read_text(encoding="utf-8"))
        self.assertFalse(co.load_settings(self.kit)["zoneip_set"])

    def test_unwritable_marker_never_changes_the_route(self):
        self.tab.settings.update(enabled=True, hosting=True, mode="direct", address="192.0.2.26")
        with patch.object(co, "save_settings", side_effect=OSError("read only")):
            with self.assertRaises(OSError):
                before_servers(self.tab)
        self.assertEqual(co.zone_address({}), self.address)
        self.assertFalse(self.tab.settings.get("zoneip_pending"))

    def test_invalid_launch_route_never_replaces_home_or_host(self):
        for address in ("192.0.2.999", "0.0.0.0", "239.1.1.1", "255.255.255.255"):
            with self.subTest(address=address), self.assertRaises(co.CoopError):
                co.set_zone_address({}, address)
        self.connect.assert_not_called()
        self.assertEqual(co.zone_address({}), self.address)
        self.assertFalse(before_servers(self.tab))
        self.assertEqual(co.zone_address({}), "127.0.0.1")

    def test_hosting_enabled_still_uses_host_address(self):
        self.tab.settings.update(enabled=True, hosting=True, address="192.0.2.26")
        with patch.object(co, "is_local_address", return_value=True):
            self.assertTrue(before_servers(self.tab))
        self.assertEqual(co.zone_address({}), "192.0.2.26")

    def sql(self, query, args=()):
        conn = sqlite3.connect(self.db)
        try:
            rows = conn.execute(query, args).fetchall()
            conn.commit()
            return rows
        finally:
            conn.close()

    def test_one_ignored_reset_rolls_back_all_rows_and_keeps_marker_for_retry(self):
        self.sql("CREATE TRIGGER held BEFORE UPDATE ON zone_settings WHEN OLD.zoneid = 250 "
                 "BEGIN SELECT RAISE(IGNORE); END")
        with self.assertRaises(co.CoopError):
            before_servers(self.tab)
        self.assertEqual(co.zone_address({}), self.address)
        self.tab.settings = co.load_settings(self.kit)
        self.assertEqual(self.tab.settings["zoneip_set"], self.address)
        self.sql("DROP TRIGGER held")
        self.assertFalse(before_servers(self.tab))
        self.assertEqual(co.zone_address({}), "127.0.0.1")
        self.assertFalse(co.load_settings(self.kit)["zoneip_set"])

    def test_ignored_host_change_never_confirms_an_unwritten_address(self):
        self.tab.settings.update(enabled=True, hosting=True, mode="direct", address="192.0.2.26")
        self.sql("CREATE TRIGGER held BEFORE UPDATE ON zone_settings BEGIN SELECT RAISE(IGNORE); END")
        with self.assertRaises(co.CoopError):
            before_servers(self.tab)
        saved = co.load_settings(self.kit)
        self.assertEqual((saved["zoneip_set"], saved["zoneip_pending"]), (self.address, "192.0.2.26"))
        self.assertEqual(co.zone_address({}), self.address)

    def test_manual_edit_between_read_and_reset_is_preserved(self):
        def concurrent_change(_):
            if self.connect.call_count == 2:
                self.sql("UPDATE zone_settings SET zoneip = '198.51.100.6' WHERE zoneid = 249")
            return sqlite3.connect(self.db)

        self.connect.side_effect = concurrent_change
        with self.assertRaises(co.CoopError):
            before_servers(self.tab)
        self.assertEqual(self.sql("SELECT zoneip FROM zone_settings ORDER BY zoneid"),
                         [("198.51.100.6",), (self.address,)])
        self.assertEqual(co.load_settings(self.kit)["zoneip_set"], self.address)

    def test_mixed_routes_are_rechecked_after_restart_without_rewriting_manual_rows(self):
        self.sql("UPDATE zone_settings SET zoneip = '198.51.100.6' WHERE zoneid = 249")
        self.assertFalse(before_servers(self.tab))
        self.assertIsNone(co.zone_address({}))
        self.tab.settings = co.load_settings(self.kit)
        self.assertEqual(self.tab.settings["zoneip_set"], self.address)
        self.sql("UPDATE zone_settings SET zoneip = ?", (self.address,))
        self.assertFalse(before_servers(self.tab))
        self.assertEqual(co.zone_address({}), "127.0.0.1")

    def test_nontransactional_partial_reset_survives_restart_then_finishes(self):
        # Autocommit keeps the first change despite rollback, like the nontransactional server table.
        self.connect.side_effect = lambda _: sqlite3.connect(self.db, isolation_level=None)
        self.sql("CREATE TRIGGER held BEFORE UPDATE ON zone_settings WHEN OLD.zoneid = 250 "
                 "BEGIN SELECT RAISE(IGNORE); END")
        with self.assertRaises(co.CoopError):
            before_servers(self.tab)
        self.assertEqual(self.sql("SELECT zoneip FROM zone_settings ORDER BY zoneid"),
                         [("127.0.0.1",), (self.address,)])
        self.sql("DROP TRIGGER held")
        self.tab.settings = co.load_settings(self.kit)
        self.assertFalse(before_servers(self.tab))
        self.assertEqual(co.zone_address({}), "127.0.0.1")
        self.assertFalse(co.load_settings(self.kit)["zoneip_set"])

    def test_disabled_zone_stays_disabled_across_host_and_reset(self):
        self.sql("INSERT INTO zone_settings VALUES (251, '')")
        self.tab.settings.update(enabled=True, hosting=True, mode="direct", address="192.0.2.26")
        self.assertTrue(before_servers(self.tab))
        self.assertEqual(co.zone_address({}), "192.0.2.26")
        self.assertEqual(self.sql("SELECT zoneip FROM zone_settings WHERE zoneid = 251"), [("",)])
        self.tab.settings.update(enabled=False, hosting=False)
        self.assertFalse(before_servers(self.tab))
        self.assertEqual(co.zone_address({}), "127.0.0.1")
        self.assertEqual(self.sql("SELECT zoneip FROM zone_settings WHERE zoneid = 251"), [("",)])


class VisitProfile(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.ashita = Path(folder.name)
        self.boot = self.ashita / "config" / "boot"
        self.boot.mkdir(parents=True)
        self.home = self.boot / "home.ini"
        self.visit = self.boot / co.VISIT_BOOT
        self.original = b"[ashita.boot]\ncommand = --server 127.0.0.1 --user fixture --pass dummy\n"
        self.home.write_bytes(self.original)
        self.host = {"address": "192.0.2.26", "login": "ds" + "ab" * 7, "ticket": "X" * 16}

    def test_hub_return_preserves_separate_home_boot(self):
        name = co.write_visit_boot(self.ashita, self.home.name, self.host)
        self.assertEqual(name, co.VISIT_BOOT)
        self.assertIn("--server 192.0.2.26", self.visit.read_text(encoding="utf-8"))
        self.visit.unlink()  # The launcher removes the one-time Hub profile after play.
        self.assertEqual(self.home.read_bytes(), self.original)

    def test_reserved_home_name_and_alias_are_never_overwritten(self):
        self.visit.write_bytes(self.original)
        for name in (co.VISIT_BOOT, co.VISIT_BOOT.upper(), "./" + co.VISIT_BOOT):
            with self.assertRaises(co.CoopError):
                co.write_visit_boot(self.ashita, name, self.host)
            self.assertEqual(self.visit.read_bytes(), self.original)

    def test_same_file_identity_is_rejected_even_under_different_names(self):
        self.visit.write_bytes(self.original)
        with patch.object(co.os.path, "samefile", return_value=True):
            with self.assertRaises(co.CoopError):
                co.write_visit_boot(self.ashita, self.home.name, self.host)
        self.assertEqual(self.visit.read_bytes(), self.original)


if __name__ == "__main__":
    unittest.main(verbosity=2)
