"""Optional loopback-only integration check for a synthetic 3DS data site.

Call wire_test(game_dir, host, port, pin, fixture_dir) while the HTTPS fixture
is running. Requires the applied game tree, OpenSSL, and MSVC or cc + libcrypto.
"""
import hashlib
import hmac
import ipaddress
import os
from pathlib import Path
import re
import runpy
import shutil
import socket
import ssl
import subprocess
import tempfile
import unittest


BUILD = "30261204_0"

# Reuse data_client.c's driver, fragmented reads and host-side filesystem.
# Replace only its synthetic HTTP generator with a byte-for-byte replay.
DRIVER = r"""
#define xi_tls_write unused_synthetic_write
#include "data_client.c"
#undef xi_tls_write
int xi_tls_write(void *c, const void *buf, size_t n)
{
    static unsigned seq;
    char path[64], request[4096];
    assert(c && open_conn && !input && n < sizeof(request));
    snprintf(path, sizeof(path), "request-%u", seq);
    FILE *f = fopen(path, "rb");
    if (!f) return 0;
    size_t got = fread(request, 1, sizeof(request), f);
    fclose(f);
    if (got != n || memcmp(request, buf, n)) return 0;
    request[n] = 0;
    if (strstr(request, "GET /3ds/files/")) ++files;
    if (strstr(request, "Range: bytes=")) ++partials;
    snprintf(path, sizeof(path), "reply-%u", seq++);
    input = fopen(path, "rb");
    return input != NULL;
}
"""


def compile_driver(game, root, host, port, pin):
    cc = os.environ.get("CC") or ("cl" if os.name == "nt" else "cc")
    env = os.environ.copy()
    if os.name == "nt" and not shutil.which(cc):
        env = runpy.run_path(str(game / "tests/test_client.py"))["compiler_env"]()
    compiler = shutil.which(cc, path=env.get("PATH"))
    if not compiler:
        raise unittest.SkipTest("no host C compiler")
    for name in ("fox_http.c", "fox_http.h", "fox_data.c", "fox_data.h"):
        shutil.copyfile(game / name, root / name)
    for name in ("data_client.c", "data_host.h"):
        shutil.copyfile(game / "tests" / name, root / name)
    (root / "net").mkdir()
    (root / "net/xinet.h").write_text("#include <stdint.h>\nuint64_t xi_ms(void);\n")
    (root / "net/xinet_sock.h").write_text(
        "#include <stdint.h>\n#include <stddef.h>\n"
        "void *xi_tls_dial(const char *, uint16_t, const char *, int, char *, size_t);\n"
        "int xi_tls_write(void *, const void *, size_t);\n"
        "long xi_tls_read(void *, void *, size_t, int);\nvoid xi_tls_hangup(void *);\n")
    (root / "fox_config.h").write_text(
        f'#define FOX_HOST "{host}"\n#define FOX_PIN "{pin}"\n#define FOX_CLIENT "{BUILD}"\n'
        f'#define FOX_PORT 54100\n#define FOX_DATA_PORT {port}\n')
    (root / "driver.c").write_text(DRIVER)
    sources = ["driver.c", "fox_http.c", "fox_data.c"]
    if Path(cc).stem.lower() in ("cl", "clang-cl"):
        exe = root / "wire.exe"
        flags = ["/nologo", "/std:c11", "/W4", "/WX", "/D_CRT_SECURE_NO_WARNINGS",
                 "/DFOX_DATA_HOST_TEST", "/Fe:wire.exe", *sources, "bcrypt.lib"]
    else:
        exe = root / "wire"
        flags = ["-std=c11", "-Wall", "-Wextra", "-Werror", "-DFOX_DATA_HOST_TEST",
                 *sources, "-lcrypto", "-o", "wire"]
    subprocess.run([compiler, *flags], cwd=root, env=env, check=True, timeout=90)
    return exe


def wire_test(game_dir, host, port, pin, fixture_dir):
    ip = ipaddress.IPv4Address(host)
    if not ip.is_loopback or str(ip) != host or type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("wire test requires an IPv4 loopback fixture")
    if not re.fullmatch(r"SHA256:[A-Za-z0-9+/]{43}", pin):
        raise ValueError("expected a fixture SPKI pin")
    here = Path(__file__).resolve().parent
    probe = runpy.run_path(str(here / "probe_3ds.py"))
    require = probe["require"]
    fixture = Path(fixture_dir)
    site = runpy.run_path(str(here / "pack_catalog.py"))
    metadata = site["inventory"](site["folder"](fixture))
    require(len(metadata) <= 32 and sum(s.st_size for s in metadata.values()) <= 16 << 20,
            "expected a small synthetic fixture")
    items = {name: (s.st_size, site["digest"](fixture / name, s)) for name, s in metadata.items()}
    key = "xinet/compress.dat"
    size, sha = items[key]
    require(min(items) == key, "expected compress.dat first")
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    tls.check_hostname = False
    tls.verify_mode = ssl.CERT_NONE  # The supplied SPKI is mandatory before each request.

    with tempfile.TemporaryDirectory(prefix="wire-", dir=here) as tmp:
        root = Path(tmp)
        exe = compile_driver(Path(game_dir).resolve(), root, host, port, pin)
        card = root / "card"
        card.mkdir()
        env = {k: v for k, v in os.environ.items() if k not in ("DISCONNECT", "PAUSE_AT", "LOW_SPACE")}

        def capture(seq, route, limit, offset=0, truncate=False):
            suffix = f"Range: bytes={offset}-\r\n" if offset else ""
            request = (f"GET {route} HTTP/1.1\r\nHost: {host}:{port}\r\n"
                       f"Accept-Encoding: identity\r\nConnection: close\r\n{suffix}\r\n").encode()
            with socket.create_connection((host, port), timeout=8) as sock:
                with tls.wrap_socket(sock) as conn:
                    actual = probe["spki_pin"](conn.getpeercert(binary_form=True))
                    require(hmac.compare_digest(actual, pin), "fixture pin mismatch")
                    conn.sendall(request)
                    raw = bytearray()
                    while chunk := conn.recv(16384):
                        raw.extend(chunk)
                        require(len(raw) <= 4096 + limit, "oversized fixture reply")
            head, split, body = raw.partition(b"\r\n\r\n")
            require(split and len(head) + 4 <= 4096, "fixture header boundary missing")
            if seq == 0:
                require(probe["catalog"](body, BUILD) == items, "site differs from synthetic fixture")
            if truncate:
                require(len(body) == size, "expected full response before simulated disconnect")
                del raw[len(head) + 4 + size // 2:]
            (root / f"request-{seq}").write_bytes(request)
            (root / f"reply-{seq}").write_bytes(raw)

        def attempt(how):
            capture(0, f"/3ds/{BUILD}/index.txt", probe["MAX_INDEX"])
            if how == "drop":
                capture(1, "/3ds/files/" + sha, size, truncate=True)
                expected = (0, 1, 0, 0)
            elif how == "resume":
                for seq, name in enumerate(sorted(items), 1):
                    length, digest = items[name]
                    offset = size // 2 if name == key else 0
                    capture(seq, "/3ds/files/" + digest, length - offset, offset)
                expected = (1, len(items), 1, 0)
            else:
                expected = (1, 0, 0, 0)
            result = subprocess.check_output([str(exe)], cwd=root, env=env, text=True, timeout=30)
            status = tuple(map(int, result.split()[:4]))
            require(status == expected, f"native {how} returned {status}, expected {expected}")

        attempt("drop")
        part = card / (key + ".xifo-part")
        require(not (card / key).exists() and part.stat().st_size == size // 2,
                "interrupted file was not retained as a partial")
        attempt("resume")
        attempt("recheck")
        installed = {p.relative_to(card).as_posix(): (p.stat().st_size, hashlib.sha256(p.read_bytes()).hexdigest())
                     for p in card.rglob("*") if p.is_file()}
        require(installed == items, "native card contents differ from fixture")
    print("PASS native C HTTP replay, interrupted file, ranged resume, full card verification and recheck")
