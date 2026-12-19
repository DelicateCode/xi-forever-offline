"""The era game files follow the game's version (XI: Forever Offline, 2026-12-03; Wolf, Hexblood, Syfin).

Phoenix's Era-DATs (the era game files this kit installs) are made for one game version. On 2026-11-30 Phoenix
changed 73 of its 155 files for the November 2026 game update: nearly every Home Point area's event file, Ru'Lude
Gardens, many dialog files, the key items and two item files. The launcher downloads the pack once, at install, so:

  - an install made before 2026-11-30 whose game was later brought up to November has the October set. Era event
    files for the wrong game version give empty selection boxes, the wrong menu (the Survival Guide in Ru'Lude
    Gardens asking for gil) and a crash at Home Point crystals (Wolf, Upper Jeuno);
  - an install made after it on an October game has the November set, the same trouble the other way round.

At PLAY (first step of launcher_client.apply_all) this compares the kit's own copy of those 73 files
(<kit>/Era-DATs) with client-patches/era_packs.json, which lists both sets by size and git blob sha1. The files that
are not the set for this game's version are downloaded from Phoenix's repository at the exact commit, checked against
the list, and put into the kit's copy and into the game. All or nothing: a download that fails or does not check out
changes nothing, and it is tried again at the next PLAY.

Two things the rest of the launcher does to these files are taken into account:
  - launcher_era_shift renumbers five event files in place (the November NPC numbers). The November set already has
    those numbers, so there it must match exactly; in the October set those five only follow the other 68.
  - launcher_client.homepoints() rebuilds a Home Point file from the untouched era copy it kept in
    backups/homepoint-events. A kept copy of a file replaced here is replaced too, or it would bring the other set back.
The launcher's other changes to these files (Crystal Boy key items, item stacks, the tutorial lines) are put back by
the steps that follow this one, as after any game update.

No GUI code. python launcher_era_pack.py <kit> <game folder>   (prints what it would do; changes nothing)
"""
import hashlib
import json
import os
import shutil
import sys

MANIFEST = os.path.join("client-patches", "era_packs.json")
MARKER = os.path.join("backups", "era-pack.json")
RAW_URL = "https://raw.githubusercontent.com/{repo}/{commit}/{path}"
STAGED = ".erapack-new"


def blob_sha(data):
    """git's own name for a file's content (what the repository lists)."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def load_manifest(kit):
    with open(os.path.join(kit, MANIFEST), encoding="utf-8") as handle:
        return json.load(handle)


def wanted_pack(build, manifest):
    """"new" or "old" for a game built on (year, month, day); None when the game's version is not known."""
    if not build:
        return None
    return "new" if tuple(build) >= tuple(manifest["new"]["from_build"]) else "old"


def _kit_file(kit, rel):
    return os.path.join(kit, "Era-DATs", *rel.split("/"))


def _stats(kit, manifest):
    out = {}
    for rel in manifest["files"]:
        try:
            info = os.stat(_kit_file(kit, rel))
            out[rel] = [info.st_size, info.st_mtime_ns]
        except OSError:
            out[rel] = None
    return out


def _read_marker(kit):
    try:
        with open(os.path.join(kit, MARKER), encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return {}


def _write_marker(kit, manifest, pack, build=None):
    path = os.path.join(kit, MARKER)
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            # (2026-12-19) with the game's build: the same files can be right for one game version and not another
            json.dump({"pack": manifest[pack]["commit"], "stats": _stats(kit, manifest),
                       "build": list(build) if build else None}, handle)
    except OSError:
        pass                                   # only saves the next PLAY a look at the files


def _december_build(kit):
    """The build the December table is for (its min_build), or None."""
    try:
        with open(os.path.join(kit, "era_npc_shift_december.json"), encoding="utf-8") as handle:
            return tuple(json.load(handle).get("min_build") or ()) or None
    except (OSError, ValueError, TypeError):
        return None


def _december_shas(kit):
    """{file: (the November set's blob sha, the same file renumbered for the December game update, ...)} from
    era_npc_shift_december.json; {} when there is none."""
    try:
        with open(os.path.join(kit, "era_npc_shift_december.json"), encoding="utf-8") as handle:
            table = json.load(handle)
        # (2026-12-18) third: the file as the first December table left it (launcher_era_shift puts it right in place),
        # so it is not downloaded again first; (2026-12-19) fourth: with the NPC numbers inside its cutscenes renumbered too
        return {rel: (info["pack_sha"], info["december_sha"], info.get("bad_december_sha", ""), info.get("full_sha", ""))
                for rel, info in table.get("files", {}).items()}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def wrong_files(kit, pack, manifest, build=None):
    """The files of the kit's era copy that are not the wanted set's, in the list's order. `build`: the game's (year,
    month, day), when known; a file renumbered for the December game update is the set's only on such a game."""
    files, own = manifest["files"], set(manifest.get("launcher_changes", ()))
    renumbered = _december_shas(kit) if pack == "new" else {}
    december = _december_build(kit)
    if build and december and tuple(build) < december:
        renumbered = {}                        # (2026-12-19, review) a November game: the renumbered files are not its
    wrong, late = [], []
    for rel, versions in files.items():
        path = _kit_file(kit, rel)
        if not os.path.isfile(path):
            continue                           # this install's pack never had it: nothing to bring in line
        with open(path, "rb") as handle:
            sha = blob_sha(handle.read())
        # (2026-12-16) a November-set file that launcher_era_shift renumbered for the December game update is the set's
        # file too (else it was downloaded again at every PLAY and renumbered again)
        same = sha == versions[pack][1] or (sha in renumbered.get(rel, ("", "", "", ""))[1:] and versions[pack][1] == renumbered[rel][0])
        if same:
            continue
        (late if rel in own else wrong).append(rel)
    if late and (pack == "new" or wrong):
        # the new set already carries the launcher's renumbering, so those five must match it; the old set is
        # renumbered by the launcher afterwards, so there they only go along when the others are replaced
        wrong = [rel for rel in files if rel in set(wrong) | set(late)]
    return wrong


def _fetch(url):
    import urllib.request
    try:
        import launcher_thirdparty
        context = launcher_thirdparty.ssl_context()
    except Exception:
        context = None
    request = urllib.request.Request(url, headers={"User-Agent": "XI-Forever-Offline"})
    with urllib.request.urlopen(request, timeout=120, context=context) as response:
        return response.read()


def download(kit, pack, manifest, wrong, fetch=None, log=print):
    """Every file of `wrong` into <kit>/downloads/era-pack/<commit>, each checked against the list. Returns the folder.
    Raises (and leaves the kit and the game alone) when one cannot be had or is not the listed file."""
    fetch = fetch or _fetch
    commit = manifest[pack]["commit"]
    folder = os.path.join(kit, "downloads", "era-pack", commit[:12])
    for number, rel in enumerate(wrong, 1):
        size, sha = manifest["files"][rel][pack]
        dest = os.path.join(folder, *rel.split("/"))
        if os.path.isfile(dest):
            with open(dest, "rb") as handle:
                if blob_sha(handle.read()) == sha:
                    continue                   # a download that was cut short carries on
        data = fetch(RAW_URL.format(repo=manifest["repo"], commit=commit, path=rel))
        if len(data) != size or blob_sha(data) != sha:
            raise RuntimeError(f"{rel} did not arrive as listed")
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest + ".part", "wb") as handle:
            handle.write(data)
        os.replace(dest + ".part", dest)
        if number % 20 == 0 and number < len(wrong):
            log(f"   {number}/{len(wrong)}")
    return folder


def install(kit, game, folder, wrong):
    """The downloaded files into the kit's era copy, the game, and the kept Home Point copies. Every file is first
    written next to its place; only when all of them could be written are they moved in (so a folder Windows protects
    stops this before anything changed)."""
    pairs = []
    for rel in wrong:
        parts = rel.split("/")
        source = os.path.join(folder, *parts)
        places = [_kit_file(kit, rel), os.path.join(game, *parts)]
        keep = os.path.join(kit, "backups", "homepoint-events", *parts)
        if os.path.isfile(keep):
            places.append(keep)
        for place in places:
            pairs.append((source, place))
    staged = []
    try:
        for source, place in pairs:
            os.makedirs(os.path.dirname(place), exist_ok=True)
            shutil.copyfile(source, place + STAGED)
            staged.append(place)
    except OSError:
        for place in staged:
            try:
                os.remove(place + STAGED)
            except OSError:
                pass
        raise
    for place in staged:
        os.replace(place + STAGED, place)
    return len(wrong)


def apply(kit, game, log=print, fetch=None, build=None, manifest=None):
    """Called at PLAY. Returns a line for the launcher's log, or None when the era files already fit the game."""
    if not game or not os.path.isdir(os.path.join(kit, "dat-backup")) or not os.path.isdir(os.path.join(kit, "Era-DATs")):
        return None                            # the era files are not installed
    manifest = manifest or load_manifest(kit)
    if build is None:
        import launcher_game
        build = launcher_game.game_build(game)
    pack = wanted_pack(build, manifest)
    if pack is None:
        return None
    marker = _read_marker(kit)
    if (marker.get("pack") == manifest[pack]["commit"] and marker.get("stats") == _stats(kit, manifest)
            and marker.get("build") == list(build)):
        return None                            # looked at before, and not touched since
    wrong = wrong_files(kit, pack, manifest, build=build)
    if not wrong:
        _write_marker(kit, manifest, pack, build)
        return None
    other = "old" if pack == "new" else "new"
    megabytes = sum(manifest["files"][rel][pack][0] for rel in wrong) / 2**20
    log(f"Era files: your game is the {manifest[pack]['game']} version, and {len(wrong)} era game file(s) here are not "
        f"the set made for it (the {manifest[other]['game']} set, or changed). Downloading the right ones "
        f"({megabytes:.0f} MB)...")
    try:
        folder = download(kit, pack, manifest, wrong, fetch=fetch, log=log)
    except Exception as problem:
        return (f"Era files: the era files for your game version could not be downloaded ({problem}). Nothing was "
                "changed. Menus and Home Points can misbehave until this works; it is tried again at the next PLAY.")
    count = install(kit, game, folder, wrong)
    shutil.rmtree(folder, ignore_errors=True)
    # (2026-12-16) the files just brought in carry the set's own NPC numbers: renumber them now (November and, for a game
    # on that update, December), or this PLAY would run with the numbers of the wrong game version
    try:
        import launcher_era_shift
        december = tuple(build) >= tuple(launcher_era_shift.load(launcher_era_shift.DECEMBER).get("min_build", (9999,)))
        for where in (os.path.join(kit, "Era-DATs"), game):
            launcher_era_shift.fix_folder(where, log=log, december=december)
    except Exception as problem:
        log(f"Era files: the NPC numbers could not be matched to your game yet ({problem}); this is done at the next PLAY.")
    _write_marker(kit, manifest, pack, build)
    return (f"Era files: {count} file(s) replaced with the set for the {manifest[pack]['game']} game version. "
            "Menus and Home Points match your game again.")


def main(argv):
    if len(argv) != 3:
        raise SystemExit(__doc__)
    kit, game = argv[1], argv[2]
    sys.path.insert(0, kit)
    import launcher_game
    manifest = load_manifest(kit)
    build = launcher_game.game_build(game)
    pack = wanted_pack(build, manifest)
    print("game build:", build, "-> wanted set:", pack and manifest[pack]["game"])
    if pack:
        wrong = wrong_files(kit, pack, manifest)
        print(f"{len(wrong)} of {len(manifest['files'])} files are not that set" + (": " + ", ".join(wrong[:12]) if wrong else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
