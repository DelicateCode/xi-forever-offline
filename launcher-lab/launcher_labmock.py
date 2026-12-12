"""LAB LAUNCHER (launcher-lab): PLAY is a mock-up. Nothing is started: no database, no servers, no game, no settings saved
at PLAY. The Home page goes through what a real PLAY shows (the status line, the worn theme's own loading animation, the
STOP button), so each theme's look can be tried without playing. Everything else in the launcher is the real one.

install(App) is called by launcher_gui.pyw (launcher-lab's copy) just before main()."""
import tkinter as tk

STEPS = (                       # what a real PLAY says, in order, and how long each line stays (ms)
    ("Starting the database...", 1100),
    ("Starting the login server...", 1100),
    ("Starting the world...", 1400),
    ("Opening the game...", 1300),
)
RUNNING = "Game is running (LAB: a mock-up, nothing was started)."


def _set(app, text):
    try:
        app.status.set(text)
    except Exception:
        pass


def _buttons(app, playing):
    for name, state in (("play_btn", "disabled" if playing else "normal"), ("stop_btn", "normal" if playing else "disabled"),
                        ("dual_btn", "disabled" if playing else "normal")):
        button = getattr(app, name, None)
        if button is not None:
            try:
                button.configure(state=state)
            except Exception:
                pass


def mock_start(app):
    """PLAY: the steps of a start, the loading animation, then 'running' until STOP."""
    if getattr(app, "mock_job", None) is not None or getattr(app, "mock_playing", False):
        return
    app.mock_playing = True
    _buttons(app, True)
    try:
        app.progress.start(14)
    except Exception:
        pass

    def step(i):
        if not getattr(app, "mock_playing", False):
            return
        if i < len(STEPS):
            text, wait = STEPS[i]
            _set(app, text)
            app.mock_job = app.after(wait, lambda: step(i + 1))
            return
        app.mock_job = None
        app.running = True                         # the Home page shows STOP, as while a game runs; a theme picked now waits
        _set(app, RUNNING)
        try:
            if hasattr(app.progress, "success"):
                app.progress.success()             # the loading crystals turn green, as in a real start
        except Exception:
            pass

    step(0)


def mock_stop(app):
    """STOP: back to the resting Home page."""
    job = getattr(app, "mock_job", None)
    if job is not None:
        try:
            app.after_cancel(job)
        except Exception:
            pass
    app.mock_job, app.mock_playing, app.running = None, False, False
    _set(app, "Stopping...")

    def rest():
        try:
            app.progress.stop()
        except Exception:
            pass
        _set(app, "Ready when you are.")
        _buttons(app, False)

    app.after(700, rest)


def mock_second(app):
    _set(app, "LAB: the second window (dualbox) is a mock-up too: nothing was started.")


_FREEZE_LOG = None


def heartbeat(app):
    """(2026-12-12, the lab launcher froze on a theme change) a freeze recorder: every 5 seconds the window says it is
    alive; if it stops for 20 seconds, where every thread is stuck goes to logs\\lab-freeze.log (Python's faulthandler).
    Only a line per window opened is written while the launcher works."""
    global _FREEZE_LOG
    try:
        import faulthandler
        import os
        import time
        if _FREEZE_LOG is None:
            here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            os.makedirs(os.path.join(here, "logs"), exist_ok=True)
            _FREEZE_LOG = open(os.path.join(here, "logs", "lab-freeze.log"), "a", encoding="utf-8")
            import atexit
            atexit.register(faulthandler.cancel_dump_traceback_later)

        def beat():
            try:
                if not app.winfo_exists():
                    return
            except Exception:
                return
            _FREEZE_LOG.write("")                  # (kept open; only a freeze writes to it)
            faulthandler.dump_traceback_later(20, repeat=False, file=_FREEZE_LOG)
            app.after(5000, beat)

        _FREEZE_LOG.write(f"--- window opened {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
        _FREEZE_LOG.flush()
        beat()
    except Exception:
        pass


def database_time_limit():
    """(2026-12-12: a hung MariaDB, its port open but never answering, froze every new lab window inside mariadb.connect,
    which waits forever by default) every connection the lab launcher makes gives up after 5 seconds; the page that
    asked then says the database could not be reached, as it does when the database is off."""
    try:
        import mariadb
        usual = mariadb.connect
        if getattr(usual, "lab_limited", False):
            return

        def connect(*args, **kwargs):
            kwargs.setdefault("connect_timeout", 5)
            return usual(*args, **kwargs)

        connect.lab_limited = True
        mariadb.connect = connect
    except Exception:
        pass


def install(App):
    """Every way the launcher starts something goes to the mock-up instead."""
    database_time_limit()
    try:                                           # the crystal WORLD page and the top bar's light (launcher_crystal.py)
        import launcher_crystal
        launcher_crystal.install()
    except Exception:
        import traceback
        print(traceback.format_exc())
    usual_init = App.__init__

    def init(self, *args, **kwargs):               # the freeze recorder beats with every window
        usual_init(self, *args, **kwargs)
        heartbeat(self)

    App.__init__ = init
    usual_go = App.go

    def go(self, name):                            # the old OPTIONS pages open as categories of the Options page
        try:
            import launcher_crystal_options
            name = launcher_crystal_options.redirect(self, name)
        except Exception:
            pass
        usual_go(self, name)

    App.go = go
    App.play_pressed = lambda self: mock_start(self)
    App.start = lambda self: mock_start(self)
    App.launch = lambda self: mock_start(self)
    App.stop = lambda self: mock_stop(self)
    App.start_second = lambda self: mock_second(self)
    usual_close = App.on_close

    def on_close(self):
        if getattr(self, "mock_playing", False):   # nothing really runs: no "servers are running" question
            mock_stop(self)
            self.running = False
        usual_close(self)

    App.on_close = on_close
