"""Offline Valkurm Journey checks. No Tk window, server, or player config."""
import ast
from pathlib import Path
import shutil
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from PIL import Image


KIT = Path(__file__).resolve().parents[2]
LOADING = KIT / "assets" / "loading"
with patch.object(sys, "path", [str(KIT), *sys.path]), patch.dict(
    sys.modules, launcher_core=SimpleNamespace(ui_fonts=lambda: ("Arial", "Courier")),
    launcher_theme=SimpleNamespace(colours=lambda _: {}),
    launcher_presets=SimpleNamespace(CARDS=[]), launcher_settings=SimpleNamespace(),
):
    import launcher_percent as pct
    import launcher_widgets as w
    import launcher_pages as pages


class ValkurmBomber(unittest.TestCase):
    def test_runner_is_only_for_valkurm(self):
        route = w.Journey(LOADING, "valkurm")
        self.assertIsInstance(route.bomber, Image.Image)
        self.assertEqual(route.bomber.size, (1800, 1050))
        self.assertEqual(len(route.poses), 8)
        for i, pose in enumerate(route.poses):
            cell = route.bomber.crop((150*i, 0, 150*i+150, 150))
            self.assertEqual(pose.size, (150, 150))
            self.assertEqual(pose.tobytes(), cell.tobytes())
        self.assertEqual(len({p.tobytes() for p in route.poses}), 8)
        other = w.Journey(LOADING, "default")
        self.assertIsNone(other.bomber)
        self.assertEqual(len(other.poses), 13)

    def test_no_gate_or_early_burst_and_last_frame_holds(self):
        route = w.Journey(LOADING, "valkurm")
        route.gates = ()  # Any attempt to draw the shared gate will fail.
        ticks = (0, 7, 23, 5000)
        running = [route.render(99, t).tobytes() for t in ticks]
        self.assertNotEqual(running[0], running[1])
        self.assertEqual(route.render(100, 23).tobytes(), route.render(100, 5000).tobytes())
        # Mark each overlay in memory. Neither the artwork nor a particular palette
        # determines which cell counts as an explosion frame.
        for i in range(24):
            route.bomber.putpixel((450*(i % 4)+225, 150*(1+i//4)+75), (251, i, 249, 255))
        self.assertEqual(running, [route.render(99, t).tobytes() for t in ticks])
        for tick in (*range(24), 24, 5000):
            with self.subTest(tick=tick):
                self.assertEqual(route.render(100, tick).getpixel((225, 75)), (251, min(tick, 23), 249))

    def test_optional_sheet_falls_back_to_the_courier(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "journey").mkdir()
            for name in ("valkurm.png", "courier.png"):
                shutil.copyfile(LOADING / "journey" / name, root / "journey" / name)
            sheet = root / "valkurm-bomber.png"
            for case in ("missing", "wrong size", "unreadable"):
                with self.subTest(case=case):
                    if case == "wrong size":
                        Image.new("RGBA", (12, 12)).save(sheet)
                    elif case == "unreadable":
                        sheet.write_bytes(b"broken")
                    route = w.Journey(root, "valkurm")
                    self.assertIsNone(route.bomber)
                    self.assertEqual(len(route.poses), 13)
                    self.assertEqual(route.render(100, 0).size, (450, 150))

    def test_actual_start_world_message_reaches_100(self):
        tree = ast.parse((KIT / "launcher_gui.pyw").read_text(encoding="utf-8-sig"))
        start = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "run_world_only")
        ready = next(n.value for n in start.body if isinstance(n, ast.Assign)
                     and any(isinstance(t, ast.Name) and t.id == "ready" for t in n.targets))
        launch = pct.LaunchPercent()
        launch.start()
        launch.note(ast.literal_eval(ready))
        self.assertEqual(launch.percent(), 100)

    def test_waiting_world_keeps_the_burst_visible_then_hides_it(self):
        scene = Mock(spec=w.SceneLoader, journey=w.Journey(LOADING, "valkurm"),
                     active=True, done=True, percent=100, ARRIVAL_END=w.SceneLoader.ARRIVAL_END)
        app = Mock(progress=scene, running=True, world_waiting=True, stop_requested=False)
        page = Mock(app=app, running_shown=(True, True), busy_shown=False, ticks=1, tucked=False)
        page.show_progress.return_value = False
        for tick in range(24):
            scene.index = tick
            pages.PlayPage.tick(page)
            self.assertEqual(page.busy_shown, tick < 23, tick)
        scene.pack.assert_called_once()
        scene.pack_forget.assert_called_once()


if __name__ == "__main__":
    unittest.main()
