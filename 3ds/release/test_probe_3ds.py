"""Run python3 -m unittest -v test_probe_3ds from this directory. Loopback only."""
import base64
import hashlib
import io
import socketserver
import ssl
import subprocess
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import Mock

import probe_3ds as p


BUILD = "30261204_0"
FILES = {name: bytes([size % 251]) * size for name, size in p.MINIMUM.items()}
SAMPLE = FILES["xinet/gear.pak"]
ROUTE = "/3ds/files/" + hashlib.sha256(SAMPLE).hexdigest()


def index(files):
    rows = [f"XIFO1 {BUILD} {len(files)} {sum(map(len, files.values()))}\n"]
    for name, data in sorted(files.items()):
        rows.append(f"{hashlib.sha256(data).hexdigest()} {len(data)} {name}\n")
    return "".join(rows).encode()


class Fixture(socketserver.StreamRequestHandler):
    def handle(self):
        request = self.rfile.readline(4096)
        if not request:  # A failed pin must send no application data.
            return
        headers = []
        while (line := self.rfile.readline(4096)) not in (b"", b"\r\n"):
            headers.append(line)
        self.server.calls.append((request, headers))
        code, body, extra = 404, b"", ""
        if request == f"GET /3ds/{BUILD}/index.txt HTTP/1.1\r\n".encode():
            code, body = 200, index(FILES)
        elif request == f"GET {ROUTE} HTTP/1.1\r\n".encode():
            code, body = 200, SAMPLE
            if b"Range: bytes=1-\r\n" in headers:
                code, body, extra = 206, SAMPLE[1:], "Content-Range: bytes 1-15/16\r\n"
        self.wfile.write(f"HTTP/1.1 {code} Test\r\nContent-Length: {len(body)}\r\n{extra}\r\n".encode() + body)


class Tests(unittest.TestCase):
    def test_pinned_server(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as folder:
            subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                            "-keyout", "key.pem", "-out", "crt.pem", "-days", "1", "-subj", "/CN=test"],
                           cwd=folder, check=True, stderr=subprocess.DEVNULL)
            der = subprocess.check_output(["openssl", "pkey", "-in", "key.pem", "-pubout",
                                           "-outform", "DER"], cwd=folder)
            pin = "SHA256:" + base64.b64encode(hashlib.sha256(der).digest()).decode().rstrip("=")
            tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            tls.load_cert_chain(str(Path(folder) / "crt.pem"), str(Path(folder) / "key.pem"))
            with socketserver.TCPServer(("127.0.0.1", 0), Fixture) as server:
                server.calls = []
                server.socket = tls.wrap_socket(server.socket, server_side=True)
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    with self.assertRaisesRegex(p.Failure, "pin mismatch"):
                        p.probe(*server.server_address, "SHA256:" + "A" * 43, BUILD)
                    with redirect_stdout(io.StringIO()):
                        p.probe(*server.server_address, pin, BUILD)
                finally:
                    server.shutdown()
                    thread.join()
                self.assertEqual(len(server.calls), 4)
                for _, headers in server.calls:
                    self.assertIn(b"Accept-Encoding: identity\r\n", headers)
                    self.assertFalse(any(b"uthorization" in line or b"ookie" in line for line in headers))

    def test_reject_bad_index(self):
        good = index(FILES)
        for body in (good[:-1], good + b"\n", good.replace(b"XIFO1", b"XIFO2"),
                     index({**FILES, "xinet/../other": b"x"}), index({**FILES, "xinet/logs/03.bin": b"x"}),
                     index({**FILES, p.START: b"x" * 68}), index({**FILES, "xinet/ui.pak": b"short"}),
                     good.replace(b" 6 ", b" 7 "), good.replace(b"xinet/ui.pak", b"xinet/gear.pak")):
            with self.assertRaises(p.Failure):
                p.catalog(body, BUILD)

    def test_reject_bad_framing_and_ranges(self):
        for issue in (b"Content-Length: 1\r\n", b"Transfer-Encoding: chunked\r\n",
                      b"Content-Encoding: gzip\r\n", b"Content-Range: bytes 0-0/1\r\n",
                      b"Invalid Name: hi\r\n", b"X: " + b"a" * 4096 + b"\r\n"):
            raw = b"HTTP/1.1 200 OK\r\nContent-Length: 1\r\n" + issue + b"\r\nx"
            with self.assertRaises(p.Failure):
                p.response(Mock(recv=Mock(side_effect=[raw[:4096], b""])), 200, 1, None)
        for head in (b"HTTP/1.1 302 Redirect\r\nLocation: https://invalid",
                     b"HTTP/1.1 200 OK", b"HTTP/1.1 206 Partial\r\nContent-Range: bytes 0-0/2"):
            raw = head + b"\r\nContent-Length: 1\r\n\r\nx"
            with self.assertRaises(p.Failure):
                p.response(Mock(recv=Mock(return_value=raw)), 206, 1, b"bytes 1-1/2")


if __name__ == "__main__":
    unittest.main()
