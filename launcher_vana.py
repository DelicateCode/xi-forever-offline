"""vana-client-xifo as XI: Forever Offline's game client: optional, and off unless the player switches it on.

config.json "game_client": "vana", and vana-client-xifo installed in the kit's vana-client-xifo folder, and PLAY starts it
in place of Ashita. Anything else, and Ashita starts as always; so does it when the client cannot be made ready or closes
with an error in its first minute. A visit to a friend's world, and the GM game, are the launcher's own flows: the client
is started for those too, told the boot profile that start uses.

The launcher stays out of the client's business: everything that has to be done before a start (XIFO's add-ons, changed
game files, monster data, settings) is `vana-client xifo prepare`, so the two projects can release apart. PROTOCOL is the
interface between them.

    use(kit, cfg)                 whether PLAY goes this way
    play(kit, cfg, check, say)    runs the game and waits; False = start Ashita instead
    install(kit, say)             downloads the latest release for this computer

The client signs in as XIFO set the game up, reading the login and the picked character from XIFO's own boot file and
start script (`play --xifo`): no password is passed on a command line or written to another file.

Every path is under <kit>/vana-client-xifo/, so a player's own vana-client is not touched (the first start copies its
settings in). Python's standard library only.
"""
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile

KEY = "game_client"                     # config.json: "vana" = PLAY starts vana-client
VALUE = "vana"
FOLDER = "vana-client-xifo"             # inside the kit folder
PROTOCOL = 3                            # `vana-client xifo protocol`; 3: play --xifo <kit> --boot <profile>
OLDEST = 1
QUICK = 60                              # seconds: an error sooner than this falls back to Ashita
RELEASES = "https://gitlab.com/api/v4/projects/pplude%2Fvana-client-xifo/releases/permalink/latest"
SUMS = "SHA256SUMS.txt"


def folder(kit):
    return os.path.join(kit, FOLDER)


def binary_name():
    return "vana-client.exe" if os.name == "nt" else "vana-client"


def exe(kit):
    return os.path.join(folder(kit), binary_name())


def installed(kit):
    return os.path.isfile(exe(kit))


def switched_on(cfg):
    return str((cfg or {}).get(KEY) or "").strip().lower() == VALUE


def use(kit, cfg):
    return switched_on(cfg) and installed(kit)


# ------------------------------------------------------------------ the client's environment
def env(kit, base=None):
    """The client's folders under the kit, and none of the frozen launcher's own libraries."""
    out = dict(os.environ if base is None else base)
    for name in ("LD_LIBRARY_PATH", "DYLD_LIBRARY_PATH"):      # PyInstaller points these at its own unpacked files
        original = out.pop(name + "_ORIG", None)
        if original is not None:
            out[name] = original
        elif getattr(sys, "frozen", False):
            out.pop(name, None)
    home = folder(kit)
    out["FFXI_CONFIG"] = os.path.join(home, "config.json")
    out["VANA_MODS_DIR"] = os.path.join(home, "mods")
    out["VANA_DATA_DIR"] = os.path.join(home, "data")
    return out


def own_folders(environ=None, system=None):
    """Where a vana-client the player already uses keeps its (settings, data)."""
    environ = os.environ if environ is None else environ
    system = system or sys.platform
    home = os.path.expanduser("~")
    if system == "win32":
        base = environ.get("APPDATA") or os.path.join(home, "AppData", "Roaming")
        return os.path.join(base, "vana-client"), os.path.join(base, "vana-client")
    if system == "darwin":
        base = os.path.join(home, "Library", "Application Support", "vana-client")
        return base, base
    return (os.path.join(environ.get("XDG_CONFIG_HOME") or os.path.join(home, ".config"), "vana-client"),
            os.path.join(environ.get("XDG_DATA_HOME") or os.path.join(home, ".local", "share"), "vana-client"))


def import_settings(kit, say, folders=None):
    """Once, before the first start: copies the player's own settings, saved data and installed mods. Nothing that is
    already in the kit's folder is replaced, and the originals stay."""
    home = folder(kit)
    if os.path.exists(os.path.join(home, "config.json")):
        return False
    config, data = folders or own_folders()
    if not os.path.isfile(os.path.join(config, "config.json")):
        return False
    pairs = [(os.path.join(config, n), os.path.join(home, n)) for n in os.listdir(config)
             if os.path.isfile(os.path.join(config, n)) and not n.endswith(".log")]
    pairs += [(os.path.join(data, "mod-data"), os.path.join(home, "mod-data"))]
    mods = os.path.join(data, "mods")
    if os.path.isdir(mods):
        pairs += [(os.path.join(mods, n), os.path.join(home, "mods", n)) for n in os.listdir(mods)]
    for src, dst in pairs:
        if os.path.exists(dst) or not os.path.exists(src):
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if os.path.isdir(src):
            shutil.copytree(src, dst, symlinks=True)
        else:
            shutil.copy2(src, dst)
    say("vana-client: copied your own client's settings and mods in (the originals are unchanged).")
    return True


# ------------------------------------------------------------------ PLAY
def prepare(kit, say, run=subprocess.run, boot=None):
    """The protocol both sides speak. Raises when the client cannot be driven or made ready. `boot` is the Ashita boot
    profile the launcher is starting the game with, so the client reads the same login and settings it would have."""
    environ = env(kit)
    asked = run([exe(kit), "xifo", "protocol"], env=environ, capture_output=True, text=True, timeout=60)
    said = (asked.stdout or "").strip()
    if asked.returncode != 0 or not said.isdigit() or int(said) < OLDEST:
        raise RuntimeError("this vana-client is too old for the launcher: install its latest version")
    spoken = min(int(said), PROTOCOL)
    command = [exe(kit), "xifo", "prepare", "--protocol", str(spoken), "--kit", os.path.abspath(kit)]
    if spoken >= 3 and boot:                     # 3 and up: told which boot profile this start uses
        command += ["--boot", boot]
    done = run(command, env=environ, capture_output=True, text=True, timeout=900)
    for line in (done.stdout or "").splitlines():
        say("vana-client: " + line)
    if done.returncode != 0:
        raise RuntimeError((done.stderr or done.stdout or "prepare failed").strip()[-400:])
    return spoken


def play(kit, cfg, check, say, popen=subprocess.Popen, run=subprocess.run, clock=time.monotonic, sleep=time.sleep,
         folders=None, boot=None):
    """Starts the game and waits until it has closed. check() is the launcher's: it raises to stop, and the game is then
    closed. True when the session was played here; False when Ashita should start instead. `boot` is the Ashita boot
    profile the launcher is starting the game with (xiforever.ini, a visit's xiforever-coop.ini, the GM game's), so the
    client signs in as that start would: only a client that knows the flag (protocol 3 and up) is ever given it."""
    try:
        import_settings(kit, say, folders)
        spoken = prepare(kit, say, run, boot)
        # as XIFO set the game up: its login, and the character a card picked
        command = [exe(kit)] + (["play", "--xifo", os.path.abspath(kit)] if spoken >= 2 else [])
        if spoken >= 3 and boot:                 # 3 and up: told which boot profile this start uses
            command += ["--boot", boot]
        os.makedirs(os.path.join(kit, "logs"), exist_ok=True)
        output = open(os.path.join(kit, "logs", "vana-client.log"), "wb")
        with output:
            proc = popen(command, cwd=folder(kit), env=env(kit), stdin=subprocess.DEVNULL, stdout=output,
                         stderr=subprocess.STDOUT)
    except Exception as e:
        say(f"vana-client could not be started ({e}) - starting the game through Ashita instead.")
        return False
    began = clock()
    try:
        say("Game is running in vana-client. Closing it will stop the servers.")
        while proc.poll() is None:
            check()
            sleep(1)
    finally:
        if proc.poll() is None:                     # STOP, or the launcher failing
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
    if proc.returncode != 0 and clock() - began < QUICK:
        say("vana-client closed with an error soon after starting (vana-client.log in the logs folder says "
            "why) - starting the game through Ashita instead.")
        return False
    say("Game closed.")
    return True


# ------------------------------------------------------------------ download
def target(system=None, machine=None):
    """The release's name for this computer, e.g. linux-x86_64."""
    system = system or sys.platform
    machine = (machine or platform.machine()).lower()
    name = {"win32": "windows", "darwin": "macos"}.get(system, "linux" if system.startswith("linux") else None)
    arch = {"x86_64": "x86_64", "amd64": "x86_64", "arm64": "aarch64", "aarch64": "aarch64"}.get(machine)
    if not name or not arch:
        raise RuntimeError(f"there is no vana-client build for {system} on {machine}")
    return f"{name}-{arch}"


def _get(url):
    if not url.startswith("https://gitlab.com/"):
        raise RuntimeError(f"refusing to download from {url}")
    request = urllib.request.Request(url, headers={"User-Agent": "xi-forever-offline-launcher"})
    with urllib.request.urlopen(request, timeout=600) as response:
        return response.read()


def latest(fetch=_get, computer=None):
    """(version, zip name, zip url, sha256) of the newest release's build for this computer."""
    computer = computer or target()
    release = json.loads(fetch(RELEASES))
    links = {link["name"]: link["url"] for link in release.get("assets", {}).get("links", [])}
    name = next((n for n in links if n.endswith(f"-{computer}.zip")), None)
    if not name:
        raise RuntimeError(f"the latest release has no build for {computer}")
    if SUMS not in links:
        raise RuntimeError("the latest release has no checksums: not installed")
    for line in fetch(links[SUMS]).decode("utf-8").splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1].lstrip("*") == name and re.fullmatch(r"[0-9a-f]{64}", parts[0]):
            return release.get("tag_name", ""), name, links[name], parts[0]
    raise RuntimeError(f"the release's checksums do not list {name}")


def unpack(archive, into):
    """The client and its mods out of a release zip (one top folder)."""
    with zipfile.ZipFile(archive) as z:
        for info in z.infolist():
            parts = info.filename.split("/")[1:]
            if info.is_dir() or not parts:
                continue
            if any(p in ("", ".", "..") or "\\" in p or ":" in p for p in parts):
                raise RuntimeError(f"a bad path in the download: {info.filename}")
            if parts[0] not in ("mods", "vana-client", "vana-client.exe", "VERSION.txt", "LICENSE"):
                continue
            path = os.path.join(into, *parts)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with z.open(info) as src, open(path, "wb") as dst:
                shutil.copyfileobj(src, dst)


def install(kit, say, fetch=_get, computer=None, progress=None):
    """Downloads the latest release, checks it, and puts it in the kit's folder. The client it replaces is kept as
    previous/. Settings and saved data stay; each shipped mod's files are replaced."""
    version, name, url, digest = latest(fetch, computer)
    say(f"vana-client: downloading {name}...")
    if progress:
        progress("Downloading...")
    data = fetch(url)
    if progress:
        progress("Verifying...")
    if hashlib.sha256(data).hexdigest() != digest:
        raise RuntimeError("the download does not match the release's checksum: not installed")
    if progress:
        progress("Installing...")
    home = folder(kit)
    os.makedirs(home, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=home) as staging:
        archive = os.path.join(staging, "release.zip")
        with open(archive, "wb") as f:
            f.write(data)
        fresh = os.path.join(staging, "new")
        unpack(archive, fresh)
        program = os.path.join(fresh, binary_name())
        if not os.path.isfile(program):
            raise RuntimeError("the download has no client in it: not installed")
        os.chmod(program, 0o755)
        if os.path.isfile(exe(kit)):
            os.makedirs(os.path.join(home, "previous"), exist_ok=True)
            os.replace(exe(kit), os.path.join(home, "previous", binary_name()))
        os.replace(program, exe(kit))
        shutil.copytree(fresh, home, dirs_exist_ok=True)
    say(f"vana-client: {version} installed.")
    return version
