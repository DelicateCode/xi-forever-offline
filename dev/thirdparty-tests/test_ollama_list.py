"""(2026-11-26) `ollama list` must never hold the launcher up: the Ollama it starts keeps the output handle open.
Meli, Lunali, Teutonic84, Rennie: the launcher did not open the first time unless Ollama was already running.
Run: python3 dev/thirdparty-tests/test_ollama_list.py   (the stand-in "ollama" is a shell script: not on Windows)"""
import io
import os
from pathlib import Path
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest
from unittest.mock import patch

KIT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, KIT)
import launcher_thirdparty as tp  # noqa: E402

TABLE = "NAME            ID      SIZE    MODIFIED\\ngemma4:12b      abc     8 GB    2 days ago\\nmistral-nemo:latest  def  7 GB  3 weeks ago\\n"

@unittest.skipIf(os.name == "nt", "the stand-in ollama is a shell script")
class OllamaListTest(unittest.TestCase):
    def setUp(self):
        self.real_find = tp.find_ollama
        self.addCleanup(lambda: setattr(tp, "find_ollama", self.real_find))
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.kids = os.path.join(self.tmp.name, "kids")

    def fake(self, body):
        path = os.path.join(self.tmp.name, "ollama")
        with open(path, "w") as f:
            f.write("#!/bin/sh\n" + body + "\n")
        os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)
        return path

    def tearDown(self):
        if os.path.exists(self.kids):
            with open(self.kids) as handle:
                pids = handle.read().split()
            for pid in pids:
                try:
                    os.kill(int(pid), 9)
                except OSError:
                    pass

    def starts_server(self, seconds=40):
        # like `ollama list` with Ollama not running: it starts Ollama (which inherits our output handle and stays),
        # prints the table and exits
        return self.fake(f'sleep {seconds} &\necho $! >> "{self.kids}"\nprintf "{TABLE}"\nexit 0')

    def test_a_started_ollama_does_not_hold_the_launcher(self):
        exe = self.starts_server()
        began = time.monotonic()
        code, text = tp.ollama_list(exe)
        self.assertLess(time.monotonic() - began, 3)
        self.assertEqual(code, 0)
        self.assertIn("gemma4:12b", text)
        tp.find_ollama = lambda kit=None: exe
        began = time.monotonic()
        self.assertEqual(tp.ollama_models(), ["gemma4:12b", "mistral-nemo:latest"])
        self.assertLess(time.monotonic() - began, 3)

    def test_the_old_way_waited_on_the_started_ollama(self):
        # the same stand-in through a pipe, as before: nothing comes back until the started program lets go
        exe = self.starts_server(seconds=6)
        began = time.monotonic()
        out = subprocess.run([exe, "list"], capture_output=True, text=True)
        self.assertGreater(time.monotonic() - began, 5)
        self.assertIn("gemma4:12b", out.stdout)

    def test_a_stuck_ollama_is_given_up_on(self):
        exe = self.fake('sleep 40')
        began = time.monotonic()
        self.assertEqual(tp.ollama_list(exe, timeout=1), (None, ""))
        self.assertLess(time.monotonic() - began, 3)

    def test_not_running_and_missing(self):
        self.assertEqual(tp.ollama_list(self.fake('echo "could not connect" >&2\nexit 1')), (1, ""))
        self.assertEqual(tp.ollama_list(os.path.join(self.tmp.name, "nothing-here")), (None, ""))
        tp.find_ollama = lambda kit=None: None
        self.assertEqual(tp.ollama_models(), [])

    def test_stand_in_run_still_works(self):
        tp.find_ollama = lambda kit=None: "ollama"
        class Out:
            stdout, returncode = TABLE.replace("\\n", "\n"), 0
        self.assertEqual(tp.ollama_models(run=lambda *a, **k: Out()), ["gemma4:12b", "mistral-nemo:latest"])
        def boom(*a, **k):
            raise subprocess.TimeoutExpired("ollama", 20)
        self.assertIsNone(tp.ollama_models(run=boom))

    def test_pull_and_remove_ask_without_a_pipe(self):
        # pull_model and remove_model ask "is Ollama answering?" the same safe way
        exe = self.starts_server()
        tp.find_ollama = lambda kit=None: exe
        asked = []
        real = tp.ollama_list
        tp.ollama_list = lambda e, timeout=20: (asked.append(e), real(e, timeout))[1]
        try:
            class Proc:
                stdout = iter(["success\n"]); returncode = 0
                def wait(self, *a, **k): return 0
                def poll(self): return 0
            try:
                tp.pull_model("gemma4:12b", log=lambda *_: None, popen=lambda *a, **k: Proc())
            except Exception:
                pass
            self.assertTrue(asked)          # models listed through ollama_list
        finally:
            tp.ollama_list = real

class LinuxKitModel(unittest.TestCase):
    """The kit passed into status and install may differ from the running launcher."""
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.kit = folder.name
        self.exe = Path(self.kit) / "ollama/bin/ollama"
        self.exe.parent.mkdir(parents=True)
        self.exe.touch()
        self.enterContext(patch.object(tp, "PLATFORM", "linux"))
        self.enterContext(patch.object(tp.shutil, "which", return_value=None))
        self.enterContext(patch.object(tp, "_kit_dir", return_value=str(Path(self.kit) / "old")))
        self.run = self.enterContext(patch.object(subprocess, "Popen"))
        self.listed = self.enterContext(patch.object(tp, "ollama_list", return_value=ModelRestart.present))
        self.enterContext(patch.object(tp.time, "sleep"))

    def disk(self):
        import json
        store = Path(self.kit) / "models"
        self.enterContext(patch.dict(os.environ, {"OLLAMA_MODELS": str(store), "OLLAMA_HOST": ""}))
        manifest = store / "manifests/registry.ollama.ai/library/gemma4/12b"
        manifest.parent.mkdir(parents=True)
        (store / "blobs").mkdir()
        config = {"digest": "sha256:" + "a" * 64, "size": 2}
        model = {"digest": "sha256:" + "b" * 64, "size": 2, "mediaType": "application/vnd.ollama.image.model"}
        manifest.write_text(json.dumps({"layers": [model], "config": config}))
        for entry in [model, config]:
            (store / "blobs" / entry["digest"].replace(":", "-")).write_bytes(b"ok")
        self.listed.return_value = (1, "")
        return manifest, store / "blobs" / ("sha256-" + "b" * 64)

    def test_stopped_service_downloads_row_checks_without_reinstalling(self):
        import ast
        from unittest.mock import MagicMock
        manifest, _ = self.disk()
        script = (Path(KIT) / "launcher_gui.pyw").read_text(encoding="utf-8-sig")
        show = next(n for n in ast.walk(ast.parse(script)) if isinstance(n, ast.FunctionDef)
                    and n.name == "show_downloads")
        view, widgets = MagicMock(), MagicMock()
        view.cfg, view.dl_filter = {}, None
        scope = dict.fromkeys("BG FG GREEN DIM PANEL ACCENT UI_FONT".split(), "")
        scope.update(tk=widgets, tp=tp, HERE=self.kit, IS_WINDOWS=False)
        exec(compile(ast.Module(body=[show], type_ignores=[]), "launcher_gui.pyw", "exec"), scope)
        item = dict(ModelRestart.item, id="aimodel", name="AI model (gemma4:12b)", author="", homepage="", license="")
        with patch.object(tp, "load_manifest", return_value=[item]), patch.object(tp, "load_state", return_value={}), \
                patch.object(tp, "known_latest", return_value={}):
            scope["show_downloads"](view)
            labels = [call.kwargs["text"] for call in widgets.Label.call_args_list]
            self.assertIn("Installed locally. Ollama unavailable.", labels)
            self.assertEqual([c.kwargs["text"] for c in widgets.Button.call_args_list], ["Check Ollama"])
            widgets.Button.call_args.kwargs["command"]()
            check = view.install_download.call_args.args[0]
            self.assertTrue(check["check_model_first"])
            manifest.unlink()
            self.listed.return_value = ModelRestart.empty
            with self.assertRaisesRegex(RuntimeError, "OLLAMA_MODELS"):
                tp.install(check, self.kit, "", log=lambda _: None)
            self.run.assert_not_called()
            self.listed.return_value = ModelRestart.present
            widgets.reset_mock()
            scope["show_downloads"](view)
            self.assertTrue(any(c.kwargs["text"].startswith("installed gemma4:12b")
                                for c in widgets.Label.call_args_list))

    def test_stopped_service_with_files_is_not_a_missing_model(self):
        self.disk()
        self.assertEqual(tp.status(ModelRestart.item, self.kit, ""), (None, "gemma4:12b"))
        self.run.assert_not_called()

    def test_incomplete_and_invalid_stores_do_not_count(self):
        manifest, blob = self.disk()
        blob.write_bytes(b"x")
        self.assertFalse(tp._local_model_files("gemma4:12b"))
        blob.unlink()
        self.assertFalse(tp._local_model_files("gemma4:12b"))
        manifest.write_text("[]")
        self.assertFalse(tp._local_model_files("gemma4:12b"))
        self.assertFalse(tp._local_model_files("../gemma4:12b"))

    def test_remote_hosts_never_use_disk_hints(self):
        self.disk()
        os.environ["OLLAMA_HOST"] = "https://other.invalid"
        self.assertEqual(tp.status(ModelRestart.item, self.kit, ""), (None, ""))

    def test_check_does_not_pull_again_when_service_uses_another_store(self):
        self.disk()
        self.listed.side_effect = [(1, ""), ModelRestart.empty]
        with self.assertRaisesRegex(RuntimeError, "OLLAMA_MODELS"):
            tp.install(dict(ModelRestart.item, check_model_first=True), self.kit, "", log=lambda _: None)
        self.assertEqual([c.args[0] for c in self.run.call_args_list], [[str(self.exe), "serve"]])

    def test_reads_the_same_kit_for_binary_and_model(self):
        self.assertEqual(tp.find_ollama(self.kit), str(self.exe))
        self.assertEqual(tp.status(ModelRestart.item, self.kit, ""), (True, "gemma4:12b"))
        self.listed.assert_called_once_with(str(self.exe))
        self.run.assert_not_called()

    def test_service_restart_uses_that_copy_and_does_not_pull_again(self):
        self.listed.side_effect = [(1, ""), ModelRestart.present]
        tp.install(dict(ModelRestart.item, check_model_first=True), self.kit, "", log=lambda _: None)
        self.assertEqual([c.args[0] for c in self.run.call_args_list], [[str(self.exe), "serve"]])
        self.assertEqual([c.args[0] for c in self.listed.call_args_list], [str(self.exe)] * 2)

    def test_installed_but_not_running_is_not_a_missing_model(self):
        self.listed.return_value = (1, "")
        self.assertEqual(tp.status(ModelRestart.item, self.kit, ""), (None, ""))
        self.run.assert_not_called()


class ModelRestart(unittest.TestCase):
    """No installed Ollama, network or game needed."""
    item = {"id": "aimodel", "source": {"type": "ollama_model", "model": "gemma4:12b"}}
    present = (0, "NAME ID SIZE MODIFIED\ngemma4:12b abc 8GB today\n")
    empty = (0, "NAME ID SIZE MODIFIED\n")

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.kit = folder.name
        self.enterContext(patch.object(tp, "find_ollama", return_value="ollama"))
        self.listed = self.enterContext(patch.object(tp, "ollama_list"))
        self.run = self.enterContext(patch.object(subprocess, "Popen"))
        self.run.return_value.stdout.read.return_value = b""
        self.run.return_value.wait.return_value = 0
        self.enterContext(patch.object(tp.time, "sleep"))

    def test_linux_update_keeps_the_model_and_reports_unavailable(self):
        import launcher_update
        tp.set_chat_model("qwen3:8b", self.kit)   # non-default name makes a reset visible
        archive = Path(self.kit) / "update.tar.gz"
        with tarfile.open(archive, "w:gz") as out:
            member = tarfile.TarInfo("XI Forever Offline/squad-chat/squad_chat.py")
            member.size = 1
            out.addfile(member, io.BytesIO(b"#"))
        launcher_update._unpack_tar(archive, self.kit, log=lambda _: None)
        self.assertEqual(tp.chat_model(self.kit), "qwen3:8b")
        self.listed.side_effect = [(1, ""), (None, ""), self.empty, self.present]
        for state in (None, None, False, True):
            self.assertIs(tp.status(self.item, self.kit, "")[0], state)
        self.run.assert_not_called()

    def test_stopped_service_recheck_finds_gemma_without_a_pull(self):
        self.listed.side_effect = lambda exe: self.present if self.run.called else (1, "")
        tp.install(self.item, self.kit, "", log=lambda _: None)
        self.assertEqual([c.args[0] for c in self.run.call_args_list], [["ollama", "serve"]])

    def test_still_unavailable_never_starts_a_download(self):
        self.listed.return_value = (1, "")
        with self.assertRaisesRegex(RuntimeError, "not answering"):
            tp.install(self.item, self.kit, "", log=lambda _: None)
        self.assertEqual([c.args[0] for c in self.run.call_args_list], [["ollama", "serve"]])

    def test_check_does_not_reinstall_but_missing_and_explicit_updates_pull(self):
        check = dict(self.item, check_model_first=True)
        self.listed.return_value = self.present
        tp.install(check, self.kit, "", log=lambda _: None)
        self.run.assert_not_called()
        tp.install(self.item, self.kit, "", log=lambda _: None)
        self.listed.return_value = self.empty
        tp.install(check, self.kit, "", log=lambda _: None)
        self.assertEqual([c.args[0] for c in self.run.call_args_list], [["ollama", "pull", "gemma4:12b"]] * 2)


class ModelOutput(unittest.TestCase):
    """A successful process exit alone cannot tell us whether to pull a model."""
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.kit = folder.name
        self.enterContext(patch.object(tp, "find_ollama", return_value="ollama"))
        self.listed = self.enterContext(patch.object(tp, "ollama_list"))
        self.run = self.enterContext(patch.object(subprocess, "Popen"))
        self.run.return_value.stdout.read.return_value = b""
        self.run.return_value.wait.return_value = 0
        self.enterContext(patch.object(tp.time, "sleep"))

    def test_successful_but_incomplete_output_is_unknown(self):
        for text in ("", "\n", "Starting service\n", "NAME ID SIZE MODIFIED\ngemma4:12b"):
            with self.subTest(output=text):
                self.listed.return_value = (0, text)
                self.assertEqual(tp.status(ModelRestart.item, self.kit, ""), (None, ""))
        self.run.assert_not_called()

    def test_leading_blank_lines_and_ansi_codes_do_not_hide_an_installed_model(self):
        self.listed.return_value = (0, "\n\x1b[1mNAME\x1b[0m ID SIZE MODIFIED\n\x1b[32mgemma4:12b\x1b[0m abc 8GB today\n")
        self.assertTrue(tp.status(ModelRestart.item, self.kit, "")[0])
        tp.install(dict(ModelRestart.item, check_model_first=True), self.kit, "", log=lambda _: None)
        self.run.assert_not_called()

    def test_incomplete_output_never_triggers_an_automatic_pull(self):
        self.listed.return_value = (0, "")
        with self.assertRaisesRegex(RuntimeError, "not answering"):
            tp.install(dict(ModelRestart.item, check_model_first=True), self.kit, "", log=lambda _: None)
        self.assertEqual([c.args[0] for c in self.run.call_args_list], [["ollama", "serve"]])

    def test_real_empty_header_is_still_a_missing_model(self):
        self.listed.return_value = ModelRestart.empty
        self.assertEqual(tp.status(ModelRestart.item, self.kit, ""), (False, ""))


if __name__ == "__main__":
    unittest.main()
