# VanaSync 0.19.1: NØX's eight decisions (report for J and NØX)

Built 2026-12-27 from `VanaSync_0.19.0_NOX_Decisions_Handoff.zip`, on kit `2293477` and app `573578b`. PC player and
app. No audio, artwork, id, path, catalog number or saved setting was changed, and nothing was imported.

| # | Decision | Result |
|---|---|---|
| 1 | `Artist – Title \| Album` on single lines | Done. PC: Library, playlists, removed tracks, every menu, window title, the text file for streaming software, the in-game note. App: queue, saved queue, listening history. Separate fields stay separate; lists still sort by title |
| 2 | NØX LP's two-language name | Kept. The search finds it by "See You Again in Vana’diel" |
| 3 | Older credits | A Starlight to Remember is DISSØNANCE; the other named songs, the promos and the footer are J-NULL × NØX. Older credits are search aliases |
| 4 | Dolph-In, Plume de Chocobo (Interlude) | Left out |
| 5 | The bonus on PC | Unchanged: by hand only, from a slot on Vol. I or an own playlist |
| 6 | The bonus in the app | Out of the collection's Play all and Shuffle, and of Radio. Tapping it plays it by itself; own playlists play it normally. XP FARMING, also a bonus, still plays with its album |
| 7 | The game's own music first | Done: the game's own, Vol. I to VI, XX, None. Same keys, same default |
| 8 | Launcher song list | Straight Outta Vana'diel, Chocobo Drift (Instrumental Remix), TOMORROW.EXE and Plume de Chocobo are J-NULL × NØX; HELLO, FOREVER! is NØX; A Starlight to Remember is DISSØNANCE |

## How I read two points

- **Battle themes in menus** read "Solo — Vol. I — J-NULL × NØX – Against the Odds". The size and volume you asked to
  keep stand for the collection, so "| Melodies of Forever: Battle Themes Vol. I" is not repeated after them.
- **Launcher songs credited to JØ alone** (Roots, Beyond the Veil and others) and "JO (jnull)" were left as they are:
  they are not credited to the duo.

## Checklist

| Check | Result |
|---|---|
| PC tests | PASS: 177 Node, 101 Python |
| App tests and TypeScript | PASS: 87 |
| PC player's real page, real files, headless Chrome on Linux | PASS: 48 checks (labels, fields, covers, order, search, menu, bonus by hand and in a playlist, Radio) |
| Same titles told apart; The Dunes; VI and XX keys, variants and covers | PASS (tests and the page) |
| Bonus never in Radio, a default, a set, Play all or Shuffle | PASS (tests, both players) |
| Audio files and ids | PASS (checked against their SHA-256) |
| Listening to anything | NOT TESTED |
| Windows, the launcher's window, media controls, the in-game note, a real fight, repeats, return to zone music | NOT TESTED |
| Upgrade of a real install | NOT TESTED |
| Built app or website, a phone | NOT TESTED |

Not published. Hurami decides when.
