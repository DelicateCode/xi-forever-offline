"""Compile and run native Hub contract tests against the pinned upstream parser."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def compiler_env():
    env = os.environ.copy()
    if os.name != "nt" or shutil.which("cl"):
        return env
    locator = Path(os.environ["ProgramFiles(x86)"]) / "Microsoft Visual Studio/Installer/vswhere.exe"
    install = subprocess.check_output(
        [str(locator), "-latest", "-products", "*", "-requires", "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
         "-property", "installationPath", "-utf8"], encoding="utf-8").strip()
    if not install:
        raise SystemExit("Install the MSVC x64 C tools or use a Developer Command Prompt.")
    settings = subprocess.check_output(
        ["cmd.exe", "/d", "/c", "VsDevCmd.bat -no_logo -arch=amd64 -host_arch=amd64 && set"],
        cwd=Path(install) / "Common7/Tools", encoding="mbcs", errors="replace")
    for line in settings.splitlines():
        key, sep, value = line.partition("=")
        if sep and key:
            env[key.upper()] = value
    return env


def main(upstream):
    source = Path(__file__).resolve().parents[1]
    platform = upstream.resolve() / "platforms/3ds"
    sources = [source / "tests/client.c", source / "fox_core.c", platform / "net/json.c"]
    env = compiler_env()
    with tempfile.TemporaryDirectory(prefix="xifo-client-") as folder:
        temp = Path(folder).resolve()
        assert temp.parent == Path(tempfile.gettempdir()).resolve()
        (temp / "fox_config.h").write_text(
            '#define FOX_HOST "hub.test"\n#define FOX_PIN "SHA256:' + "x" * 43 + '"\n', encoding="ascii")
        includes = [temp, source, platform]
        if os.name == "nt":
            output = temp / "client.exe"
            cl = shutil.which("cl.exe", path=env["PATH"])
            if not cl:
                raise SystemExit("MSVC compiler was not found.")
            command = [cl, "/nologo", "/std:c11", "/utf-8", "/W3", "/WX", "/D_CRT_SECURE_NO_WARNINGS",
                       *["/I" + str(p) for p in includes], *sources, "/Fe:" + str(output)]
        else:
            output = temp / "client"
            command = [env.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror",
                       *["-I" + str(p) for p in includes], *sources, "-o", output]
        subprocess.run(command, check=True, cwd=temp, env=env)
        subprocess.run([output], check=True, cwd=temp, env=env, timeout=30)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python3 tests/test_client.py <upstream>")
    main(Path(sys.argv[1]))
