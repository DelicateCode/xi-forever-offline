"""VanaCore as the game client: optional, and off unless the player switches it on (2026-12-17).

redhairss (Discord, "Vanacore setup", 2026-12-14) ran XI: Forever Offline through VanaCore from the launcher's own PLAY
button and sent the module this one is made from. Hurami: "lets add it in ... keep it off ... Ashita as the default".

VanaCore (github.com/CatsAndBoats/VanaCore, by Vekien and Carver, GPL-3.0-or-later) draws the game on Direct3D 12 with
DLSS / FSR and runs Ashita add-ons. It is one of the downloads (thirdparty.json "vanacore": into the kit's own VanaCore
folder, never fetched unless the player presses Install), and its row there has the switch: config.json
"game_client": "vanacore". Anything else, or VanaCore not installed, and PLAY starts Ashita as always.

With the switch on, PLAY does all it did before. Where it would start Ashita-cli.exe with the main boot file,
launcher_gui.launch_ashita calls prepare() and start() here. VanaCore runs xiloader as its bootloader, so the launcher
still watches xiloader and stops the servers when the game closes. When prepare() fails, VanaCore can't be started, or
the game loader hasn't appeared after a minute, Ashita starts instead. The second window, the GM game and a visit to a
friend's world always use Ashita. Windows only (on Linux the launcher starts Ashita through Proton itself).

prepare(), before each start:
  - xiloader.exe is copied in from Ashita's bootloader folder (the copy the launcher keeps current);
  - every Ashita add-on folder, and each add-on's settings folder, is joined into VanaCore (addons\\ashita and
    config\\addons) as a folder junction, so both clients run the same files and save the same settings;
  - scripts\\boot.txt is written from the Ashita script the Addons page keeps, without what VanaCore does itself;
  - vanacore.ini gets the login, the bootloader, the window size and the controller from the boot file. VanaCore's own
    Discord status is switched off the first time only (it shows another server's name, and our discordpresence add-on
    shows XI: Forever Offline); a player who turns it back on in /vana keeps it.

Changed from redhairss's module: no hook on subprocess.Popen (the launcher calls this itself), VanaCore lives in the kit
folder, junctions in place of symlinks (Windows refuses symlinks without Developer Mode, and a copy would go stale at the
next add-on update), and nothing is written into Windows' own system folders.

Optional, in config.json: "vanacore_skip": ["addon", ...] keeps add-ons out of boot.txt (one a VanaCore add-on replaces);
"vanacore_extra": ["/addon load yunaui vanacore", ...] adds lines at its end.
"""
import os
import re
import shlex
import shutil
import stat
import subprocess

KEY = "game_client"                     # config.json: "vanacore" = PLAY starts VanaCore; anything else = Ashita
FOLDER = "VanaCore"                     # inside the kit folder (thirdparty.json puts it there)
SKIP_ADDONS = {"fps", "drawdistance", "aspect", "autologin", "dlss5"}   # VanaCore does these itself; dlss5 is the launcher's own DLSS 5 window (dgVoodoo)
PLUGINS = {"minimap"}                   # the Ashita plugins VanaCore is given (plugins\ashita)
REPARSE = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)


def folder(kit):
    return os.path.join(kit, FOLDER)


def exe(kit):
    return os.path.join(folder(kit), "VanaCore.exe")


def installed(kit):
    return os.path.exists(exe(kit))


def switched_on(cfg):
    return str((cfg or {}).get(KEY) or "").strip().lower() == "vanacore"


def use(kit, cfg, main_game=True, windows=None):
    """True when this start goes through VanaCore: switched on, installed, Windows, and the main game in your own world."""
    windows = (os.name == "nt") if windows is None else windows
    return bool(windows and main_game and switched_on(cfg) and installed(kit))


# ------------------------------------------------------------------ ini files, line by line (comments kept)
def read_sections(path):
    out, section = {}, None
    with open(path, encoding="utf-8-sig", errors="replace") as handle:
        for line in handle:
            s = line.strip()
            if s.startswith("[") and s.endswith("]"):
                section = s[1:-1].strip().lower()
                out.setdefault(section, {})
            elif section and "=" in s and not s.startswith((";", "#")):
                key, value = s.split("=", 1)
                out[section][key.strip().lower()] = value.strip()
    return out


def set_ini(path, values):
    """values: {section: {key: value, or None to take the key out}}. Every other line stays as it is."""
    lines = []
    if os.path.exists(path):
        with open(path, encoding="utf-8-sig", errors="replace") as handle:
            lines = handle.read().splitlines()
    for section, keys in values.items():
        start = next((i for i, line in enumerate(lines) if line.strip().lower() == "[" + section + "]"), None)
        if start is None:
            lines += ["", "[" + section + "]"]
            start = len(lines) - 1
        end = next((i for i in range(start + 1, len(lines)) if lines[i].strip().startswith("[")), len(lines))
        for key, value in keys.items():
            at = next((i for i in range(start + 1, end) if re.match(r"\s*" + re.escape(key) + r"\s*=", lines[i], re.I)), None)
            if value is None:
                if at is not None:
                    del lines[at]
                    end -= 1
            elif at is not None:
                lines[at] = f"{key}={value}"
            else:
                lines.insert(end, f"{key}={value}")
                end += 1
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")


# ------------------------------------------------------------------ joining Ashita's folders into VanaCore
def is_link(path):
    """A symlink or a Windows folder junction (os.path.islink says no to a junction before Python 3.12)."""
    try:
        if os.path.islink(path):
            return True
        return bool(getattr(os.lstat(path), "st_file_attributes", 0) & REPARSE)
    except OSError:
        return False


def unjoin(path):
    """Takes a junction or a symlink away, never what it points at, and never a real file or folder."""
    try:
        os.rmdir(path)                      # a junction or a folder symlink on Windows (a real folder with files in it stays)
        return True
    except OSError:
        pass
    try:
        if os.path.islink(path):            # a symlink elsewhere
            os.unlink(path)
            return True
    except OSError:
        pass
    return False


def same_place(a, b):
    try:
        return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))
    except OSError:
        return False


def join(src, dst):
    """Makes dst the same folder as src. Returns "joined", "kept" (already right, or a real folder of VanaCore's own is
    there: left alone) or "copied" (no link could be made). A link to somewhere else, or to nothing, is made again."""
    src = os.path.abspath(src)
    if is_link(dst):
        if os.path.isdir(dst) and same_place(src, dst):
            return "kept"
        if not unjoin(dst):
            return "kept"
    elif os.path.lexists(dst):
        return "kept"
    try:
        import _winapi
        _winapi.CreateJunction(src, dst)
        return "joined"
    except (ImportError, AttributeError, OSError):
        pass
    try:
        os.symlink(src, dst, target_is_directory=True)
        return "joined"
    except (OSError, NotImplementedError, AttributeError):
        shutil.copytree(src, dst)
        return "copied"


def join_folders(here, there, skip=("libs",)):
    """Every folder in `here` (Ashita's) joined into `there` (VanaCore's); links left over from a folder that is gone
    are taken out. Returns (number joined now, names that had to be copied)."""
    os.makedirs(there, exist_ok=True)
    joined, copied = 0, []
    names = sorted(os.listdir(here)) if os.path.isdir(here) else []
    for name in names:
        if name.lower() in skip or name.startswith(".") or not os.path.isdir(os.path.join(here, name)):
            continue
        how = join(os.path.join(here, name), os.path.join(there, name))
        joined += how == "joined"
        if how == "copied":
            copied.append(name)
    for name in os.listdir(there):
        path = os.path.join(there, name)
        if is_link(path) and not os.path.exists(path):
            unjoin(path)
    return joined, copied


def same_file(a, b):
    try:
        return os.path.getsize(a) == os.path.getsize(b) and int(os.path.getmtime(a)) == int(os.path.getmtime(b))
    except OSError:
        return False


# ------------------------------------------------------------------ before each start
def boot_txt(vc, ashita, script, cfg=None):
    """VanaCore's scripts\\boot.txt from the Ashita script the launcher keeps (the Addons page writes it).
    Returns the add-ons the script loads that were left out because VanaCore has no folder for them."""
    cfg = cfg or {}
    out = ["# Made by the XI: Forever Offline launcher (launcher_vanacore.py) from Ashita's scripts\\" + script + " at every PLAY.",
           "# Change add-ons in the launcher (OPTIONS > Addons); a change made here by hand is replaced at the next start.", ""]
    skip = SKIP_ADDONS | {str(n).lower() for n in cfg.get("vanacore_skip") or []}
    missing = []
    with open(os.path.join(ashita, "scripts", script), encoding="utf-8-sig", errors="replace") as handle:
        for line in handle:
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            words = s.split()
            cmd = words[0].lower()
            if cmd == "/load" and len(words) > 1:                 # an Ashita plugin
                if words[1].lower() in PLUGINS and words[1].lower() not in skip:
                    out.append("/plugin load " + words[1].lower())
            elif cmd == "/addon" and len(words) > 2 and words[1].lower() == "load":
                name = words[2]
                if name.lower() in skip:
                    continue
                if any(os.path.isdir(os.path.join(vc, "addons", kind, name)) for kind in ("ashita", "vanacore")):
                    out.append("/addon load " + name)
                else:
                    missing.append(name)
            elif cmd in ("/bind", "/wait", "/alias"):
                if cmd == "/bind" and len(words) > 2 and words[2].lower() == "/screenshot":
                    continue        # Ashita's screenshot plugin; VanaCore's own Print Screen saves to its screenshots folder
                out.append(s)
    out += [""] + [str(line) for line in cfg.get("vanacore_extra") or []]
    os.makedirs(os.path.join(vc, "scripts"), exist_ok=True)
    with open(os.path.join(vc, "scripts", "boot.txt"), "w", encoding="utf-8") as handle:
        handle.write("\n".join(out) + "\n")
    return missing


def login(command):
    """The boot file's --server / --user / --pass, for vanacore.ini [server]."""
    words, out = shlex.split(command or "", posix=False), {}
    for i, word in enumerate(words[:-1]):
        key = {"--server": "server", "--user": "user", "--username": "user", "--pass": "password", "--password": "password"}.get(word.lower())
        if key:
            value = words[i + 1].strip('"')
            out[key] = '"' + value + '"' if key == "password" else value
    return out


def prepare(kit, ashita, boot, cfg=None):
    """Everything VanaCore needs from Ashita's side, made again before each start. Returns lines for the launcher's log.
    Raises when a part VanaCore can't start without is missing (the caller then starts Ashita)."""
    vc = folder(kit)
    boot_path = os.path.join(ashita, "config", "boot", boot)
    ini = read_sections(boot_path)
    said = []
    # xiloader: the one the launcher keeps up to date inside Ashita
    src, dst = os.path.join(ashita, "bootloader", "xiloader.exe"), os.path.join(vc, "bootloader", "xiloader.exe")
    if not os.path.exists(src):
        raise RuntimeError("Ashita's bootloader\\xiloader.exe is missing")
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if not same_file(src, dst):
        shutil.copy2(src, dst)
    # add-ons and their settings, joined so both clients share them
    joined, copied = join_folders(os.path.join(ashita, "addons"), os.path.join(vc, "addons", "ashita"))
    joined2, copied2 = join_folders(os.path.join(ashita, "config", "addons"), os.path.join(vc, "config", "addons"), skip=())
    if joined or joined2:
        said.append(f"{joined} add-on folder(s) and {joined2} settings folder(s) joined in from Ashita.")
    if copied or copied2:
        said.append("could not be joined, so they were copied (changes made in one client won't show in the other): "
                    + ", ".join(copied + copied2))
    for plugin in sorted(PLUGINS):
        path = os.path.join(ashita, "plugins", plugin + ".dll")
        if os.path.exists(path):
            there = os.path.join(vc, "plugins", "ashita", plugin + ".dll")
            os.makedirs(os.path.dirname(there), exist_ok=True)
            if not same_file(path, there):
                shutil.copy2(path, there)
            if os.path.isdir(os.path.join(ashita, "config", plugin)):
                join(os.path.join(ashita, "config", plugin), os.path.join(vc, "config", plugin))
    script = ini.get("ashita.boot", {}).get("script") or "xiforever.txt"
    missing = boot_txt(vc, ashita, script, cfg)
    if missing:
        said.append("not loaded (no folder for them): " + ", ".join(missing))
    # the controller and the window size: the boot file's registry values (the Controller and Graphics pages write them)
    reg, ffxi = ini.get("ffxi.registry", {}), {}
    for key, name in (("padmode000", "gamepad.mode"), ("padsin000", "gamepad.buttons"), ("padexsin000", "gamepad.buttons_ex"),
                      ("padguid000", "gamepad.guid")):
        value = reg.get(key, "")
        ffxi[name] = value if value not in ("", "-1") else None
    if reg.get("0001", "-1") not in ("", "-1") and reg.get("0002", "-1") not in ("", "-1"):
        ffxi["resolution.game"] = f"{reg['0001']}x{reg['0002']}"
    if reg.get("0037", "-1") not in ("", "-1") and reg.get("0038", "-1") not in ("", "-1"):
        ffxi["resolution.ui"] = f"{reg['0037']}x{reg['0038']}"
    who = login(ini.get("ashita.boot", {}).get("command", ""))
    if not who.get("user") or not who.get("password"):
        raise RuntimeError(f"no login was found in the boot file {boot}")
    values = {
        "client": {"bootloader": r"bootloader\xiloader.exe", "autoclose": "1"},
        "server": who,
        "addons": {"boot.follow": "0"},
        "ffxi": ffxi,
    }
    settings = os.path.join(vc, "vanacore.ini")
    have = read_sections(settings) if os.path.exists(settings) else {}
    if "enabled" not in have.get("discord", {}):          # once: the player's own later choice in /vana stays
        values["discord"] = {"enabled": "0"}
    set_ini(settings, values)
    return said


def start(kit, log_handle=None, popen=None, flags=0):
    """Starts VanaCore.exe in its own folder; what it prints goes to log_handle."""
    kwargs = {"cwd": folder(kit)}
    if log_handle is not None:
        kwargs.update(stdout=log_handle, stderr=subprocess.STDOUT)
    if flags:
        kwargs["creationflags"] = flags
    return (popen or subprocess.Popen)([exe(kit)], **kwargs)
