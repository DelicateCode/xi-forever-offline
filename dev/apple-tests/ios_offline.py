"""Index an immutable Forever server revision for the future on-device iOS world.

Only Git blob names, sizes, checksums and the desktop database plan go in the JSON.
No archive, live files, accounts, game client, SQL executor or server runtime.
A release uses the server's own tag. --commit <full hash> marks a preview instead.
"""
import argparse
import ast
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import unicodedata

TAG = r"v[0-9]+(?:\.[0-9]+)+(?:[-+][A-Za-z0-9.-]+)?"
OID = r"(?:[0-9a-f]{40}|[0-9a-f]{64})"
ROOTS = ["data", "scripts", "modules", "sql", "settings/default", "tools/dbtool.py",
         "tools/migrations", "navmeshes", "ximeshes"]
MODULES = "modules/init.txt"
DBTOOL = "tools/dbtool.py"
# Restrict this to release source inputs. Omit client assets, mesh contents,
# generated data, desktop executables, override settings and player state.
SOURCE = re.compile(
    r"(?:scripts/.+\.lua|data/.+\.yaml|modules/.+\.(?:lua|sql|yaml|cpp|h)|"
    r"sql/[a-zA-Z0-9_]+\.sql|settings/default/[a-z_]+\.lua|tools/migrations/.+\.py)$"
)


def git(server, *args, data=None):
    return subprocess.run(["git", "--no-replace-objects", "-C", server, *args],
                          env=dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1"),
                          input=data, stdout=subprocess.PIPE, check=True).stdout


def validate_path(path):
    if (not path or any(c in path for c in "\\:") or not path.isprintable()
            or any(part in ("", ".", "..") or part.endswith((" ", ".")) for part in path.split("/"))):
        raise ValueError(f"Unsafe source path {path!r}")


def sources(tree):
    files, pins, seen = {}, {}, set()
    for line in tree.split(b"\0"):
        if not line:
            continue
        metadata, path = line.decode("utf-8").split("\t", 1)
        mode, kind, oid = metadata.split()
        if not re.fullmatch(OID, oid):
            raise ValueError("Invalid Git object identifier")
        validate_path(path)
        if mode == "160000" and kind == "commit":
            pins[path] = oid
            continue
        if path not in (DBTOOL, MODULES) and not SOURCE.fullmatch(path):
            continue
        lower = path.lower().split("/")
        if (any(p.startswith(".") or p in {"backup", "backups", "user", "saves", "logs", "chat_memory"}
                for p in lower) or any(s in path.lower() for s in (".bak.", ".before-", ".retired.", ".codegen."))):
            continue
        key = unicodedata.normalize("NFD", path).casefold()
        if key in seen or mode not in ("100644", "100755") or kind != "blob":
            raise ValueError(f"Ambiguous Apple filename or non-regular source {path}")
        seen.add(key)
        files[path] = oid
    return files, pins


def blobs(server, files):
    # Use Git itself as the source, even when the working tree holds a live
    # world. Read bounded batches to avoid one subprocess per source file.
    names = sorted(files)
    for start in range(0, len(names), 512):
        group = names[start:start + 512]
        oids = "".join(files[p] + "\n" for p in group).encode("ascii")
        stream = io.BytesIO(git(server, "cat-file", "--batch", data=oids))
        for name in group:
            header = stream.readline().decode("ascii").split()
            if len(header) != 3 or header[:2] != [files[name], "blob"]:
                raise ValueError(f"Expected committed file {name}")
            body = stream.read(int(header[2]))
            if len(body) != int(header[2]) or stream.read(1) != b"\n":
                raise ValueError(f"Truncated Git blob for {name}")
            yield name, body


def protected_names(text):
    # Never import a server's Python or execute its SQL.
    definitions = [node.value for node in ast.parse(text).body if isinstance(node, ast.Assign)
                   and any(isinstance(t, ast.Name) and t.id == "player_data" for t in node.targets)]
    if len(definitions) != 1:
        raise ValueError("Missing or ambiguous player_data")
    names = ast.literal_eval(definitions[0])
    if (not isinstance(names, list) or not all(isinstance(n, str) and re.fullmatch(r"[a-z_0-9]+\.sql", n)
                                              for n in names)
            or len(set(names)) != len(names) or not {"accounts.sql", "chars.sql", "char_inventory.sql"} <= set(names)):
        raise ValueError("Incomplete player_data table list")
    return sorted("sql/" + name for name in names)


def database_plan(files, init, dbtool, pins):
    # Match launcher_setup.import_order for committed SQL. The launcher skips
    # protected tables on an update only when those tables already exist.
    base = sorted(p for p in files if p.startswith("sql/") and p.endswith(".sql"))
    if "sql/triggers.sql" not in base:
        raise ValueError("Missing sql/triggers.sql")
    base.remove("sql/triggers.sql")
    base.append("sql/triggers.sql")
    protected = protected_names(dbtool)
    if set(protected) - set(base):
        raise ValueError("Missing player table definitions")
    modules = sorted(p for p in files if p.startswith("modules/") and p.endswith(".sql"))
    selected, external = [], []
    for line in init.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        target = "modules/" + line.rstrip("/")
        validate_path(target)
        if any(target == p or target.startswith(p + "/") for p in pins):
            external.append(target)
            continue
        selected.extend(p for p in modules if p == target or p.startswith(target + "/"))
    return {
        "desktop_fresh_order": base + selected,
        "skip_when_table_exists": protected,
        "module_sql_for_manual_review": selected,
        "external_module_inputs_excluded": external,
        "migration_sources_for_porting": sorted(p for p in files if p.startswith("tools/migrations/")),
    }


def snapshot(server, tag, commit=None):
    if not re.fullmatch(TAG, tag) or ".." in tag or tag.endswith("."):
        raise ValueError("Invalid release tag")
    if commit is not None and not re.fullmatch(OID, commit):
        raise ValueError("Expected a full server commit hash for a preview")
    ref = commit or ("refs/tags/" + tag)
    revision = git(server, "rev-parse", "--verify", ref + "^{commit}").decode("ascii").strip()
    if not re.fullmatch(OID, revision) or (commit and commit != revision):
        raise ValueError("Server revision could not be resolved")
    files, pins = sources(git(server, "ls-tree", "-rz", revision, "--", *ROOTS))
    if not {MODULES, DBTOOL} <= files.keys() or not {"navmeshes", "ximeshes"} <= pins.keys():
        raise ValueError("Missing server metadata or mesh submodule revisions")
    index, metadata = {}, {}
    for path, body in blobs(server, files):
        index[path] = {"bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}
        if path in (MODULES, DBTOOL):
            metadata[path] = body.decode("utf-8-sig")
    plan = database_plan(files, metadata[MODULES], metadata[DBTOOL], pins)
    return {
        "format": 1, "release": tag, "source": "preview" if commit else "tag", "server_commit": revision,
        "scope": "source metadata only", "playable": False,
        "remaining": ["in-process world services", "persistent database and migrations", "scripts/enum/*.codegen.lua",
                      "mesh integration", "iOS client integration and save recovery"],
        "excluded_submodule_revisions": pins, "database": plan,
        "source_bytes": sum(row["bytes"] for row in index.values()), "files": index,
    }


def main(args=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server", type=Path, required=True)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--commit", help="Preview only. Use a full SHA instead of reading the release tag.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--out", type=Path, help="New JSON metadata file")
    mode.add_argument("--verify", type=Path, help="Check the complete index against the trusted server checkout")
    options = parser.parse_args(args)
    result = snapshot(options.server, options.tag, options.commit)
    expected = (json.dumps(result, sort_keys=True, indent=2) + "\n").encode()
    if options.verify:
        if options.verify.read_bytes() != expected:
            raise ValueError("iOS offline source manifest does not match the server revision")
    else:
        with options.out.open("xb") as output:
            output.write(expected)
    plan = result["database"]
    print(f"{result['release']} ({result['source']} {result['server_commit'][:12]}), "
          f"{len(result['files'])} offline inputs, {len(plan['skip_when_table_exists'])} save schemas, "
          f"{len(plan['module_sql_for_manual_review'])} module SQL files to review. Metadata only.")


if __name__ == "__main__":
    main()
