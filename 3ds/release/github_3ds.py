"""Prepare a 3DS draft or fetch a published prerelease. Both commands default to an offline plan."""
import argparse
from contextlib import contextmanager, nullcontext
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

import bundles_3ds as bundles
from bundles_3ds import require
import pack_catalog as catalog


REPO = "Hurami89/xi-forever-gamefiles"
TEST_MARKER = hashlib.sha256(b"XIFO-SYNTHETIC-TEST-ONLY\n" * 8).hexdigest()
MAX_ASSETS = bundles.MAX_BUNDLES + 2


def _options():
    env = dict(os.environ, GH_HOST="github.com", GH_PROMPT_DISABLED="1",
               GH_NO_UPDATE_NOTIFIER="1", GH_NO_EXTENSION_UPDATE_NOTIFIER="1")
    return dict(shell=False, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL, env=env)


def _run(*args, cwd=None):
    proc = subprocess.run(["gh", *args], cwd=cwd, **_options())
    require(proc.returncode == 0, "gh command failed. Check authentication and inspect drafts before retrying.")
    return proc.stdout


def _get(path):
    return ["api", "--hostname", "github.com", "--method", "GET", f"repos/{REPO}/{path}"]


def _api(path, kind=dict):
    data = json.loads(_run(*_get(path)))
    require(isinstance(data, kind), "Unexpected GitHub response")
    return data


def _positive(n):
    return type(n) is int and n > 0


def _android():
    latest = _api("releases/latest")
    tag, assets = latest.get("tag_name"), latest.get("assets")
    require(latest.get("draft") is False and latest.get("prerelease") is False
            and _positive(latest.get("id")) and isinstance(tag, str) and tag
            and not tag.lower().startswith("3ds-") and isinstance(assets, list),
            "Expected a published Android release as latest")
    entries = [a for a in assets if isinstance(a, dict) and a.get("name") == "gamefiles.json"]
    require(len(entries) == 1 and entries[0].get("state") == "uploaded"
            and _positive(entries[0].get("id")) and _positive(entries[0].get("size")),
            "No unique gamefiles.json on the latest release")
    asset = entries[0]
    return latest["id"], tag, asset["id"], asset["size"], asset.get("digest"), asset.get("updated_at")


@contextmanager
def _protect_android():
    before = _android()
    try:
        yield
    finally:
        require(_android() == before, "Android latest or gamefiles.json changed. Inspect releases manually.")


def _matching(tag):
    # A draft may have no ref. List authenticated drafts as well as published releases.
    return _run(*_get("releases?per_page=100"), "--paginate", "--jq",
                f'.[] | select(.tag_name == "{tag}") | .id').split()


def _assets(release, tag, draft):
    rid = release.get("id")
    require(_positive(rid) and release.get("tag_name") == tag and release.get("draft") is draft
            and release.get("prerelease") is True, "Wrong release, visibility or prerelease flag")
    result, ids = {}, set()
    for page in range(1, MAX_ASSETS // 100 + 2):
        rows = _api(f"releases/{rid}/assets?per_page=100&page={page}", list)
        require(len(rows) <= 100 and len(result) + len(rows) <= MAX_ASSETS, "Too many assets")
        for a in rows:
            require(isinstance(a, dict), "Invalid asset")
            name, size, aid = a.get("name"), a.get("size"), a.get("id")
            require(isinstance(name, str) and name not in result and _positive(aid)
                    and aid not in ids and a.get("state") == "uploaded", "Invalid or duplicate asset")
            maximum = {"release.json": bundles.MAX_MANIFEST, "index.txt": bundles.MAX_INDEX}.get(name)
            if maximum is None:
                require(re.fullmatch(r"data-(?:0[1-9]|[1-9][0-9]{1,2})\.zip", name),
                        "Unexpected asset name")
                maximum = bundles.BUNDLE_LIMIT
            require(_positive(size) and size <= maximum, "Invalid release asset size")
            result[name] = a
            ids.add(aid)
        if len(rows) < 100:
            break
    require("release.json" in result, "Missing release.json")
    return result


def _records(manifest, size, digest):
    first = {"name": "release.json", "size": size, "sha256": digest}
    return {a["name"]: a for a in (first, manifest["index"], *manifest["bundles"])}


def _check_assets(assets, expected):
    require(assets.keys() == expected.keys(), "Incomplete or unexpected release files")
    for name, record in expected.items():
        a = assets[name]
        require(a["size"] == record["size"] and a.get("digest") in (None, "sha256:" + record["sha256"]),
                f"Remote size or SHA-256 mismatch for {name}")


def _snapshot(source, tag, digest, dest):
    raw = bundles._read(source / "release.json", bundles.MAX_MANIFEST)
    manifest = bundles.parse_manifest(raw, tag, digest)
    records = _records(manifest, len(raw), digest)
    require({p.name for p in source.iterdir()} == records.keys(), "Source must contain only release files")
    index = bundles._read(source / "index.txt", bundles.MAX_INDEX)
    require(len(index) == manifest["index"]["size"]
            and hashlib.sha256(index).hexdigest() == manifest["index"]["sha256"], "Index mismatch")
    blobs = bundles.parse_index(index, manifest["build"])
    if dest is not None:
        require(TEST_MARKER not in blobs, "Synthetic test data cannot be uploaded")
        (dest / "release.json").write_bytes(raw)
        (dest / "index.txt").write_bytes(index)
    for record in manifest["bundles"]:
        name, size = record["name"], record["size"]
        with bundles._reader(source / name, size) as src, (
                (dest / name).open("xb") if dest is not None else nullcontext()) as dst:
            require(bundles._transfer(src, size, dst) == record["sha256"], f"Bundle mismatch for {name}")
    return records


def draft(source, tag, manifest_sha256, *, execute=False, confirm_distribution_rights=False):
    require(not execute or confirm_distribution_rights is True, "Confirm distribution rights to create a draft")
    source = catalog.folder(source)
    # Snapshot while hashing so later changes to the source cannot affect the upload.
    with (tempfile.TemporaryDirectory(prefix="3ds-draft-") if execute else nullcontext()) as tmp:
        stage = Path(tmp) if execute else None
        records = _snapshot(source, tag, manifest_sha256, stage)
        if not execute:
            return f"Offline plan for {REPO} draft prerelease {tag}, {len(records)} verified files"
        with _protect_android():
            matches = _api(f"git/matching-refs/tags/{tag}", list)
            require(all(isinstance(ref, dict) and isinstance(ref.get("ref"), str)
                        and ref["ref"] != "refs/tags/" + tag for ref in matches)
                    and not _matching(tag), "Tag or release already exists")
            _run("release", "create", "--repo", REPO, "--draft", "--prerelease", "--latest=false",
                 "--title", f"3DS data {tag}", "--notes", f"3DS release.json SHA-256 {manifest_sha256}",
                 "--", tag, *records, cwd=stage)
            ids = _matching(tag)
            require(len(ids) == 1 and ids[0].isdigit(), "Cannot confirm unique draft. Inspect drafts manually.")
            assets = _assets(_api("releases/" + ids[0].decode("ascii")), tag, True)
            _check_assets(assets, records)
    return f"Verified draft prerelease {tag} in {REPO}. Android latest unchanged."


def _download(asset, path, digest):
    args = ["gh", *_get(f"releases/assets/{asset['id']}"), "-H", "Accept: application/octet-stream"]
    with path.open("xb") as dst, subprocess.Popen(args, **_options()) as proc:
        try:
            actual = bundles._transfer(proc.stdout, asset["size"], dst)
            require(proc.wait() == 0 and actual == digest, f"Download or digest failure for {path.name}")
        except BaseException:
            proc.kill()
            raise


def fetch(out, tag, manifest_sha256, *, execute=False):
    build = bundles.tag_build(tag)
    require(bundles.HEX.fullmatch(manifest_sha256), "Expected lowercase SHA-256 for release.json")
    require(out.name not in ("", ".", ".."), "Choose a new destination")
    out = catalog.folder(out.parent) / out.name
    bundles._fresh(out)
    if not execute:
        return f"Offline plan to fetch published prerelease {REPO} {tag} into {out}"
    with tempfile.TemporaryDirectory(prefix=".3ds-fetch-", dir=out.parent) as tmp:
        stage = Path(tmp) / "files"
        stage.mkdir()
        with _protect_android():
            assets = _assets(_api("releases/tags/" + tag), tag, False)
            first = stage / "release.json"
            _download(assets[first.name], first, manifest_sha256)
            raw = bundles._read(first, bundles.MAX_MANIFEST)
            manifest = bundles.parse_manifest(raw, tag, manifest_sha256)
            records = _records(manifest, len(raw), manifest_sha256)
            _check_assets(assets, records)
            for record in (manifest["index"], *manifest["bundles"]):
                name = record["name"]
                _download(assets[name], stage / name, record["sha256"])
                if name == "index.txt":
                    bundles.parse_index(bundles._read(stage / name, bundles.MAX_INDEX), build)
        bundles._fresh(out)
        stage.rename(out)
    return f"Verified {len(records)} files for {tag} in {out}. Android latest unchanged."


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    sub = parser.add_subparsers(dest="action", required=True)
    make = sub.add_parser("draft", allow_abbrev=False)
    make.add_argument("--source", required=True, type=Path)
    make.add_argument("--confirm-distribution-rights", action="store_true")
    get = sub.add_parser("fetch", allow_abbrev=False)
    get.add_argument("--out", required=True, type=Path)
    for cmd in (make, get):
        cmd.add_argument("--tag", required=True)
        cmd.add_argument("--manifest-sha256", required=True, help="Independently trusted SHA-256 of release.json")
        cmd.add_argument("--execute", action="store_true", help="Contact GitHub via gh")
    args = vars(parser.parse_args(argv))
    action = args.pop("action")
    try:
        print((draft if action == "draft" else fetch)(**args))
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
