"""Set up my 3DS (2026-12-22): everything a New 3DS needs to play on the Hub, made and copied by one button.

The Hub's 3DS app is a download, but its data is not: it is made on the player's PC from the player's own game and may
not be shared. The makers are Inamul_Hasan's (github.com/hasanzainul10/xi-on-3dswitch), and so is the way this file
talks to them, from his launcher page (#64). What one press does, each part skipped when an earlier press finished it:

  1. Python 3.12, with Windows' own winget: the makers can't run on the launcher's Python
  2. the makers' source: two fixed commits, checked file by file against SOURCES
  3. the data, by 3ds\\setup\\make_data.py, into 3ds-setup\\card (an hour or more to several hours, once)
  4. the data onto the SD card, only what changed
  5. the Hub's app from the newest release (3ds\\release\\refresh_sd.py), so 5 alone is how a player updates it
  6. a look at the card for the files the app needs (3ds\\release\\check_sd.py)

This file has no window: launcher_3ds_gui.py is it.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import string
import subprocess
import sys
import zipfile

import launcher_core as core

FOLDER = "3ds-setup"                             # in the kit: the makers, what they keep and the card's folder
REPO = "hasanzainul10/xi-on-3dswitch"
# name: (commit, size to expect in MB, SHA-256 over every file's path and SHA-256). GitHub makes these archives when they
# are asked for, so the archive's own hash may change; the files' may not. "data" is the commit the Hub's app is built from
# (3ds\\game\\apply.py's REVISION; test_3ds_setup.py checks it). "game" is the first that knows the December 2026 game.
SOURCES = {
    "game": ("6513247bc4197b730d57f7063b4585db172d290b", 57, "e9edb4b1153c246882a356f91e6b9919b4dca15fc802462fcb70ecf0cf2b17eb"),
    "data": ("7ab333dee0f0237de29c8ef7bb45353bb48e1b91", 33, "c2c4cb05ad6edfa1b847b83f51c86a0b6cfeb48cb549ea5881515944b210a5a4"),
}
PYTHON_WINGET = "Python.Python.3.12"
STOPPED = "Stopped. Press Set up to carry on from here."
PC_ROOM_GB, CARD_ROOM_GB = 25, 20
NO_WINDOW = core.NO_WINDOW


class N3dsError(Exception):
    pass


class Procs(list):
    """What runs right now, and whether Stop was pressed: then nothing new starts."""
    stopped = False


def home(kit):
    return os.path.join(kit, FOLDER)


def card_dir(kit):
    return os.path.join(home(kit), "card")


def source_dir(kit, name):
    return os.path.join(home(kit), f"{name}-{SOURCES[name][0][:7]}")


def gb(count):
    return count / 2 ** 30


# ----- 1. Python -----
def python312(run=subprocess.run):
    """The command that runs Python 3.12 or newer, or None."""
    tries = [["py", "-3.12"], ["py", "-3"], ["python3.12"], ["python"]] if os.name == "nt" else [["python3.12"], ["python3"]]
    if os.name == "nt":                          # winget's, before a new launcher sees the changed PATH
        tries.append([os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Python", "Python312", "python.exe")])
    for cmd in tries:
        if not shutil.which(cmd[0]):
            continue
        try:
            out = run(cmd + ["-c", "import sys; print(sys.version_info >= (3, 12))"], capture_output=True, text=True, timeout=20,
                      creationflags=NO_WINDOW)
        except (OSError, subprocess.TimeoutExpired):
            continue
        if out.returncode == 0 and out.stdout.strip() == "True":
            return cmd
    return None


def install_python(run=subprocess.run):
    if os.name != "nt" or not shutil.which("winget"):
        raise N3dsError("This PC has no winget. Install Python 3.12 from python.org, then press Set up again.")
    out = run(["winget", "install", "-e", "--id", PYTHON_WINGET, "--scope", "user", "--accept-source-agreements",
               "--accept-package-agreements"], capture_output=True, text=True, errors="replace", creationflags=NO_WINDOW)
    found = python312()
    if not found:
        raise N3dsError("Python did not install: " + ((out.stdout or "") + (out.stderr or "")).strip()[-300:])
    return found


# ----- 2. the makers -----
def content_hash(archive):
    """(the archive's top folder, SHA-256 over its files). Refuses a path that leaves the folder and any link."""
    names = [i for i in archive.infolist() if not i.is_dir()]
    if not names:
        raise N3dsError("The download is empty.")
    top = names[0].filename.split("/")[0] + "/"
    total = hashlib.sha256()
    for item in sorted(names, key=lambda i: i.filename):
        rel = item.filename[len(top):]
        if (not item.filename.startswith(top) or not rel or "\\" in rel or ":" in rel or
                any(part in ("", ".", "..") for part in rel.split("/")) or (item.external_attr >> 28) == 0xA):
            raise N3dsError("The download holds a file it should not.")
        total.update(rel.encode() + b"\0" + hashlib.sha256(archive.read(item)).digest())
    return top, total.hexdigest()


def _tool_sources(folder):
    """Record the exact Python reader files after a verified tools extraction."""
    root = Path(folder)
    return {path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted((root / "tools").rglob("*.py")) if path.is_file()}


def check_cached_tool(kit, name, script):
    """Reject a stale tool in a reused folder. Leave its files available for recovery."""
    folder = source_dir(kit, name)
    try:
        with open(os.path.join(folder, "BUILD_ID"), encoding="ascii") as handle:
            current = handle.read(128).strip() == SOURCES[name][0]
        record = Path(folder) / "reader-files.json"
        if current and record.exists():
            current = json.loads(record.read_text(encoding="utf8")) == _tool_sources(folder)
    except (OSError, ValueError):
        current = False
    if not current or not os.path.isfile(os.path.join(folder, "tools", script)):
        raise N3dsError(f"The cached 3DS tools in {os.path.basename(folder)} are incomplete or out of date. "
                        "Move that folder out of 3ds-setup for backup, then press Set up my 3DS again.")


def get_source(kit, name, on_event, download=None):
    """One of SOURCES, downloaded and checked before anything of it is unpacked. Returns its folder."""
    commit, size, wanted = SOURCES[name]
    folder = source_dir(kit, name)
    mark = os.path.join(folder, "BUILD_ID")      # the makers read it too; written last
    if os.path.isfile(mark):
        check_cached_tool(kit, name, "setup_3ds.py")
        return folder
    if os.path.lexists(folder):
        raise N3dsError("The cached 3DS tools lack a build record. Move the incomplete folder "
                        + os.path.basename(folder) + " aside for backup and retry.")
    if download is None:
        import launcher_game
        download = launcher_game.download_to
    os.makedirs(home(kit), exist_ok=True)
    path = os.path.join(home(kit), f"{name}-{commit[:7]}.zip")
    on_event({"t": "note", "text": f"downloading the 3DS tools, part {list(SOURCES).index(name) + 1} of {len(SOURCES)} ({size} MB)"})
    try:
        download(f"https://codeload.github.com/{REPO}/zip/{commit}", path, log=lambda text: on_event({"t": "note", "text": text.strip()}))
    except Exception as e:
        raise N3dsError(f"The 3DS tools did not download ({e}). Press Set up to try again.") from None
    try:
        with zipfile.ZipFile(path) as archive:
            top, found = content_hash(archive)
            if found != wanted:
                raise N3dsError("The 3DS tools did not download whole, or are not the files this launcher knows. Nothing was unpacked.")
            import tempfile
            fresh = tempfile.mkdtemp(prefix=os.path.basename(folder) + ".new-", dir=home(kit))
            for item in archive.infolist():      # without the long top folder: Windows' paths may not pass 260 letters
                if not item.is_dir():
                    into = os.path.join(fresh, *item.filename[len(top):].split("/"))
                    os.makedirs(os.path.dirname(into), exist_ok=True)
                    with archive.open(item) as src, open(into, "wb") as out:
                        shutil.copyfileobj(src, out)
    except zipfile.BadZipFile:
        raise N3dsError("The 3DS tools did not download whole. Press Set up to try again.") from None
    finally:
        os.remove(path)
    (Path(fresh) / "reader-files.json").write_text(json.dumps(_tool_sources(fresh)), encoding="utf8")
    (Path(fresh) / "BUILD_ID").write_text(commit + "\n", encoding="ascii")
    os.rename(fresh, folder)
    return folder


# ----- running the tools -----
def run_events(cmd, on_event, procs=None):
    """Runs a tool that prints one JSON object a line and hands each to on_event. Any other line comes as a note. Returns
    the last "done" event; an "error" raises N3dsError. procs, a list, holds the process so stop() can end it."""
    if getattr(procs, "stopped", False):
        raise N3dsError(STOPPED)
    try:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", encoding="utf-8",
                             creationflags=NO_WINDOW, env=dict(os.environ, PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8"))
    except OSError as e:
        raise N3dsError(f"Could not start {os.path.basename(cmd[0])}: {e}") from None
    if procs is not None:
        procs.append(p)
    done = error = None
    for line in p.stdout:
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
            if not isinstance(event, dict) or "t" not in event:
                raise ValueError
        except ValueError:
            event = {"t": "note", "text": line}
        if event["t"] == "done":
            done = event
        elif event["t"] == "error":
            error = event.get("text", "")
        elif event["t"] == "stopped":
            error = STOPPED
        on_event(event)
    p.stdout.close()
    code = p.wait()
    if procs is not None and p in procs:
        procs.remove(p)
    if getattr(procs, "stopped", False):
        raise N3dsError(STOPPED)
    if error is not None:
        raise N3dsError(error)
    if code:
        raise N3dsError(f"The 3DS tools stopped ({code}). Press Set up to carry on from here.")
    return done or {}


def stop(procs, run=subprocess.run):
    """Ends the tools with everything they started: the copies of the game that walk the areas are theirs."""
    procs.stopped = True
    for p in list(procs):
        if p.poll() is not None:
            continue
        if os.name == "nt":
            run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True, creationflags=NO_WINDOW)
        else:
            p.terminate()


# ----- 3. the data -----
def game_stamp(cfg):
    """What the data was made from. A game update changes it, and the data is made again."""
    try:
        found = os.stat(os.path.join(cfg.get("ffxi_client_dir") or "", "FFXiMain.dll"))
    except OSError:
        raise N3dsError("The launcher does not know where your game is. Finish the launcher's own setup first.") from None
    return [SOURCES["game"][0], SOURCES["data"][0], os.path.normcase(cfg["ffxi_client_dir"]), found.st_size, int(found.st_mtime)]


def _game_content(cfg):
    """Game updates can preserve file size and the whole-second timestamp used by the original stamp."""
    try:
        with open(os.path.join(cfg["ffxi_client_dir"], "FFXiMain.dll"), "rb") as source:
            return hashlib.file_digest(source, "sha256").hexdigest()
    except OSError as err:
        raise N3dsError("Could not read FFXiMain.dll. Check the game folder and close the updater.") from err


def _check_pc_areas(kit, count):
    """Validate the converter's area count and its two copies of Bastok Markets before any card write."""
    base = Path(card_dir(kit)) / "3ds"
    zones = base / "xinet/zones"
    incomplete = "The PC area data is incomplete. Keep the card intact and rebuild the 3DS data on the PC."
    try:
        _plain(base, True)
        _plain(base / "xinet", True)
        _plain(base / "xizone", True)
        _plain(zones, True)
        found = {p.name: _plain(p).st_size for p in zones.iterdir() if re.fullmatch(r"z[0-9]+\.xz3", p.name)}
        if len(found) != count or "z235.xz3" not in found or min(found.values()) < 68:
            raise N3dsError(incomplete)
        first = zones / "z235.xz3"
        start = base / "xizone/zone.xz3"
        if _plain(start).st_size != found[first.name]:
            raise N3dsError(incomplete)
        with first.open("rb") as a, start.open("rb") as b:
            if hashlib.file_digest(a, "sha256").digest() != hashlib.file_digest(b, "sha256").digest():
                raise N3dsError("The two cached copies of zone 235 disagree. Rebuild the 3DS data before copying.")
        checker = release_tools(kit)[1]
        for name, size in found.items():
            reason = checker.zone_problem(zones / name, size)
            if reason:
                raise N3dsError(f"The cached area {name} {reason}. Rebuild the 3DS data before copying.")
    except OSError as err:
        raise N3dsError(incomplete) from err


def _recover_missing_start(kit, cfg, on_event):
    """Repair one absent or interrupted PC copy from two agreeing, independent files."""
    receipt = _receipt(kit) or {}
    if (not receipt.get("game_content") or receipt.get("stamp") != game_stamp(cfg)
            or receipt["game_content"] != _game_content(cfg)):
        return
    card = Path(card_dir(kit)) / "3ds"
    first = card / "xinet/zones/z235.xz3"
    start = card / "xizone/zone.xz3"
    if not os.path.lexists(first) and not os.path.lexists(start):
        return
    original = Path(source_dir(kit, "data")) / "build/3ds/xinet/zones/z235.xz3"
    partial = None
    try:
        if os.path.lexists(first) and os.path.lexists(start):
            target, source = sorted((first, start), key=lambda path: _plain(path).st_size)
            partial = _plain(target)
            if partial.st_nlink != 1 or partial.st_size == _plain(source).st_size:
                return
        else:
            target, source = (first, start) if os.path.lexists(start) else (start, first)
        for entry in (source, target, original):
            for folder in entry.parents:
                if folder == Path(home(kit)):
                    break
                _plain(folder, True)
        size = _plain(source).st_size
        if size < 68 or _plain(original).st_size != size or source.samefile(original):
            return
        if release_tools(kit)[1].zone_problem(source, size):
            return
        with source.open("rb") as a, original.open("rb") as b:
            digest = hashlib.file_digest(a, "sha256").digest()
            if digest != hashlib.file_digest(b, "sha256").digest():
                return
        if partial is not None:
            # Never treat an unrelated, shorter file as an interrupted copy.
            with target.open("rb") as short, source.open("rb") as full:
                while block := short.read(1024 * 1024):
                    if block != full.read(len(block)):
                        raise N3dsError("The two cached copies of zone 235 disagree. Rebuild the 3DS data before copying.")
    except FileNotFoundError:
        return
    # Never replace a concurrently restored copy.
    import tempfile
    with tempfile.TemporaryDirectory(dir=home(kit)) as stage:
        candidate = Path(stage) / "z235.xz3"
        shutil.copyfile(source, candidate)
        with candidate.open("rb") as handle:
            if hashlib.file_digest(handle, "sha256").digest() != digest:
                raise N3dsError("Zone 235 changed during recovery. Check the PC setup folder.")
        try:
            if partial is not None:
                current = _plain(target)
                if (not os.path.samestat(partial, current) or current.st_nlink != 1 or
                        (current.st_size, current.st_mtime_ns) != (partial.st_size, partial.st_mtime_ns)):
                    raise N3dsError("Zone 235 changed during recovery. Check the PC setup folder.")
                os.replace(candidate, target)
            elif os.name == "nt":
                os.rename(candidate, target)  # Windows refuses an existing destination.
            else:
                os.link(candidate, target)
        except FileExistsError:
            return
        except OSError as exc:
            raise N3dsError("Could not restore the missing PC copy of zone 235. Rebuild the PC data.") from exc
    on_event({"t": "note", "text": "Recovered the incomplete local copy of zone 235 from matching PC data."})


def complete_conversion(result):
    """The converter's final event must identify the game and contain at least one area."""
    return (isinstance(result, dict) and isinstance(result.get("game"), str) and bool(result["game"].strip())
            and type(result.get("areas")) is int and result["areas"] > 0)


def _receipt(kit):
    try:
        with open(os.path.join(home(kit), "made.json"), encoding="utf-8") as handle:
            result = json.load(handle)
            return result if complete_conversion(result) else None
    except (OSError, ValueError, AttributeError):
        return None


def made_for(kit):
    return (_receipt(kit) or {}).get("stamp")


def data_ready(kit, cfg):
    receipt = _receipt(kit) or {}
    if receipt.get("stamp") != game_stamp(cfg) or missing_files(kit, card_dir(kit)):
        return False
    # Existing receipts predate content stamps. Avoid invalidating hours of work on update.
    return "game_content" not in receipt or receipt["game_content"] == _game_content(cfg)


def make_data(kit, cfg, python, on_event, procs=None):
    stamp = game_stamp(cfg)
    content = _game_content(cfg)
    free = gb(shutil.disk_usage(kit).free)
    if made_for(kit) is None and free < PC_ROOM_GB:
        raise N3dsError(f"The 3DS data needs about {PC_ROOM_GB} GB on this PC, and the launcher's drive has {free:.0f} GB free. "
                        "Make room there, then press Set up again.")
    tools = {name: get_source(kit, name, on_event) for name in SOURCES}
    # A repair of a missing file can leave the stamp unchanged. Retire the old
    # receipt before the converter can restore that file and then stop early.
    try:
        os.remove(os.path.join(home(kit), "made.json"))
    except FileNotFoundError:
        pass
    except OSError as err:
        raise N3dsError("Could not retire the old 3DS setup record. Check the 3ds-setup folder.") from err
    done = run_events(python + [os.path.join(kit, "3ds", "setup", "make_data.py"), "--game-tools", tools["game"],
                                "--data-tools", tools["data"], "--game", cfg["ffxi_client_dir"], "--out", card_dir(kit)],
                      on_event, procs)
    # Existing files can belong to an earlier game version. A clean process exit
    # alone does not establish that this conversion finished.
    if not complete_conversion(done):
        raise N3dsError("The 3DS tools did not confirm the game version and area count. "
                        "Check the setup log and press Set up again before copying to the card.")
    lost = missing_files(kit, card_dir(kit))
    if lost:
        raise N3dsError("The data is not whole: " + ", ".join(sorted(lost)) + ". Press Set up to make what is missing.")
    if game_stamp(cfg) != stamp or _game_content(cfg) != content:
        raise N3dsError("The game changed during conversion. Finish updating it and run Set up my 3DS again.")
    _check_pc_areas(kit, done["areas"])
    with open(os.path.join(home(kit), "made.json"), "w", encoding="utf-8") as handle:
        json.dump({"stamp": stamp, "game_content": content, "game": done["game"], "areas": done["areas"]}, handle)
    return done


# ----- 4. to 6. the SD card -----
def drives():
    """[(root, label, looks like a 3DS's card, free GB)]: this PC's removable drives, the 3DS ones first."""
    if os.name != "nt":
        return []
    import ctypes
    k32, found = ctypes.windll.kernel32, []
    for letter in string.ascii_uppercase:
        root = letter + ":\\"
        if k32.GetDriveTypeW(root) != 2 or not os.path.exists(root):          # 2: a card reader or a USB stick
            continue
        name = ctypes.create_unicode_buffer(261)
        k32.GetVolumeInformationW(root, name, 261, None, None, None, None, 0)
        try:
            found.append((root, name.value, looks_like_3ds(root), gb(shutil.disk_usage(root).free)))
        except OSError:
            continue
    return sorted(found, key=lambda d: not d[2])


def looks_like_3ds(root):
    return any(os.path.isdir(os.path.join(root, name)) for name in ("Nintendo 3DS", "luma", "3ds"))


def to_copy(kit, root):
    """The bytes of the card's folder that the card does not have yet."""
    total = 0
    base = card_dir(kit)
    for folder, _, names in os.walk(base):
        for name in names:
            path = os.path.join(folder, name)
            size = os.path.getsize(path)
            try:
                same = os.path.getsize(os.path.join(root, os.path.relpath(path, base))) == size
            except OSError:
                same = False
            total += 0 if same else size
    return total


def copy_data(kit, python, root, on_event, procs=None):
    need, free = to_copy(kit, root), shutil.disk_usage(root).free
    if need > free:
        raise N3dsError(f"The SD card needs {gb(need):.1f} GB free and has {gb(free):.1f} GB. Make room or use a bigger card "
                        "(32 GB or more), then press Set up again.")
    # A repeat copy can skip make_data entirely, even if the tools have since been moved.
    folder = source_dir(kit, "data")
    if not os.path.exists(folder):
        get_source(kit, "data", on_event)
    check_cached_tool(kit, "data", "card3ds.py")
    run_events(python + [os.path.join(folder, "tools", "card3ds.py"), "send", card_dir(kit), "--to", root,
                         "--json"], on_event, procs)
    _verify_sd_start(kit, root, on_event, procs)


def _verify_sd_start(kit, root, on_event, procs):
    """The sender skips equal sizes. Verify both area copies and every required startup pack."""
    import tempfile

    def digest(path):
        result = hashlib.sha256()
        with path.open("rb") as handle:
            while chunk := handle.read(1024 * 1024):
                check_running()
                result.update(chunk)
        return result.digest()

    def check_running():
        if getattr(procs, "stopped", False):
            raise N3dsError(STOPPED)

    source = Path(card_dir(kit)) / "3ds"
    card = Path(root) / "3ds"
    first = Path("xinet/zones/z235.xz3")
    start = Path("xizone/zone.xz3")
    try:
        check_running()
        for base in (source, card):
            for folder in (base, base / "xinet", base / "xinet/zones", base / "xizone"):
                _plain(folder, True)
        for rel in (first, start):
            if _plain(source / rel).st_size < 68:
                raise N3dsError("The PC copy of zone 235 is incomplete.")
        zone_digest = digest(source / first)
        if digest(source / start) != zone_digest:
            raise N3dsError("The PC copies of zone 235 changed during transfer.")
        files = {first: 68, start: 68}
        for name, minimum in release_tools(kit)[1].REQUIRED.items():
            files[Path(name).relative_to("3ds")] = minimum
        for rel, minimum in files.items():
            check_running()
            target = card / rel
            label = "Zone 235" if rel in (first, start) else rel.name
            if _plain(source / rel).st_size < minimum:
                raise N3dsError(f"The PC copy of {label} is incomplete.")
            expected = zone_digest if rel in (first, start) else digest(source / rel)
            if os.path.lexists(target):
                info = _plain(target)
                if digest(target) == expected:
                    continue
                if info.st_nlink > 1:
                    raise N3dsError(f"Cannot replace a linked SD copy of {label}.")
            # Leave a previous copy intact until the entire replacement is ready.
            with tempfile.TemporaryDirectory(dir=target.parent) as stage:
                candidate = Path(stage) / target.name
                shutil.copyfile(source / rel, candidate)
                if digest(candidate) != expected:
                    raise N3dsError(f"{label} changed during transfer. Check both drives and retry.")
                check_running()
                os.replace(candidate, target)
            if digest(target) != expected:
                raise N3dsError(f"Could not verify {label} on the SD card.")
            on_event({"t": "note", "text": f"Restored the SD copy of 3ds/{rel.as_posix()}."})
    except OSError as exc:
        raise N3dsError("Could not verify or restore startup data. Check both drives and free space on the SD card.") from exc


def release_tools(kit):
    """The kit's own 3ds\\release scripts, which need only Python's own library."""
    folder = os.path.join(kit, "3ds", "release")
    if folder not in sys.path:
        sys.path.append(folder)
    import check_sd
    import refresh_sd
    return refresh_sd, check_sd


def missing_files(kit, root):
    from pathlib import Path
    return release_tools(kit)[1].check(Path(root))


def install_app(kit, root):
    """The newest release's Hub app on the card. Returns (its version, "installed", "updated" or "current")."""
    from pathlib import Path
    refresh, _ = release_tools(kit)
    try:
        tag, data = refresh.download("game")
        os.makedirs(os.path.join(root, "3ds"), exist_ok=True)
        return tag, refresh.install(Path(root), "game", data)
    except (ValueError, KeyError, TypeError, AttributeError, OSError, zipfile.BadZipFile, RuntimeError) as e:
        raise N3dsError(f"The Hub's 3DS app could not be put on the card ({e}). Press the button to try again.") from None


_PENDING = b"30261204_0\n"


def _plain(path, directory=False):
    info = path.lstat()
    kind = stat.S_ISDIR if directory else stat.S_ISREG
    if not kind(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
        raise N3dsError("Cannot verify linked or unexpected paths. Check the card and PC setup folder.")
    return info


def _pending_marker(root):
    marker = Path(root) / "3ds" / "xifo-data.pending"
    try:
        try:
            _plain(marker.parent, True)
            info = _plain(marker)
        except FileNotFoundError:
            return None
        if info.st_nlink == 1 and info.st_size == len(_PENDING) and marker.read_bytes() == _PENDING:
            return info.st_dev, info.st_ino, info.st_mtime_ns
    except OSError as exc:
        raise N3dsError("Could not read the Wi-Fi setup marker. Check the SD card and retry.") from exc
    raise N3dsError("Unknown Wi-Fi setup marker. Keep the card intact and use the matching Hub build to resume.")


def _finish_pending(kit, root, marker, on_event, procs):
    """Only a complete PC data copy may finish an interrupted Wi-Fi install."""
    def cancelled():
        if getattr(procs, "stopped", False):
            raise N3dsError(STOPPED)

    on_event({"t": "part", "text": "Checking every copied file after the interrupted Wi-Fi setup"})
    base = Path(card_dir(kit)) / "3ds"
    card = Path(root) / "3ds"
    incomplete = "The PC data is incomplete. Rebuild it in a fresh 3ds-setup folder before retrying."
    try:
        cancelled()
        with (Path(home(kit)) / "made.json").open(encoding="utf-8") as handle:
            receipt = json.load(handle)
        if not complete_conversion(receipt) or missing_files(kit, card_dir(kit)):
            raise N3dsError(incomplete)
        _plain(base, True)
        _plain(card, True)
        if {p.name for p in base.iterdir()} != {"xinet", "xizone"}:
            raise N3dsError(incomplete)
        pending = [Path("xinet"), Path("xizone")]
        zones = 0
        first = False
        while pending:
            folder = pending.pop()
            _plain(base / folder, True)
            _plain(card / folder, True)
            for source in (base / folder).iterdir():
                cancelled()
                rel = folder / source.name
                if stat.S_ISDIR(source.lstat().st_mode):
                    pending.append(rel)
                    continue
                size = _plain(source).st_size
                if re.fullmatch(r"xinet/zones/z[0-9]+\.xz3", rel.as_posix()):
                    if size < 68:
                        raise N3dsError(incomplete)
                    zones += 1
                    first |= rel.as_posix() == "xinet/zones/z235.xz3"
                target = card / rel
                mismatch = (f"Verification failed for 3ds/{rel.as_posix()}. Setup can skip files of the same size. "
                            "Replace this file from 3ds-setup/card on the PC, then run Set up my 3DS again.")
                if _plain(target).st_size != size:
                    raise N3dsError(mismatch)
                with source.open("rb") as pc, target.open("rb") as sd:
                    remaining = size
                    while remaining:
                        cancelled()
                        block = pc.read(min(remaining, 1024 * 1024))
                        if not block or block != sd.read(len(block)):
                            raise N3dsError(mismatch)
                        remaining -= len(block)
                    if pc.read(1) or sd.read(1):
                        raise N3dsError(mismatch)
        if not first or zones != receipt["areas"]:
            raise N3dsError(incomplete)
        if _pending_marker(root) != marker:
            raise N3dsError("The Wi-Fi setup marker changed. Check the card and retry.")
        cancelled()
        (card / "xifo-data.pending").unlink()
    except (OSError, ValueError) as exc:
        raise N3dsError("Could not verify the PC copy or finish the Wi-Fi setup. Check both drives and retry.") from exc


class Awake:
    """Keeps Windows from going to sleep during the hours this can take (the screen may still switch off)."""

    def __enter__(self):
        self.ask(0x80000000 | 0x00000001)        # ES_CONTINUOUS | ES_SYSTEM_REQUIRED, for this thread

    def __exit__(self, *_):
        self.ask(0x80000000)

    @staticmethod
    def ask(state):
        if os.name == "nt":
            import ctypes
            ctypes.windll.kernel32.SetThreadExecutionState(ctypes.c_uint(state))


def set_up(kit, cfg, root, on_event, procs=None):
    """The whole of it. root may be None while the card is not in yet: then it ends with the data made. Returns
    {"app": version or None, "missing": [...]}."""
    def part(text):
        on_event({"t": "part", "text": text})
    python = python312()
    if not python:
        part("Installing Python")
        python = install_python()
    _recover_missing_start(kit, cfg, on_event)
    if not data_ready(kit, cfg):
        part("Making the 3DS data")
        with Awake():
            make_data(kit, cfg, python, on_event, procs)
    else:
        _check_pc_areas(kit, (_receipt(kit) or {}).get("areas"))
    if not root:
        return {"app": None, "missing": []}
    if not os.path.isdir(root):
        raise N3dsError("The SD card is not in this PC any more. Put it back, then press Set up again.")
    marker = _pending_marker(root)
    part("Copying the data to the SD card")
    with Awake():
        copy_data(kit, python, root, on_event, procs)
    result = update_app(kit, root, on_event)
    if marker is not None and not result["missing"]:
        with Awake():
            _finish_pending(kit, root, marker, on_event, procs)
        result.pop("pending", None)
    return result


def update_app(kit, root, on_event):
    on_event({"t": "part", "text": "Putting the Hub's app on the SD card"})
    tag, how = install_app(kit, root)
    on_event({"t": "note", "text": f"XIFO-Hub {tag}: {how}"})
    problems = missing_files(kit, root)
    startup = "3ds/xizone/zone.xz3"
    if startup not in problems:
        zone = Path(root) / startup
        try:
            reason = release_tools(kit)[1].zone_problem(zone, _plain(zone).st_size)
            if reason:
                problems[startup] = reason
        except OSError:
            problems[startup] = "cannot read"
    result = {"app": tag, "missing": sorted(problems)}
    # App-only refresh never finishes a data transfer. Only the verified
    # full setup above can clear its marker and report readiness.
    if os.path.lexists(Path(root) / "3ds/xifo-data.pending"):
        result["pending"] = True
    return result


def card_root(path):
    """A picked folder as a drive's root ("E:\\"), or None: the files only work at the top of the card."""
    if re.fullmatch(r"[A-Za-z]:[\\/]?", path or ""):
        return path[0].upper() + ":\\"
    return None
