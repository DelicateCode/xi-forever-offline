"""Compile the unmodified Hub transport against a network-free fake xinet."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile


def main():
    tests = Path(__file__).resolve().parent
    src = tests.parent
    with tempfile.TemporaryDirectory(prefix="fox-http-") as tmp:
        work = Path(tmp)
        for name in ("fox_http.c", "fox_http.h"):
            shutil.copyfile(src / name, work / name)
        shutil.copyfile(tests / "test_fox_http.c", work / "test_fox_http.c")

        (work / "net").mkdir()
        (work / "net/xinet.h").write_text(
            "#include <stdint.h>\nuint64_t xi_ms(void);\n", encoding="ascii"
        )
        (work / "net/xinet_sock.h").write_text(
            """#include <stdint.h>
#include <stddef.h>
void *xi_tls_dial(const char *, uint16_t, const char *, int, char *, size_t);
int xi_tls_write(void *, const void *, size_t);
long xi_tls_read(void *, void *, size_t, int);
void xi_tls_hangup(void *);
""", encoding="ascii"
        )
        (work / "fox_config.h").write_text(
            """extern const char *test_host, *test_pin;
extern int test_port, test_data_port;
#define FOX_HOST test_host
#define FOX_PORT test_port
#define FOX_DATA_PORT test_data_port
#define FOX_CLIENT "30261204_0"
#define FOX_PIN test_pin
""", encoding="ascii"
        )

        compiler = os.environ.get("CC") or ("cl" if shutil.which("cl") else "cc")
        sources = ["fox_http.c", "test_fox_http.c"]
        exe = "test-http.exe" if os.name == "nt" else "test-http"
        if Path(compiler).stem.lower() in ("cl", "clang-cl"):
            args = ["/nologo", "/std:c11", "/W4", "/WX", "/O2", "/Fe:" + exe]
        else:
            args = ["-std=c11", "-Wall", "-Wextra", "-Werror", "-pedantic", "-O2", "-o", exe]
        subprocess.run([compiler, *args, *sources], cwd=work, check=True)
        subprocess.run([str(work / exe)], cwd=work, check=True)


if __name__ == "__main__":
    main()
