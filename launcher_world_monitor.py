"""(2026-12-04, the user) kenny-wong's World monitor in the launcher.

The World monitor (github.com/kenny-wong/xifo-world-monitor, GNU GPL v3) is a local web page of your world: the bot
players, the NMs, the server programs and the local AI. The kit carries it in world-monitor/ (where the project itself
looks for a kit: the folder above it). BUNDLED.md records the version and kit-specific notes.

It runs while your world is up when either of these is on (both off by default):
  * the worldmonitor add-on (OPTIONS > Addons): the monitor's tabs in game (/wm);
  * "Run the World monitor with the world" (OPTIONS > Addons, config.json world_monitor): for the page and the app's
    Wiki > World on this PC.
It is closed again when the world stops or both are off. Its page: http://127.0.0.1:8870/ (only this PC can open it).

Its server add-on (up to six Lua files for live data and local history) is put into the game server before the map
server starts (prepare), so the live tabs work from the first world start. Lua only: no rebuild.
"""
import hashlib
import os
import socket
import subprocess
import webbrowser
from pathlib import Path

FOLDER = "world-monitor"        # in the kit
ADDON = "worldmonitor"          # the Ashita add-on (addons-src/worldmonitor)
SETTING = "world_monitor"       # config.json: run it with the world even without the add-on
PORT = 8870
URL = "http://127.0.0.1:%d/" % PORT
TRIES = 3                       # starts per world session; one that keeps stopping is not started forever
CREDIT = "World monitor by kenny-wong (GNU GPL v3): github.com/kenny-wong/xifo-world-monitor"


def script(kit):
    return os.path.join(kit, FOLDER, "world_monitor.py")


def installed(kit):
    return os.path.isfile(script(kit))


def addon_on(ashita, boot_name):
    """True while the worldmonitor add-on is switched on in the launcher's script."""
    if not ashita:
        return False
    try:
        import launcher_core as core
        return ADDON in core.ScriptManager(ashita, boot_name).enabled("addon")
    except Exception:
        return False


def wanted(kit, cfg, ashita, boot_name):
    """Should the monitor run (with the world)?"""
    return installed(kit) and (bool(cfg.get(SETTING)) or addon_on(ashita, boot_name))


def answers(port=PORT, timeout=0.3):
    """True when something answers on the monitor's port (a copy started by hand, or ours)."""
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=timeout):
            return True
    except OSError:
        return False


def _history_files(server):
    """Only the two history writers in the add-on's installation folders, never the server's own modules."""
    modules = Path(server).resolve() / "modules"
    for root in (modules / "custom" / "late", modules):
        folder = root / "world_monitor"
        if folder.resolve() != folder:
            continue
        for name in ("player_trail.lua", "kill_log.lua"):
            yield folder / name


def _history_marker(path):
    """Tie ownership to the installed contents. A fresh install gets an empty marker, a pause keeps the file."""
    data = path.read_bytes()
    marker = path.with_suffix(".lua.xifo-" + hashlib.sha256(data).hexdigest())
    if not marker.is_symlink() and (not marker.exists() or (marker.is_file() and marker.read_bytes() in (b"", data))):
        return marker


def _pause_history(server):
    """Only .lua files load at map startup. Leave independent installs and user edits alone."""
    paused = []
    for path in _history_files(server):
        if path.is_symlink() or not path.is_file():
            continue
        saved = _history_marker(path)
        if saved and saved.is_file():
            path.replace(saved)
            paused.append(path.name)
    if paused:
        return "World monitor: paused local history (" + ", ".join(paused) + ")."


def prepare(kit, cfg, ashita, boot_name, run=subprocess.run):
    """Before the servers start: installs or updates the monitor's server add-on in the game server, so the map server
    loads it now. When both switches are off, pause the two history writers the launcher installed."""
    server = cfg.get("server_dir") or ""
    tool = os.path.join(kit, FOLDER, "tools", "install_server_addon.py")
    if not server or not os.path.isfile(tool):
        return None
    if not wanted(kit, cfg, ashita, boot_name):
        return _pause_history(server)
    import launcher_core as core
    try:
        # Remember only files we install or upgrade. Do not adopt an independent installation.
        managed = []
        for path in _history_files(server):
            if path.is_symlink():
                continue
            saved = _history_marker(path) if path.is_file() else None
            if not os.path.lexists(path) or (saved and saved.is_file()):
                managed.append(path)
        out = run(core.py_cmd(tool, server), cwd=os.path.join(kit, FOLDER), capture_output=True, text=True,
                  errors="replace", timeout=60, creationflags=core.NO_WINDOW)
        if out.returncode == 0:
            for path in managed:
                if path.is_file() and not path.is_symlink():
                    marker = _history_marker(path)
                    if marker and not marker.exists():
                        marker.touch(exist_ok=False)
    except Exception as e:
        return "World monitor: its server add-on could not be checked (%s)." % e
    said = " ".join((out.stdout or out.stderr or "").split())
    return ("World monitor: " + said[:300]) if said else None


def _quiet_errors():
    """(2026-12-05, Redacted: "NETSTAT.EXE - System Error ... snmpapi.dll was not found" every 15-20 seconds) the monitor
    asks netstat which program listens on a port; on a Windows without snmpapi.dll each try opened that box. A process
    passes its error mode to the programs it starts, so the monitor is started with Windows' error boxes for a missing
    DLL turned off: netstat then just fails quietly and the monitor does without it. Returns the mode to put back."""
    if os.name != "nt":
        return None
    try:
        import ctypes
        k32 = ctypes.windll.kernel32
        old = k32.SetErrorMode(0)
        k32.SetErrorMode(old | 0x0001 | 0x0002 | 0x8000)   # SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX | SEM_NOOPENFILEERRORBOX
        return old
    except Exception:
        return None


def _restore_errors(old):
    if old is None:
        return
    try:
        import ctypes
        ctypes.windll.kernel32.SetErrorMode(old)
    except Exception:
        pass


def start(kit, logs_dir, popen=subprocess.Popen):
    """Starts the monitor without a browser. Returns the process."""
    import launcher_core as core
    os.makedirs(logs_dir, exist_ok=True)
    log = open(os.path.join(logs_dir, "world-monitor.log"), "ab")
    old_mode = _quiet_errors()
    try:
        return popen(core.py_cmd(script(kit), "--no-browser", "--kit", kit, unbuffered=True),
                     cwd=os.path.join(kit, FOLDER), stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                     creationflags=core.NO_WINDOW)
    finally:
        _restore_errors(old_mode)
        log.close()     # the child has its own handle


def tick(state, kit, cfg, ashita, boot_name, running, log=print, popen=subprocess.Popen):
    """Called every few seconds by the launcher; state is a dict the launcher keeps. Starts the monitor while it is
    wanted and the world runs, closes it when either stops. A monitor someone started by hand is left alone."""
    want = bool(running) and wanted(kit, cfg, ashita, boot_name)
    proc = state.get("proc")
    alive = proc is not None and proc.poll() is None
    if want and not alive:
        if proc is not None:
            state.pop("proc", None)
            log("World monitor: it stopped; starting it again." if state.get("tries", 0) < TRIES
                else "World monitor: it stopped again and again; it starts with the world next time.")
        if state.get("tries", 0) < TRIES and not answers():
            state["tries"] = state.get("tries", 0) + 1
            try:
                state["proc"] = start(kit, os.path.join(kit, "logs"), popen=popen)
                if state["tries"] == 1:
                    log("World monitor started: " + URL)
            except Exception as e:
                state["tries"] = TRIES
                log("World monitor: could not start (%s)." % e)
    elif not want and alive:
        stop(state)
    if not running:
        state.pop("tries", None)


def stop(state):
    proc = state.pop("proc", None)
    if proc is not None and proc.poll() is None:
        try:
            import launcher_core as core
            core.kill_tree(proc)
        except Exception:
            try:
                proc.terminate()
            except Exception:
                pass


def open_page():
    webbrowser.open(URL)


def build_box(page, app, kit, look, save_value):
    """The Addons page's World monitor box: the switch, Open World monitor, and the credit."""
    import tkinter as tk
    box = tk.Frame(page, bg=look["panel"], highlightbackground=look["border"], highlightthickness=1)
    box.pack(fill="x", padx=14, pady=(0, 6))
    tk.Label(box, text="World monitor", bg=look["panel"], fg=look["fg"], font=(look["font"], 12, "bold")).pack(
        anchor="w", padx=12, pady=(10, 2))
    tk.Label(box, text="See bots, NM timers, the World map and My stats in your browser. The app's Wiki > World "
                       "and the in-game /wm add-on also use this PC's monitor. While enabled, the server records "
                       "players' travel, knockouts and party kills locally even with the page closed. Its Live Players "
                       "map of other people's worlds is off until you turn sharing on there. To pause "
                       "launcher-installed history, turn off both switches and restart the world.",
             bg=look["panel"], fg=look["dim"], wraplength=880, justify="left", font=(look["font"], 9)).pack(
        anchor="w", padx=12, pady=(2, 4))
    var = tk.BooleanVar(value=bool(app.cfg.get(SETTING)))

    def switched():
        app.cfg[SETTING] = bool(var.get())
        try:
            save_value(SETTING, True if var.get() else None)
        except Exception as e:
            print("world monitor setting:", e)

    tk.Checkbutton(box, text="Run the World monitor with the world", variable=var, command=switched,
                   bg=look["panel"], fg=look["fg"], selectcolor=look["panel2"], activebackground=look["panel"],
                   activeforeground=look["fg"], font=(look["font"], 10)).pack(anchor="w", padx=8)

    def open_now():
        if answers():
            open_page()
        else:
            from tkinter import messagebox
            messagebox.showinfo("World monitor", "The World monitor runs while your world is up. Tick \"Run the World "
                                "monitor with the world\" (or switch on the worldmonitor add-on), press PLAY, and open "
                                "it again.", parent=box)

    tk.Button(box, text="Open World monitor", command=open_now, bg=look["panel2"], fg=look["fg"], relief="flat",
              padx=12, pady=5, activebackground=look["border"], activeforeground=look["fg"]).pack(
        anchor="w", padx=12, pady=(4, 2))
    tk.Label(box, text=CREDIT, bg=look["panel"], fg=look["dim"], font=(look["font"], 8)).pack(anchor="w", padx=12,
                                                                                               pady=(0, 10))
    if not installed(kit):
        var.set(False)
        for child in box.winfo_children():
            try:
                child.configure(state="disabled")
            except tk.TclError:
                pass
    return box
