"""StinkShell for the !ps2 menu in a world without the launcher window (launcher_world.py, The Hub). No network, no game."""
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest

KIT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(KIT))
import launcher_world as wd


class Map:
    code = None

    def poll(self):
        return self.code

    def terminate(self):
        self.code = 0

    def wait(self, timeout=None):
        return self.code


class WorldChat(unittest.TestCase):
    def world(self, menu=True):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        server = Path(folder.name, "server")
        late = server / "modules/custom/late"
        late.mkdir(parents=True)
        if menu:
            (late / "ps2_menu.lua").write_text("")
        world = wd.World.__new__(wd.World)
        world.lines = []
        world.__dict__.update(kit=folder.name, logs=folder.name, cfg={"server_dir": str(server)}, rates={}, helpers={}, logfiles=[],
                              procs={"xi_map": Map()}, host=None, ps2_chat=None, state="running", log=world.lines.append,
                              clock=time.time, sleep=lambda s: None, cloud_chat=lambda: False, write_status=lambda: None,
                              script=lambda *a, **k: None, stop_database=lambda *a: None, release_lock=lambda: None)
        self.addCleanup(world.stop, 0)
        return world, server / "ps2chat/ready.txt"

    def wait(self, true):
        end = time.time() + 5
        while time.time() < end and not true():
            time.sleep(0.05)
        return true()

    def test_it_runs_with_the_world_and_ends_with_it(self):
        world, ready = self.world()
        world.start_helpers()
        self.assertTrue(self.wait(ready.exists), world.lines)
        self.assertEqual(list(ready.parent.glob("keys/*")), [])
        world.stop(grace=0)
        self.assertFalse(ready.exists())
        self.assertEqual((world.state, world.ps2_chat), ("stopped", None))

    def test_a_server_without_the_menu_starts_nothing(self):
        world, ready = self.world(menu=False)
        world.start_helpers()
        self.assertIsNone(world.ps2_chat)
        self.assertFalse(ready.parent.exists())

    def test_a_problem_never_stops_the_world(self):
        world, _ready = self.world()
        world.cfg = {}
        world.start_helpers()
        self.assertEqual(world.state, "running")
        self.assertTrue(any("did not start" in line for line in world.lines))


if __name__ == "__main__":
    unittest.main()
