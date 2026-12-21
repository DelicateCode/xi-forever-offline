"""Start the world over, made safe (2026-12-20, Discord "Server Crashing after World Reset": the launcher was closed while
the new world's tables were loading; the database stayed half made, the next PLAY ended in "Table 'xiforever.zone_settings'
doesn't exist", and none of the start-over's lines were in launcher.log).
  - a load that fails puts the world before back by itself (the kit's copy, or XITrove's restore of its backup);
  - a note in backups\\world says while the database is empty that a start-over is under way, and where the old world is;
  - PLAY stops a world without its game tables with what happened and the steps to get the old world back;
  - the launcher does not close while the world is being started over, and every line of it goes to launcher.log;
  - XITrove's history check works on such a half-made database (no server_variables), so it can be started over again."""
import gzip
import os
import sys
import tempfile
import unittest

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
sys.path.insert(0, HERE)
import launcher_world_keep as wk  # noqa: E402
import launcher_trove             # noqa: E402


class Result:
    def __init__(self, code=0, err="", out=""):
        self.returncode, self.stderr, self.stdout = code, err, out


def text_of(cmd):
    return " ".join(map(str, cmd))


class StartOver(unittest.TestCase):
    def setUp(self):
        self.kit = tempfile.mkdtemp()
        self.server = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.server, "sql"))
        for n in ("accounts.sql", "chars.sql", "zone_settings.sql", "triggers.sql"):
            open(os.path.join(self.server, "sql", n), "w").write("-- x")
        self.mdb = tempfile.mkdtemp()
        open(os.path.join(self.mdb, "xiforever-db.json"), "w").write('{"root": "R", "xi": "P"}')
        self.cfg = {"mariadb_dir": self.mdb, "db_port": 3307, "db_name": "xiforever", "db_user": "xi", "db_pass": "P"}
        self.calls, self.said, self.fail = [], [], set()
        self.mark_at_drop = None
        self.patch(launcher_trove, "require_no_history", lambda *a, **k: None)   # a world that never used XITrove

    def patch(self, module, name, value):
        old = getattr(module, name)
        setattr(module, name, value)
        self.addCleanup(setattr, module, name, old)

    def run_stub(self, cmd, **kw):
        self.calls.append(cmd)
        text = text_of(cmd)
        for part in cmd:
            if str(part).startswith("--result-file="):
                open(part.split("=", 1)[1], "w").write("REPLACE INTO accounts VALUES (1);\n-- Dump completed on now\n")
        if "DROP DATABASE" in text and self.mark_at_drop is None:
            self.mark_at_drop = wk.unfinished_start_over(self.kit)
        for word in self.fail:
            if word in text:
                return Result(1, f"ERROR 2013 (HY000): Lost connection to server during query ({word})")
        return Result()

    def backup(self, cfg, kit, kind, log, run):
        """A whole copy, as backup_now makes one (check_backup reads it before it is put back)."""
        os.makedirs(wk.backup_folder(kit), exist_ok=True)
        path = os.path.join(wk.backup_folder(kit), "db-before-erase-20261220-234900.sql.gz")
        with gzip.open(path, "wb") as out:
            out.write(b"CREATE TABLE `chars` (x int);\n-- Dump completed on 2026-12-20\n")
        return path

    def erase(self):
        return wk.erase_world(self.cfg, self.kit, self.server, log=self.said.append, run=self.run_stub, backup=self.backup)

    # ----- the kit's own copy (a world that never used XITrove) -----
    def test_note_while_empty_and_gone_when_done(self):
        copy = self.erase()
        self.assertIsNotNone(self.mark_at_drop, "the note is written before the database is emptied")
        self.assertEqual(self.mark_at_drop["copy"], os.path.abspath(copy))
        self.assertFalse(self.mark_at_drop["xitrove"])
        self.assertIsNone(wk.unfinished_start_over(self.kit), "and removed when the new world is complete")

    def test_failed_load_puts_the_old_world_back(self):
        self.fail = {"zone_settings.sql"}
        with self.assertRaises(wk.KeepError) as caught:
            self.erase()
        said = str(caught.exception)
        self.assertIn("Starting over stopped part way", said)
        self.assertIn("Your old world was put back as it was", said)
        texts = [text_of(c) for c in self.calls]
        failed = max(i for i, t in enumerate(texts) if "zone_settings.sql" in t)
        after = texts[failed + 1:]
        self.assertTrue(any("DROP DATABASE IF EXISTS `xiforever`" in t for t in after), "emptied again for the copy")
        self.assertTrue(any("SOURCE" in t and "restore-" in t for t in after), "the copy loaded")
        self.assertIsNone(wk.unfinished_start_over(self.kit), "nothing is left unfinished")
        self.assertTrue(any("Putting your old world back" in line for line in self.said))

    def test_failed_load_and_failed_put_back_say_how(self):
        self.fail = {"zone_settings.sql", "restore-"}
        with self.assertRaises(wk.KeepError) as caught:
            self.erase()
        said = str(caught.exception)
        self.assertIn("could not be put back by itself", said)
        self.assertIn("db-before-erase-20261220-234900.sql.gz", said)
        self.assertIn("launcher_world.py restore", said)
        mark = wk.unfinished_start_over(self.kit)
        self.assertTrue(mark and mark["copy"].endswith("db-before-erase-20261220-234900.sql.gz"), "the note stays for PLAY")

    def test_logins_of_a_start_over_that_was_cut_short(self):
        # the launcher was closed during the load: its note and its saved logins stayed; the half-made world has no
        # accounts table, so this start-over cannot save them again and takes the earlier file
        os.makedirs(wk.backup_folder(self.kit), exist_ok=True)
        earlier = os.path.join(wk.backup_folder(self.kit), "erase-accounts-20261220-235000-1234.sql")
        with open(earlier, "w") as handle:
            handle.write("REPLACE INTO accounts VALUES (1000);\n-- Dump completed on then\n")
        wk._write_json(wk.start_over_mark(self.kit), {"started": "x", "copy": "c.sql", "xitrove": False, "accounts": earlier})
        real = self.run_stub

        def run(cmd, **kw):
            if any(str(p).startswith("--result-file=") for p in cmd):
                self.calls.append(cmd)
                return Result(2, "Table 'xiforever.accounts' doesn't exist")
            return real(cmd, **kw)
        wk.erase_world(self.cfg, self.kit, self.server, log=self.said.append, run=run, backup=self.backup)
        texts = [text_of(c) for c in self.calls]
        self.assertIn(earlier.replace(os.sep, "/"), texts[-1], "the earlier logins go back in, last")
        self.assertEqual(self.mark_at_drop["accounts"], os.path.abspath(earlier))
        self.assertFalse(os.path.exists(earlier), "and the file goes when the new world is complete")
        self.assertIsNone(wk.unfinished_start_over(self.kit))

    def test_logins_kept_while_the_note_names_them(self):
        self.fail = {"zone_settings.sql", "restore-"}
        with self.assertRaises(wk.KeepError):
            self.erase()
        mark = wk.unfinished_start_over(self.kit)
        self.assertTrue(os.path.isfile(mark["accounts"]), "the next start-over can still put the logins back")

    # ----- a world with XITrove history: XITrove's own backup and restore -----
    def test_xitrove_failed_load_uses_xitroves_restore(self):
        dump = os.path.join(self.kit, "backups", "db-before-erase-20261220-234900.sql")
        record = {"dump": dump, "file": os.path.basename(dump), "sha256": "s", "world_id": "w", "made": "m",
                  "old_epoch": None, "history": ["1 stored stack(s)"]}
        restored = []
        self.patch(launcher_trove, "require_no_history", lambda *a, **k: ["1 stored stack(s)"])
        self.patch(launcher_trove, "start_over_backup", lambda *a, **k: record)
        self.patch(launcher_trove, "start_over_begun", lambda *a, **k: None)
        self.patch(launcher_trove, "start_over_done", lambda *a, **k: None)
        self.patch(launcher_trove, "restore_backup_file",
                   lambda cfg, path, kit=None, backup_first=True, log=print, run=None: restored.append((path, backup_first)) or {})
        self.fail = {"chars.sql"}
        with self.assertRaises(wk.KeepError) as caught:
            wk.erase_world(self.cfg, self.kit, self.server, log=self.said.append, run=self.run_stub)
        self.assertEqual(restored, [(dump, False)], "XITrove's restore of its own backup, no second backup first")
        self.assertIn("Your old world was put back as it was", str(caught.exception))
        self.assertTrue(self.mark_at_drop["xitrove"])
        self.assertIsNone(wk.unfinished_start_over(self.kit))

    def test_xitrove_put_back_refused_names_the_restore_button(self):
        dump = os.path.join(self.kit, "backups", "db-before-erase-20261220-234900.sql")
        record = {"dump": dump, "file": os.path.basename(dump), "sha256": "s", "world_id": "w", "made": "m",
                  "old_epoch": None, "history": ["1 stored stack(s)"]}

        def refuse(*a, **k):
            raise launcher_trove.TroveRefusal("running", "A game server is running.")
        self.patch(launcher_trove, "require_no_history", lambda *a, **k: ["1 stored stack(s)"])
        self.patch(launcher_trove, "start_over_backup", lambda *a, **k: record)
        self.patch(launcher_trove, "start_over_begun", lambda *a, **k: None)
        self.patch(launcher_trove, "start_over_done", lambda *a, **k: None)
        self.patch(launcher_trove, "restore_backup_file", refuse)
        self.fail = {"chars.sql"}
        with self.assertRaises(wk.KeepError) as caught:
            wk.erase_world(self.cfg, self.kit, self.server, log=self.said.append, run=self.run_stub)
        said = str(caught.exception)
        self.assertIn("Restore a backup", said)
        self.assertIn("db-before-erase-20261220-234900.sql", said)
        self.assertNotIn("python launcher_trove.py", said)
        self.assertTrue(wk.unfinished_start_over(self.kit))


class PlayCheck(unittest.TestCase):
    """unfinished_world: what PLAY says about a database without its game tables."""

    def setUp(self):
        self.kit = tempfile.mkdtemp()
        self.cfg = {"mariadb_dir": "m", "db_port": 3307, "db_name": "xiforever", "db_user": "xi", "db_pass": "P"}

    def tables(self, *names):
        return lambda cmd, **kw: Result(0, "", "\n".join(names) + "\n")

    def test_whole_world_says_nothing_and_drops_a_stale_note(self):
        saved = os.path.join(wk.backup_folder(self.kit), "erase-accounts-20261220-235000-1.sql")
        wk._write_json(wk.start_over_mark(self.kit), {"started": "x", "copy": "c.sql", "xitrove": True, "accounts": saved})
        open(saved, "w").close()
        self.assertIsNone(wk.unfinished_world(self.cfg, self.kit, run=self.tables("accounts", "chars", "zone_settings")))
        self.assertIsNone(wk.unfinished_start_over(self.kit))
        self.assertFalse(os.path.exists(saved), "the logins it kept go with it")

    def test_cut_short_start_over_with_xitrove(self):
        copy = os.path.join(self.kit, "backups", "db-before-erase-20261220-234900.sql")
        wk._write_json(wk.start_over_mark(self.kit), {"started": "2026-12-20 23:50:01", "copy": copy, "xitrove": True})
        text = wk.unfinished_world(self.cfg, self.kit, run=self.tables("accounts", "auction_house", "warehouse_admin"))
        self.assertIn("missing: zone_settings, chars", text)
        self.assertIn("did not finish", text)
        self.assertIn("2026-12-20 23:50:01", text)
        self.assertIn("SYSTEM > Characters > Whole database > Restore a backup...", text)
        self.assertIn("db-before-erase-20261220-234900.sql", text)

    def test_no_note_names_the_newest_copy(self):
        # (a launcher of before this fix began the start-over: no note, but XITrove's copy is in backups)
        os.makedirs(os.path.join(self.kit, "backups", "world"))
        for name in ("db-before-erase-20261219-065000.sql", "db-before-erase-20261220-234900.sql",
                     "db-before-erase-20261220-234900.sql.manifest.json", "db-manual-20261221-000000.sql"):
            open(os.path.join(self.kit, "backups", name), "w").close()
        text = wk.unfinished_world(self.cfg, self.kit, run=self.tables("accounts", "auction_house"))
        self.assertIn("db-before-erase-20261220-234900.sql.", text)
        self.assertIn("Restore a backup", text)
        self.assertNotIn("did not finish", text)

    def test_unknown_when_the_database_cannot_be_asked(self):
        self.assertIsNone(wk.unfinished_world(self.cfg, self.kit, run=lambda cmd, **kw: Result(1, "Can't connect")))


class HistoryOnHalfMadeWorld(unittest.TestCase):
    def test_no_server_variables_is_no_epoch(self):
        asked = []

        def q(sql, params=()):
            asked.append(sql)
            if "information_schema.tables" in sql:
                return [("warehouse_admin",)] if params == ("warehouse_admin",) else []
            if "warehouse_admin" in sql and "COUNT" in sql:
                return [(1,)]
            raise AssertionError("not asked of a half-made world: " + sql)
        self.assertEqual(launcher_trove.world_history(q), ["1 audit record(s)"])
        self.assertFalse([s for s in asked if "FROM server_variables" in s])


class Helpers(unittest.TestCase):
    """The setup's database step and the character pages' script, on a world a start-over cut short."""

    @staticmethod
    def read(name):
        with open(os.path.join(HERE, name), encoding="utf-8") as handle:
            return handle.read()

    def test_setup_again_says_so_and_changes_nothing(self):
        text = self.read("launcher_setup.py")
        step = text[text.index('log("5/9 Database and tables'):text.index('log("6/9 Your game account')]
        self.assertIn('"SHOW TABLES"', step)
        self.assertIn('for t in ("zone_settings", "chars") if t not in tables', step)
        between = step[step.index("elif lacking:"):step.index("else:", step.index("elif lacking:"))]
        self.assertNotIn("import_sql", between, "nothing is loaded into a half-made world (XITrove's way back stays)")
        self.assertIn("_how_to_put_back", between)

    def test_character_pages_never_crash_the_exe(self):
        import launcher_armory
        calls = []

        def broken(cfg):
            calls.append(cfg)
            raise type("ProgrammingError", (Exception,), {})("Table 'xiforever.chars' doesn't exist")
        kit = tempfile.mkdtemp()
        with open(os.path.join(kit, "config.json"), "w") as handle:
            handle.write("{}")
        old_here, old_sync, old_load = launcher_armory.HERE, launcher_armory.sync, launcher_armory.load
        launcher_armory.HERE, launcher_armory.sync, launcher_armory.load = kit, broken, lambda *a: {"sync": True}
        try:
            self.assertEqual(launcher_armory._main(["launcher_armory.py", "sync"]), 1)
        finally:
            launcher_armory.HERE, launcher_armory.sync, launcher_armory.load = old_here, old_sync, old_load
        self.assertEqual(len(calls), 1)


class Window(unittest.TestCase):
    """The launcher window's part (read from the source: no window in these tests)."""

    @classmethod
    def setUpClass(cls):
        with open(os.path.join(HERE, "launcher_gui.pyw"), encoding="utf-8") as handle:
            cls.gui = handle.read()

    def body(self, name):
        start = self.gui.index(f"    def {name}(self")
        end = self.gui.index("\n    def ", start + 10)
        return self.gui[start:end]

    def test_no_closing_while_starting_over(self):
        close = self.body("on_close")
        self.assertLess(close.index('"erasing"'), close.index("self.running and not"))
        self.assertLess(close.index('"erasing"'), close.index("stop_portable"))
        erase = self.body("player_erase")
        self.assertIn("self.erasing = True", erase)
        self.assertIn("self.erasing = False", erase)
        self.assertLess(erase.index("self.erasing = True"), erase.index("threading.Thread"))

    def test_lines_go_to_launcher_log(self):
        erase = self.body("player_erase")
        self.assertIn("write_launcher_log", erase)
        self.assertIn("log=say", erase)

    def test_play_checks_the_world_before_touching_it(self):
        launch = self.body("launch")
        self.assertIn("wk.unfinished_world(cfg, HERE)", launch)
        self.assertLess(launch.index("wk.unfinished_world"), launch.index("ensure_triggers"))
        self.assertLess(launch.index("wk.unfinished_world"), launch.index("ensure_module_tables"))


if __name__ == "__main__":
    unittest.main()
