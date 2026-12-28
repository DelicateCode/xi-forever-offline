"""Check imported immutable releases and render a standalone Caddyfile. No network changes."""
import argparse
import hashlib
from pathlib import Path
import re
import stat

import bundles_3ds as b
import pack_catalog as catalog


TEST_DIGEST = hashlib.sha256(b"XIFO-SYNTHETIC-TEST-ONLY\n" * 8).hexdigest()
CREDENTIALS = Path("/run/credentials/xifo-3ds-data.service")


def validate(root, tag, trusted, public):
    folder = catalog.folder(root / "releases" / tag)
    raw = b._read(folder / "release.json", b.MAX_MANIFEST)
    manifest = b.parse_manifest(raw, tag, trusted)
    index = b._read(folder / "index.txt", b.MAX_INDEX)
    b.require(len(index) == manifest["index"]["size"] and
              hashlib.sha256(index).hexdigest() == manifest["index"]["sha256"], "Index changed since import")
    blobs = b.parse_index(index, manifest["build"])
    b.require(not public or TEST_DIGEST not in blobs, "Test releases must stay on loopback")
    store = catalog.folder(folder / "blobs")
    b.require({f.name for f in store.iterdir()} == set(blobs), "Unexpected or missing content")
    for sha, size in blobs.items():
        path = store / sha
        info = catalog.metadata(path)
        b.require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size == size,
                  "Invalid file in release")
        b.require(catalog.digest(path, info) == sha, "Content changed since import")
    return manifest["build"]


def safe_path(path):
    # Reject placeholders, quotes, argument separators and environment expansions.
    p = path.absolute().as_posix()
    b.require(".." not in path.parts and re.fullmatch(r"(?:[a-zA-Z]:)?/[A-Za-z0-9_./ +()-]+", p),
              "Use simple absolute deployment paths")
    return '"' + p + '"'


def render(root, releases, *, port=54101, public=False, cert=CREDENTIALS/"login.cert",
           key=CREDENTIALS/"login.key"):
    b.require(1024 <= port <= 65535 and port != 54100, "Use a separate unprivileged data port")
    b.require(1 <= len(releases) <= 16, "Supply the active release and up to 15 retained releases")
    tags = [tag for tag, _ in releases]
    b.require(len(set(tags)) == len(tags), "Duplicate release")
    for tag in tags:
        b.tag_build(tag)
    root = catalog.folder(root)
    builds = [validate(root, tag, sha, public) for tag, sha in releases]
    b.require(len(set(builds)) == 1, "Retained releases must use the same build")
    current = tags[0]
    bind = "0.0.0.0" if public else "127.0.0.1"
    fallback = " ".join("/" + tag + "/blobs/{re.blob.1}" for tag in tags)
    lines = [
        "{", "\tadmin off", "\tauto_https off", "\tpersist_config off",
        "\tservers {", "\t\tprotocols h1", "\t}", "}", "",
        f"https://:{port} {{", f"\tbind {bind}",
        f"\ttls {safe_path(cert)} {safe_path(key)}",
        "\t@list {", "\t\tmethod GET HEAD", f"\t\tpath /3ds/{builds[0]}/index.txt", "\t}",
        "\t@file {", "\t\tmethod GET HEAD",
        '\t\tpath_regexp blob "^/3ds/files/([0-9a-f]{64})$"', "\t}",
        "\thandle @list {", f"\t\troot * {safe_path(root/'releases'/current)}",
        '\t\theader Cache-Control "no-store"', "\t\trewrite * /index.txt", "\t\tfile_server", "\t}",
        "\thandle @file {", f"\t\troot * {safe_path(root/'releases')}",
        '\t\theader Cache-Control "public, max-age=31536000, immutable"',
        f"\t\ttry_files {fallback} =404", "\t\tfile_server", "\t}",
        "\thandle {", "\t\trespond 404", "\t}", "}", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--retain", action="append", default=[], metavar="TAG=SHA256")
    parser.add_argument("--out", required=True, type=Path, help="New Caddyfile path")
    parser.add_argument("--port", type=int, default=54101)
    parser.add_argument("--cert", type=Path, default=CREDENTIALS/"login.cert")
    parser.add_argument("--key", type=Path, default=CREDENTIALS/"login.key")
    parser.add_argument("--public", action="store_true", help="Render an all-IPv4 listener instead of loopback")
    parser.add_argument("--confirm-distribution-rights", action="store_true")
    args = parser.parse_args()
    if args.public and not args.confirm_distribution_rights:
        parser.error("Review the distribution rights of all included revisions before enabling public access")
    try:
        releases = [(args.tag, args.manifest_sha256)]
        for pair in args.retain:
            tag, _, digest = pair.partition("=")
            releases.append((tag, digest))
        text = render(args.root, releases, port=args.port, public=args.public, cert=args.cert, key=args.key)
        with args.out.open("x", encoding="ascii", newline="\n") as f:
            f.write(text)
        print("Validated and rendered", args.out, "for", "all IPv4 addresses" if args.public else "loopback only")
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
