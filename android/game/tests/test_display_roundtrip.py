"""The window mode chosen in the game is still there at the next start (apply.py: display).

  python3 android/game/tests/test_display_roundtrip.py <clean XI on Anything checkout at the pinned revision>

It takes the checkout's host/modern.c, adds the overlay's fix, and compiles the client's own code that writes and
reads the display settings for this machine. Only the file swap and the older setting it falls back to are stand-ins.
The checkout is not changed, and no phone or screen is involved. By way of Codex, 27 December 2026.
"""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import apply  # noqa: E402

ROOT = Path(sys.argv.pop(1)).resolve() if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else None


def compile_program(folder):
    source = (ROOT / "host/modern.c").read_bytes()
    if apply.blob(source) != apply.BLOBS[apply.DISPLAY]:
        raise SystemExit("Expected a clean checkout at the pinned revision")
    source = source.decode("utf-8") if os.environ.get("XIFO_TEST_OLD") else apply.display(source.decode("utf-8"))

    def function(signature, following):
        begin = source.index(signature)
        return source[begin:source.index(following, begin)]

    program = r"""
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <errno.h>
#ifdef _WIN32
#include <windows.h>
#endif
static const char g_settings_reg[] = "sample.reg";
static int g_win_w=1280, g_win_h=720, g_menu_w=1024, g_menu_h=576, g_mode, g_bg=4096;
static int fail_replace;
static int reg_get_dword(const char *path, const char *name, uint32_t *value) {
    if (strcmp(name, "0034")) return 0;
    *value = 3;
    return 1;
}
static int SDL_RenamePath(const char *tmp, const char *dst) {
    if (fail_replace) return 0;
#ifdef _WIN32
    return MoveFileExA(tmp, dst, MOVEFILE_REPLACE_EXISTING) != 0;
#else
    return rename(tmp, dst) == 0;
#endif
}
"""
    program += function("static void save_display(void)\n{", "static void save(void)\n{")
    program += function("static int settings_dword(", "static void res_add(")
    program += r"""
int main(int argc, char **argv) {
    if (argc != 3) return 1;
    if (!strcmp(argv[1], "write")) {
        g_mode = atoi(argv[2]);
        save_display();
    } else if (!strcmp(argv[1], "fail")) {
        fail_replace = 1;
        save_display();
    } else {
        if (settings_dword("0034", 1) != atoi(argv[2])) return 10;
        if (settings_dword("0001", 0)!=1280 || settings_dword("0002", 0)!=720) return 11;
        if (settings_dword("0037", 0)!=1024 || settings_dword("0038", 0)!=576) return 12;
    }
    return 0;
}
"""
    (folder / "test.c").write_text(program, encoding="utf-8")
    exe = folder / ("test.exe" if os.name == "nt" else "test")
    if shutil.which("cl"):
        command = ["cl", "/nologo", "/std:c11", "/D_CRT_SECURE_NO_WARNINGS", "test.c", "/Fe:test.exe"]
    else:
        command = [os.environ.get("CC", "cc"), "-std=c11", "test.c", "-o", str(exe)]
    subprocess.run(command, cwd=folder, check=True)
    return exe


class Display(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name).resolve()
        cls.reg = cls.root / "sample.reg"
        cls.exe = compile_program(cls.root)

    def invoke(self, action, mode=1):
        result = subprocess.run([self.exe, action, str(mode)], cwd=self.root, capture_output=True)
        self.assertEqual(result.returncode, 0, (action, mode, result.returncode, result.stderr))

    def test_modes_survive_a_new_process(self):
        # Windowed, borderless, full screen, back to windowed. The registry fallback is borderless.
        for eol in (b"\n", b"\r\n"):
            header = b"REGEDIT4" + eol + eol + br"[HKEY_LOCAL_MACHINE\SOFTWARE\PlayOnlineUS\SquareEnix\FinalFantasyXI]" + eol
            dims = b"".join(b'"' + k + b'"=dword:00000001' + eol for k in (b"0001", b"0002", b"0037", b"0038"))
            other = b'"OTHER"=dword:00001234'
            mode = b'"0034"=dword:00000003'
            background = b'"0003"=dword:00000400'
            for tail in (dims + other, other, other + eol, dims + mode, mode + eol + mode, dims + background,
                         dims + b";" * 511 + mode, dims + b";" * 255 + mode, b"", None):
                with self.subTest(eol=eol, ending=tail[-24:] if tail else tail):
                    if tail is None:
                        self.reg.unlink(missing_ok=True)
                    else:
                        self.reg.write_bytes(header + tail if tail else b"")
                    for chosen in (1, 3, 0, 1):
                        self.invoke("write", chosen)
                        self.invoke("read", chosen)
                        data = self.reg.read_bytes()
                        self.assertTrue(data.startswith(b"REGEDIT4"))
                        self.assertEqual(sum(row.startswith(b'"0034"=') for row in data.splitlines()), 1)
                        for expected in (other, background, b";" * 511 + mode, b";" * 255 + mode):
                            if tail and expected in tail.splitlines():
                                self.assertIn(expected, data.splitlines())
                        if tail and eol == b"\r\n":
                            self.assertNotIn(b"\n", data.replace(b"\r\n", b""))

    def test_failed_replace_preserves_settings_and_cleans_up(self):
        self.reg.write_bytes(b'REGEDIT4\n"0034"=dword:00000003')
        original = self.reg.read_bytes()
        self.invoke("fail")
        self.assertEqual(self.reg.read_bytes(), original)
        self.assertFalse((self.root / "sample.reg.new").exists())


if __name__ == "__main__":
    if ROOT is None:
        raise SystemExit(__doc__)
    unittest.main()
