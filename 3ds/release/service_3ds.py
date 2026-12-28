"""Render the isolated systemd unit after checking the existing Hub public key pin."""
import argparse
from pathlib import Path
import re
import ssl
import stat

import pack_catalog
import probe_3ds


def unit(server_dir, pin, caddy):
    server_dir = pack_catalog.folder(server_dir)
    for path in (server_dir, caddy):
        if not (path.is_absolute() and ".." not in path.parts and
                re.fullmatch(r"(?:[a-zA-Z]:)?/[-A-Za-z0-9_./]+", path.as_posix())):
            raise ValueError("Supply simple absolute paths without spaces")
    cert = server_dir/"login.cert"
    key = server_dir/"login.key"
    for path in (cert, key):
        info = pack_catalog.metadata(path)
        if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= 1048576:
            raise ValueError("Expected the existing Hub TLS files")
    # Only the public leaf certificate is read here. systemd supplies private credentials at runtime.
    leaf, end, _ = cert.read_text(encoding="ascii").partition("-----END CERTIFICATE-----")
    if not end or probe_3ds.spki_pin(ssl.PEM_cert_to_DER_cert(leaf + end)) != pin:
        raise ValueError("Certificate does not match the configured 3DS public key pin")
    return f"""[Unit]
Description=Forever XI 3DS static downloads
After=network.target
ConditionPathExists=/etc/xifo-3ds-data/Caddyfile

[Service]
Type=simple
DynamicUser=yes
StateDirectory=xifo-3ds-data
WorkingDirectory=/var/lib/xifo-3ds-data
Environment=XDG_CONFIG_HOME=/var/lib/xifo-3ds-data/config
Environment=XDG_DATA_HOME=/var/lib/xifo-3ds-data/data
LoadCredential=login.cert:{cert.as_posix()}
LoadCredential=login.key:{key.as_posix()}
ExecStartPre={caddy.as_posix()} validate --config /etc/xifo-3ds-data/Caddyfile --adapter caddyfile
ExecStart={caddy.as_posix()} run --config /etc/xifo-3ds-data/Caddyfile --adapter caddyfile
Restart=on-failure
RestartSec=5
NoNewPrivileges=yes
CapabilityBoundingSet=
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes
ProtectKernelTunables=yes
ProtectKernelModules=yes
ProtectControlGroups=yes
RestrictSUIDSGID=yes
UMask=0077

[Install]
WantedBy=multi-user.target
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--server-dir", required=True, type=Path, help="Hub directory with login.cert and login.key")
    parser.add_argument("--pin", required=True, help="Trusted FOXI_3DS_PIN")
    parser.add_argument("--caddy", type=Path, default=Path("/usr/bin/caddy"))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = unit(args.server_dir, args.pin, args.caddy)
        with args.out.open("x", encoding="ascii", newline="\n") as f:
            f.write(result)
        print("Verified Hub pin and rendered", args.out, "without installing or starting it")
    except (OSError, ValueError, probe_3ds.Failure) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
