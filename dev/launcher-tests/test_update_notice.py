"""Exercise Home and Updates together, without Tk, a database, or release downloads."""
import ast
from pathlib import Path
from queue import Empty, Queue
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[2]


def methods(filename, cls, names, namespace):
    tree = ast.parse((ROOT / filename).read_text(encoding="utf-8"))
    source = next(c for c in tree.body if isinstance(c, ast.ClassDef) and c.name == cls)
    funcs = [f for f in source.body if isinstance(f, ast.FunctionDef) and f.name in names]
    exec(compile(ast.Module(body=funcs, type_ignores=[]), filename, "exec"), namespace)
    return type(cls, (), {name: namespace[name] for name in names})


def releases(kit=False, server=True, version="v0.5.2"):
    return {key: dict(installed="v0.5.1" if pending else version, newest=version,
                      newer=pending, notes="", release={"tag_name": version})
            for key, pending in (("kit", kit), ("server", server))}


class UpdateNotice(unittest.TestCase):
    def setUp(self):
        self.jobs, self.idle = [], []
        self.service = Mock(version_key=lambda tag: tuple(map(int, tag[1:].split("."))),
                            size_text=lambda size: "", update_kit=Mock(return_value=True))
        imports = patch.dict(sys.modules, {
            "launcher_update": self.service, "launcher_theme": Mock(), "launcher_setup": Mock(),
            "launcher_mods": Mock(before_update=Mock(return_value=[])), "launcher_thirdparty": Mock(),
            "launcher_percent": Mock(file_reading=Mock(return_value=None))})
        imports.start()
        self.addCleanup(imports.stop)
        thread = lambda target, daemon: SimpleNamespace(start=lambda: self.jobs.append(target))
        env = dict(HERE=".", threading=SimpleNamespace(Thread=thread), queue=SimpleNamespace(Empty=Empty))
        tab = self.tab = methods("launcher_gui.pyw", "UpdatesTab",
                                 ("player_check", "player_update", "offer_update", "pump"), env)()
        tab.app = SimpleNamespace(cfg={}, running=False, updates_tab=tab)
        tab.buttons = tab.gm_buttons = []
        tab.busy, tab.lines, tab.write = False, Queue(), Mock()
        tab.update_status, tab.restart_launcher = Mock(), Mock()
        tab.update_status.winfo_manager.return_value = ""
        tab.after = lambda delay, fn: self.idle.append(fn) if not delay else None
        tab.update_info = releases()
        home = self.home = methods("launcher_pages.py", "PlayPage", ("update_info", "refresh_notice"), {})()
        home.app, home.player = tab.app, True
        home.notice_shown, home.notice_text, home.notice, home.top = False, Mock(), Mock(), Mock()

    def run_job(self, index=0):
        self.jobs.pop(index)()
        while self.idle:
            self.idle.pop(0)()
        self.tab.pump()
        self.home.refresh_notice()

    def test_server_only_success_hides_notice_and_stops_repeat_install(self):
        self.home.refresh_notice()
        self.assertTrue(self.home.notice_shown)
        self.tab.player_update()
        self.run_job()
        self.assertFalse(self.home.notice_shown)
        self.home.notice.pack_forget.assert_called_once()
        self.tab.player_update()
        self.assertEqual(self.jobs, [])
        self.service.update_server.assert_called_once()

    def test_failure_still_allows_retry(self):
        self.service.update_server.side_effect = OSError("unavailable")
        self.tab.player_update()
        self.run_job()
        self.assertTrue(self.home.notice_shown)
        self.service.update_server.side_effect = None
        self.tab.player_update()
        self.run_job()
        self.assertEqual(self.service.update_server.call_count, 2)

    def test_kit_failure_does_not_repeat_successful_server_work(self):
        self.tab.update_info = releases(kit=True)
        self.service.update_kit.side_effect = OSError("unavailable")
        self.tab.player_update()
        self.run_job()
        self.assertEqual(self.home.update_info()[1], ["kit"])
        self.service.update_kit.side_effect = None
        self.tab.player_update()
        self.run_job()
        self.service.update_server.assert_called_once()
        self.assertEqual(self.service.update_kit.call_count, 2)

    def test_older_check_finishing_last_cannot_resurrect_notice(self):
        self.tab.player_check(False)
        self.tab.player_check(False)
        self.service.check.return_value = releases(server=False)
        self.run_job(1)
        self.service.check.return_value = releases()
        self.run_job()
        self.assertFalse(self.home.notice_shown)

    def test_check_from_before_install_cannot_offer_it_again(self):
        self.tab.player_check(False)
        self.tab.player_update()
        self.run_job(1)
        self.service.check.return_value = releases()
        self.run_job()
        self.assertFalse(self.home.notice_shown)

    def test_queued_prompt_ignores_current_install(self):
        self.tab.update_info = releases(server=False)
        self.tab.offer_update()
        self.assertEqual(self.jobs, [])

    def test_silent_check_offers_only_the_newer_release(self):
        self.tab.offer_update = Mock()
        self.service.check.return_value = releases(server=False)
        self.tab.player_check(True)
        self.run_job()
        self.tab.offer_update.assert_not_called()
        self.service.check.return_value = releases()
        self.tab.player_check(True)
        self.run_job()
        self.tab.offer_update.assert_called_once()

    def test_banner_tracks_release_changes_while_visible(self):
        self.home.refresh_notice()
        self.tab.update_info = releases(version="v0.5.3")
        self.home.refresh_notice()
        self.assertIn("0.5.3", self.home.notice_text.configure.call_args.kwargs["text"])
        self.home.notice.pack.assert_called_once()


if __name__ == "__main__":
    unittest.main()
