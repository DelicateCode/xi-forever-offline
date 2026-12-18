"""A percentage (1-100%) for PLAY, shown in front of the launcher's status line (2026-12-17, Hurami: "a load percentage
... players need to see it's still running": his own start that night took four minutes).

The launcher cannot know how long a start will take, so the number is made from two things:
- the lines the launcher already says while it starts (STAGES): each one puts the number at a fixed mark;
- time: between two marks the number creeps toward the next mark, fast at first and ever slower, so it keeps moving and
  never passes a step that has not happened. How fast it creeps comes from how long that step took on this PC the last
  time (logs/launch-times.json, written after each good start), or a guess the first time.
It never goes down, and it shows 100 only when the game (or a world-only session) is running.
File operations publish their own measured progress. Only the UI thread draws the current reading."""
import json
import math
import os
import threading
import time

# (how a line of the launcher starts, the percent the start has reached when it is said, seconds the step that follows
# usually takes on a first guess)
STAGES = [
    ("Cleaning up old processes", 1, 45),      # then: era game files, the database service
    ("Database", 25, 20),                      # "Database started." / "Database: ..." (an update of it can take a minute)
    ("Applying your rates", 35, 30),
    ("Starting xi_connect", 48, 16),           # the servers, three seconds apart
    ("Loading the world", 55, 90),             # the map server reads every area
    ("The world is ready", 93, 4),
    ("Starting the game through", 96, 3),
    ("Game is running", 100, 0),
]
LAST = len(STAGES) - 1


class LaunchPercent:
    def __init__(self, path=None, clock=time.time):
        self.path, self.clock = path, clock
        self.active, self.stage, self.since, self.shown = False, -1, 0.0, 0
        self.took = {}                               # this start: {stage index: seconds}
        self.usual = self._read()                    # the last good start: {stage index: seconds}

    def _read(self):
        try:
            with open(self.path, encoding="utf-8") as handle:
                data = json.load(handle).get("seconds", {})
            return {int(k): float(v) for k, v in data.items() if 0 <= int(k) < LAST and 0 < float(v) < 3600}
        except (OSError, ValueError, TypeError, AttributeError):
            return {}

    def start(self):
        self.active, self.stage, self.since, self.shown, self.took = True, -1, self.clock(), 0, {}

    def stop(self):
        self.active = False

    def note(self, line):
        """One line the launcher said. Moves on to the step it names (never back)."""
        text = str(line)
        if text.startswith(("Servers stopped", "Stopping", "Game closed.")):
            self.active = False
            self.shown = 0
            return
        if not self.active:
            return
        if text.startswith("The world is running without the game"):
            text = STAGES[LAST][0]
        elif text == "Starting the game...":
            text = STAGES[LAST - 1][0]
        for index in range(LAST, self.stage, -1):
            if text.startswith(STAGES[index][0]):
                now = self.clock()
                if self.stage >= 0:
                    self.took[self.stage] = now - self.since
                self.stage, self.since = index, now
                if index == LAST:
                    self.shown = 100
                    self.active = False
                    self._write()
                return

    def percent(self):
        """The number to show now (1-100), or None when no start is running."""
        if not self.active:
            return 100 if self.shown == 100 else None
        if self.stage < 0:
            value = 1.0
        else:
            mark, guess = STAGES[self.stage][1], STAGES[self.stage][2]
            top = STAGES[self.stage + 1][1] - 1
            usual = max(1.0, self.usual.get(self.stage, guess))
            # reaches about nine tenths of the way at the usual time, then slows down for good
            value = mark + (top - mark) * (1 - math.exp(-2.3 * (self.clock() - self.since) / usual))
        self.shown = max(self.shown, min(99, int(value)), 1)
        return self.shown

    def text(self, line):
        """The status line with the number in front ("37%  Applying your rates..."), or the line as it is."""
        if not self.active:                          # nothing in front once the game runs (or the start ended)
            return str(line)
        return f"{self.percent()}%  {line}"

    def _write(self):
        if not self.path or not self.took:
            return
        try:
            known = dict(self.usual)
            known.update(self.took)
            with open(self.path, "w", encoding="utf-8") as handle:
                json.dump({"seconds": {str(k): round(v, 1) for k, v in sorted(known.items())}}, handle)
        except OSError:
            pass


def update_fraction(checked, downloaded, download_total, written, write_total):
    """The game files update as one number from 0 to 1: the check is the first tenth, then the downloads and the files
    put in place share the rest by their size."""
    total = (download_total or 0) + (write_total or 0)
    work = 1.0 if total <= 0 else min(1.0, ((downloaded or 0) + (written or 0)) / total)
    return 0.1 * max(0.0, min(1.0, checked)) + 0.9 * (work if checked >= 1 else 0.0)


class FileProgress:
    """One operation. The download watcher and the install worker can report at the same time."""

    def __init__(self, label, clock=time.perf_counter):
        self.label, self.clock = label, clock
        self.number, self.finished = 1, None
        self.lock = threading.Lock()

    def report(self, fraction, label=None):
        with self.lock:
            if self.finished is None:
                self.number = max(self.number, min(99, int(100 * fraction)))
                if label:
                    self.label = label

    def finish(self, success):
        with self.lock:
            self.finished = self.clock()
            self.number = 100 if success else None
            if self.label == "Finishing update" and success:
                self.label = "Update complete"

    def reading(self):
        with self.lock:
            if self.finished is not None and self.clock() - self.finished >= 4:
                return None
            return (self.label, self.number) if self.number else None

    def release(self, name, index, count):
        """Each selected package gets a slot. Reserve its last tenth for verification and installation."""
        def report(received, total):
            if received is None:
                self.report((index + 0.9) / count, "Installing " + name)
            elif total:
                self.report((index + 0.9 * min(1, received / total)) / count, name.title() + " update")

        self.report(index / count, name.title() + " update")
        return report


def file_reading(app):
    jobs = [getattr(app, attr, None) for attr in ("file_progress", "release_progress")]
    # A new job takes precedence over a previous completion glow.
    for job in jobs:
        if job and job.finished is None:
            return job.reading()
    latest = max((job for job in jobs if job), key=lambda job: job.finished or 0, default=None)
    return latest.reading() if latest else None


def reading(app):
    """The Home crystal is empty at rest. A stopped launch can still remember its last 100%."""
    if app.running:
        start = getattr(app, "launch_pct", None)
        if start is None or getattr(app, "stop_requested", False):
            return None
        number = start.percent()
        if number is None:
            return None
        label = "World ready" if number == 100 else "Starting game" if number >= 96 else "Loading world"
        return label, number
    return file_reading(app)
