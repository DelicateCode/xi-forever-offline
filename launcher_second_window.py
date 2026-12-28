"""The second (dualbox) window's size and mode, on OPTIONS > Graphics. (2026-12-03, Hasuko: "dualbox resolution")

The second window has a boot file of its own (config.json "ashita_boot2", made by setup_dualbox.py: 1280 x 720,
windowed). Until now its size could only be changed with "python setup_dualbox.py window 1600 900", and a player's PC
has no Python. The row below the Graphics page shows what that boot file says and writes a change straight into it:
only the screen size, the menu size and the window mode ([ffxi.registry] 0001, 0002, 0037, 0038, 0034); every other
line of the file stays as it was, and the main window's boot file is never touched. A change is used the next time
the second window starts. The file as it was before the first change is kept once as <file>.before-graphics.

Nothing is stored anywhere else: the boot file is the setting. A new install keeps what setup made (1280 x 720,
windowed) until the player changes it here.
"""
import os
import re
import shutil

KEYS = ("screen_w", "screen_h", "menu_w", "menu_h", "window_mode")
NOT_SET_UP = "Not set up yet. Press PLAY, then SYSTEM > Logs > 'Second window (dualbox)': it offers to set the second window up. Then its size can be changed here."
HINT = "Saved as you change it. Used the next time the second window starts."


# ---------- the boot file ----------
def boot_name(cfg):
    """The second boot file's name: config.json's, else the name setup_dualbox.py gives it (xiforever2.ini)."""
    if cfg.get("ashita_boot2"):
        return cfg["ashita_boot2"]
    root, ext = os.path.splitext(cfg.get("ashita_boot") or "xiforever.ini")
    return f"{root}2{ext or '.ini'}"


def boot_path(ashita, cfg):
    """Where the second boot file is, or "" while the second window is not set up."""
    ashita = ashita or cfg.get("ashita_dir") or ""
    path = os.path.join(ashita, "config", "boot", boot_name(cfg)) if ashita else ""
    return path if path and os.path.isfile(path) else ""


def read(path, core):
    """{screen_w, screen_h, menu_w, menu_h, window_mode} as the boot file says them."""
    values = core.read_boot_graphics(path)
    return {key: values[key] for key in KEYS}


def parse(core, screen_w, screen_h, menu_w, menu_h, mode):
    """What was typed, as numbers inside the game's limits. mode: the window mode's number or its name on the page.
    Raises ValueError when a size is not a whole number or the mode is not one of the three."""
    if not isinstance(mode, int):
        found = [number for number, text in core.WINDOW_MODES.items() if text == mode]
        if not found:
            raise ValueError("window mode")
        mode = found[0]
    if mode not in core.WINDOW_MODES:
        raise ValueError("window mode")
    typed = {"screen_w": screen_w, "screen_h": screen_h, "menu_w": menu_w, "menu_h": menu_h}
    values = dict(core.GRAPHICS_DEFAULTS)
    for key, text in typed.items():
        values[key] = int(str(text).strip())          # ValueError for "", "abc", "12.5"
    values["window_mode"] = mode
    clean = core.clean_graphics(values)
    return {key: clean[key] for key in KEYS}


def write(path, wanted, core):
    """Puts the five values into the second boot file's [ffxi.registry]. Only those lines change (a missing one is
    added at the end of the section), and a borderless window starts at the screen's corner as on the main window.
    True when the file was changed; a file that already says all of it is not written again."""
    with open(path, "r", encoding="utf-8-sig", newline="") as f:       # newline="" keeps the file's own line endings
        text = f.read()
    newline = "\r\n" if "\r\n" in text else "\n"
    lines = text.splitlines()
    start, end = core._section_bounds(lines)
    if start is None:
        raise RuntimeError("The second window's boot file has no [ffxi.registry] section.")
    before = list(lines)
    pending = {core.GRAPHICS_KEYS[key][0]: int(wanted[key]) for key in KEYS}
    # An older profile can repeat a setting. Keep both first- and last-value readers in sync.
    selected = pending.copy()
    for i in core._registry_lines(lines):
        m = re.match(r"^(\s*)(\d{4})(\s*=\s*)(-?\d+)(.*)$", lines[i])
        if m and m.group(2) in selected:
            if i < end:
                pending.pop(m.group(2), None)
            lines[i] = f"{m.group(1)}{m.group(2)}{m.group(3)}{selected[m.group(2)]}{m.group(5)}"
    insert_at = end
    while insert_at > start + 1 and not lines[insert_at - 1].strip():
        insert_at -= 1                                 # blank lines before the next section stay where they were
    for key in sorted(pending):
        lines.insert(insert_at, f"{key} = {pending[key]}")
        insert_at += 1
    lines = core._borderless_startpos(lines, int(wanted["window_mode"]) == 3)
    if lines == before:
        return False
    backup = path + ".before-graphics"
    if not os.path.exists(backup):
        shutil.copy2(path, backup)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(newline.join(lines) + newline)
    return True


def saved_text(values, core):
    """The line under the row after a change."""
    text = f"Saved: {values['screen_w']} x {values['screen_h']}, {core.WINDOW_MODES[values['window_mode']].lower()}."
    warning = core.aspect_warning(values)
    return text + (" " + warning if warning else "")


def before_start(app):
    """Called by App.start_second: a size still being typed is saved before the window opens."""
    row = getattr(getattr(app, "graphics_tab", None), "second_row", None)
    if row is not None:
        row.save()


# ---------- the row on the Graphics page ----------
def make_row(parent, core, look):
    """The row itself (tkinter is only needed here). look: {"bg", "fg", "dim", "panel", "font"} of the page."""
    import tkinter as tk
    from tkinter import ttk

    bg, fg, dim, panel, font = look["bg"], look["fg"], look["dim"], look["panel"], look["font"]

    class Row(tk.Frame):
        def __init__(self):
            super().__init__(parent, bg=bg)
            self.core = core
            self.path = ""
            self.v = {key: tk.StringVar(value="") for key in KEYS[:4]}
            self.window = tk.StringVar(value="")
            self.status = tk.StringVar(value="")
            tk.Frame(self, bg=panel, height=1).pack(fill="x", pady=(0, 6))
            head = tk.Frame(self, bg=bg)
            head.pack(fill="x")
            tk.Label(head, text="Second window (dualbox)", bg=bg, fg=fg, font=(font, 10, "bold")).pack(side="left")
            tk.Label(head, text=HINT, bg=bg, fg=dim, font=(font, 9)).pack(side="left", padx=(10, 0))
            line = tk.Frame(self, bg=bg)
            line.pack(fill="x", pady=(4, 0))
            self.controls = []

            def text(words, pad):
                tk.Label(line, text=words, bg=bg, fg=fg).pack(side="left", padx=pad)

            def number(key):
                lo, hi = core.GRAPHICS_KEYS[key][2], core.GRAPHICS_KEYS[key][3]
                box = ttk.Spinbox(line, from_=lo, to=hi, increment=64, textvariable=self.v[key], width=7, command=self.save)
                box.pack(side="left", padx=4)
                box.bind("<FocusOut>", lambda _e: self.save())
                box.bind("<Return>", lambda _e: self.save())
                self.controls.append((box, "normal"))

            text("Window", (0, 4))
            self.mode_box = ttk.Combobox(line, values=list(core.WINDOW_MODES.values()), textvariable=self.window,
                                         state="readonly", width=16)
            self.mode_box.pack(side="left", padx=4)
            self.mode_box.bind("<<ComboboxSelected>>", lambda _e: self.save())
            self.controls.append((self.mode_box, "readonly"))
            text("Screen", (14, 0))
            number("screen_w")
            number("screen_h")
            text("Menu", (14, 0))
            number("menu_w")
            number("menu_h")
            self.match_btn = tk.Button(line, text="Match screen", command=self.match_menu, bg=panel, fg=fg, relief="flat", padx=6)
            self.match_btn.pack(side="left", padx=(8, 0))
            self.controls.append((self.match_btn, "normal"))
            self.status_label = tk.Label(self, textvariable=self.status, bg=bg, fg=dim, font=(font, 9), wraplength=900,
                                         justify="left")
            self.status_label.pack(anchor="w", pady=(4, 0))
            parent.bind("<Map>", self.on_shown, add="+")       # the page is shown again: what the file says now
            parent.bind("<Unmap>", self.on_hidden, add="+")    # leaving the page: a size still being typed is saved
            self.load()

        def app_values(self):
            app = self.winfo_toplevel()
            return getattr(app, "ashita", "") or "", getattr(app, "cfg", None) or {}

        def on_shown(self, event):
            if event.widget is parent:
                self.load()

        def on_hidden(self, event):
            if event.widget is parent:
                self.save()

        def load(self):
            """Shows what the second boot file says, or that the second window is not set up yet."""
            ashita, cfg = self.app_values()
            self.path = boot_path(ashita, cfg)
            for control, on in self.controls:
                control.configure(state=on if self.path else "disabled")
            if not self.path:
                self.status.set(NOT_SET_UP)
                return
            values = read(self.path, core)
            for key in KEYS[:4]:
                self.v[key].set(str(values[key]))
            self.window.set(core.WINDOW_MODES[values["window_mode"]])
            if self.status.get() == NOT_SET_UP:
                self.status.set("")

        def match_menu(self):
            self.v["menu_w"].set(self.v["screen_w"].get())
            self.v["menu_h"].set(self.v["screen_h"].get())
            self.save()

        def save(self):
            """Writes what the row shows into the second boot file. True when the file was changed."""
            if not self.path or not os.path.isfile(self.path):
                return False
            try:
                wanted = parse(core, self.v["screen_w"].get(), self.v["screen_h"].get(), self.v["menu_w"].get(),
                               self.v["menu_h"].get(), self.window.get())
            except ValueError:
                self.status.set("Use whole numbers for the sizes (for example 1600 and 900).")
                self.status_label.configure(fg="#e0a030")
                return False
            try:
                changed = write(self.path, wanted, core)
            except (OSError, RuntimeError) as problem:
                self.status.set(f"Could not save the second window's size: {problem}")
                self.status_label.configure(fg="#e0a030")
                return False
            for key in KEYS[:4]:                       # a number outside the game's limits shows as what was saved
                if self.v[key].get().strip() != str(wanted[key]):
                    self.v[key].set(str(wanted[key]))
            warning = core.aspect_warning(wanted)
            if changed or warning or self.status_label.cget("fg") == "#e0a030":
                self.status.set(saved_text(wanted, core) if changed else warning)
                self.status_label.configure(fg="#e0a030" if warning else dim)
            return changed

    return Row()
