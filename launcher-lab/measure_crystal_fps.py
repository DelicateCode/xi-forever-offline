"""LAB launcher: how smoothly the crystal WORLD and RULES pages draw. A real window (off the screen) opens each page for a
few seconds; every frame is timed: how many frames a second really happen, how long each frame's work takes, and which
part of the work costs what. Nothing is written to config.json, nothing is started.
Run with the kit's build Python:   build\\venv\\Scripts\\python.exe launcher-lab\\measure_crystal_fps.py"""
import cProfile
import importlib.machinery
import importlib.util
import io
import os
import pstats
import sys
import time
from tkinter import messagebox

LAB = os.path.dirname(os.path.abspath(__file__))
loader = importlib.machinery.SourceFileLoader("launcher_gui_lab", os.path.join(LAB, "launcher_gui.pyw"))
spec = importlib.util.spec_from_loader("launcher_gui_lab", loader)
gui = importlib.util.module_from_spec(spec)
sys.modules["launcher_gui_lab"] = gui
loader.exec_module(gui)
import launcher_theme as theme  # noqa: E402
import launcher_crystal as cr  # noqa: E402

for name in ("askyesno", "askokcancel", "askyesnocancel", "showinfo", "showwarning", "showerror"):
    setattr(messagebox, name, lambda *a, **k: None)
theme.save_all = lambda changes: None
theme.PLAYER.play = lambda *a, **k: False

app = gui.App()
app.geometry("+20000+20000")
end = time.time() + 1.0
while time.time() < end:
    app.update()
times, stamps = [], []
usual = cr.CrystalPage.frame


def timed(self, now):
    start = time.perf_counter()
    usual(self, now)
    times.append(time.perf_counter() - start)
    stamps.append(start)


cr.CrystalPage.frame = timed
profile = cProfile.Profile()


def run(page_name, category, seconds=4.0, profiled=False):
    app.go(page_name)
    page = app.world_page if page_name == "World" else app.rules_page
    page.pick(category)
    t = time.time() + 0.8
    while time.time() < t:
        app.update()
    times.clear()
    stamps.clear()
    if profiled:
        profile.enable()
    t = time.time() + seconds
    while time.time() < t:
        app.update()
        time.sleep(0.001)
    if profiled:
        profile.disable()
    gaps = [b - a for a, b in zip(stamps, stamps[1:])]
    fps = len(stamps) / seconds
    work = sorted(times)
    print(f"{page_name:5} / {page.categories[category][0]:18} {fps:5.1f} frames a second | work per frame: "
          f"median {1000 * work[len(work) // 2]:.1f} ms, slowest {1000 * work[-1]:.1f} ms | gap between frames: "
          f"median {1000 * sorted(gaps)[len(gaps) // 2]:.1f} ms | animations: {len(page.anim)}")


print(f"target: {cr.FPS} frames a second")
run("World", 0, profiled=True)
run("World", 1, profiled=True)
run("World", 2)
run("Rules", 0)
run("Rules", 2, profiled=True)
out = io.StringIO()
pstats.Stats(profile, stream=out).sort_stats("tottime").print_stats(14)
print("\nwhere the time goes (all the frames above, own time):")
print("\n".join(line for line in out.getvalue().splitlines()[6:]))
app.theme_rebuild = None
app.destroy()
