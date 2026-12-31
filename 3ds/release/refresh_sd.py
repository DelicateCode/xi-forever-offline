"""Refresh XIFO 3DS executables on a mounted SD card. Never extract an archive."""
import argparse
import io
import json
import os
import stat
import sys
import tempfile
import urllib.request
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from package_3ds import NAMES, check_binary, checked_tag, digest, require

REPOS = {"game": "Hurami89/xi-forever-offline", "companion": "Hurami89/xifo-app"}
MAX = 32 * 1024**2


def fetch(url, maximum):
    request = urllib.request.Request(url, headers={"User-Agent": "XIFO-3DS-SD-refresh"})
    with urllib.request.urlopen(request, timeout=45) as response:
        require(response.geturl().startswith("https://"), "Expected an HTTPS download")
        data = response.read(maximum + 1)
    require(0 < len(data) <= maximum, "Empty or oversized download")
    return data


def download(product, get=fetch):
    repo, name = REPOS[product], NAMES[product]
    release = json.loads(get(f"https://api.github.com/repos/{repo}/releases/latest", 2 * 1024**2))
    tag = checked_tag(release["tag_name"])
    require(release["draft"] is False and release["prerelease"] is False,
            "Expected a published stable release")

    def asset(filename, limit):
        matches = [a for a in release["assets"] if a["name"] == filename and a["state"] == "uploaded"]
        require(len(matches) == 1, f"{tag} has no unique uploaded {filename}. Try again after the 3DS build.")
        size = matches[0]["size"]
        require(type(size) is int and 0 < size <= limit, f"Invalid release size for {filename}")
        blob = get(f"https://github.com/{repo}/releases/download/{tag}/{filename}", size)
        require(len(blob) == size, f"Truncated {filename}")
        published = matches[0].get("digest")
        if published:
            require(published == "sha256:" + digest(blob), f"GitHub digest mismatch for {filename}")
        return blob

    info = json.loads(asset(f"{name}-3DS.json", 16384))
    archive = f"{name}-3DS-{tag}.zip"
    sd_path = f"3ds/{name}/{name}.3dsx"
    expected = {"schema": 1, "platform": "3ds", "product": product, "repository": repo,
                "tag": tag, "file": archive, "sd_path": sd_path}
    require(all(info.get(k) == v for k, v in expected.items()), "Wrong manifest, version or target")
    if product == "game":
        require(info.get("hub_only") is True, "Expected a Hub build")
    blob = asset(archive, MAX + 1024**2)
    require(len(blob) == info["bytes"] and digest(blob) == info["sha256"], "ZIP verification failed")
    with ZipFile(io.BytesIO(blob)) as bundle:
        binaries = [item for item in bundle.infolist() if item.filename.lower().endswith(".3dsx")]
        require(len(binaries) == 1 and binaries[0].filename == sd_path, "Unexpected executable path")
        item = binaries[0]
        require(not stat.S_ISLNK(item.external_attr >> 16) and 0 < item.file_size <= MAX and
                item.file_size == info["binary_bytes"], "Bad executable type or size")
        # No archive-supplied path is ever used to create a file.
        data = bundle.read(item)
    require(len(data) == info["binary_bytes"] and digest(data) == info["binary_sha256"],
            "Executable verification failed")
    check_binary(data)
    return tag, data


def ordinary(path, directory=False):
    metadata = path.lstat()
    expected = stat.S_ISDIR if directory else stat.S_ISREG
    require(expected(metadata.st_mode) and
            not getattr(metadata, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
            f"Refusing a link or unexpected file type at {path}")


def homebrew(sd):
    require(sd.is_absolute(), "Give an absolute path to the mounted card, such as E:/")
    ordinary(sd, directory=True)
    folder = sd / "3ds"
    ordinary(folder, directory=True)
    return folder


def replace_file(path, data):
    # Same-directory staging keeps the final rename on one filesystem.
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as output:
        temporary = Path(output.name)
        try:
            output.write(data)
            output.flush()
            os.fsync(output.fileno())
        except BaseException:
            output.close()
            temporary.unlink(missing_ok=True)
            raise
    try:
        require(temporary.read_bytes() == data, "SD card staging verification failed")
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def intact(data):
    try:
        check_binary(data)
    except ValueError:
        return False
    return True


def install(sd, product, data, check=False):
    check_binary(data)
    name = NAMES[product]
    folder = homebrew(sd) / name
    if os.path.lexists(folder):
        ordinary(folder, directory=True)
    elif not check:
        folder.mkdir()
    target = folder / f"{name}.3dsx"
    backup = target.with_suffix(".3dsx.previous")
    existing = os.path.lexists(target)
    if existing:
        ordinary(target)
        require(target.stat().st_size <= MAX, "Existing executable is unexpectedly large")
        old = target.read_bytes()
        if old == data:
            return "current"
        if os.path.lexists(backup):
            ordinary(backup)
    if check:
        return "update available" if existing else "ready to install"
    if existing:
        # Repairing a truncated executable must not overwrite a usable
        # previous version with the damaged file. Keep the rollback path
        # available until the replacement has passed SD readback.
        keep = (not intact(old) and os.path.lexists(backup) and backup.stat().st_size <= MAX
                and intact(backup.read_bytes()))
        if not keep:
            replace_file(backup, old)
            require(backup.read_bytes() == old, "SD backup readback failed")
    # A failed rename leaves the old file intact. Roll back if readback fails after the rename.
    replace_file(target, data)
    try:
        require(target.read_bytes() == data, "SD card readback failed")
    except BaseException:
        if existing:
            os.replace(backup, target)
        else:
            target.unlink(missing_ok=True)
        raise
    return "updated" if existing else "installed"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sd", required=True, type=Path, help="Absolute SD root containing 3ds/")
    parser.add_argument("--only", choices=REPOS)
    parser.add_argument("--check", action="store_true", help="Validate downloads and compare without writing")
    args = parser.parse_args()
    failed = False
    for product in [args.only] if args.only else REPOS:
        try:
            homebrew(args.sd)
            tag, data = download(product)
            print(f"{NAMES[product]} {tag} — {install(args.sd, product, data, args.check)}")
        except (ValueError, KeyError, TypeError, AttributeError, OSError, BadZipFile, RuntimeError) as error:
            print(f"{NAMES[product]} failed — {error}", file=sys.stderr)
            failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
