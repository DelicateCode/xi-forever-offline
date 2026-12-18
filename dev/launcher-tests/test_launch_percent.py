"""The 1-100% in front of the launcher's status line while PLAY starts the world (launcher_percent, 2026-12-17).
python dev/launcher-tests/test_launch_percent.py"""
import os
import sys
import tempfile
import unittest

KIT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, KIT)
import launcher_percent as P  # noqa: E402

LINES = ["Cleaning up old processes...", "Database started.", "Applying your rates...", "Starting xi_connect...",
         "Starting xi_world...", "Loading the world (this can take a minute or two)...", "The world is ready (77 seconds).",
         "Applied your graphics settings.", "Starting the game through Ashita...",
         "Game is running. Closing it will stop the servers."]


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


class Percent(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.path = os.path.join(tempfile.mkdtemp(), "launch-times.json")
        self.p = P.LaunchPercent(self.path, self.clock)

    def test_idle_shows_nothing(self):
        self.assertIsNone(self.p.percent())
        self.assertEqual(self.p.text("Ready when you are."), "Ready when you are.")

    def test_never_down_never_100_before_the_game(self):
        self.p.start()
        seen = [self.p.percent()]
        for line in LINES[:-1]:
            self.p.note(line)
            for _ in range(40):                       # 10 minutes in each step: far longer than usual
                self.clock.now += 15
                seen.append(self.p.percent())
        self.assertEqual(seen, sorted(seen))
        self.assertGreaterEqual(seen[0], 1)
        self.assertLessEqual(max(seen), 99)
        self.p.note(LINES[-1])
        self.assertEqual(self.p.percent(), 100)
        self.assertEqual(self.p.text("Game is running."), "Game is running.")   # no number once the game runs

    def test_a_start_that_is_called_off(self):
        self.p.start()
        self.p.note(LINES[0])
        self.assertTrue(self.p.text("x").endswith("%  x"))
        self.p.note("Servers stopped.")
        self.assertEqual(self.p.text("Servers stopped."), "Servers stopped.")

    def test_a_step_is_never_passed_before_it_happens(self):
        self.p.start()
        self.p.note(LINES[0])
        self.clock.now += 3600
        self.assertLess(self.p.percent(), 25)         # "Database" is the 25 mark
        self.p.note("Loading the world (this can take a minute or two)...")
        self.assertGreaterEqual(self.p.percent(), 55)
        self.clock.now += 3600
        self.assertLess(self.p.percent(), 93)

    def test_keeps_moving_within_a_step(self):
        self.p.start()
        self.p.note("Loading the world (this can take a minute or two)...")
        first = self.p.percent()
        self.clock.now += 30
        self.assertGreater(self.p.percent(), first)

    def test_remembers_how_long_this_pc_takes(self):
        self.p.start()
        for line in LINES:
            self.p.note(line)
            self.clock.now += 200                     # a slow PC: every step takes 200 seconds
        again = P.LaunchPercent(self.path, self.clock)
        self.assertEqual(again.usual.get(4), 200.0)   # "Loading the world"
        fresh = P.LaunchPercent(None, self.clock)
        for p in (again, fresh):
            p.start()
            p.note("Loading the world (this can take a minute or two)...")
        self.clock.now += 60
        self.assertLess(again.percent(), fresh.percent())   # the slow PC's number climbs more slowly

    def test_a_broken_times_file_is_ignored(self):
        with open(self.path, "w") as handle:
            handle.write("{not json")
        self.assertEqual(P.LaunchPercent(self.path, self.clock).usual, {})

    def test_update_fraction(self):
        self.assertEqual(P.update_fraction(0, 0, 100, 0, 100), 0)
        self.assertAlmostEqual(P.update_fraction(0.5, 0, 100, 0, 100), 0.05)
        self.assertAlmostEqual(P.update_fraction(1, 100, 100, 0, 100), 0.55)
        self.assertAlmostEqual(P.update_fraction(1, 100, 100, 100, 100), 1.0)
        self.assertAlmostEqual(P.update_fraction(1, 0, 0, 0, 0), 1.0)


if __name__ == "__main__":
    unittest.main()
