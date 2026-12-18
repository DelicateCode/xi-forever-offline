"""Offline checks for the Play row. No launcher, network, game or player settings."""
from pathlib import Path
import sys
import tkinter as tk
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from PIL import Image, ImageChops, ImageTk

KIT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KIT))
theme = SimpleNamespace(worn=lambda: "starlight", colours=lambda _: {})
with patch.dict(sys.modules, launcher_theme=theme):
    import launcher_pages as pages
    import launcher_widgets as widgets


THEMES = ("default", "starlight", "chronicle", "plume", "vows", "8bit", "vaporwave",
          "vsr_original", "vsr_after_dark", "vsr_remix", "vsr_underground")


class JourneyArt(unittest.TestCase):
    def test_four_legs_and_arrival(self):
        self.assertEqual([widgets.Journey.stage(p) for p in (0, 1, 24, 25, 49, 50, 74, 75, 99, 100)],
                         [0, 0, 0, 1, 1, 2, 2, 3, 3, 4])

    def test_themes_are_distinct_and_layers_show_through(self):
        seen = set()
        for key in THEMES:
            with self.subTest(key=key):
                j = widgets.Journey(KIT / "assets" / "loading", key)
                self.assertEqual(j.border.getpixel((225,75))[3], 0)
                self.assertEqual(len({im.tobytes() for im in j.poses}), 13)
                self.assertEqual(len({im.tobytes() for im in j.names}), 5)
                frame = j.render(1, 0)
                self.assertEqual((frame.size, frame.mode), ((450, 150), "RGB"))
                self.assertGreater(len(frame.getcolors(450*150)), 100)
                seen.add(frame.tobytes())
                self.assertNotEqual(frame.tobytes(), j.render(1, 1).tobytes())
                self.assertEqual(frame.tobytes(), j.render(1, 0).tobytes())
        self.assertEqual(len(seen), len(THEMES))

    def test_long_wait_keeps_gate_closed_until_arrival(self):
        j = widgets.Journey(KIT / "assets" / "loading", "starlight")
        middle = (384, 96, 406, 120)
        for percent, tick, gate in [(99, 0, 0), (99, 5000, 0), (100, 0, 1), (100, 23, 1)]:
            frame = j.render(percent, tick)
            expected = j.gates[gate].crop((39,91,61,115)).convert("RGB")
            self.assertIsNone(ImageChops.difference(frame.crop(middle), expected).getbbox())


class MockJourney:
    SIZE = (450, 150)

    def render(self, percent, tick):
        return Image.new("RGB", self.SIZE, (percent, tick % 256, 0))


class JourneyWidget(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.scene = widgets.SceneLoader(self.root, MockJourney())
        self.scene.winfo_ismapped = Mock(return_value=True)

    def test_arrival_stops_at_last_frame_and_resets(self):
        s = self.scene
        s.start(14)
        first = s.job
        self.assertIsNotNone(first)
        s.start(14)
        self.assertEqual(s.job, first)
        s.set_progress(99)
        self.assertFalse(s.done)
        s.success()
        self.assertEqual((s.percent, s.index), (100, 0))
        for tick in range(1, 24):
            self.assertIsNotNone(s.job)
            s.after_cancel(s.job)       # step the clock without waiting 60 ms
            s._tick()
            s.success()
            self.assertEqual(s.index, tick)
        self.assertIsNone(s.job)
        s.stop()
        self.assertEqual((s.percent, s.index, s.job, s.done), (1, 0, None, False))

    def test_pause_resume_destroy(self):
        s = self.scene
        s.winfo_id()                 # create the withdrawn widget before generating events
        s.winfo_ismapped.return_value = False
        s.start()
        self.assertIsNone(s.job)
        s.winfo_ismapped.return_value = True
        s.event_generate("<Map>")
        self.assertIsNotNone(s.job)
        s.event_generate("<Unmap>")
        self.assertIsNone(s.job)
        s.event_generate("<Map>")
        job = s.job
        self.assertIsNotNone(job)
        s.destroy()
        self.assertNotIn(job, self.root.tk.call("after", "info"))

    def test_only_the_world_meter_drives_the_journey(self):
        s = self.scene
        s.start()
        page = Mock(app=SimpleNamespace(progress=s), tucked=True)
        page.meter.master.winfo_width.return_value = 1060
        page.buttons.winfo_reqwidth.return_value = 290
        page.strip.winfo_width.return_value = 450
        with patch.object(pages.launcher_percent, "reading") as reading:
            reading.return_value = ("Game check", 80)
            self.assertTrue(pages.PlayPage.show_progress(page, False, True))
            reading.return_value = ("Game check", 100)
            pages.PlayPage.show_progress(page, False, True)
            self.assertEqual(s.percent, 1)
            for value in (25, 50, 75, 99, 100):
                reading.return_value = ("Loading world", value)
                pages.PlayPage.show_progress(page, True, True)
                self.assertEqual(s.percent, value)
                self.assertEqual(s.done, value == 100)

    def test_fit_reuses_one_photo_per_width(self):
        s = self.scene
        s.start()
        for width in (450, 390, 255, 900):
            s.fit(width)
            photo = s.photo
            self.assertEqual(photo.width(), min(width, 450))
            self.assertEqual(photo.height(), photo.width() // 3)
            s.set_progress(s.percent + 1)
            self.assertIs(s.photo, photo)

    def test_real_themes_and_hidden_resizing(self):
        with patch.object(widgets.core, "KIT_DIR", str(KIT)), patch.dict(sys.modules, launcher_theme=theme):
            for key in THEMES:
                with self.subTest(key=key), patch.object(theme, "worn", return_value="" if key == "default" else key):
                    scene = widgets.CrystalLoader(self.root)
                    self.assertIsInstance(scene, widgets.SceneLoader)
                    self.assertIsInstance(scene.journey, widgets.Journey)
                    self.assertEqual(scene.natural_width, 450)
                    scene.start()
                    for percent, room in ((1, 600), (25, 450), (50, 350), (75, 250), (99, 450), (100, 450)):
                        scene.set_progress(percent)
                        scene.fit(room)
                        self.assertEqual(scene.photo.width(), min(450, room))
                    actual = ImageTk.getimage(scene.photo).convert("RGB")
                    self.assertIsNone(ImageChops.difference(actual, scene.journey.render(100, 0)).getbbox())
                    scene.destroy()

    def test_theme_falls_back_to_legacy_gif_then_crystals(self):
        with patch.dict(sys.modules, launcher_theme=theme), patch.object(widgets, "Journey", create=True) as loader:
            loader.side_effect = OSError("missing art")
            s = widgets.CrystalLoader(self.root)
            self.assertIsInstance(s, widgets.SceneLoader)
            self.assertIsNone(s.journey)
            s.fit(300)
            s.start()
            s.set_progress(80)
            s.success()
            self.assertEqual(s.index, s.finished)
            s.stop()
            self.assertEqual(s.index, 0)
            with patch.object(widgets.core, "KIT_DIR", "no-art-here"):
                self.assertIsInstance(widgets.CrystalLoader(self.root), (widgets.CrystalLoader, widgets._WaveLoader))


if __name__ == "__main__":
    unittest.main()
