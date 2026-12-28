"""Index one approved, frozen 3DS publishing directory. Never point this at an SD card."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import stat


# Relative to xinet. Keep the same lists and decimal rule in the client.
EXACT = [
    "compress.dat", "ui.pak", "gear.pak", "furniture.pak", "ships.pak",
    "tables.bin", "dust.bin", "items.bin", "items_one.bin", "items_many.bin",
    "spells.bin", "abilities.bin", "keyitems.bin", "titles.bin", "zones.bin",
    "descs.bin", "messages.bin", "sysmes.bin", "words.bin", "statuses.bin",
    "spelldescs.bin", "merits.bin", "jobpoints.bin", "abilitydescs.bin",
    "spellinfo.bin", "abilityinfo.bin", "equip.bin", "item_icons.bin",
    "status_icons.bin", "jobicons.bin", "maps/maps.bin", "zones/lines.bin",
    "zones/submaps.bin", "zones/mhdoors.bin"
]
PATTERNS = [
    "zones/zN.xz3", "zones/mhN.xz3", "zones/mhN.col", "zones/cutN.bin",
    "zones/N.fx", "zones/N.skx", "zones/N.wx", "zones/N.npc", "zones/N.msg",
    "zones/N.col", "maps/N_N.tex", "spells/N.rfx", "spells/N.sfx", "world/N.rfx",
    "logs/N.bin", "logs/Nd.bin"
]
NUMBER = r"(?:0|[1-9][0-9]{0,5})"
NAMED = re.compile("|".join(re.escape(p).replace("N", NUMBER) for p in PATTERNS))
FOLDERS = {"xinet", "xizone"} | {"xinet/" + p.split("/")[0] for p in EXACT + PATTERNS if "/" in p}
START = "xizone/zone.xz3"
FIRST = "xinet/zones/z235.xz3"
MINIMUM = {
    START: 68, FIRST: 68, "xinet/compress.dat": 2048,
    "xinet/ui.pak": 116, "xinet/tables.bin": 3500, "xinet/gear.pak": 16,
}
MAX_FILES = 32768
MAX_SIZE = 2147483647
MAX_PATH = 127
MAX_INDEX = 8 * 1024 * 1024


def allowed(name):
    if name == START:
        return True
    if not name.startswith("xinet/") or len(name) > MAX_PATH:
        return False
    tail = name[6:]
    return tail in EXACT or NAMED.fullmatch(tail) is not None


def metadata(path):
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
        raise ValueError("Linked paths and reparse points are forbidden")
    return info


def folder(path):
    if ".." in path.parts:
        raise ValueError("Use a path without parent traversal")
    path = path.absolute()
    for part in [*reversed(path.parents), path]:
        if not stat.S_ISDIR(metadata(part).st_mode):
            raise ValueError("Expected a directory")
    return path


def inventory(stage):
    # Validate the entire tree before reading a single file.
    if stage.is_mount() or (stage.name.lower() == "3ds" and stage.parent.is_mount()):
        raise ValueError("Use a dedicated publishing directory, never a card root")
    found = {}
    pending = [stage]
    while pending:
        for path in pending.pop().iterdir():
            name = path.relative_to(stage).as_posix()
            info = metadata(path)
            if stat.S_ISDIR(info.st_mode) and name in FOLDERS:
                pending.append(path)
                continue
            if not allowed(name) or not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError("Unexpected path or non-regular file in publishing directory")
            minimum = MINIMUM.get(name, 68 if name.endswith(".xz3") else 1)
            if not minimum <= info.st_size <= MAX_SIZE:
                raise ValueError(f"Invalid size for {name}")
            if len(found) >= MAX_FILES:
                raise ValueError("Too many files")
            found[name] = info
    missing = MINIMUM.keys() - found.keys()
    if missing:
        raise ValueError("Missing " + ", ".join(sorted(missing)))
    return found


def fingerprint(info):
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_nlink


def digest(path, expected):
    check = fingerprint(expected)
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    sha = hashlib.sha256()
    with os.fdopen(os.open(path, flags), "rb") as stream:
        if fingerprint(os.fstat(stream.fileno())) != check:
            raise ValueError("Staging file changed before indexing")
        remaining = expected.st_size
        while remaining:
            block = stream.read(min(remaining, 1024 * 1024))
            if not block:
                raise ValueError("Staging file truncated while indexing")
            sha.update(block)
            remaining -= len(block)
        if stream.read(1) or fingerprint(metadata(path)) != check:
            raise ValueError("Staging file changed while indexing")
    return sha.hexdigest()


def publish(stage, out, build, *, confirm_distribution_rights=False):
    if confirm_distribution_rights is not True:
        raise ValueError("Confirm distribution rights for every file first")
    if not re.fullmatch(r"30[0-9]{6}_[0-9]", build):
        raise ValueError("Invalid 3DS client build")
    stage = folder(stage)
    if out.name in ("", ".", "..") or out.absolute().is_relative_to(stage):
        raise ValueError("Choose a new output directory outside staging")
    out = folder(out.parent) / out.name
    if out.exists() or out.is_symlink():
        raise ValueError("Output directory must be new")
    files = inventory(stage)
    total = sum(info.st_size for info in files.values())
    index = bytearray(f"XIFO1 {build} {len(files)} {total}\n", "ascii")
    routes = {}
    first = None
    for name, info in sorted(files.items()):
        sha = digest(stage / name, info)
        if name == FIRST:
            first = sha, info.st_size
        if name == START and first != (sha, info.st_size):
            raise ValueError("Startup zone must match z235.xz3")
        index.extend(f"{sha} {info.st_size} {name}\n".encode("ascii"))
        if len(index) > MAX_INDEX:
            raise ValueError("Index too large")
        routes.setdefault(sha, name)
    # Nginx map entries. All names are safe literal paths from the list above.
    mapping = "".join(f"{sha} /{name};\n" for sha, name in sorted(routes.items()))
    out.mkdir()
    (out / "files.map").write_bytes(mapping.encode("ascii"))
    (out / "index.txt").write_bytes(index)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--stage", type=Path, required=True, help="Approved site tree containing xinet and xizone")
    parser.add_argument("--out", type=Path, required=True, help="New metadata directory outside the site tree")
    parser.add_argument("--build", default="30261204_0")
    parser.add_argument("--confirm-distribution-rights", action="store_true", required=True,
                        help="I have distribution rights for every file and this is a dedicated, reviewed staging tree")
    args = parser.parse_args(argv)
    try:
        publish(args.stage, args.out, args.build, confirm_distribution_rights=args.confirm_distribution_rights)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
