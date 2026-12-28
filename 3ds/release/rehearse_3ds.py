"""Run an isolated 3DS release rehearsal with synthetic bytes and ephemeral TLS on 127.0.0.1."""
import argparse
from contextlib import contextmanager
import hashlib
import http.client
import os
from pathlib import Path
import shutil
import socket
import ssl
import subprocess
import tempfile
import time

import bundles_3ds as b
import probe_3ds
import site_3ds

BUILD = "30261204_0"
TAG1, TAG2 = "3ds-" + BUILD + "-r1", "3ds-" + BUILD + "-r2"
LIMIT = 550 * 1024


def synthetic(folder, revision=1):
    """Generate conspicuous test bytes with no game content. Never use on a real card."""
    data = {
        "xinet/compress.dat": 512 * 1024,
        "xinet/tables.bin": 200 * 1024,
        "xinet/ui.pak": 12288,
        "xinet/zones/z235.xz3": 32768,
        "xinet/zones/z51.xz3": 32768,
    }
    for name, count in data.items():
        path = folder / name
        path.parent.mkdir(exist_ok=True, parents=True)
        marker = b"XIFO-SYNTHETIC-TEST-ONLY|" + name.encode("ascii")
        if name == "xinet/compress.dat":
            marker += f"|r{revision}".encode()
        pattern = marker + b"\n" + bytes(range(256))
        path.write_bytes((pattern * (count // len(pattern) + 1))[:count])
    (folder/"xinet/gear.pak").write_bytes(b"XIFO-SYNTHETIC-TEST-ONLY\n" * 8)
    (folder/"xizone").mkdir()
    shutil.copyfile(folder/"xinet/zones/z235.xz3", folder/"xizone/zone.xz3")


def fixture(folder, out, revision=1):
    synthetic(folder, revision)
    tag = {1: TAG1, 2: TAG2}[revision]
    return b.pack(folder, out, tag, confirm_distribution_rights=True, limit=LIMIT)


def compare(wanted, generated):
    names = {p.name for p in generated.iterdir()}
    b.require(names == {p.name for p in wanted.iterdir()}, "Unexpected fixture file list")
    for name in names:
        b.require(b._read(wanted/name, LIMIT) == (generated/name).read_bytes(), "Unexpected fixture content")


def test_cert(temp):
    cert, key = temp / "login.cert", temp / "login.key"
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
                    "-subj", "/CN=local-xifo-test", "-out", str(cert), "-keyout", str(key)],
                   capture_output=True, check=True)
    pin = probe_3ds.spki_pin(ssl.PEM_cert_to_DER_cert(cert.read_text(encoding="ascii")))
    return cert, key, pin


@contextmanager
def server(temp, root, releases, cert, key):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    config = temp/"Caddyfile"
    config.write_text(site_3ds.render(root, releases, cert=cert, key=key, port=port),
                      encoding="ascii", newline="\n")
    env = dict(os.environ, XDG_DATA_HOME=str(temp/"data"), XDG_CONFIG_HOME=str(temp/"config"),
               APPDATA=str(temp/"data"), LOCALAPPDATA=str(temp/"data"))
    with (temp/"server.log").open("wb") as log:
        args = ["--config", str(config), "--adapter", "caddyfile"]
        subprocess.run(["caddy", "validate", *args], stdout=log, stderr=log, env=env, cwd=temp, check=True)
        proc = subprocess.Popen(["caddy", "run", *args], stdout=log, stderr=log, cwd=temp, env=env,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        try:
            for _ in range(120):
                if proc.poll() is not None:
                    raise RuntimeError("Local Caddy process exited")
                try:
                    with socket.create_connection(("127.0.0.1", port), 0.25):
                        break
                except OSError:
                    time.sleep(0.05)
            else:
                raise RuntimeError("Local Caddy did not start")
            yield port
        finally:
            if proc.poll() is None:
                proc.terminate()
            proc.wait(timeout=10)


def request(port, pin, path, *, method="GET", offset=0):
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    context.maximum_version = ssl.TLSVersion.TLSv1_2
    connection = http.client.HTTPSConnection("127.0.0.1", port, timeout=5, context=context)
    try:
        connection.connect()
        b.require(probe_3ds.spki_pin(connection.sock.getpeercert(binary_form=True)) == pin, "Unexpected pin")
        connection.request(method, path, headers={"Range": f"bytes={offset}-"} if offset else {})
        response = connection.getresponse()
        return response.status, response.read(1 << 20)
    finally:
        connection.close()


def rehearse(temp, existing=None, game_dir=None):
    cert, key, pin = test_cert(temp)
    root = temp/"site"
    src = temp/"fixtures"
    assets = temp/"release"
    sha1 = fixture(src, assets)
    if existing:
        existing = Path(os.path.abspath(existing))
        compare(existing, assets)
        assets = existing
    first = b.ingest(assets, root, TAG1, sha1)
    b.require(site_3ds.TEST_DIGEST in b.parse_index((first/"index.txt").read_bytes(), BUILD),
              "Missing test sentinel")
    try:
        site_3ds.render(root, [(TAG1, sha1)], public=True)
    except ValueError as exc:
        if "loopback" not in str(exc):
            raise
    else:
        raise ValueError("Public test deployment was allowed")
    print("PASS fixture, import, public-host guard and deduplicated startup zone")
    old = (src/"xinet/compress.dat").read_bytes()
    old_url = "/3ds/files/" + hashlib.sha256(old).hexdigest()
    with server(temp, root, [(TAG1, sha1)], cert, key) as port:
        probe_3ds.probe("127.0.0.1", port, pin, BUILD)
        for path in ["/", "/release.json", "/3ds/" + BUILD + "/release.json",
                     "/3ds/files/index.txt", "/3ds/30261205_0/index.txt", "/3ds/files/" + "A"*64]:
            b.require(request(port, pin, path)[0] == 404, "Unexpected public path")
        b.require(request(port, pin, old_url, method="POST")[0] == 404, "Unexpected method")
        b.require(request(port, pin, old_url, offset=len(old))[0] == 416, "Bad range accepted")
        print("PASS TLS 1.2, unlisted paths, method and invalid range")
        if game_dir:
            from test_client_wire import wire_test
            wire_test(game_dir.resolve(), "127.0.0.1", port, pin, src)
    second = temp/"next"
    sha2 = fixture(temp/"new", second, 2)
    b.ingest(second, root, TAG2, sha2)
    index_url = f"/3ds/{BUILD}/index.txt"
    for active, retained, expected in [((TAG2, sha2), (TAG1, sha1), second),
                                        ((TAG1, sha1), (TAG2, sha2), assets)]:
        with server(temp, root, [active, retained], cert, key) as port:
            b.require(request(port, pin, index_url) == (200, (expected/"index.txt").read_bytes()),
                      "Wrong active release")
            b.require(request(port, pin, old_url, offset=65539) == (206, old[65539:]),
                      "Could not resume a retained release")
    print("PASS revision switch, old URL resume and rollback")
    print("Synthetic release.json SHA256", sha1)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fixture", type=Path, help="Also compare and ingest prebuilt synthetic assets")
    p.add_argument("--game-dir", type=Path, help="Run the native HTTP/SD replay against patched 3ds/game")
    args = p.parse_args()
    for name in ("caddy", "openssl"):
        if not shutil.which(name):
            p.error(f"Missing {name} on PATH")
    with tempfile.TemporaryDirectory(prefix="xifo-local-") as temp:
        rehearse(Path(temp), args.fixture, args.game_dir)


if __name__ == "__main__":
    main()
