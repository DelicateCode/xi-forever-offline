#!/usr/bin/env python3
"""Check a 3DS data endpoint using Python 3.9+ and the OpenSSL CLI.

Supply the IPv4 address, data port and public key pin from the trusted release
configuration. Like the handheld, this authenticates the key directly, including
on self-signed deployments. No cookies, redirects, proxies or files on disk.
"""
import argparse
import base64
import hashlib
import hmac
import io
import ipaddress
import re
import socket
import ssl
import subprocess
import sys
import time


MAX_INDEX = 8 * 1024 * 1024
MAX_SAMPLE = 1024 * 1024
MAX_SIZE = 2147483647
FIRST, START = "xinet/zones/z235.xz3", "xizone/zone.xz3"
MINIMUM = {START: 68, FIRST: 68, "xinet/compress.dat": 2048,
           "xinet/ui.pak": 116, "xinet/tables.bin": 3500, "xinet/gear.pak": 16}
# Mirror the publishing and client allowlists. Never follow a path from the index.
EXACT = set("""
compress.dat ui.pak gear.pak furniture.pak ships.pak tables.bin dust.bin
items.bin items_one.bin items_many.bin spells.bin abilities.bin keyitems.bin
titles.bin zones.bin descs.bin messages.bin sysmes.bin words.bin statuses.bin
spelldescs.bin merits.bin jobpoints.bin abilitydescs.bin spellinfo.bin
abilityinfo.bin equip.bin item_icons.bin status_icons.bin jobicons.bin
maps/maps.bin zones/lines.bin zones/submaps.bin zones/mhdoors.bin
""".split())
PATTERNS = """
zones/zN.xz3 zones/mhN.xz3 zones/mhN.col zones/cutN.bin zones/N.fx zones/N.skx
zones/N.wx zones/N.npc zones/N.msg zones/N.col maps/N_N.tex spells/N.rfx
spells/N.sfx world/N.rfx logs/N.bin logs/Nd.bin
""".split()
NAMED = re.compile("|".join(re.escape(p).replace("N", "(?:0|[1-9][0-9]{0,5})") for p in PATTERNS))


class Failure(Exception):
    """Only local, safe diagnostics may be displayed."""


def require(ok, message):
    if not ok:
        raise Failure(message)


def catalog(body, build):
    require(0 < len(body) <= MAX_INDEX, "invalid index length")
    stream = io.BytesIO(body)
    header = re.fullmatch(rb"XIFO1 (30[0-9]{6}_[0-9]) ([1-9][0-9]{0,4}) ([1-9][0-9]{0,13})\n",
                          stream.readline(80))
    require(header and header[1].decode() == build, "invalid index header or wrong build")
    count, total = int(header[2]), int(header[3])
    require(count <= 32768 and total <= count * MAX_SIZE, "invalid index totals")
    entries, objects, last = {}, {}, ""
    for _ in range(count):
        row = re.fullmatch(rb"([0-9a-f]{64}) ([1-9][0-9]{0,9}) ([a-z0-9_./]{1,127})\n",
                           stream.readline(210))
        require(row, "invalid index row")
        digest, size, path = row[1].decode(), int(row[2]), row[3].decode()
        allowed = path == START or (path.startswith("xinet/") and
                                    (path[6:] in EXACT or NAMED.fullmatch(path[6:])))
        require(allowed and path > last, "unexpected, repeated or unordered index path")
        require(MINIMUM.get(path, 68 if path.endswith(".xz3") else 1) <= size <= MAX_SIZE,
                "invalid indexed size")
        require(objects.setdefault(digest, size) == size, "inconsistent sizes for one digest")
        entries[path] = size, digest
        last = path
        total -= size
    require(not stream.read(1) and total == 0, "index count or byte total mismatch")
    require(MINIMUM.keys() <= entries.keys() and entries[START] == entries[FIRST],
            "incomplete startup set or mismatched startup zone")
    return entries


def spki_pin(der):
    """Extract the leaf SubjectPublicKeyInfo using the system OpenSSL."""
    try:
        pem = ssl.DER_cert_to_PEM_cert(der).encode("ascii")
        result = subprocess.run(["openssl", "x509", "-pubkey", "-noout"], input=pem,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True, timeout=5)
        lines = result.stdout.splitlines()
        require(len(lines) >= 3 and lines[0] == b"-----BEGIN PUBLIC KEY-----" and
                lines[-1] == b"-----END PUBLIC KEY-----", "invalid OpenSSL result")
        spki = base64.b64decode(b"".join(lines[1:-1]), validate=True)
    except (ValueError, OSError, subprocess.SubprocessError):
        raise Failure("cannot extract SPKI with OpenSSL") from None
    return "SHA256:" + base64.b64encode(hashlib.sha256(spki).digest()).decode().rstrip("=")


def response(conn, status, limit, expected_range):
    # Reproduce the handheld's framing rules without a client library silently
    # normalizing duplicate headers, decoding gzip or following redirects.
    end = time.monotonic() + 15
    data = bytearray()
    while b"\r\n\r\n" not in data:
        require(len(data) < 4096, "HTTP headers exceed 4096 bytes")
        left = end - time.monotonic()
        require(left > 0, "header timeout")
        conn.settimeout(left)
        part = conn.recv(4096 - len(data))
        require(part, "incomplete HTTP headers")
        data.extend(part)
    raw, _, body = data.partition(b"\r\n\r\n")
    lines = bytes(raw).split(b"\r\n")
    first = re.fullmatch(rb"HTTP/1\.[01] ([0-9]{3})(?: [^\x00-\x1f\x7f]*)?", lines[0])
    require(first, "invalid HTTP status line")
    require(int(first[1]) == status, f"expected HTTP {status}, got {int(first[1])}")
    fields = {}
    for line in lines[1:]:
        name, sep, value = line.partition(b":")
        require(sep and re.fullmatch(rb"[a-zA-Z0-9!#$%&'*+.^_~|\x60-]+", name)
                and not re.search(rb"[\x00-\x08\x0a-\x1f\x7f]", value), "invalid HTTP header")
        name, value = name.lower(), value.strip(b" \t")
        require(name != b"transfer-encoding" and
                (name != b"content-encoding" or value.lower() == b"identity"), "encoded response")
        if name in (b"content-length", b"content-range"):
            require(name not in fields, "duplicate length or range")
            fields[name] = value
    length = fields.get(b"content-length", b"")
    require(length.isdigit(), "missing or invalid Content-Length")
    length = int(length)
    require(length <= limit and (length or status == 404), "unexpected body length")
    require(fields.get(b"content-range") == expected_range, "incorrect Content-Range")
    conn.settimeout(15)
    while len(body) < length:
        part = conn.recv(4096)
        require(part, "truncated HTTP body")
        body.extend(part)
    require(len(body) == length, "body exceeds Content-Length")
    return body


def probe(host, port, pin, build):
    try:
        address = ipaddress.IPv4Address(host)
    except ValueError:
        raise Failure("supply the configured IPv4 address only") from None
    require(str(address) == host and 1 <= port <= 65535, "invalid IPv4 address or port")
    require(re.fullmatch(r"30[0-9]{6}_[0-9]", build), "invalid build")
    require(re.fullmatch(r"SHA256:[A-Za-z0-9+/]{43}", pin) and
            base64.b64encode(base64.b64decode(pin[7:] + "=")).decode()[:-1] == pin[7:],
            "expected a canonical, unpadded SHA256 SPKI pin")
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    # The configured pin is the trust anchor. Check it on every connection
    # before sending even the request path. There is no unpinned option.
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE

    def get(route, status, limit, offset=0):
        suffix = f"Range: bytes={offset}-\r\n" if offset else ""
        expected = f"bytes {offset}-{limit-1}/{limit}".encode() if offset else None
        request = (f"GET {route} HTTP/1.1\r\nHost: {host}:{port}\r\n"
                   f"Accept-Encoding: identity\r\nConnection: close\r\n{suffix}\r\n")
        with socket.create_connection((host, port), timeout=8) as sock:
            with context.wrap_socket(sock) as conn:
                actual = spki_pin(conn.getpeercert(binary_form=True))
                require(hmac.compare_digest(actual, pin), "TLS public key pin mismatch")
                conn.sendall(request.encode("ascii"))
                return response(conn, status, limit - offset, expected)

    entries = catalog(get(f"/3ds/{build}/index.txt", 200, MAX_INDEX), build)
    print(f"PASS pinned HTTPS, index for {build}, {len(entries)} entries")
    sample = min((item for item in entries.values() if 2 <= item[0] <= MAX_SAMPLE), default=None)
    require(sample, "no range-testable file at or below 1 MiB")
    size, digest = sample
    route = "/3ds/files/" + digest
    data = get(route, 200, size)
    require(len(data) == size and hashlib.sha256(data).hexdigest() == digest, "file size or SHA mismatch")
    print(f"PASS HTTP 200, {size} bytes, SHA256 verified")
    offset = max(1, size - 128)
    require(get(route, 206, size, offset) == data[offset:], "resumed bytes differ")
    print(f"PASS HTTP 206, exact Content-Range and {size-offset} resumed bytes")
    known = {d for _, d in entries.values()}
    absent = next(f"{i:064x}" for i in range(len(known) + 1) if f"{i:064x}" not in known)
    get("/3ds/files/" + absent, 404, 65536)
    print("PASS HTTP 404 for unknown digest")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--host", required=True, help="Release IPv4 address")
    parser.add_argument("--port", type=int, required=True, help="HTTPS data port")
    parser.add_argument("--pin", required=True, help="Trusted SHA256: SPKI pin")
    parser.add_argument("--build", default="30261204_0")
    args = parser.parse_args()
    try:
        probe(**vars(args))
    except Failure as exc:
        print(f"FAIL {exc}", file=sys.stderr)
        return 1
    except OSError:
        print("FAIL connection, TLS handshake or network read", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
