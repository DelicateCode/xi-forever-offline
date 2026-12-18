"""(2026-12-16) CO-OP in the crystal menu look, like WORLD, RULES, OPTIONS, SQUADS and SYSTEM.

The usual CO-OP page (launcher_coop_gui.CoopTab) is still made, never shown, and does all the work: hosting, visiting,
the world cards, visitors and characters away. This page only lays it out in categories, the crystal way, and every
control works that page's own Tk variables and methods (its world name, who can come in, how friends reach you, START
and STOP HOSTING, COPY INVITE, PLAY on a world...).

  Play together   your character, The Hub, the open worlds and your friends' worlds: PLAY on each
  Host my world   the world, how visitors get in (with the Tailscale share link), hosting and the invite code
  Visitors        who is in your world: send home, kick, ban
  Visit a friend  a code or link, TEST CONNECTION and PLAY
  Away            your characters in other worlds, and the places open worlds keep for them
  About co-op     what it is, and turning it off
With co-op switched off there is one category, with the button that turns it on.

Saving and carrying characters are on SYSTEM > Characters, as before.

install() (from launcher_crystal.install) adds the page and points the CO-OP button at it (no row of page names)."""
import os
import time
import tkinter as tk
from tkinter import messagebox

import launcher_coop as co
import launcher_coop_gui as gui
import launcher_crystal as cr
import launcher_crystal_options as opt
import launcher_passport as pp
import launcher_pages as pages
import tkinter.font as tkfont

try:
    from PIL import Image, ImageOps, ImageTk
except ImportError:
    Image = None

CATS = [   # (key, name, a few words)
    ("play", "Play together", "Pick your character, then PLAY on a world: it goes there, and comes home when you close the game."),
    ("host", "Host my world", "Let friends, or anyone with your world's link, bring their characters into your world."),
    ("visitors", "Visitors", "Who is in your world right now."),
    ("visit", "Visit a friend", "Paste a friend's invite code or a world's link, and go."),
    ("away", "Away", "Your characters in other worlds, and the places open worlds keep for them."),
    ("about", "About co-op", "What co-op is, and turning it off. (An early test version.)"),
]
OFF = [("Co-op", "Play in a friend's world, or let friends into yours.", ["@off"])]
REACH = [("lan", "Same network"), ("tailscale", "Tailscale"), ("direct", "Direct")]
BOTS_WAIT_MS = 700              # the bots slider is sent to the game once it has stayed still this long


def tkfont_measure(widget, font, text):
    fonts = widget.__dict__.setdefault("_fonts", {})
    if font not in fonts:
        fonts[font] = tkfont.Font(root=widget, family=font[0], size=font[1], weight="bold" if "bold" in font[2:] else "normal")
    return fonts[font].measure(text)


class CrystalCoopPage(opt.CrystalOptionsPage):
    TITLE = "Co-op"

    def __init__(self, parent, app):
        self.coop = app.coop_tab
        self.thumbs, self.last_worlds, self.bots_job = {}, 0.0, None
        self.kept, self.kept_at, self.kept_loading = None, 0.0, False   # (places kept and bans, drawn on Visitors)
        self.cats_on = bool(self.coop.settings["enabled"])
        super().__init__(parent, app)
        self.coop.note_text.trace_add("write", lambda *_a: self.say(self.coop.note_text.get()))
        self.bots_quiet = False
        usual_show = self.coop.show_everything

        def show_everything(*args, **kwargs):          # (its bots number is the CONFIG page's: not a move of the slider)
            self.bots_quiet = True
            try:
                return usual_show(*args, **kwargs)
            finally:
                self.bots_quiet = False
        self.coop.show_everything = show_everything

    def watch_options(self):                       # (the OPTIONS page's own settings: nothing to hear here)
        pass

    # ----- the categories -----
    def make_categories(self):
        if not self.coop.settings["enabled"]:
            return list(OFF)
        return [(name, blurb, ["@" + key]) for key, name, blurb in CATS]

    def special_count(self, part):
        c = self.coop
        try:
            if part == "@play":
                return len(self.worlds()[0]) + len(self.worlds()[1]) + len(c.friend_rows)
            if part == "@visitors":
                return len([g for g in c.guest_rows if g["state"] == "active"])
            if part == "@away":
                return len(c.away_rows) + len(self.places())
        except Exception:
            pass
        return 0

    def count(self, parts):
        n = super().count(parts)
        return n if n != 0 else ""

    # ----- redrawn when the page underneath changes (a world answered, a visitor came, hosting started...) -----
    def signature(self, part):
        c = self.coop
        try:
            bits = [c.settings.get("enabled"), c.settings.get("hosting"), c.settings.get("open"), bool(c.closing_since),
                    c.character.get(), [n for _i, n in c.characters], c.invite_code.get(), c.host_state.cget("text"),
                    c.share_text.cget("text"), c.share_row.winfo_manager(), c.card_box.winfo_manager(), c.bots_row.winfo_manager(),
                    repr(c.address_box.cget("values")), c.address.get(), c.max_guests.get(), c.who.get(), c.mode.get(),
                    repr(c.cards), len(c.world_rows), repr(c.friend_rows), repr(c.guest_rows), repr(c.away_rows),
                    repr(c.place_rows), opt.text_box_words(c.info, lines=40), c.banner_note.cget("text"),
                    getattr(self.app, "running", False), repr(self.kept), repr(c.visitor_kinds())]
        except Exception:
            bits = [c.settings.get("enabled")]
        return repr(bits)

    def frame(self, now):
        super().frame(now)
        c = self.coop
        # co-op was switched on or off: other categories. (2026-12-17, polish) Only once the old page has built its parts:
        # TURN ON sets the flag in the background before it builds them, and drawing early broke the page.
        on = bool(c.settings["enabled"]) and hasattr(c, "friend_rows") and hasattr(c, "host_btn")
        if on != self.cats_on:
            self.cats_on = on
            self.categories, self.cat = self.make_categories(), 0
            self.size = (0, 0)
            self.layout()
            return
        # the usual page looks at the open worlds only while it is on the screen, and it never is: look from here
        if self.cats_on and not c.looking and now - self.last_worlds >= gui.WORLDS_SECONDS and hasattr(c, "hub_area"):
            self.last_worlds = now
            c.looking, c.last_worlds = True, time.time()
            c.job(c.look_at_worlds, c.looked)

    def traced(self, var, react):
        """The usual page's radio buttons call its method when clicked; here the sliding choice sets the variable."""
        if var is not None and not getattr(var, "_crystal_coop", False):
            var.trace_add("write", lambda *_a: (self.act(react)))
            var._crystal_coop = True

    def act(self, action):
        try:
            action()
        except Exception:
            import traceback
            traceback.print_exc()
        self.after_action()

    # ----- the pieces the categories share -----
    def worlds(self):
        c = self.coop
        mine = co.server_fingerprint(c.cfg.get("server_dir"))          # your own open world is not a place to visit
        rows = [w for w in c.world_rows if not mine or w["invite"].get("pin") != mine]
        official = [w for w in rows if w["official"]][:1]
        return official, [w for w in rows if w not in official][:gui.WORLDS_SHOWN]

    def places(self):
        c = self.coop
        there = {(str(r["host"].get("world", {}).get("id")), r["charid"]) for r in c.away_rows}      # visiting right now
        return [p for p in c.place_rows if (p["world_id"], p["charid"]) not in there]

    @staticmethod
    def on(button):
        return getattr(button, "state", "normal") != "disabled"

    def thumb(self, world, card, size):
        """The world's banner, filled into size (The Hub's from the kit), or None."""
        path = card.get("banner")
        if not path and world["official"]:
            path = os.path.join(self.coop.kit, "assets", "worlds", "hub_banner.jpg")
        if not path or Image is None or not os.path.exists(path):
            return None
        key = (path, size)
        if key not in self.thumbs:
            try:
                with Image.open(path) as picture:
                    self.thumbs[key] = ImageTk.PhotoImage(ImageOps.fit(picture.convert("RGB"), size), master=self.sheet)
            except Exception:
                self.thumbs[key] = None
        return self.thumbs[key]

    def card(self, world, x, y, cw, big=False, tall=0, measure=False):
        """(2026-12-16, the user: keep "the cool screen that shows other worlds and the hub") a world's card: its banner
        across the top, then its name, its words, who is there, and PLAY (a friend's world: Forget too). The Hub's card is
        as wide as the sheet; the others are two to a line. Returns the card's height."""
        s, pal, c = self.sheet, self.pal, self.coop
        card = c.cards.get(world["link"]) or {"state": "looking...", "up": None, "name": world["name"], "about": world["about"],
                                              "banner": None, "password": False}
        bw = cw - 16
        bh = bw // 4                                   # the banners are 4:1 (The Hub 560 x 140, a card 320 x 80)
        there = c.visiting(world)
        buttons = [("Play" if not there else f"Play ({there['name']})", lambda: c.play_world(world),
                    bool(there) or card.get("up") is not False)]
        if world.get("friend"):
            buttons.insert(0, ("Forget", lambda: c.forget_friend(world), True))
        widths = [self.f_bold.measure(t) + 30 for t, _f, _e in buttons]
        widths[-1] = tkfont_measure(self, (pal.font, 12 if big else 10, "bold"), buttons[-1][0].upper()) + (44 if big else 30)
        room = cw - 28 - sum(b + 8 for b in widths)
        name_font = (pal.font, 17 if big else 11, "bold")
        about_h = 0
        if card["about"]:
            probe = s.create_text(0, 0, text=card["about"], anchor="nw", font=self.f[9], width=room)
            about_h = s.bbox(probe)[3] + 2
            s.delete(probe)
        rules = card.get("rules") or ""             # (2026-12-17) the world's rules, before you visit
        if rules:
            probe = s.create_text(0, 0, text=rules, anchor="nw", font=(pal.font, 8, "bold"), width=room)
            about_h += s.bbox(probe)[3] + 3
            s.delete(probe)
        height = max(tall, 8 + bh + 10 + (32 if big else 22) + about_h + (28 if big else 24))
        if measure:
            return height
        key = f"w{len(self.rows_art)}"
        tag = f"row:{key}"
        normal = self.photo(("wcard", cw, height, big), lambda: cr.glass(
            (cw, height), cr.mix(pal.PANEL, pal.GLOW, 0.12 if big else 0.0), 220, 160, edge=pal.GLOW if big else pal.FG,
            edge_alpha=230 if big else 22), master=s)
        lit = self.photo(("wcardlit", cw, height), lambda: cr.glass((cw, height), cr.mix(pal.PANEL, pal.GLOW, 0.22), 230, 165,
                                                                     edge=pal.GLOW, edge_alpha=150), master=s)
        item = s.create_image(x, y, image=lit if self.hover == key else normal, anchor="nw", tags=("content", tag))
        s.tag_bind(tag, "<Enter>", lambda e: (self.set_hover(key), self.say(card["about"] or card["name"])))
        self.rows_art[key] = (item, normal, lit)
        picture = self.thumb(world, card, (bw, bh))
        if picture is not None:
            s.create_image(x + 8, y + 8, image=picture, anchor="nw", tags=("content", tag))
        else:
            plate = self.photo(("plate", bw, bh), lambda: cr.glass((bw, bh), pal.BG, 200, 150, edge=pal.FG, edge_alpha=40), master=s)
            s.create_image(x + 8, y + 8, image=plate, anchor="nw", tags=("content", tag))
            s.create_text(x + 8 + bw // 2, y + 8 + bh // 2, text=card["name"], fill=pal.GLOW, width=bw - 16,
                          font=(pal.font, 16 if big else 12, "bold"), tags=("content", tag))
        ty = y + 8 + bh + 10
        name = s.create_text(x + 14, ty, text=card["name"], anchor="nw", fill=pal.FG, font=name_font, tags=("content", tag))
        bx = s.bbox(name)[2] + 10
        for badge, shown in (("OFFICIAL", world["official"]), ("PASSWORD", card.get("password"))):
            if shown:
                b = s.create_text(bx, ty + (5 if big else 3), text=badge, anchor="nw", fill=pal.GLOW, font=(pal.font, 7, "bold"),
                                  tags=("content", tag))
                bx = s.bbox(b)[2] + 8
        ty = s.bbox(name)[3] + 3
        if card["about"]:
            words = s.create_text(x + 14, ty, text=card["about"], anchor="nw", fill=pal.DIM, font=self.f[9], width=room,
                                  tags=("content", tag))
            ty = s.bbox(words)[3] + 3
        if rules:
            s.create_text(x + 14, ty, text=rules, anchor="nw", fill=cr.mix(pal.FG, pal.GLOW, 0.55), font=(pal.font, 8, "bold"),
                          width=room, tags=("content", tag))
        state = f"{there['name']} is there" if there else card["state"]
        colour = gui.GREEN if (there or card.get("up")) else (pal.DIM if card.get("up") is None else gui.RED)
        sy = y + height - 15
        s.create_oval(x + 14, sy - 4, x + 22, sy + 4, fill=colour, outline="", tags=("content", tag))
        s.create_text(x + 28, sy, text=state, anchor="w", fill=colour, font=(pal.font, 10 if big else 9, "bold" if big else "normal"),
                      tags=("content", tag))
        right, mid = x + cw - 12, y + 8 + bh + 10 + (height - 8 - bh - 10) // 2
        for n, ((text, command, ok), wd) in enumerate(zip(reversed(buttons), reversed(widths))):
            if n == 0:                                 # PLAY, in the old page's colours: green for The Hub, gold for the others
                wd = self.play_button(right, mid, text, lambda f=command: self.act(f), ok, tag, big)
            else:
                self.button(right, mid, text, lambda f=command: self.act(f), ok, tag)
            right -= wd + 8
        return height

    def play_button(self, right, mid, text, command, enabled, tag, big):
        """A bright PLAY: green on The Hub's card, gold on the others (as on the usual CO-OP page). Returns its width."""
        s, pal = self.sheet, self.pal
        font = (pal.font, 12 if big else 10, "bold")
        bw = tkfont_measure(self, font, text.upper()) + (44 if big else 30)
        h = 36 if big else 28
        colour = gui.GREEN if big else pal.GLOW
        art = self.photo(("play", bw, h, colour, enabled), lambda: cr.rounded((bw, h), 6, colour if enabled else pal.DIM,
                                                                           235 if enabled else 90), master=s)
        lit = self.photo(("playlit", bw, h, colour), lambda: cr.rounded((bw, h), 6, cr.mix(colour, "#ffffff", 0.25), 255), master=s)
        image = s.create_image(right - bw, mid - h // 2, image=art, anchor="nw", tags=("content", tag))
        words = s.create_text(right - bw // 2, mid, text=text.upper(), fill="#06121a" if enabled else pal.BG, font=font,
                              tags=("content", tag))
        if enabled:
            for item in (image, words):
                s.tag_bind(item, "<Button-1>", lambda e: command())
                s.tag_bind(item, "<Enter>", lambda e: (s.configure(cursor="hand2"), s.itemconfigure(image, image=lit)))
                s.tag_bind(item, "<Leave>", lambda e: (s.configure(cursor=""), s.itemconfigure(image, image=art)))
        return bw

    def cards(self, worlds, width):
        """Cards two to a line."""
        gap = 10
        cw = (width - gap) // 2
        for i in range(0, len(worlds), 2):
            y = self.y + 4
            line = worlds[i:i + 2]
            tall = max(self.card(world, 0, y, cw, measure=True) for world in line)     # one height for the line
            for j, world in enumerate(line):
                self.card(world, j * (cw + gap), y, cw, tall=tall)
            self.y = y + tall + 4


    def r_code(self, label, code, tip):
        """The invite code (or world link), large enough to read out."""
        s, pal = self.sheet, self.pal
        shown = code if len(code) <= 40 else code[:37] + "..."
        y, mid, tag, right = self.row(label, tip, min(460, self.f[11].measure(shown) + 30))
        s.create_text(right, mid, text=shown, anchor="e", fill=pal.GLOW, font=(pal.font, 13 if len(code) <= 20 else 10, "bold"),
                      tags=("content", tag))

    # ----- Co-op is off -----
    def part_off(self, width):
        c = self.coop
        self.heading("Co-op", width)
        self.note(gui.INTRO, width, colour=self.pal.FG)
        official = [world["name"] for world in co.listed_worlds(c.kit) if world["official"]]
        if official:
            self.note(f"{official[0]}, the official world, is always online. Turn co-op on to visit it.", width, colour=self.pal.GLOW)
        self.r_buttons("Turn co-op on", [("Turn co-op on", c.turn_on, True)],
                       "A copy of your whole database is saved first, and a copy of each character before every trip.")

    # ----- Play together -----
    def part_play(self, width):
        c = self.coop
        names = [name for _id, name in c.characters]
        self.character_line(names, width)
        official, others = self.worlds()
        if official:
            self.y += 4
            self.y += self.card(official[0], 0, self.y, width, big=True) + 4
        self.world_heading("Open worlds", "Other players' worlds, open to everyone. Their rules, your character.", width)
        if others:
            self.cards(others, width)
        else:
            self.note("No other open worlds right now. Yours can be the first: under Host my world, pick Anyone and a "
                      "way in (Direct, for players without Tailscale), then turn on Open my world.", width)
        self.world_heading("Your friends' worlds", "Visited once with an invite code, one click from now on.", width)
        if c.friend_rows:
            self.cards([c.friend_world(row) for row in c.friend_rows], width)
        else:
            self.note("None yet. Paste a friend's invite code under Visit a friend and press Play: after that, their world is "
                      "right here.", width)

    def character_line(self, names, width):
        """Your character, on one slim line above the worlds (as on the usual page)."""
        s, pal, c = self.sheet, self.pal, self.coop
        mid = self.y + 18
        label = s.create_text(2, mid, text="Your character", anchor="w", fill=pal.FG, font=(pal.font, 10, "bold"), tags="content")
        x = s.bbox(label)[2] + 12
        self.dropdown(x + 210, mid, 210, c.character.get() or "Pick one", names, c.character.set, bool(names), "content")
        if not names:
            s.create_text(x + 224, mid, text="No characters yet: make one in the game first.", anchor="w", fill=pal.GLOW,
                          font=self.f[9], width=width - x - 224, tags="content")
        self.y += 40

    def world_heading(self, title, words, width):
        """A gold title with its words beside it, as on the usual page (OPEN WORLDS, YOUR FRIENDS' WORLDS)."""
        s, pal = self.sheet, self.pal
        self.y += 14
        item = s.create_text(2, self.y, text=title.upper(), anchor="nw", fill=pal.GLOW, font=(pal.font, 12, "bold"), tags="content")
        box = s.bbox(item)
        s.create_text(box[2] + 12, (box[1] + box[3]) // 2, text=words, anchor="w", fill=pal.DIM, font=self.f[9],
                      width=width - box[2] - 14, tags="content")
        s.create_line(2, box[3] + 5, width, box[3] + 5, fill=cr.mix(pal.BG, pal.GLOW, 0.45), tags="content")
        self.y = box[3] + 10

    # ----- Host my world -----
    def part_host(self, width):
        c, pal = self.coop, self.pal
        hosting = bool(c.settings["hosting"])
        busy = hosting or bool(c.closing_since)
        is_open = bool(c.settings.get("open")) if busy else c.who.get() == "open"
        self.traced(c.who, c.who_changed)
        self.traced(c.mode, c.mode_changed)
        self.heading("Your world", width)
        y, mid, tag, right = self.row("World name", "The name your visitors see.", 260, on=not busy)
        self.box(right - 260, mid, c.world_name, 260, not busy, None, tag)
        options = [("friends", "Friends"), ("open", "Anyone")]
        y, mid, tag, right = self.row("Who can come in", "Friends come in with your invite code; anyone, with your world's link.",
                                      sum(self.f_bold.measure(t) + 24 for _v, t in options) + 6, on=not busy)
        self.choice(right, mid, c.who, options, not busy, tag)
        most = co.MAX_OPEN_GUESTS if is_open else co.MAX_GUESTS
        values = [str(n) for n in range(1, most + 1)]          # one dropdown, never a row of numbers (they read as a limit)
        self.r_dropdown("Visitors at most", c.max_guests.get, values, c.max_guests.set, "How many can be in your world at once.",
                        on=not busy)
        self.r_kinds(width)

        self.heading("How " + ("visitors" if is_open else "friends") + " get in", width)
        how_w = self.f_bold.measure("How?") + 30
        choice_w = sum(self.f_bold.measure(t) + 24 for _v, t in REACH) + 6
        y, mid, tag, right = self.row(c.reach_label.cget("text"), "Same network: your Wi-Fi. Tailscale: the internet, nothing to open. "
                                      "Direct: the internet, ports opened on your router.",
                                      choice_w + 8 + how_w, on=not busy)
        self.button(right, mid, "How?", lambda: self.act(c.direct_help if c.mode.get() == "direct" else c.tailscale_help), True, tag)
        self.choice(right - how_w - 8, mid, c.mode, REACH, not busy, tag)
        if c.mode.get() == "direct":
            y, mid, tag, right = self.row("My address", "Your address on the internet (your router's), found by itself. Type it "
                                          "if it was not found.", 200, on=not busy)
            self.box(right - 200, mid, c.address, 200, not busy, None, tag)
        else:
            self.r_dropdown("My address", lambda: c.address.get() or "None found", list(c.address_box.cget("values")), c.address.set,
                            "This PC's address on that network.", on=not busy)
        if c.share_row.winfo_manager():
            text = c.share_text.cget("text")
            good = text.startswith("✓")
            y, mid, tag, right = self.row("Tailscale share link", "", self.f_bold.measure("Share my PC") + 30 + 8 + 300)
            s = self.sheet
            self.button(right, mid, "Share my PC", lambda: self.act(c.share_my_pc), True, tag)
            s.create_text(right - self.f_bold.measure("Share my PC") - 30 - 14, mid, text=text, anchor="e", width=300,
                          fill=gui.GREEN if good else pal.GLOW, font=self.f[9], tags=("content", tag))
        if c.card_box.winfo_manager():
            self.heading("Your world's card", width)
            y, mid, tag, right = self.row("About my world", "A line under your world's name in everyone's Open worlds.", 330)
            self.box(right - 330, mid, c.about, 330, True, None, tag)
            self.r_buttons("Banner", [("Choose a picture...", c.choose_banner, True), ("Remove", lambda: c.choose_banner(remove=True), True)],
                           c.banner_note.cget("text") or "A picture for your world's card.")
            self.r_toggle("List my world in everyone's Open worlds", c.list_mine, "Players find it under Play together. "
                          "Works with Direct only: they need an address on the internet.",
                          command=c.listed_changed)

        self.heading("Hosting", width)
        y, mid, tag, right = self.row("Open my world", c.host_state.cget("text"), 80)
        self.toggle(right, mid, hosting, lambda: self.act(c.stop_hosting if hosting else c.start_hosting),
                    enabled=not c.closing_since, tag=tag)
        code = c.invite_code.get()
        if code:
            self.r_code(c.code_label.cget("text"), code, "Send it to your friends: that is all they need." if not is_open else
                        "Anyone with this link can come in.")
            buttons = [(b, words) for b, words in ((c.copy_btn, "Copy invite"), (c.code_btn, "New code"), (c.long_btn, "Copy long code"),
                                                   (c.link_btn, "Copy link"), (c.pass_btn, "Password"))
                       if b.winfo_manager()]
            self.r_buttons("Share it", [(words, b.command, self.on(b)) for b, words in buttons], "")
        if c.bots_row.winfo_manager():
            self.heading("Bots", width)
            if not getattr(c.bots_value, "_crystal_coop", False):
                c.bots_value.trace_add("write", lambda *_a: self.bots_moved())
                c.bots_value._crystal_coop = True
            self.r_slider("Bots online right now", c.bots_value, 0, 550, 10, True, "", "Lower it if the game stutters. "
                          "It changes the running game only.")

    def r_kinds(self, width):
        """(2026-12-17) which kinds of characters may visit: one pill each, lit when the world takes that kind."""
        import launcher_hardcore as hc
        c, s, pal = self.coop, self.sheet, self.pal
        allowed = c.visitor_kinds()
        options = [(mode, hc.VISITOR_NAMES[mode]) for mode in hc.VISITOR_KINDS]
        widths = [self.f_bold.measure(text) + 22 for _m, text in options]
        total = sum(widths) + 6
        y, mid, tag, right = self.row("Visitors it takes", "Each plays by its own mode's rules here.", total)
        h = 26
        box = self.photo(("seg", total), lambda: cr.rounded((total, h), h // 2, pal.BG, 170, outline=pal.FG, outline_alpha=55),
                         master=s)
        x = right - total
        s.create_image(x, mid - h // 2, image=box, anchor="nw", tags=("content", tag))
        cx = x + 3
        for (mode, text), wd in zip(options, widths):
            on = allowed.get(mode, True)
            if on:
                pw = wd - 4                             # (a gap between two lit pills: each reads as its own switch)
                pill = self.photo(("pill", pw, True), lambda pw=pw: cr.rounded((pw, h - 6), (h - 6) // 2, pal.GLOW, 235), master=s)
                s.create_image(cx + 2, mid - (h - 6) // 2, image=pill, anchor="nw", tags=("content", tag))
            item = s.create_text(cx + wd // 2, mid, text=text, fill=pal.ON if on else pal.DIM, font=self.f_bold, tags=("content", tag))
            s.tag_bind(item, "<Button-1>", lambda e, m=mode, now=on: self.act(lambda: c.set_visitor_kind(m, not now)))
            s.tag_bind(item, "<Enter>", lambda e: s.configure(cursor="hand2"))
            s.tag_bind(item, "<Leave>", lambda e: s.configure(cursor=""))
            cx += wd

    def bots_moved(self):
        if self.bots_quiet:
            return
        if self.bots_job is not None:
            self.after_cancel(self.bots_job)
        self.bots_job = self.after(BOTS_WAIT_MS, lambda: (setattr(self, "bots_job", None), self.coop.set_bots()))

    # ----- Visitors -----
    def part_visitors(self, width):
        c = self.coop
        rows = [g for g in c.guest_rows if g["state"] in ("active", "left")]
        self.heading("In your world", width)
        if not rows:
            self.note("Nobody is visiting." + ("" if c.settings["hosting"] else " Open your world under Host my world first."), width)
        tools = bool(c.settings.get("open")) or any(g.get("kept") for g in rows)
        for guest in rows:
            name = guest.get("local") or guest["name"]
            kind = "leaving" if guest["state"] == "left" else ("playing" if guest["online"] else "resting")
            detail = "its launcher has not picked it up yet" if guest["state"] == "left" else f"arrived {guest['arrived'][:16]}"
            active = guest["state"] == "active"

            def run(method, g=guest):
                c.guest_pick.set(g["guest_id"])
                method()
            buttons = [("Send home", lambda r=run: r(c.send_home), active)]
            if tools:
                buttons += [("Kick", lambda r=run: r(c.kick), active), ("Ban", lambda r=run: r(c.ban), active)]
            self.r_buttons(f"{name}  ·  {kind.upper()}", buttons, detail)
        if c.settings.get("open") and c.settings["hosting"]:
            self.part_kept(width)

    # (2026-12-17, the user: "these pop ups need some crystal love") the places kept and the bans, on the page itself
    # instead of the old page's window (CoopTab.kept_places, which the old page still uses)
    def load_kept(self, force=False):
        c = self.coop
        if self.kept_loading or (not force and self.kept is not None and time.time() - self.kept_at < 30):
            return
        self.kept_loading = True
        host = c.host_object()

        def work():
            try:
                return host.lockers(), host.bans()
            except Exception as e:             # (an error must not leave the lists stuck on "Looking...")
                return e

        def got(data):
            self.kept_loading, self.kept_at = False, time.time()
            if isinstance(data, tuple):
                self.kept = data
            else:
                self.kept = self.kept or ([], [])
                c.note(f"Could not read the places kept and the bans ({data}).")
        c.job(work, got)

    def part_kept(self, width):
        c = self.coop
        self.load_kept()
        places, bans = self.kept if self.kept is not None else ([], [])
        self.heading("Places your world keeps", width)
        if self.kept is None:
            self.note("Looking...", width)
        elif not places:
            self.note(f"No places are kept right now. A visitor who goes home keeps their place here (their name, linkshells, "
                      f"auction listings and delivery box) for {pp.LOCKER_DAYS} days after their last visit.", width)
        host = c.host_object()

        def done(_result=None):
            self.load_kept(force=True)
        for place in places[:20]:
            def forget(p=place):
                if messagebox.askyesno("Forget this place", f"Clear the place kept for {p['local']}?\n\nIts copy here goes, with "
                                       "anything it left in your auction house or delivery box. They can still visit again and "
                                       "start fresh.", icon="warning", parent=self):
                    c.job(lambda: host.forget(p["guest_id"]), done)

            def ban(p=place):
                if messagebox.askyesno("Ban", f"Ban {p['local']} from your world?\n\nTheir launcher can't bring any character in "
                                       "again. The place stays until you forget it or its time runs out.", icon="warning", parent=self):
                    c.job(lambda: host.ban(p["guest_id"], reason=p["local"]), done)
            self.r_buttons(place["local"], [("Forget", forget, True), ("Ban", ban, True)],
                           f"Last here {place['since'][:10]}, kept until {place['expires'][:10]}.")
        if len(places) > 20:
            self.note(f"... and {len(places) - 20} more.", width)
        self.heading("Bans", width)
        if self.kept is not None and not bans:
            self.note("Nobody is banned.", width)
        for item in bans[:20]:
            def lift(b=item):
                c.job(lambda: host.unban(b["kind"], b["value"]), done)
            how = "their launcher" if item["kind"] == "key" else "the address " + item["value"]
            self.r_buttons(item["reason"] or "A visitor", [("Lift ban", lift, True)], f"Banned by {how}, since {item['since'][:10]}.")

    # ----- Visit a friend -----
    def part_visit(self, width):
        c = self.coop
        self.heading("Their code", width)
        y, mid, tag, right = self.row("Code or link", "Paste what your friend sent you.", 380)
        self.box(right - 380, mid, c.their_code, 380, True, None, tag)
        self.r_buttons("Check it first, or go straight in", [("Test connection", c.test_connection, True), ("Play", c.visit, True)],
                       f"Play takes {c.character.get() or 'the character picked under Play together'}.")
        words = opt.text_box_words(c.info, lines=40)
        if words:
            self.heading("Results", width)
            self.note(words, width, colour=self.pal.FG)

    # ----- Away -----
    def part_away(self, width):
        c = self.coop
        self.heading("Your characters in other worlds", width)
        if not c.away_rows:
            self.note("All your characters are home.", width)
        for row in c.away_rows:
            host = row["host"]

            def run(method, r=row):
                c.away_pick.set(str(r["charid"]))
                method()
            if not host.get("arrived"):
                detail = "Packed, but your friend's launcher has not answered yet."
                buttons = [("Try again", lambda f=run: f(c.try_again), True), ("Cancel visit", lambda f=run: f(c.cancel_visit), True)]
            else:
                if host.get("unreachable_since"):
                    detail = f"No answer since {gui.when(host['unreachable_since'])}."
                else:
                    detail = (f"Copy saved {gui.when(host.get('checkpoint_at'))}." if host.get("checkpoint_at") else "No saved copy yet.")
                if host.get("local") and host["local"] != row["name"]:
                    detail = f"There as {host['local']}. " + detail
                allowed, why = co.can_take_back(host)
                if not allowed and why:
                    detail += f" Take back: {why}"
                buttons = [("Play there", lambda f=run: f(c.play_there), True), ("Come home", lambda f=run: f(c.come_home), True),
                           ("Take back", lambda f=run: f(c.take_back), allowed), ("Load file", lambda f=run: f(c.load_file), True)]
            self.r_buttons(f"{row['name']}  →  {host.get('world', {}).get('name', '?')}", buttons, detail)
        places = self.places()
        if places:
            self.heading("Your places in open worlds", width)
            for place in places:

                def run(method, p=place):
                    c.place_pick.set(f"{p['world_id']}|{p['charid']}")
                    method()
                self.r_buttons(f"{place['local']} in {place['world'] or 'a world'}",
                               [("Visit again", lambda f=run: f(c.visit_again), True), ("Forget", lambda f=run: f(c.forget_place), True)],
                               f"Kept until {gui.day(place['until'])}.")

    # ----- About co-op -----
    def part_about(self, width):
        c = self.coop
        self.heading("What it is", width)
        self.note(gui.INTRO, width, colour=self.pal.FG)
        self.note("Hosting over the internet also works Direct, with the game's ports opened on your router (How? under "
                  "Host my world). Saving and carrying characters: SYSTEM > Characters.", width)
        self.heading("Turn it off", width)
        self.r_buttons("Turn co-op off", [("Turn co-op off", c.turn_off, True)], "Your world goes back to being only yours.")


# ---------------------------------------------------------------- putting it in place
def install():
    if getattr(pages, "_crystal_coop", False):
        return
    pages._crystal_coop = True
    pages.NAV_BUTTONS = tuple((image, title, ("Coop",) + tuple(names)) if title == "CO-OP" else (image, title, names)
                              for image, title, names in pages.NAV_BUTTONS)
    usual_subnav = pages.show_subnav

    def show_subnav(app, group, index):
        if group is not None and group["title"] == "CO-OP":       # the categories are on the page itself
            for child in app.subnav.winfo_children():
                child.destroy()
            app.subnav.pack_forget()
            return
        usual_subnav(app, group, index)

    pages.show_subnav = show_subnav
    usual_build = pages.build

    def build(app, tabs):
        usual_build(app, tabs)
        app.coop_page = None
        if getattr(app, "coop_tab", None) is None:                 # no co-op on this install: no page
            return
        try:
            page = CrystalCoopPage(tabs, app)
            tabs.add(page, text="  Coop  ")
            app.coop_page = page
        except Exception:
            import traceback
            traceback.print_exc()

    pages.build = build
