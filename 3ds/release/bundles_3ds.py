"""Build approved 3DS release assets or verify an offline release into an inactive directory."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import struct
import tempfile
import zipfile

import pack_catalog as catalog


BUNDLE_LIMIT = 1900 * 2**20
MAX_BUNDLES = 998  # Two more release assets are the index and the manifest.
MAX_MANIFEST = 1 << 20
MAX_INDEX = catalog.MAX_INDEX
CHUNK = 1 << 20
HEX = re.compile(r"[0-9a-f]{64}")
BUILD = r"30[0-9]{6}_[0-9]"
# Classic ZIP, stored entries named by 64 ASCII characters, no extras or comments.
END = struct.Struct("<4s4H2IH")
CENTRAL = 46 + 64
ENTRY = 30 + 64 + CENTRAL


def require(ok, message):
    if not ok:
        raise ValueError(message)


def tag_build(tag: str) -> str:
    match = isinstance(tag, str) and re.fullmatch(rf"3ds-({BUILD})-r[1-9][0-9]{{0,8}}", tag)
    require(match, "Invalid 3DS release tag")
    return match[1]


def _rows(data, build):
    require(isinstance(build, str) and re.fullmatch(BUILD, build), "Invalid client build")
    require(0 < len(data) <= MAX_INDEX and data.endswith(b"\n"), "Invalid index size or termination")
    require(data.count(b"\n") <= catalog.MAX_FILES + 1, "Too many index rows")
    header, *lines = data[:-1].decode("ascii").split("\n")
    fields = re.fullmatch(r"XIFO1 (\S+) ([1-9][0-9]{0,4}) ([1-9][0-9]{0,13})", header)
    require(fields and fields[1] == build and int(fields[2]) == len(lines), "Invalid index header")
    previous, total = "", 0
    rows, blobs = {}, {}
    for line in lines:
        row = re.fullmatch(r"([0-9a-f]{64}) ([1-9][0-9]{0,9}) (\S{1,127})", line)
        require(row, "Invalid index row")
        sha, size, path = row[1], int(row[2]), row[3]
        require(path > previous and catalog.allowed(path), "Unexpected or out-of-order path")
        minimum = catalog.MINIMUM.get(path, 68 if path.endswith(".xz3") else 1)
        require(minimum <= size <= catalog.MAX_SIZE, "Invalid file size")
        require(blobs.setdefault(sha, size) == size, "Conflicting sizes for one digest")
        rows[path] = (sha, size)
        total += size
        previous = path
    require(total == int(fields[3]) and catalog.MINIMUM.keys() <= rows.keys(), "Incomplete index")
    require(rows[catalog.FIRST] == rows[catalog.START], "Startup zone mismatch")
    return rows, blobs


def parse_index(data: bytes, build: str) -> dict[str, int]:
    """Return the distinct blobs in a validated, canonical SD index."""
    return _rows(data, build)[1]


def _number(n, maximum):
    return type(n) is int and 0 < n <= maximum


def _unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "Duplicate manifest key")
    return obj


def _asset(item, name, maximum):
    require(isinstance(item, dict) and set(item) == {"name", "size", "sha256"} and item["name"] == name
            and _number(item["size"], maximum) and isinstance(item["sha256"], str)
            and HEX.fullmatch(item["sha256"]), "Invalid asset record")


def parse_manifest(data: bytes, tag: str, manifest_sha256: str) -> dict:
    build = tag_build(tag)
    require(0 < len(data) <= MAX_MANIFEST and isinstance(manifest_sha256, str) and HEX.fullmatch(manifest_sha256)
            and hashlib.sha256(data).hexdigest() == manifest_sha256, "Untrusted release.json")
    try:
        m = json.loads(data.decode("ascii"), object_pairs_hook=_unique)
    except RecursionError as exc:
        raise ValueError("Nested release metadata") from exc
    require(isinstance(m, dict) and set(m) == {"format", "tag", "build", "limit", "index", "bundles"}
            and _number(m["format"], 1) and m["tag"] == tag and m["build"] == build
            and _number(m["limit"], BUNDLE_LIMIT) and isinstance(m["bundles"], list)
            and 1 <= len(m["bundles"]) <= MAX_BUNDLES, "Invalid release manifest or tag")
    _asset(m["index"], "index.txt", MAX_INDEX)
    for i, asset in enumerate(m["bundles"], 1):
        _asset(asset, f"data-{i:02d}.zip", m["limit"])
    return m


def _groups(blobs, limit):
    """Derive the only legal bundle membership from the verified index."""
    groups, size = [[]], END.size
    for sha, length in sorted(blobs.items()):
        cost = ENTRY + length
        require(cost + END.size <= limit, f"Blob {sha} exceeds single ZIP budget")
        if size + cost > limit:
            groups.append([])
            size = END.size
        groups[-1].append(sha)
        size += cost
    require(len(groups) <= MAX_BUNDLES, "Too many ZIP assets")
    return groups


@contextmanager
def _reader(path, maximum):
    info = catalog.metadata(path)
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and 0 < info.st_size <= maximum,
            f"Invalid or linked input {path.name}")
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    with os.fdopen(os.open(path, flags), "rb") as stream:
        before = catalog.fingerprint(info)
        require(before == catalog.fingerprint(os.fstat(stream.fileno())), "Input changed before reading")
        yield stream
        require(before == catalog.fingerprint(catalog.metadata(path)), "Input changed during reading")


def _read(path, maximum):
    with _reader(path, maximum) as stream:
        data = stream.read(maximum + 1)
        require(len(data) <= maximum, "Oversize metadata")
        return data


def _transfer(stream, size, dest=None):
    digest = hashlib.sha256()
    while size:
        block = stream.read(min(size, CHUNK))
        require(block, "Truncated file")
        if dest is not None:
            require(dest.write(block) == len(block), "Short file write")
        digest.update(block)
        size -= len(block)
    require(not stream.read(1), "Unexpected trailing data")
    return digest.hexdigest()


def _record(path, maximum):
    with _reader(path, maximum) as stream:
        size = os.fstat(stream.fileno()).st_size
        return {"name": path.name, "size": size, "sha256": _transfer(stream, size)}


def _mode(path, mode):
    if os.name == "posix":
        path.chmod(mode)


def _fresh(path):
    require(not os.path.lexists(path), "Destination already exists. Choose a new release.")


def pack(stage: Path, out: Path, tag: str, *, confirm_distribution_rights=False, limit=BUNDLE_LIMIT) -> str:
    """Return the SHA-256 of release.json. Deliver this digest through a trusted channel."""
    require(confirm_distribution_rights is True, "Confirm distribution rights before packing")
    build = tag_build(tag)
    require(_number(limit, BUNDLE_LIMIT), "Invalid ZIP limit")
    stage = catalog.folder(stage)
    require(out.name not in ("", ".", "..") and not out.absolute().is_relative_to(stage),
            "Output must be outside the publishing tree")
    out = catalog.folder(out.parent) / out.name
    _fresh(out)
    with tempfile.TemporaryDirectory(prefix=".pack-", dir=out.parent) as tmp:
        work = Path(tmp)
        catalog.publish(stage, work / "catalog", build, confirm_distribution_rights=True)
        index = _read(work / "catalog/index.txt", MAX_INDEX)
        rows, blobs = _rows(index, build)
        names = {sha: path for path, (sha, _) in rows.items()}
        ready = work / "assets"
        ready.mkdir()
        (ready / "index.txt").write_bytes(index)
        bundles = []
        for i, group in enumerate(_groups(blobs, limit), 1):
            path = ready / f"data-{i:02d}.zip"
            with zipfile.ZipFile(path, "x", allowZip64=False) as archive:
                for sha in group:
                    item = zipfile.ZipInfo(sha)
                    item.create_system = 3
                    item.external_attr = (stat.S_IFREG | 0o644) << 16
                    item.file_size = blobs[sha]
                    with _reader(stage / names[sha], blobs[sha]) as src, archive.open(item, "w") as dst:
                        require(_transfer(src, blobs[sha], dst) == sha, "Staging changed during packing")
            bundles.append(_record(path, limit))
        manifest = {"format": 1, "tag": tag, "build": build, "limit": limit, "bundles": bundles,
                    "index": _record(ready / "index.txt", MAX_INDEX)}
        raw = (json.dumps(manifest, sort_keys=True, separators=(",", ":")) + "\n").encode("ascii")
        trusted = hashlib.sha256(raw).hexdigest()
        parse_manifest(raw, tag, trusted)
        (ready / "release.json").write_bytes(raw)
        _fresh(out)
        ready.rename(out)
    return trusted


def _import_zip(path, record, group, blobs, dest):
    size = END.size + sum(blobs[sha] + ENTRY for sha in group)
    require(size == record["size"], "Unexpected ZIP size")
    with _reader(path, size) as src:
        require(_transfer(src, size) == record["sha256"], "ZIP digest mismatch")
        # Bound central directory allocation before passing the file to zipfile.
        # The last member name must end here. This also rules out a ZIP64 locator.
        src.seek(-END.size - 20, os.SEEK_END)
        require(src.read(20) == group[-1][-20:].encode("ascii"), "Invalid ZIP footer")
        n = len(group)
        require(END.unpack(src.read(END.size)) == (b"PK\x05\x06", 0, 0, n, n, CENTRAL*n,
                                                  size - END.size - CENTRAL*n, 0), "Invalid ZIP directory")
        with zipfile.ZipFile(src) as archive:
            require(len(archive.infolist()) == n, "Unexpected member count")
            for sha, item in zip(group, archive.infolist()):
                require(item.orig_filename == sha == item.filename and not item.flag_bits
                        and item.compress_type == zipfile.ZIP_STORED and item.file_size == blobs[sha]
                        and item.compress_size == item.file_size and not item.extra and not item.comment
                        and stat.S_ISREG(item.external_attr >> 16), "Unexpected ZIP member")
                target = dest / sha
                with archive.open(item) as source, target.open("xb") as sink:
                    require(_transfer(source, item.file_size, sink) == sha, "Blob digest mismatch")
                _mode(target, 0o644)


def ingest(source: Path, root: Path, tag: str, manifest_sha256: str) -> Path:
    """Import only a complete authenticated release. Never change the active selection."""
    source = catalog.folder(source)
    raw = _read(source / "release.json", MAX_MANIFEST)
    m = parse_manifest(raw, tag, manifest_sha256)
    index = _read(source / "index.txt", MAX_INDEX)
    require(len(index) == m["index"]["size"] and hashlib.sha256(index).hexdigest() == m["index"]["sha256"],
            "Index digest mismatch")
    blobs = parse_index(index, m["build"])
    groups = _groups(blobs, m["limit"])
    require(len(groups) == len(m["bundles"]), "Wrong number of ZIPs")
    require(".." not in root.parts and not root.absolute().is_relative_to(source), "Choose a separate hosting root")
    root = catalog.folder(root.parent) / root.name
    for folder in (root, root / "releases"):
        if not os.path.lexists(folder):
            folder.mkdir()
            _mode(folder, 0o755)
        catalog.folder(folder)
    dest = root / "releases" / tag
    _fresh(dest)
    with tempfile.TemporaryDirectory(prefix=".import-", dir=dest.parent) as tmp:
        ready = Path(tmp) / "release"
        (ready / "blobs").mkdir(parents=True)
        _mode(ready, 0o755)
        _mode(ready / "blobs", 0o755)
        try:
            for group, record in zip(groups, m["bundles"]):
                _import_zip(source / record["name"], record, group, blobs, ready / "blobs")
        except (zipfile.BadZipFile, zipfile.LargeZipFile, EOFError, struct.error) as exc:
            raise ValueError("Damaged ZIP") from exc
        for name, data in (("release.json", raw), ("index.txt", index)):
            (ready / name).write_bytes(data)
            _mode(ready / name, 0o644)
        saved = _read(ready / "index.txt", MAX_INDEX)
        require(saved == index and parse_index(saved, m["build"]) == blobs, "Staged index failed verification")
        _fresh(dest)
        ready.rename(dest)
    return dest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    sub = parser.add_subparsers(dest="action", required=True)
    make = sub.add_parser("pack", allow_abbrev=False)
    make.add_argument("--stage", type=Path, required=True)
    make.add_argument("--out", type=Path, required=True)
    make.add_argument("--tag", required=True)
    make.add_argument("--confirm-distribution-rights", action="store_true", required=True)
    load = sub.add_parser("ingest", allow_abbrev=False)
    load.add_argument("--source", type=Path, required=True)
    load.add_argument("--root", type=Path, required=True)
    load.add_argument("--tag", required=True)
    load.add_argument("--manifest-sha256", required=True)
    args = vars(parser.parse_args(argv))
    action = args.pop("action")
    try:
        if action == "pack":
            print(pack(**args))
        else:
            print(ingest(**args))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
