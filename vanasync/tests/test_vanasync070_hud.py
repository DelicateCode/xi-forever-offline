"""(0.7.0) J's Notifications handoff: the in-game Now Playing note, run on the real hud.lua (LuaJIT through lupa).
It follows the track and what really plays, waits until the music settles (zone-in plus a new track give one note),
replaces instead of stacking, keeps quiet while paused or loading, and keeps the player's own settings."""
import json
import sys
import unittest
from pathlib import Path

HUD = Path(__file__).resolve().parents[2] / "addons-src" / "vanasync" / "hud.lua"


def runtime():
    try:
        import lupa.luajit21 as lupa
    except ImportError:
        try:
            import lupa.luajit20 as lupa
        except ImportError:
            return None
    return lupa.LuaRuntime(unpack_returned_tuples=True)


class NoteTest(unittest.TestCase):
    def setUp(self):
        self.lua = runtime()
        if self.lua is None:
            self.skipTest("lupa with LuaJIT is not installed (python -m pip install lupa)")
        self.H = self.lua.execute(HUD.read_text(encoding="utf-8"))
        self.t = 0.0

    def report(self, **fields):
        state = {"page": True, "mode": "sync", "label": "Game Sync", "paused": False, "playing": True, "title": "Song",
                 "artist": "J-NULL", "context": "", "combat": False, "track": 1, "play": "Zone",
                 "set": {"toast": True, "toastSeconds": 4, "artist": True, "quietInCombat": True}}
        state.update(fields)
        self.H.state = self.lua.eval("function(s) return s end")(self.lua.table_from(
            {k: (self.lua.table_from(v) if isinstance(v, dict) else v) for k, v in state.items()}))
        self.H.replyAt = self.t

    def tick(self, dt=0.1, in_world=True, times=1):
        for _ in range(times):
            self.t += dt
            self.H.replyAt = self.t
            self.H.noteTrack(self.t, in_world)

    def toast(self):
        t = self.H.toast
        return None if t is None else (t.mode, t.text)

    def test_first_report_is_quiet_then_a_new_track_shows_once_settled(self):
        self.report(track=1)
        self.tick()
        self.assertIsNone(self.toast())
        self.report(track=2, title="Battle Theme", play="Battle", combat=False)
        self.tick()
        self.assertIsNone(self.toast())                      # waiting for the music to settle
        self.tick(times=12)
        self.assertEqual(self.toast(), ("Battle", "J-NULL – Battle Theme"))

    def test_zone_in_shows_the_settled_state_even_with_the_same_track(self):
        self.report(track=5, title="Playlist Song", play="Playlist", mode="playlist")
        self.tick()
        self.H.zoneIn(self.t)
        self.tick(in_world=False, times=30)                  # still zoning: no note yet
        self.assertIsNone(self.toast())
        self.tick(times=13)
        self.assertEqual(self.toast(), ("Playlist", "J-NULL – Playlist Song"))

    def test_the_note_names_the_album_after_the_title(self):
        """(0.19.1, NØX's decision 1) Artist – Title | Album; without "Show the artist" the title alone"""
        for shown, text in ((True, "NØX – ROOTS | VANA AFTER HOURS"), (False, "ROOTS")):
            self.setUp()
            fields = dict(title="ROOTS", artist="NØX", album="VANA AFTER HOURS",
                          set={"toast": True, "toastSeconds": 4, "artist": shown, "quietInCombat": True})
            self.report(track=1, **fields)
            self.tick()
            self.report(track=2, **fields)
            self.tick(times=13)
            self.assertEqual(self.toast(), ("Zone", text))

    def test_rapid_changes_give_one_note_with_the_last_state(self):
        self.report(track=1)
        self.tick()
        for n, title in ((2, "A"), (3, "B"), (4, "C")):
            self.report(track=n, title=title)
            self.tick(times=3)                               # 0.3 s apart: shorter than the settle time
            self.assertIsNone(self.toast())
        self.tick(times=12)
        self.assertEqual(self.toast(), ("Zone", "J-NULL – C"))

    def test_nothing_while_paused_or_loading_or_switched_off(self):
        self.report(track=1)
        self.tick()
        self.report(track=2, paused=True)
        self.tick(times=15)
        self.assertIsNone(self.toast())
        self.report(track=3, playing=False)
        self.tick(times=15)
        self.assertIsNone(self.toast())
        self.report(track=4, set={"toast": False, "toastSeconds": 4})
        self.tick(times=15)
        self.assertIsNone(self.toast())

    def test_unbroken_playlist_while_riding_makes_no_note_and_older_players_still_get_a_mode(self):
        self.report(track=7, play="Playlist", mode="playlist")
        self.tick()
        self.report(track=7, play="Playlist", mode="playlist", context="mount")
        self.tick(times=15)
        self.assertIsNone(self.toast())
        old = self.lua.table_from({"mode": "sync", "context": "fishing", "play": ""})
        self.assertEqual(self.H.playName(old), "Fishing")
        self.assertEqual(self.H.playName(self.lua.table_from({"mode": "radio", "play": ""})), "Radio")

    def test_duration_is_the_players_choice(self):
        self.report(track=1)
        self.tick()
        self.report(track=2, set={"toast": True, "toastSeconds": 7, "artist": False, "quietInCombat": True})
        self.tick(times=13)
        self.assertAlmostEqual(self.H.toast.untilAt - self.t, 7.0, delta=0.2)
        self.assertEqual(self.toast()[1], "Song")             # artist switched off



class AddonNoteTest(unittest.TestCase):
    """The launcher's recovery lines reach the game's chat log once each (the real vanasync.lua, stand-in game)."""

    def test_recovery_lines_once_each_and_not_an_old_one_after_loading(self):
        try:
            from lupa import LuaRuntime
        except ImportError:
            self.skipTest("lupa is not installed (python -m pip install lupa)")
        here = Path(__file__).resolve().parent
        source = here.parents[1] / "addons-src" / "vanasync" / "vanasync.lua"
        lua = LuaRuntime()
        G = lua.globals()
        G.SRC = str(source)
        lua.execute((here / "addon_harness.lua").read_text(encoding="utf-8"))
        said = []
        G.print = lambda text: said.append(str(text))
        G.step(0.1, '{"own":false,"note":[4,"recovered"]}')          # already there when the add-on loaded
        self.assertEqual(said, [])
        G.step(0.1, '{"own":false,"note":[4,"recovered"]}')          # the same line again: once is enough
        G.step(0.1, '{"own":false,"note":[5,"recovered"]}')
        G.step(0.1, '{"own":false,"note":[5,"recovered"]}')
        G.step(0.1, '{"own":false,"note":[6,"failed"]}')
        self.assertEqual(len(said), 2)
        self.assertIn("opened again", said[0])
        self.assertIn("/vanasync open", said[1])


if __name__ == "__main__":
    unittest.main()
