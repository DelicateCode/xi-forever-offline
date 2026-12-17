"""The Squad tab's "Alliance plans" window (2026-12-13, alliances step A6).

The saved alliance plans of one character: look at them, change them, delete them, and share them. A plan can be
imported from a share code (pasted from Discord) or a file, and exported as a share code or a file; a shared plan has
no line-up, its roles name places and every place says the job it needs. The files, the formats and the rules are in
launcher_plans.py; this file is only the window.

    launcher_plans_gui.open_dialog(squad_tab, theme, server_dir, charid, "Hurami")

theme: the launcher's colours and fonts (BG, PANEL, PANEL2, FG, DIM, GOLD, ACCENT, UI_FONT).
The game reads the plan file again for every !squad plan command, so what is saved here is there at once (!squad plan
load <name>); the plan in use in a running game is the game's own and is never touched from here.
(2026-12-16, plans) The game stores the plan in use as it changes, in the same file: while the game runs that plan is read
only here (running: a callable that says whether the game runs). What the game keeps that this window does not show (a
member's gambits and settings per job, a tactic's pin, the camp ...) is kept as it was.
"""
import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import launcher_plans as lp

NEED_CHOICES = ["", "anyone", "any healer", "any tank"] + lp.JOBS
# (2026-12-15, the owner: kiting is left out of the first release) routes are only for a kiter: not named here while False
KITING = False


def open_dialog(tab, theme, server_dir, owner_id, owner_name="", running=None):
    return PlansDialog(tab, theme, server_dir, owner_id, owner_name, running)


class PlansDialog(tk.Toplevel):
    def __init__(self, tab, theme, server_dir, owner_id, owner_name="", running=None):
        super().__init__(tab)
        self.t = theme
        self.running = running or (lambda: False)
        self.in_use = None
        self.server_dir, self.owner_id, self.owner_name = server_dir, owner_id, owner_name
        self.entries, self.entry = [], None
        self.title("Alliance plans" + (" - " + owner_name if owner_name else ""))
        self.configure(bg=theme["BG"])
        try:
            self.geometry("900x700")
        except tk.TclError:
            pass
        self.build()
        self.reload()

    # ----- layout -----
    def button(self, parent, text, command, accent=False):
        t = self.t
        return tk.Button(parent, text=text, command=command, bg=t["ACCENT"] if accent else t["PANEL"], fg="white" if accent else t["FG"],
                         relief="flat", padx=8)

    def label(self, parent, text, dim=False, gold=False, **more):
        t = self.t
        return tk.Label(parent, text=text, bg=t["BG"], fg=t["GOLD"] if gold else (t["DIM"] if dim else t["FG"]), **more)

    def entry_box(self, parent, width):
        t = self.t
        return tk.Entry(parent, width=width, bg=t["PANEL"], fg=t["FG"], insertbackground=t["FG"], relief="flat")

    def text_box(self, parent, height):
        t = self.t
        return tk.Text(parent, height=height, width=40, bg=t["PANEL"], fg=t["FG"], insertbackground=t["FG"], relief="flat", wrap="word",
                       font=(t["UI_FONT"], 9))

    def build(self):
        t = self.t
        top = tk.Frame(self, bg=t["BG"])
        top.pack(fill="x", padx=12, pady=(12, 4))
        self.button(top, "Import a share code...", self.import_code).pack(side="left", padx=(0, 4))
        self.button(top, "Import a file...", self.import_file).pack(side="left", padx=4)
        self.button(top, "New plan", self.new_plan).pack(side="left", padx=4)
        self.button(top, "Refresh", self.reload).pack(side="left", padx=4)
        self.status = tk.Label(self, text="", bg=t["BG"], fg=t["GOLD"], wraplength=860, justify="left", font=(t["UI_FONT"], 10, "bold"))
        self.status.pack(anchor="w", padx=12, pady=(2, 4))

        body = tk.Frame(self, bg=t["BG"])
        body.pack(fill="both", expand=True, padx=12)
        left = tk.Frame(body, bg=t["BG"])
        left.pack(side="left", fill="y")
        self.listbox = tk.Listbox(left, height=14, width=24, bg=t["PANEL"], fg=t["FG"], selectbackground=t["ACCENT"], relief="flat",
                                  exportselection=False, font=(t["UI_FONT"], 10))
        self.listbox.pack()
        self.listbox.bind("<<ListboxSelect>>", lambda e: self.on_select())
        self.about = self.label(left, "", dim=True, wraplength=190, justify="left")
        self.about.pack(anchor="w", pady=6)
        for text, command in (("Copy share code", self.copy_code), ("Export a file...", self.export_file), ("Delete", self.delete_plan)):
            self.button(left, text, command).pack(fill="x", pady=2)

        right = tk.Frame(body, bg=t["BG"])
        right.pack(side="left", fill="both", expand=True, padx=(12, 0))
        row = tk.Frame(right, bg=t["BG"])
        row.pack(fill="x")
        self.label(row, "Name").pack(side="left")
        self.name_box = self.entry_box(row, 18)
        self.name_box.pack(side="left", padx=6)
        self.label(row, "Party names").pack(side="left", padx=(10, 0))
        self.party_boxes = []
        for n in (1, 2, 3):
            box = self.entry_box(row, 10)
            box.pack(side="left", padx=3)
            self.party_boxes.append(box)
        self.button(row, "Save changes", self.save_changes, accent=True).pack(side="right")

        # the places: three parties, what each place needs and who is lined up in it
        places = tk.Frame(right, bg=t["BG"])
        places.pack(fill="x", pady=(8, 2))
        self.need_boxes, self.member_labels = {}, {}
        for n in (1, 2, 3):
            col = tk.Frame(places, bg=t["BG"])
            col.pack(side="left", padx=(0, 14), anchor="n")
            self.label(col, "Party %d" % n, gold=True).pack(anchor="w")
            if n == 1:
                self.label(col, "the player", dim=True).pack(anchor="w")
            for place in range(1, lp.PARTY_ROOM[n] + 1):
                line = tk.Frame(col, bg=t["BG"])
                line.pack(anchor="w")
                # (the number is the place's own, as the roles name it: "#1.1" is the first member place of party 1)
                self.label(line, "%d" % place, dim=True, width=2).pack(side="left")
                box = ttk.Combobox(line, values=NEED_CHOICES, width=11)
                box.pack(side="left", padx=2, pady=1)
                member = self.label(line, "", dim=True, width=12, anchor="w")
                member.pack(side="left")
                self.need_boxes[(n, place)], self.member_labels[(n, place)] = box, member
        self.label(right, "What a place needs: a job (WHM), a job and support job (WHM/BLM), any healer, any tank, anyone, or nothing. "
                          "The name beside it is the member of your own line-up; a shared plan leaves the names out.",
                   dim=True, wraplength=640, justify="left").pack(anchor="w")

        # the roles: names of your members or places, in turn order
        roles = tk.Frame(right, bg=t["BG"])
        roles.pack(fill="x", pady=(8, 2))
        self.role_boxes = {}
        for i, role in enumerate(lp.SHOWN_ROLES):
            cell = tk.Frame(roles, bg=t["BG"])
            cell.grid(row=i // 2, column=i % 2, sticky="w", padx=(0, 12), pady=1)
            self.label(cell, role, width=8, anchor="w").pack(side="left")
            box = self.entry_box(cell, 34)
            box.pack(side="left")
            self.role_boxes[role] = box
        self.label(right, "Roles: members or places in turn order, with commas. A place is #2.3 (party 2, place 3).",
                   dim=True, wraplength=640, justify="left").pack(anchor="w")

        texts = tk.Frame(right, bg=t["BG"])
        texts.pack(fill="both", expand=True, pady=(8, 2))
        self.text_boxes = {}
        for i, (key, title, height) in enumerate((("tactics", "Tactics   (name: what it is for)", 4),
                                                  ("watchlists", "Watchlists   (name: skill, spell, ...)", 4),
                                                  ("macros", "Suggested macro lines", 5))):   # (fix 6: cautions are kept, not shown: nothing acts on them yet)
            cell = tk.Frame(texts, bg=t["BG"])
            cell.grid(row=i // 2, column=i % 2, sticky="nsew", padx=(0, 10), pady=2)
            self.label(cell, title, gold=True).pack(anchor="w")
            box = self.text_box(cell, height)
            box.pack(fill="both", expand=True)
            self.text_boxes[key] = box
        texts.columnconfigure(0, weight=1)
        texts.columnconfigure(1, weight=1)
        self.zones = self.label(right, "", dim=True, wraplength=640, justify="left")
        self.zones.pack(anchor="w", pady=(4, 0))
        # (2026-12-15) the plan's Defaults and what each tactic calls when it turns on: read only here (edited in the game)
        self.defaults_calls = self.label(right, "", dim=True, wraplength=640, justify="left")
        self.defaults_calls.pack(anchor="w", pady=(2, 0))
        self.tactic_calls = self.label(right, "", dim=True, wraplength=640, justify="left")
        self.tactic_calls.pack(anchor="w", pady=(2, 0))
        self.label(self, ("Marks, routes and layouts are placed in the game (!squad mark, !squad route, !squad layout) and travel with "
                          if KITING else "Marks and layouts are placed in the game (!squad mark, !squad layout) and travel with ") +
                         "the plan. Saved here, a plan is in the game at once: !squad plan load <name>.",
                   dim=True, wraplength=860, justify="left").pack(anchor="w", padx=12, pady=(4, 12))

    # ----- data -----
    def say(self, text):
        self.status.configure(text=text)

    def guard(self, action):
        """Runs one change; a problem is said, never raised into Tk."""
        try:
            return action()
        except lp.PlanError as problem:
            self.say(str(problem))
        except OSError as problem:
            self.say("That did not work: %s" % problem)
        return None

    def reload(self, select=None):
        store = self.guard(lambda: lp.read_store(self.server_dir))
        if store is None:
            return
        keep = select or (self.entry["name"] if self.entry else None)
        self.entries = lp.saved(store, self.owner_id)
        self.in_use = lp.in_use(store, self.owner_id)
        self.listbox.delete(0, "end")
        for entry in self.entries:
            self.listbox.insert("end", entry["name"] + ("   (in use)" if entry["name"] == self.in_use else "") + ("   (shared)" if entry["shared"] else ""))
        names = [e["name"] for e in self.entries]
        self.entry = None
        if self.entries:
            at = names.index(keep) if keep in names else 0
            self.listbox.selection_set(at)
            self.show(self.entries[at])
        else:
            self.show(None)
            self.say("No saved plans yet. Save one in the game (!squad plan save <name>), import one, or start with New plan.")
        if store["bad"]:
            self.say("%d plan(s) in the file could not be read and are left out (they are kept in the file as comments)." % len(store["bad"]))

    def on_select(self):
        picked = self.listbox.curselection()
        if picked:
            self.show(self.entries[picked[0]])

    def set_box(self, box, text):
        box.delete(0, "end")
        box.insert(0, text)

    def show(self, entry):
        self.entry = entry
        plan = entry["plan"] if entry else lp.empty_plan()
        self.set_box(self.name_box, entry["name"] if entry else "")
        for n, box in enumerate(self.party_boxes, start=1):
            self.set_box(box, plan["partyNames"].get(n, ""))
        for (n, place), box in self.need_boxes.items():
            slot = plan["slots"][n].get(place)
            stated = slot is not None and not (slot.get("auto") and not slot.get("job"))
            box.set(lp.need_text(slot) if stated else "")
            # (2026-12-14) the Rule Set the place names, after its member
            rs = lp.rs_text(plan, slot)
            self.member_labels[(n, place)].configure(text=(slot or {}).get("name", "") + (" [%s]" % rs if rs else ""))
        for role, box in self.role_boxes.items():
            self.set_box(box, lp.names_text(plan["roles"].get(role, [])))
        # (2026-12-15) a tactic's description is edited here; what it calls is shown below, and set in the game (the Plan view's Tactics)
        fill = {"tactics": lp.keyed_text({name: t["about"] for name, t in plan["tactics"].items()}), "watchlists": lp.keyed_text(plan["watchlists"]),
                "macros": "\n".join(plan["macros"])}
        for key, box in self.text_boxes.items():
            box.delete("1.0", "end")
            box.insert("1.0", fill[key])
        if KITING:
            zones = ["zone %d: %d marks, %d routes, %d layouts" % (z, len(v["marks"]), len(v["routes"]), len(v["layouts"]))
                     for z, v in sorted(plan["zones"].items())]
        else:
            zones = ["zone %d: %d marks, %d layouts" % (z, len(v["marks"]), len(v["layouts"])) for z, v in sorted(plan["zones"].items())]
        self.zones.configure(text="Marks: " + ("; ".join(zones) if zones else "none yet"))
        self.defaults_calls.configure(text="Defaults, how the alliance stands when no tactic is on (set in the game: Squads menu, "
                                           "Alliance tab, Plan view, Defaults):\n" + lp.defaults_text(plan))
        calls = ["%s  %s" % (name, lp.tactic_text(t)) for name, t in sorted(plan["tactics"].items()) if lp.tactic_text(t)]
        self.tactic_calls.configure(text=("What the tactics call when turned on; turning one off returns what it changed to the Defaults "
                                          "(set in the game: Squads menu, Alliance tab, Plan view, Tactics):\n" + "\n".join(calls))
                                    if calls else "")
        self.about.configure(text=lp.summary(plan) if entry else "")
        if entry and entry["name"] == self.in_use and self.running():
            self.say("%s is the plan in use in the game: read only here while the game runs (change it in the Squads menu)." % entry["name"])

    def edited(self):
        """The plan as the boxes say it: the selected plan with the boxes' values. Raises PlanError for a bad value."""
        base = self.entry["plan"] if self.entry else lp.empty_plan()
        plan, _ = lp.clean(lp.as_table(base), True)
        plan["partyNames"] = {}
        for n, box in enumerate(self.party_boxes, start=1):
            text = box.get().strip()
            if text:
                name = lp.word(text)
                if name is None:
                    raise lp.PlanError("A party name is one word of letters and digits: %s" % text)
                plan["partyNames"][n] = name
        for (n, place), box in self.need_boxes.items():
            need = lp.parse_need(box.get())
            slot = plan["slots"][n].get(place)
            if need is None and slot is None:
                continue
            if need is None:
                if slot.get("name"):
                    # (2026-12-16, plans) what the game keeps for the member there stays with it
                    plan["slots"][n][place] = dict(lp.slot_extras(slot), name=slot["name"], auto=True)
                    # (2026-12-14) the Rule Set the place names stays with it
                    if slot.get("rs") is not None:
                        plan["slots"][n][place]["rs"] = slot["rs"]
                else:
                    del plan["slots"][n][place]
            elif slot is None or lp.need_text(slot) != lp.need_text(need) or (slot.get("auto") and not slot.get("job")):
                if slot and slot.get("name"):
                    need.update(lp.slot_extras(slot))
                    need["name"] = slot["name"]
                if slot and slot.get("rs") is not None:
                    need["rs"] = slot["rs"]
                plan["slots"][n][place] = need
        # (fix 6) a role that is not shown (pullers) keeps what the plan had
        plan["roles"] = {role: names for role, names in plan["roles"].items() if role not in self.role_boxes}
        for role, box in self.role_boxes.items():
            names = lp.parse_names(box.get())
            if names:
                plan["roles"][role] = names
        # (2026-12-15) the box holds the descriptions; a tactic keeps its calls (a new one has none), the plan its Defaults
        abouts = lp.parse_keyed(self.text_boxes["tactics"].get("1.0", "end"), False, "tactic")
        plan["tactics"] = {name: dict(plan["tactics"].get(name, {}), about=about, on=list(plan["tactics"].get(name, {}).get("on", [])))
                           for name, about in abouts.items()}
        plan["watchlists"] = lp.parse_keyed(self.text_boxes["watchlists"].get("1.0", "end"), True, "watchlist")
        lines = [lp.line(text, 120) for text in self.text_boxes["macros"].get("1.0", "end").splitlines()]
        plan["macros"] = [text for text in lines if text][:lp.MAX_LIST]
        lp.sync_slots(plan)
        return plan

    # ----- actions -----
    def save_changes(self):
        def work():
            plan = self.edited()
            name = lp.word(self.name_box.get().strip())
            if name is None:
                raise lp.PlanError("Give the plan a name: one word of letters and digits.")
            old = self.entry["name"] if self.entry else None
            running = self.running()
            if running and self.in_use in (old, name):
                raise lp.PlanError(getattr(self.running, "why", None) or (lp.IN_USE % self.in_use))
            shared = bool(self.entry and self.entry["shared"] and not any(plan["lineup"].values()))
            if old and old != name:
                # (fix pass) a rename is one write: refused (General, the plan in use) before anything is written
                lp.rename(self.server_dir, self.owner_id, old, name, plan, shared=shared, running=running)
                return name
            if name != old and lp.saved(lp.read_store(self.server_dir), self.owner_id, name) is not None:
                raise lp.PlanError("There is a plan called %s already." % name)
            lp.keep(self.server_dir, self.owner_id, name, plan, shared=shared, running=running)
            return name
        name = self.guard(work)
        if name:
            self.reload(select=name)
            self.say("Saved the plan %s. In the game: !squad plan load %s" % (name, name))

    def new_plan(self):
        self.listbox.selection_clear(0, "end")
        self.show(None)
        self.say("A new plan: give it a name, fill in what you know, then Save changes.")

    def delete_plan(self):
        if not self.entry:
            return
        name = self.entry["name"]
        if not messagebox.askyesno("Alliance plans", "Delete the saved plan %s?" % name, parent=self):
            return
        if self.guard(lambda: lp.keep(self.server_dir, self.owner_id, name, None, running=self.running()) or True):
            self.entry = None
            self.reload()
            self.say("Deleted the plan %s." % name)

    def copy_code(self):
        if not self.entry:
            return
        code = self.guard(lambda: lp.encode(lp.to_share(self.entry["plan"])))
        if code:
            self.clipboard_clear()
            self.clipboard_append(code)
            self.say("The share code of %s is on the clipboard (%d characters, without your line-up). Paste it in Discord.%s" % (
                self.entry["name"], len(code), lp.uncarried_note(self.entry["plan"])))

    def export_file(self):
        if not self.entry:
            return
        path = filedialog.asksaveasfilename(parent=self, title="Export a plan", defaultextension=".txt",
                                            initialfile=self.entry["name"] + ".plan.txt", filetypes=[("Alliance plan", "*.plan.txt"), ("Text", "*.txt")])
        if path and self.guard(lambda: lp.export_file(path, self.entry["plan"]) or True):
            self.say("Exported %s to %s (without your line-up).%s" % (self.entry["name"], path, lp.uncarried_note(self.entry["plan"])))

    def take_in(self, text, name):
        got = self.guard(lambda: lp.import_text(self.server_dir, self.owner_id, text, name))
        if got:
            self.reload(select=got[0])
            self.say("Imported the plan %s.%s In the game: !squad plan load %s" % (
                got[0], (" Left out: %s." % ", ".join(got[1][:6])) if got[1] else "", got[0]))

    def import_file(self):
        path = filedialog.askopenfilename(parent=self, title="Import a plan", filetypes=[("Alliance plan", "*.plan.txt"), ("Text", "*.txt"), ("All files", "*.*")])
        if not path:
            return
        try:
            if os.path.getsize(path) > lp.MAX_TEXT:
                self.say("That file is too large to be a plan.")
                return
            with open(path, "rb") as f:
                text = f.read().decode("latin-1")
        except OSError as problem:
            self.say("The file could not be read: %s" % problem)
            return
        self.take_in(text, None)

    def import_code(self):
        t = self.t
        box = tk.Toplevel(self)
        box.title("Import a share code")
        box.configure(bg=t["BG"])
        tk.Label(box, text="Paste the share code (it starts with AP1):", bg=t["BG"], fg=t["FG"]).pack(anchor="w", padx=12, pady=(12, 4))
        code = tk.Text(box, height=8, width=70, bg=t["PANEL"], fg=t["FG"], insertbackground=t["FG"], relief="flat", wrap="char")
        code.pack(padx=12)
        row = tk.Frame(box, bg=t["BG"])
        row.pack(fill="x", padx=12, pady=8)
        tk.Label(row, text="Name here (empty: the plan's own name)", bg=t["BG"], fg=t["FG"]).pack(side="left")
        name = tk.Entry(row, width=18, bg=t["PANEL"], fg=t["FG"], insertbackground=t["FG"], relief="flat")
        name.pack(side="left", padx=6)

        def done():
            text, as_name = code.get("1.0", "end"), name.get().strip() or None
            box.destroy()
            self.take_in(text, as_name)
        tk.Button(row, text="Import", command=done, bg=t["ACCENT"], fg="white", relief="flat", padx=10).pack(side="right")
        try:
            code.insert("1.0", self.clipboard_get() if self.clipboard_get().strip().startswith("AP") else "")
        except tk.TclError:
            pass
