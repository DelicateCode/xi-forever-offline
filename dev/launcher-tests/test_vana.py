"""launcher_vana.py (vana-client as XIFO's game client) with stand-ins for the client, the launcher and GitLab.

    python dev/launcher-tests/test_vana.py      (nothing outside a temporary folder is touched)
"""
import ast
import hashlib
import io
import json
import os
import queue
import sys
import tempfile
import types
import unittest
from unittest.mock import Mock, patch
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..")))
import launcher_vana as vana  # noqa: E402


def put(path, data=""):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data if isinstance(data, bytes) else data.encode())


def read(path):
    with open(path, "rb") as f:
        return f.read()


class Proc:
    def __init__(self, polls, code=0):
        self.polls, self.code, self.returncode, self.terminated = polls, code, None, False

    def poll(self):
        if self.returncode is None:
            if self.polls <= 0:
                self.returncode = self.code
            self.polls -= 1
        return self.returncode

    def terminate(self):
        self.terminated, self.returncode = True, -15

    def wait(self, timeout=None):
        return self.returncode


def client(protocol="1", prepare=0, calls=None):
    def run(args, **kwargs):
        if calls is not None:
            calls.append(list(args))
        if args[2] == "protocol":
            return types.SimpleNamespace(returncode=0, stdout=protocol + "\n", stderr="")
        return types.SimpleNamespace(returncode=prepare, stdout="2 add-ons\n", stderr="boom")
    return run


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.kit = os.path.join(self.tmp.name, "kit")
        put(vana.exe(self.kit), "client")
        os.makedirs(os.path.join(self.kit, "logs"), exist_ok=True)
        self.said, self.none = [], (os.path.join(self.tmp.name, "no"),) * 2

    def tearDown(self):
        self.tmp.cleanup()

    def play(self, proc, run=None, check=lambda: None, seconds=(0, 600)):
        times = iter(seconds)
        return vana.play(self.kit, {}, check, self.said.append, popen=lambda *a, **k: proc, run=run or client(),
                         clock=lambda: next(times), sleep=lambda s: None, folders=self.none)


class Switch(Base):
    def test_off_unless_switched_on_and_installed(self):
        self.assertFalse(vana.use(self.kit, {}))
        self.assertTrue(vana.use(self.kit, {"game_client": "Vana"}))
        self.assertFalse(vana.use(os.path.join(self.tmp.name, "other"), {"game_client": "vana"}))


class Play(Base):
    def test_signs_in_only_with_a_client_that_knows_how(self):
        for protocol, want in (("1", []), ("2", ["play", "--xifo", os.path.abspath(self.kit)])):
            seen = []
            vana.play(self.kit, {}, lambda: None, self.said.append, popen=lambda a, **k: seen.append(a) or Proc(0),
                      run=client(protocol=protocol), clock=lambda: 0, sleep=lambda s: None, folders=self.none)
            self.assertEqual(seen[0][1:], want)

    def test_plays_and_reports(self):
        self.assertTrue(self.play(Proc(2)))
        self.assertIn("vana-client: 2 add-ons", self.said)
        self.assertEqual(self.said[-1], "Game closed.")

    def test_ashita_when_the_client_cannot_be_made_ready(self):
        for run in (client(protocol="x"), client(protocol="0"), client(prepare=1)):
            self.assertFalse(self.play(Proc(0), run=run))
        self.assertIn("Ashita instead", self.said[-1])

    def test_ashita_after_an_early_error_only(self):
        self.assertFalse(self.play(Proc(1, code=1), seconds=(0, 5)))
        self.assertTrue(self.play(Proc(1, code=1), seconds=(0, 500)))
        self.assertTrue(self.play(Proc(1, code=0), seconds=(0, 5)))

    def test_stop_closes_the_game(self):
        proc = Proc(100)

        def stop():
            raise KeyboardInterrupt

        with self.assertRaises(KeyboardInterrupt):
            self.play(proc, check=stop)
        self.assertTrue(proc.terminated)

    def test_environment_stays_in_the_kit_and_drops_the_launchers_libraries(self):
        e = vana.env(self.kit, {"LD_LIBRARY_PATH": "/frozen", "LD_LIBRARY_PATH_ORIG": "/real", "HOME": "h"})
        self.assertEqual(e["LD_LIBRARY_PATH"], "/real")
        for name in ("FFXI_CONFIG", "VANA_MODS_DIR", "VANA_DATA_DIR"):
            self.assertTrue(e[name].startswith(vana.folder(self.kit)), name)

    def test_settings_are_copied_in_once_and_the_originals_stay(self):
        config, data = os.path.join(self.tmp.name, "c"), os.path.join(self.tmp.name, "d")
        put(os.path.join(config, "config.json"), "mine")
        put(os.path.join(data, "mods", "own", "init.lua"), "m")
        put(os.path.join(data, "mod-data", "own", "x"), "d")
        put(os.path.join(vana.folder(self.kit), "mods", "shipped", "a"), "new")
        put(os.path.join(data, "mods", "shipped", "a"), "old")
        self.assertTrue(vana.import_settings(self.kit, self.said.append, (config, data)))
        home = vana.folder(self.kit)
        self.assertEqual(read(os.path.join(home, "mods", "own", "init.lua")), b"m")
        self.assertEqual(read(os.path.join(home, "mod-data", "own", "x")), b"d")
        self.assertEqual(read(os.path.join(home, "mods", "shipped", "a")), b"new")
        self.assertTrue(os.path.exists(os.path.join(config, "config.json")))
        self.assertFalse(vana.import_settings(self.kit, self.said.append, (config, data)))


class Boot(Base):
    """The boot profile the launcher starts Ashita with (config.json's ashita_boot, a visit's xiforever-coop.ini, the GM
    game's) reaches the client, and only a client that knows the flag (protocol 3 and up) is ever given it."""

    def play_line(self, protocol, boot):
        seen = []
        vana.play(self.kit, {}, lambda: None, self.said.append, boot=boot,
                  popen=lambda args, **k: seen.append(args) or Proc(0), run=client(protocol=protocol),
                  clock=lambda: 0, sleep=lambda s: None, folders=self.none)
        return seen[0][1:]

    def test_play_carries_the_boot_profile_only_to_a_client_that_knows_it(self):
        kit = os.path.abspath(self.kit)
        self.assertEqual(self.play_line("3", "xiforever.ini"), ["play", "--xifo", kit, "--boot", "xiforever.ini"])
        self.assertEqual(self.play_line("2", "xiforever.ini"), ["play", "--xifo", kit])     # nothing on the line changes

    def test_the_command_line_is_what_it_was_when_no_boot_profile_is_given(self):
        kit = os.path.abspath(self.kit)
        self.assertEqual(self.play_line("3", None), ["play", "--xifo", kit])
        self.assertEqual(self.play_line("2", None), ["play", "--xifo", kit])
        self.assertEqual(self.play_line("1", None), [])

    def test_prepare_carries_the_boot_profile_only_to_a_client_that_knows_it(self):
        for protocol, want in (("3", True), ("2", False), ("1", False)):
            calls = []
            vana.prepare(self.kit, self.said.append, client(protocol=protocol, calls=calls), boot="xiforever.ini")
            line = calls[-1]                                    # the xifo prepare line, not the protocol one
            self.assertEqual("--boot" in line, want)
            if want:
                self.assertEqual(line[line.index("--boot") + 1], "xiforever.ini")

    def test_a_visits_profile_name_reaches_the_client_unchanged(self):
        self.assertEqual(self.play_line("3", "xiforever-coop.ini"),
                         ["play", "--xifo", os.path.abspath(self.kit), "--boot", "xiforever-coop.ini"])


def release(files, sums=True, digest=None):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in files.items():
            z.writestr("top/" + name, data)
    data = buf.getvalue()
    name = "vana-client-xifo-9.0.0-abc-linux-x86_64.zip"
    links = [{"name": name, "url": "u/zip"}] + ([{"name": vana.SUMS, "url": "u/sums"}] if sums else [])
    pages = {vana.RELEASES: json.dumps({"tag_name": "xifo-v9.0.0", "assets": {"links": links}}).encode(),
             "u/zip": data, "u/sums": f"{digest or hashlib.sha256(data).hexdigest()}  {name}\n".encode()}
    return pages.__getitem__


class Install(Base):
    FILES = {vana.binary_name(): "new client", "mods/m/init.lua": "lua", "install.sh": "no"}

    def test_installs_the_build_and_keeps_the_old_one(self):
        put(os.path.join(vana.folder(self.kit), "config.json"), "kept")
        version = vana.install(self.kit, self.said.append, release(self.FILES), "linux-x86_64")
        home = vana.folder(self.kit)
        self.assertEqual(version, "xifo-v9.0.0")
        self.assertEqual(read(vana.exe(self.kit)), b"new client")
        self.assertEqual(read(os.path.join(home, "previous", vana.binary_name())), b"client")
        self.assertEqual(read(os.path.join(home, "mods", "m", "init.lua")), b"lua")
        self.assertEqual(read(os.path.join(home, "config.json")), b"kept")
        self.assertFalse(os.path.exists(os.path.join(home, "install.sh")))

    def test_installer_reports_real_phases(self):
        stages = []
        vana.install(self.kit, self.said.append, release(self.FILES), "linux-x86_64", progress=stages.append)
        self.assertEqual(stages, ["Downloading...", "Verifying...", "Installing..."])
        stages.clear()
        with self.assertRaises(RuntimeError):
            vana.install(self.kit, self.said.append, release(self.FILES, digest="0" * 64), "linux-x86_64", progress=stages.append)
        self.assertEqual(stages, ["Downloading...", "Verifying..."])

    def test_refuses_what_it_cannot_check(self):
        for fetch in (release(self.FILES, sums=False), release(self.FILES, digest="0" * 64),
                      release({"mods/../../x": "bad"})):
            with self.assertRaises(RuntimeError):
                vana.install(self.kit, self.said.append, fetch, "linux-x86_64")
        with self.assertRaises(RuntimeError):
            vana.install(self.kit, self.said.append, release(self.FILES), "windows-x86_64")
        self.assertEqual(read(vana.exe(self.kit)), b"client")

    def test_computer_names_and_the_download_host(self):
        self.assertEqual(vana.target("linux", "aarch64"), "linux-aarch64")
        self.assertEqual(vana.target("darwin", "arm64"), "macos-aarch64")
        self.assertEqual(vana.target("win32", "AMD64"), "windows-x86_64")
        with self.assertRaises(RuntimeError):
            vana._get("http://example.com/x")


class InstallFeedback(Base):
    """Use the actual launcher handlers with a queue and inert controls. No Tk or worker thread."""
    def setUp(self):
        super().setUp()
        with open(os.path.join(HERE, "..", "..", "launcher_gui.pyw"), encoding="utf-8-sig") as handle:
            app = next(n for n in ast.parse(handle.read()).body if isinstance(n, ast.ClassDef) and n.name == "App")
        methods = [n for n in app.body if isinstance(n, ast.FunctionDef) and n.name in ("vana_row", "install_vana")]
        self.jobs, self.callbacks, self.cells = [], [], {}
        self.dialogs = Mock()
        def cell(parent, **props):
            return types.SimpleNamespace(grid=lambda row, column, **kw: self.cells.update({(row, column): props}),
                                         configure=props.update, winfo_exists=lambda: True)
        def thread(target, daemon):
            return types.SimpleNamespace(start=lambda: self.jobs.append(target))
        self.threads = types.SimpleNamespace(Thread=thread)
        ctx = dict.fromkeys(["UI_FONT", "FG", "BG", "DIM", "ACCENT", "PANEL", "GREEN"], "test")
        ctx.update(HERE=self.kit, messagebox=self.dialogs, queue=queue,
                   tk=types.SimpleNamespace(Label=cell, Button=cell), threading=self.threads)
        exec(compile(ast.Module(methods, []), "launcher_gui.pyw", "exec"), ctx)
        self.app = types.SimpleNamespace(dl_busy=False, running=False, dl_rows=None, cfg={}, say=self.said.append,
                                         after=lambda delay, fn: self.callbacks.append(fn))
        self.app.install_vana = lambda: ctx["install_vana"](self.app)
        self.app.show_downloads = lambda: ctx["vana_row"](self.app, 0)
        self.app.show_downloads()

    def test_busy_row_survives_refresh_until_completion(self):
        def install(kit, say, progress):
            progress("Downloading...")
            self.callbacks.pop(0)()
            self.app.show_downloads()
            self.assertEqual(self.cells[0, 1]["text"], "Downloading...")
            return "v2.4"
        with patch.object(vana, "install", side_effect=install):
            for _ in range(7):
                self.app.install_vana()
            self.assertEqual(len(self.jobs), 1)
            self.assertEqual(self.cells[0, 2]["state"], "disabled")
            self.assertIn("Checking", self.cells[0, 1]["text"])
            self.jobs.pop()()
            self.assertTrue(self.app.dl_busy)
            self.callbacks.pop()()
            self.assertFalse(self.app.dl_busy)
            self.assertEqual(self.cells[0, 2]["state"], "normal")
            self.dialogs.showinfo.assert_called_once()
            self.assertIn("v2.4", self.dialogs.showinfo.call_args.args[1])

    def test_failed_install_restores_button_and_explains_retry(self):
        os.remove(vana.exe(self.kit))
        with patch.object(vana, "install", side_effect=RuntimeError("offline")):
            self.app.install_vana()
            self.jobs.pop()()
            self.callbacks.pop()()
        self.dialogs.showerror.assert_called_once()
        self.assertIn("offline", self.dialogs.showerror.call_args.args[1])
        self.assertFalse(self.app.dl_busy)
        self.assertEqual(self.cells[0, 2]["text"], "Install")
        self.assertEqual(self.cells[0, 2]["state"], "normal")
        self.app.install_vana()
        self.assertEqual(len(self.jobs), 1)

    def test_other_download_and_game_guards_are_preserved(self):
        self.app.dl_busy = True
        self.app.install_vana()
        self.app.dl_busy = False
        self.app.running = True
        self.app.install_vana()
        self.assertEqual(self.jobs, [])
        self.dialogs.showinfo.assert_called_once()

    def test_worker_start_failure_releases_download_lock(self):
        self.threads.Thread = Mock(side_effect=RuntimeError("cannot start thread"))
        self.app.install_vana()
        self.callbacks.pop()()
        self.assertFalse(self.app.dl_busy)
        self.assertEqual(self.jobs, [])
        self.assertEqual(self.cells[0, 2]["state"], "normal")
        self.dialogs.showerror.assert_called_once()


if __name__ == "__main__":
    unittest.main()
