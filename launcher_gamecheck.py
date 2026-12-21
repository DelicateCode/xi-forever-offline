""""Check game files": the game compared with the up-to-date files, on request. (2026-12-03, Syfin)

Syfin's Burning Circle in Balga's Dais showed one of the game's leftover lines where the battlefield menu belongs: his
game folder holds files from two different game versions (an update that stopped part-way, or two ways of updating
mixed). The launcher already knows how to put that right - launcher_gamefiles.update() compares every game file with
XI: Forever Offline's own release of the up-to-date game (size and SHA-256) and downloads only what differs - but it
only offered that when the game looked old by the date of FFXiMain.dll. This is the same check behind a button, in
the "Game folder" box of the launcher.

What the check replaces is put back the way the kit needs it at the next PLAY: the era files stay (the Era-DATs rule
in launcher_gamefiles), the era set for the game's version is fetched (launcher_era_pack), and the launcher's own
changes to game files are made again (launcher_client.apply_all). Because of those changes a healthy game is never an
exact copy of the release, so the check always finds some files to fetch again (about 0.5 to 2 GB).
"""
import os
import threading

TITLE = "Check game files"
WHY = ("This compares every file of your game with the up-to-date game files and downloads the ones that differ. "
       "It is for a game whose update stopped part-way, or that shows the wrong menus or text in one area.\n\n"
       "It always finds the files the launcher changes itself, so expect a download of about 0.5 to 2 GB even on a "
       "healthy game (at most {most:.1f} GB). Your era files, your settings and your characters stay, and the launcher "
       "puts its own changes back the next time you press PLAY.\n\nCheck the game files now?")
RUNNING = "Close the game first (press STOP), then check the game files."
BUSY = "The game files are being checked already. Wait for \"Your game files are checked\" in the log."
NO_FOLDER = "The launcher does not know where your game is. Set the game folder above first."
NO_LIST = ("The list of up-to-date game files could not be reached ({problem}). Check your internet connection and "
           "try again.")
HINT = ("Wrong menus or text in one area, or an update that stopped part-way? This compares your game with the "
        "up-to-date files and downloads the ones that differ.")
DONE = "Your game files are checked. Press PLAY: the launcher puts its own changes back."


def start(app, kit, ask, notify, fetch_manifest=None, update=None, in_thread=True):
    """The button's action. ask(text) -> bool and notify(text) are the two message boxes. True when the check started."""
    if getattr(app, "running", False):
        notify(RUNNING)
        return False
    # (2026-12-03, Syfin) a second press while a check was still looking at the files started a second check: two
    # downloads of the same bundles into the same file ("[WinError 32] ... being used by another process") and two
    # threads replacing the same game files at once. One check at a time.
    if getattr(app, "gamecheck_busy", False):
        notify(BUSY)
        return False
    app.gamecheck_busy = True
    try:
        return _start(app, kit, ask, notify, fetch_manifest, update, in_thread)
    finally:
        if not getattr(app, "gamecheck_thread", False):
            app.gamecheck_busy = False


def _start(app, kit, ask, notify, fetch_manifest, update, in_thread):
    import launcher_game as lg
    ffxi = app.cfg.get("ffxi_client_dir", "")
    viewer = lg.viewer_dir(app.cfg)
    if not ffxi or not viewer or not os.path.isdir(ffxi):
        notify(NO_FOLDER)
        return False
    context = None
    try:
        import launcher_gamefiles as gf
        import launcher_thirdparty as tp
        context = tp.ssl_context()
        manifest = (fetch_manifest or gf.fetch_manifest)(context=context, timeout=15)
    except Exception as problem:
        notify(NO_LIST.format(problem=problem))
        return False
    most = sum(bundle["size"] for bundle in manifest["bundles"]) / 2**30
    if not ask(WHY.format(most=most)):
        return False
    viewer = gf.release_viewer(viewer, lg.install_lang(app.cfg), log=app.say)
    options = {}
    meter = None
    if update is None:
        from launcher_percent import FileProgress
        meter = app.file_progress = FileProgress("Game check")
        options["progress"] = meter.report
        update = gf.update
    _busy(app, True)

    def work():
        try:
            update(kit, ffxi, viewer, log=app.say, context=context, manifest=manifest, **options)
            if meter:
                meter.finish(True)
            app.say(DONE)
        except Exception as problem:
            if meter:
                meter.finish(False)
            app.say(f"Could not finish checking the game files: {problem}  Press the button to try again "
                    "(finished parts are kept).")
        finally:
            app.gamecheck_thread = False
            app.gamecheck_busy = False
            try:
                app.after(0, lambda: _busy(app, False))
            except Exception:
                _busy(app, False)

    if in_thread:
        app.gamecheck_thread = True
        threading.Thread(target=work, daemon=True).start()
    else:
        work()
    return True


def _busy(app, busy):
    """PLAY waits while game files are being replaced (as during the first game update)."""
    try:
        app.play_btn.configure(state="disabled" if busy else "normal")
        if busy:
            app.progress.start(14)
        else:
            app.progress.stop()
            app.age_checked = False                # PLAY looks at the game's version again
    except Exception:
        pass


def add_button(box, app, kit, look):
    """The hint and the button, under "Change game folder..." (look: the page's colours and font)."""
    import tkinter as tk
    from tkinter import messagebox

    def pressed():
        start(app, kit, ask=lambda text: messagebox.askyesno(TITLE, text, parent=box),
              notify=lambda text: messagebox.showinfo(TITLE, text, parent=box))

    tk.Label(box, text=HINT, bg=look["bg"], fg=look["dim"], wraplength=880, justify="left",
             font=(look["font"], 9)).pack(anchor="w", padx=12, pady=(0, 4))
    button = tk.Button(box, text="Check game files...", command=pressed, bg=look["panel"], fg=look["fg"], relief="flat",
                       padx=12, pady=5, activebackground=look["border"], activeforeground=look["fg"])
    button.pack(anchor="w", padx=12, pady=(0, 12))
    return button
