"""In CI, exercise the actual packaged launcher and setup pages without starting setup."""
from pathlib import Path
import runpy
import sys


def main():
    if sys.platform != "darwin" or not getattr(sys, "frozen", False):
        raise SystemExit("Run with the packaged Mac launcher and --run.")
    import mariadb
    import psutil
    root = Path(sys.executable).parent
    if (root / "config.json").exists():
        raise SystemExit("Use a clean kit for this smoke test.")
    ui = runpy.run_path(str(root / "launcher_gui.pyw"))
    wizard = ui["SetupWizard"]()
    try:
        wizard.withdraw()
        for step in (0, 1, 2):
            wizard.show(step)
            wizard.update_idletasks()
            assert wizard.body.winfo_children()
        assert not wizard.done
    finally:
        wizard.destroy()
    print("Packaged Mac wizard opened. No setup or login performed.")


if __name__ == "__main__":
    main()
