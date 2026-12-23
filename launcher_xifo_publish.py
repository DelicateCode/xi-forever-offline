"""Developer-only XIFO release step. Preview locally, check before the kit, then queue a tag."""
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

import launcher_publish as lp

REPO = "Hurami89/xifo-app"
ACTIONS = f"https://github.com/{REPO}/actions/workflows/release.yml"
FILES = ("app.json", "package.json", "package-lock.json")
VERSION = re.compile(r"v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")


@dataclass(frozen=True)
class Plan:
    folder: str
    head: str
    previous: str
    previous_oid: str
    tag: str
    code: int

    def summary(self):
        if not self.tag:
            return f"XIFO unchanged since {self.previous}. No new app tag."
        return (f"XIFO {self.tag} (Android code {self.code}) from main {self.head[:10]}.\n"
                "After both releases, push the app version commit and tag for public builds "
                "of web, Windows, Linux and Android.")


def app_dir(kit):
    default = Path(kit).resolve().parent / "xifo-app"
    return str(Path(os.environ.get("XIFO_APP_DIR") or default).resolve())


def _git(folder, *args, data=None, index=None):
    env = os.environ.copy()
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR",
                "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES"):
        env.pop(key, None)
    env.update(GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0")
    if index:
        env["GIT_INDEX_FILE"] = index
    try:
        result = subprocess.run(["git", "-C", folder, *args], input=data, env=env,
                                capture_output=True, creationflags=lp.NO_WINDOW, timeout=90)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise RuntimeError(f"Could not finish git {args[0]} in XIFO. Check Git and connectivity.") from error
    if result.returncode:
        # Remote error text can contain credentials or private URLs.
        raise RuntimeError(f"XIFO git {args[0]} failed. Check the checkout, Git identity and access.")
    return result.stdout.decode("utf-8").rstrip("\r\n")


def _check_origin(folder):
    urls = {f"https://github.com/{REPO}", f"git@github.com:{REPO}", f"ssh://git@github.com/{REPO}"}
    urls |= {u + ".git" for u in urls}
    for options in ((), ("--push",)):
        if _git(folder, "remote", "get-url", "--all", *options, "origin") not in urls:
            raise RuntimeError(f"XIFO needs a single origin pointing to {REPO} for fetch and push.")


def _clean_main(folder, expected):
    if (_git(folder, "branch", "--show-current") != "main"
            or _git(folder, "rev-parse", "HEAD") != expected):
        raise RuntimeError("XIFO main changed or is not checked out. Review it and check again.")
    if _git(folder, "status", "--porcelain", "--untracked-files=no"):
        raise RuntimeError("XIFO has uncommitted tracked changes. Commit and push them first.")


def _latest(tags):
    versions = [t for t in tags if VERSION.fullmatch(t)]
    if not versions:
        raise RuntimeError("No stable XIFO tag found. Fetch origin and its tags first.")
    return max(versions, key=lambda t: tuple(map(int, VERSION.fullmatch(t).groups())))


def _metadata(plan):
    raw = [_git(plan.folder, "show", f"{plan.head}:{path}") for path in FILES]
    app, package, lock = map(json.loads, raw)
    expo = app["expo"]
    android = expo["android"]
    records = [expo, package, lock, lock["packages"][""]]
    if any(r["version"] != plan.previous[1:] for r in records) or android["versionCode"] != plan.code - 1:
        raise RuntimeError("XIFO has a separate version bump or mismatched metadata. Review before releasing.")
    for record in records:
        record["version"] = plan.tag[1:]
    android["versionCode"] = plan.code
    # Preserve the existing formatting, including dependency records with matching version numbers.
    changed = []
    for name, source, model, count in zip(FILES, raw, (app, package, lock), (1, 1, 2)):
        source = source.replace('"version": "' + plan.previous[1:] + '"',
                                '"version": "' + plan.tag[1:] + '"', count)
        if name == "app.json":
            source = source.replace(f'"versionCode": {plan.code - 1}', f'"versionCode": {plan.code}', 1)
        if json.loads(source) != model:
            raise RuntimeError(f"Unexpected XIFO {name} layout. Review the version fields.")
        changed.append((source + "\n").encode("utf-8"))
    return changed


def preview(folder):
    """No fetch, credentials or writes. Only committed app files can enter the release."""
    folder = str(Path(folder).resolve())
    if not (Path(folder) / ".git").exists():
        raise RuntimeError(f"Missing XIFO checkout at {folder}. Set XIFO_APP_DIR or turn off Include XIFO.")
    _check_origin(folder)
    head = _git(folder, "rev-parse", "HEAD")
    _clean_main(folder, head)
    prev = _latest(_git(folder, "tag", "--list", "v*").splitlines())
    oid = _git(folder, "rev-parse", "refs/tags/" + prev)
    _git(folder, "merge-base", "--is-ancestor", oid, head)
    changed = _git(folder, "rev-parse", oid + "^{tree}") != _git(folder, "rev-parse", head + "^{tree}")
    try:
        expo = json.loads(_git(folder, "show", oid + ":app.json"))["expo"]
        code = expo["android"]["versionCode"]
        if type(code) is not int or not 0 < code < 2100000000 or expo["version"] != prev[1:]:
            raise ValueError("tag metadata")
        plan = Plan(folder, head, prev, oid, lp.next_version(prev) if changed else "", code + int(changed))
        if changed:
            _metadata(plan)
    except (TypeError, ValueError, KeyError) as error:
        raise RuntimeError("Check XIFO app.json, package.json and package-lock.json against the last tag.") from error
    return plan


def _remote_refs(folder):
    rows = _git(folder, "ls-remote", "--refs", "origin", "refs/heads/main", "refs/tags/v*")
    return {ref: oid for oid, ref in (line.split() for line in rows.splitlines())}


def verify(plan, token):
    """Run on the worker before the kit starts and again just before pushing."""
    if not plan.tag or preview(plan.folder) != plan:
        raise RuntimeError("The XIFO preview changed. Check again before publishing.")
    for identity in ("GIT_AUTHOR_IDENT", "GIT_COMMITTER_IDENT"):
        _git(plan.folder, "var", identity)
    base = lp.API + REPO
    workflow = lp.api("GET", base + "/actions/workflows/release.yml", token)
    if workflow.get("state") != "active":
        raise RuntimeError("XIFO Release workflow is disabled. Check Actions.")
    release = lp.api("GET", base + "/releases/latest", token)
    assets = {a["name"] for a in release.get("assets", [])}
    if (release.get("tag_name") != plan.previous or release.get("draft") or release.get("prerelease")
            or not {"xifo-web.tar.gz", "xifo-web.tar.gz.sha256", "XIFO.apk",
                    "XIFO-Setup.exe", "XIFO.AppImage"}.issubset(assets)):
        raise RuntimeError("Last XIFO tag does not match a complete public release. Check Actions and Releases.")
    refs = _remote_refs(plan.folder)
    prefix = "refs/tags/"
    latest = _latest(ref[len(prefix):] for ref in refs if ref.startswith(prefix))
    if (refs.get("refs/heads/main") != plan.head or latest != plan.previous
            or refs.get("refs/tags/" + plan.previous) != plan.previous_oid):
        raise RuntimeError("XIFO main or tags differ from GitHub. Sync the checkout and check again.")


def _version_commit(plan):
    """Create a child of the approved SHA using a temporary index, never staging the developer's work."""
    folder = plan.folder
    with tempfile.TemporaryDirectory(prefix="xifo-version-") as tmp:
        index = os.path.join(tmp, "index")
        _git(folder, "read-tree", plan.head, index=index)
        for name, data in zip(FILES, _metadata(plan)):
            blob = _git(folder, "hash-object", "-w", "--stdin", data=data)
            _git(folder, "update-index", "--cacheinfo", f"100644,{blob},{name}", index=index)
        tree = _git(folder, "write-tree", index=index)
    paths = _git(folder, "diff", "--name-only", plan.head, tree).splitlines()
    if sorted(paths) != sorted(FILES):
        raise RuntimeError("Unexpected XIFO version diff. Stopped before pushing.")
    return _git(folder, "commit-tree", tree, "-p", plan.head, "-m", f"App: Release {plan.tag}")


def queue_release(plan, token, log=print):
    verify(plan, token)
    folder = plan.folder
    commit = _version_commit(plan)
    _clean_main(folder, plan.head)
    _check_origin(folder)
    tag_ref = "refs/tags/" + plan.tag
    log(f"Pushing XIFO {plan.tag} at {commit}.")
    try:
        _git(folder, "push", "--atomic", "--no-follow-tags", "origin",
             f"{commit}:refs/heads/main", f"{commit}:{tag_ref}")
    except RuntimeError as error:
        # A dropped connection may hide a successful push. Never auto-retry or move a tag.
        try:
            refs = _remote_refs(folder)
        except RuntimeError:
            refs = {}
        on_main = refs.get("refs/heads/main") == commit
        on_tag = refs.get(tag_ref) == commit
        if on_main and not on_tag:
            raise RuntimeError(f"XIFO main has {commit} but {plan.tag} is missing or different. "
                               "Review both refs. Do not bump the version again.") from error
        if on_tag and not on_main:
            raise RuntimeError(f"XIFO {plan.tag} exists at {commit} but main differs. "
                               "Check Actions and reconcile main without retagging.") from error
        if not on_tag:
            raise RuntimeError(f"Cannot confirm XIFO {plan.tag}. Check remote main, tag and Actions before retrying.") from error
    log(f"XIFO {plan.tag} tag pushed. Builds and publication still need to succeed. Follow {ACTIONS}")
    try:
        _git(folder, "tag", "--no-sign", plan.tag, commit)
        _clean_main(folder, plan.head)
        _git(folder, "-c", "merge.autoStash=false", "merge", "--ff-only", "--no-edit", commit)
    except Exception as error:
        log(f"XIFO tag already pushed. Sync local main and tags manually. Do not republish. {error}")


def main():
    """Local preview by default. Explicit app-only recovery requires the original full SHA and exact tag."""
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queue", nargs=2, metavar=("TAG", "FULL_SHA"))
    args = parser.parse_args()
    plan = preview(app_dir(Path(__file__).parent))
    print(plan.summary())
    print("Source commit", plan.head)
    if args.queue:
        if not plan.tag or args.queue != [plan.tag, plan.head]:
            parser.error("XIFO tag or source differs from the requested release. Nothing pushed.")
        queue_release(plan, lp.github_token())


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        raise SystemExit(f"XIFO stopped. {error}")
