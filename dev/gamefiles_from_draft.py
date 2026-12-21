"""Brings THIS PC's game up to date from a game files release that is still a draft on GitHub (2026-12-17, Hurami:
"can you force my client to update, the files are on the github"). A draft cannot be downloaded without signing in,
so this uses GitHub's own tool (gh, signed in as the repo's owner) for the downloads and the launcher's own updater
(launcher_gamefiles.update) for everything else: the same check, unpacking and era rules a player's PLAY runs.

    python dev\\gamefiles_from_draft.py game-2026-12-16            what it would do (nothing is changed)
    python dev\\gamefiles_from_draft.py game-2026-12-16 --go       do it
    python dev\\gamefiles_from_draft.py game-2026-12-16 --go --all every file that differs from the release (a player's
                                                                   update does this; it also replaces HD texture packs)

Without --all only the files that the draft changed compared with the release that is live now are looked at, so files
you replaced yourself (HD packs) stay unless that update changed them too. Close the game first."""
import json
import os
import subprocess
import sys

KIT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, KIT)
import launcher_game as lg          # noqa: E402
import launcher_gamefiles as gf     # noqa: E402


def gh(tag, name, folder):
    os.makedirs(folder, exist_ok=True)
    try:
        done = subprocess.run(["gh", "release", "download", tag, "--repo", gf.REPO, "--pattern", name, "--dir", folder,
                               "--clobber"])
    except FileNotFoundError:
        raise SystemExit("GitHub's tool (gh) is not on this PC. Install it (winget install --id GitHub.cli -e), open a "
                         "new PowerShell window, sign in (gh auth login) and run this again.")
    if done.returncode != 0:
        raise RuntimeError(f"gh could not download {name} from {tag}. Is gh installed and signed in (gh auth status)?")
    return os.path.join(folder, name)


def only_changed(draft, live):
    """The draft's list cut down to the files that are new or different from the live release's."""
    before = {entry["path"]: entry["sha256"] for entry in live["files"]}
    files = [entry for entry in draft["files"] if before.get(entry["path"]) != entry["sha256"]]
    out = dict(draft)
    out["files"] = files
    return out


def main(argv):
    flags = {a for a in argv if a.startswith("--")}
    names = [a for a in argv if not a.startswith("--")]
    if len(names) != 1:
        print(__doc__)
        return 2
    tag = names[0]
    with open(os.path.join(KIT, "config.json"), encoding="utf-8-sig") as handle:
        cfg = json.load(handle)
    ffxi, viewer = cfg.get("ffxi_client_dir", ""), lg.viewer_dir(cfg)
    if not ffxi or not os.path.isdir(ffxi) or not viewer:
        print("The launcher has no game folder set.")
        return 1
    print(f"Game: {ffxi}\nPlayOnline viewer: {viewer}\nGame build now: {lg.build_text(lg.game_build(ffxi))}")
    work = os.path.join(KIT, "downloads", "gamefiles-draft", tag)
    with open(gh(tag, "gamefiles.json", work), encoding="utf-8") as handle:
        draft = json.load(handle)
    if draft.get("tag") != tag or draft.get("format") != gf.FORMAT:
        print(f"That list is for {draft.get('tag')} (format {draft.get('format')}), not {tag}.")
        return 1
    print(f"Draft {tag}: game build {draft.get('game_build')}, {len(draft['files'])} files, {len(draft['bundles'])} bundles.")
    manifest = draft
    if "--all" not in flags:
        import launcher_thirdparty as tp
        live = gf.fetch_manifest(context=tp.ssl_context())
        if live.get("tag") == tag:
            print("That release is live already: press PLAY (or use --all).")
            return 0
        manifest = only_changed(draft, live)
        print(f"Changed since {live['tag']} (live now): {len(manifest['files'])} files.")
    viewer = gf.release_viewer(viewer, lg.install_lang(cfg))
    plan = gf.plan(manifest, ffxi, viewer, KIT)
    size = plan["download"] / 2**30
    print(f"To update on this PC: {len(plan['files'])} files, from {len(plan['bundles'])} download(s), {size:.1f} GB:")
    for bundle in plan["bundles"]:
        print(f"   {bundle['name']}  {bundle['size'] / 2**30:.2f} GB")
    for entry, dest in plan["files"][:12]:
        print(f"   {entry['path']}")
    if len(plan["files"]) > 12:
        print(f"   ... and {len(plan['files']) - 12} more")
    if "--go" not in flags:
        print("Nothing was changed. Add --go to do it.")
        return 0

    def download(url, path, log=print, context=None):
        gh(tag, os.path.basename(path), os.path.dirname(path))

    written = gf.update(KIT, ffxi, viewer, manifest=manifest, download=download)
    print(f"Done: {written} files. Game build now: {lg.build_text(lg.game_build(ffxi))}. Press PLAY.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
