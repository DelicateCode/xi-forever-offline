# VanaSync 0.19.0: The Dunes, Vol. VI — The Linkshell Calls, Vol. XX's bonus track and cover, your approved titles (report for J and NØX)

Built 2026-12-26 from your four DM handoffs of 25 and 26 December:

| Package | What it asked for |
|---|---|
| `VanaSync_The_Dunes_Final_Handoff.zip` | a new album, The Dunes |
| `VanaSync_The_Linkshell_Calls_Vol_VI_Final_Handoff.zip` | a new battle profile, Vol. VI — The Linkshell Calls |
| `Melodies of Forever - Battle Themes Vol XX - Handoff.zip` | Vol. XX: titles, a cover of its own, a bonus track |
| `VanaSync - Title and Artist Consistency Handoff.zip` | titles, artists and album names as your approved list has them |

Both players were changed: the PC player (this folder, now 0.19.0) and the XIFO app (website and phone).
The automated tests pass on both. The PC player's real page was also run in headless Chrome against the real host
with the real files (48 checks, all pass), and the app's screens were drawn from its real components and looked at as
pictures. Nobody listened to anything, and nothing was run on Windows, in the launcher's own window, in the game or
on a phone (see "Not tested"). Nothing is published yet (see "Release status").

## The answers you asked for

- **The Dunes' album id is A008.** Its six track ids are in section 1.
- **Vol. VI:** set key `v6`, variant 6, catalog numbers 21 to 23, roles `battle-solo-vi`, `battle-party-vi` and
  `battle-alliance-vi`. Its three track ids are in section 2.
- **Vol. XX's bonus track:** id `1142a2df610662628fafe558647c4f4e`, catalog number 20, role `battle-bonus`.
- **Consistency:** 112 rows in your list. 82 matched a track in the player: 70 were updated, 11 already read exactly
  as approved, 1 is the new bonus track. 30 rows are not in the player. None was ambiguous. The preserve list is
  untouched. Details in section 4.

Every package was checked before anything was copied: each zip is intact, every MP3 and picture matches its
manifest's SHA-256, and all ten MP3s decode to the end without an error at the manifest's length (48 kHz stereo).
The MP3s are copied byte for byte. A track's id is the first 32 hex digits of its file's SHA-256, as for every
bundled track, so it is the same on both players. No existing file was changed, moved or re-encoded.

## 1. The Dunes (album A008)

A008 is the next unused album id. A001 to A007 keep their ids, songs and covers. Artist J-NULL × NØX, six songs,
15 min 32 s.

| # | Id | Title | PC file in `battle-pack/` | App file |
|---:|---|---|---|---|
| 01 | 6d316b90f3f40ebd07b41d7d24f18d02 | {Party} {Do you need it?} | THE DUNES 01 - Party - Do you need it.mp3 | A008/01.mp3 |
| 02 | fbb28aeb7562ef03734a42838fd4c78b | Back to {Camp} | THE DUNES 02 - Back to Camp.mp3 | A008/02.mp3 |
| 03 | 98e8e0492ec3c488ba42eab403249726 | {No more MP!} <call14> | THE DUNES 03 - No more MP - call14.mp3 | A008/03.mp3 |
| 04 | 0c4cf770397420412be886c8865e339d | {Magicked Skull} {Can I have it?} | THE DUNES 04 - Magicked Skull - Can I have it.mp3 | A008/04.mp3 |
| 05 | 92f0771382432e3234864646a1ad7b98 | {Raise} {please} | THE DUNES 05 - Raise - please.mp3 | A008/05.mp3 |
| 06 | 80dbb921fdea685c4632e40deebdfa07 | 300 TNL {Just for a short time is fine.} (Camp Take) | THE DUNES 06 - 300 TNL - Just for a short time is fine (Camp Take).mp3 | A008/06.mp3 |

- The braces, the question marks and `<call14>` are in the titles on both players, shown as plain text. The PC file
  names leave them out (the kit's file names are plain and safe on every Windows setup); a title is never taken
  from a file name.
- Playlist Mode: the album plays 01 to 06 in order and reads "6 of 6 tracks available".
- Radio: all six are ordinary Radio songs, one record per song. The album is offered to Radio once, ticked, and an
  untick stays. On a PC that already has VanaSync the songs are marked NEW for a week, like every new album.
- Cover: your 1400 x 1400 WebP, unchanged, at `app/art/A008/cover.webp` (PC) and `assets/vanasync/A008/cover.webp`
  (app). The album and all six songs show it; no song has a picture of its own. The 360 px copy is not used: both
  players keep one cover per album and scale it down.
- None of the six is a Game Sync theme, a default or a bonus.

## 2. Vol. VI — The Linkshell Calls

| Slot | Id | Title | Catalog no. | PC file in `battle-pack/` | App file |
|---|---|---|---:|---|---|
| Solo | 2c61edc3579de86bc1c2fac46c852337 | One Blade Out | 21 | Melodies Vol VI - Solo - One Blade Out.mp3 | G001/21.mp3 |
| Party | 0733747fb0dfcc5660e0e290df3248f2 | Close the Chain | 22 | Melodies Vol VI - Party - Close the Chain.mp3 | G001/22.mp3 |
| Alliance | a3c76d99ec204d8805fde04fe87ad068 | When the Third Horn Sounds | 23 | Melodies Vol VI - Alliance - When the Third Horn Sounds.mp3 | G001/23.mp3 |

- It is a seventh set of G001, credited J-NULL × NØX. Its titles are the bare song names, as you asked; the slot is
  shown where it always was (the menus read "Solo — Vol. VI — The Linkshell Calls — One Blade Out — J-NULL × NØX").
- **Listed between Vol. V and Vol. XX** in the Battle music menu, in the Track assignments menus and in the Library.
  The menu order is its own list in the code and no longer follows the variant number.
- **Vol. XX keeps everything it had:** set key `vxx`, variant 5, catalog numbers 17 to 19, the roles ending in
  `vol6`, its three recordings. Vol. VI got keys of its own (above). A listener who saved Vol. XX, or any other
  volume, hears the same themes after the update; a test pins all 18 older themes to their sets.
- The game's own music is still a choice of the same menu. It stands where it stood, after the Melodies of Forever
  sets and before None (see Questions, 7).
- Cover: your `vol-vi-mini.webp`, unchanged, as the profile cover of variant 6 (`app/art/G001/profile-6.webp` on
  the PC, `assets/vanasync/G001/profile-6.webp` in the app). It shows while one of the three plays. G001's own
  cover is the file it was (same SHA-256) and the other volumes show it.
- Never in Radio, and not an album.
- In the app there is no Game Sync. The three themes are rows of the Battle Themes collection, under a heading
  "Vol. VI — The Linkshell Calls", and play from there.

## 3. Vol. XX

Four entries, no second album or profile:

| Order | Id | Title | Role | Catalog no. |
|---|---|---|---|---:|
| I | 1142a2df610662628fafe558647c4f4e | The First Experiment (Origin Story) | Bonus Track, manual only | 20 (new) |
| II | 274a2e6c19d187180d1f90d1bcac8906 | The Second Experiment (Solo Battle) | Solo | 17 |
| III | 10646fb0b84a20ff58bb82a69c3f74b2 | The Third Experiment (Party Battle) | Party | 18 |
| IV | 725d73fa95b2a5cd9445c26376556032 | The Fourth Experiment (Alliance Battle) | Alliance | 19 |

- The bonus track's title is the one of your consistency note (section 5 there, which supersedes the first label).
  "The First Experiment" is a search alias. "Bonus Track" is a badge beside the title, never part of it.
- II to IV are renamed only. Ids, files, numbers, roles, mode and variant are the ones they had. No G001 number was
  changed.
- **The bonus track is never chosen for the listener.** In the catalog it has no mode, and the player only ever
  picks a battle theme by mode. So no battle set (Vol. XX included), no default, no reset and no profile can play
  it, and it is not in Radio. A test tries every set, group size and sound profile.
- **How a listener plays it on the PC:**
  1. More settings > Track assignments: the Solo, Party and Alliance menus list it with the battle themes, as
     "Bonus Track — Vol. XX — The First Experiment (Origin Story) — J-NULL × NØX". Picking it there is honoured
     while Battle music is on Vol. I, which is the choice that plays the slots' own assignments. With another volume
     chosen, that volume's three themes play. That is how every hand assignment has worked since the battle sets
     came in; the assignment itself is kept either way (see Questions, 5).
  2. Or add it to a playlist of the listener's own (Playlist Mode).
- In the Library it is listed in G001 after the battle themes, with the badge.
- **Cover:** your 512 x 512 PNG as a lossless WebP (the same pixels), as the profile cover of variant 5
  (`profile-5.webp` on both players). The four entries show it while they play, in Now Playing and in Windows Now
  Playing. G001's cover is not touched. A track's own picture (ROOTS) still comes first, then the profile's cover,
  then the set's.
- There is no Vol. XX tile, because Vol. XX is not an album of its own on either player. The PC Library shows one
  cover per set (G001's) beside the set's heading, and the app's shelf shows the Battle Themes collection's. The
  Vol. XX and Vol. VI covers are shown in Now Playing. The Battle music menu is a plain drop-down without pictures.
- In the app the four are the last rows of the Battle Themes collection, under a heading "Vol. XX", the bonus
  first with its badge.

## 4. Title and artist consistency

**How rows were matched.** The player stores no YouTube ids, so each row was matched by its collection and the
song's place and name in it, never by a title alone. Each matched row found exactly one track. Track ids are file
hashes and did not change.

| Collection in your list | Rows | Result |
|---|---:|---|
| Melodies of Forever: Battle Themes Vol. I to V | 15 | 15 updated: "Against the Odds (Solo Battle)", artist J-NULL × NØX |
| Melodies of Forever: Battle Themes Vol. XX | 4 | 3 updated, 1 new (the bonus track) |
| RESONANCE OF VANA'DIEL | 13 | 11 updated (artist J-NULL × NØX). 2 not in the player: Dolph-In, Plume de Chocobo (Interlude) |
| Straight Outta Vana'diel | 10 | 10 updated (artist; a plain apostrophe in 01 and 10) |
| CHAINS OF CREATION | 8 | 8 updated (titles in capitals) |
| GILDED EMPIRE | 12 | 3 updated (04 to 06 without the job after the title), 9 already exact |
| See You Again in Vana’diel | 8 | 6 updated (01 to 04 credited NØX; 03, 06, 07 with their Japanese titles), 2 already exact |
| VANA AFTER HOURS | 14 | 14 updated (no "(VANA AFTER HOURS)" in a title; 13 is EVERLIGHT; ROOTS is J-NULL × NØX) |
| EXPERIMENTAL, J//ZERO, PREVIOUSLY ØN | 28 | not in the player; nothing was imported |
| **Total** | **112** | **70 updated, 11 already exact, 1 new, 30 not in the player, 0 ambiguous** |

- **Album and collection names.** RESONANCE OF VANA'DIEL, CHAINS OF CREATION, GILDED EMPIRE and VANA AFTER HOURS are
  written as in your list. Straight Outta Vana'diel already matched. A battle theme's album is now its volume,
  "Melodies of Forever: Battle Themes Vol. III". The NØX LP keeps its two-language name (see Questions, 2).
- **The older names still find the songs.** Every title or credit that changed is a search alias of its track (for
  all 70, on both players; tests check each one). A title that only changed its capitals needs no alias: the search
  does not mind capitals. The Library's search also looks at a track's album now, since the album left the titles.
- **Separate fields.** Title, artist and album are separate where the player has the fields: Now Playing on the PC
  (title, "by" artist, and a line for the album), Windows Now Playing, and the app's Now Playing. A battle theme
  now shows its collection there too.
- **Single lines.** The player's combined lines read "Title — Artist", and they still do. Menus that mix albums now
  add the album: "HELLO, FOREVER! — NØX | VANA AFTER HOURS". They were not turned into "Artist – Title | Album":
  that changes every menu, list and their sort order on both players (see Questions, 1).
- **Five titles are now each shared by two recordings**, since the album left the titles: Loaded Dice, A Different
  Tomorrow and Beyond the Gold (GILDED EMPIRE and VANA AFTER HOURS), HELLO, FOREVER! and 君と歩いた道 (The Road We
  Walked Together) (the NØX LP and VANA AFTER HOURS). Roots and ROOTS differ by their capitals only. They stay
  separate records with their own ids, and the album tells them apart.
- **Preserve list.** None of its 14 entries was changed. Those that are in the player read as before: A Starlight
  to Remember, Choose to Fight, Just One More Cast (Fishing Theme), A Place to Call Home (Mog House Theme), both
  Plume de Chocobo mount themes, XP FARMING (Limit Break), and the launcher's own songs. The station promos, the
  podcast and Beyond the Next Hill (Venture Theme) are not in your list and are unchanged too.
- **No migration.** The catalog is a data file that ships with the player. A listener's settings hold track ids,
  set keys and album ids, and none of those changed, so nothing is converted on a listener's PC or phone and there
  is nothing to run twice. Going back is the previous catalog file.
- One thing found on the way and fixed: when a battle theme played from a listener's own playlist, Windows Now
  Playing was told "Battle Themes" as its album. It is told the theme's collection now.

## 5. Tests

- **PC player:** 176 Node tests and 100 Python tests pass (157 and 100 before). `tests/handoffs0190.test.js` holds
  the 19 new ones; the older tests that named a changed title were updated to the approved name, not loosened.
  Sixteen deliberate breakages (variants swapped, the bonus given a mode or a slot, a cover missing or G001's
  replaced, a title put back, an alias dropped, the album reordered ...) were each caught by the new tests.
- **PC player in a browser:** `tests/browser-check-0190.mjs`, 48 checks, all pass, twice in a row. Headless Chrome
  158 on Linux against `server.py` with an empty data folder and the real `battle-pack`. In the page's own
  simulator a fight alone, in a party and in an alliance played the right recording with the right title, credit,
  collection line and cover for Vol. I, VI and XX (and alone for II to V); the bonus assigned to Solo by hand
  played; The Dunes played 01 to 06; Windows Now Playing was told title, artist, album and cover; Radio held the six
  Dunes songs once and no battle track; six Library searches, three of them by an older title or credit, found
  their songs; the page reported no error.
- **App:** 83 tests and the TypeScript check pass (79 before). The Battle Themes, Gilded Empire and Radio pages were
  drawn from the app's own components and looked at.

## Your acceptance checklists

**The Dunes**

| Check | PC | App |
|---|---|---|
| Six titles; each track plays from the album, in order | PASS (headless Chrome: each started, right recording) | PASS (player logic with a stand-in decoder); real playback NOT TESTED |
| The six are eligible when The Dunes is selected for Radio | PASS | PASS |
| Cover on the album, track 01, track 06 and in Now Playing | PASS (Now Playing and Windows Now Playing, 01 to 06) | PASS (catalog and picture of the shelf) |
| Switch to another album and back: the right cover | PASS (the cover follows the playing track) | PASS |
| After a restart, no stale art or metadata | the page was reloaded and kept its choice; an updated real install NOT TESTED | NOT TESTED |
| Shipped files match the manifest hashes | PASS | PASS |
| Earlier playlists and Radio choices still load | PASS | PASS |
| A second import reuses the same entries | PASS (ids are file hashes; each is registered once) | PASS |

**Vol. VI**

| Check | PC | App |
|---|---|---|
| Select VI: each slot plays its title, file and cover | PASS (simulator, headless Chrome) | PASS (rows 17 to 19 of Battle Themes) |
| Each cue repeats across its end; leaving the fight returns to zone music | NOT TESTED (the code path is the other volumes') | not applicable |
| Switch to Vol. XX and back, restart: both resolve, the choice persists | PASS | not applicable |
| The web build serves the three MP3s and the WebP after a refresh | not applicable | NOT TESTED (no build was made) |

**Vol. XX** (your numbering)

1. Exactly four entries on each player, original ids intact, titles as in the table: **PASS**.
2. The bonus file matches the SHA-256 and decodes: **PASS**. Manual playback: **PASS** on the PC (assigned to a
   slot, and from an own playlist), **PASS** in the app's player logic, real playback in the app **NOT TESTED**.
   Never assigned by itself and never in Radio: **PASS**. Assigning it changes no default: **PASS**.
3. Fresh and existing settings keep II, III and IV on Solo, Party and Alliance, and earlier choices stay: **PASS**.
4. The four entries show the one cover in Now Playing, and the right cover comes back after another volume or
   album: **PASS** on both. List rows and tiles: see section 3 (neither player has a per-row picture or a Vol. XX
   tile).
5. The existing MP3s, the other profiles and the app's Radio are unchanged: **PASS** (files and ids are pinned).
   Game audio and transitions by ear: **NOT TESTED**.
6. This report. Versions and release: below.

**Consistency**

| Criterion | Result |
|---|---|
| Exact title, artist and album for every unambiguous match | PASS, with one open point: the NØX LP's album name (Questions, 2) |
| The 14 preserve-list entries are untouched | PASS |
| The PC player and the app show the same metadata | PASS (the app's table was written from the PC catalog; tests pin both) |
| Old titles and new titles both find their songs | PASS (all 70, on both players) |
| Japanese, Ø and × display correctly | Ø and × seen in pictures of both players. The Japanese titles are compared character for character by the tests; they were not looked at this round |
| The original and the VANA AFTER HOURS versions stay separate and selectable | PASS |
| Album order, track order and saved settings | PASS |
| Vol. XX I manual only; II, III, IV on their slots; the volume's own cover | PASS |
| Audio paths, file count, hashes and ids unchanged | PASS (no existing media file was touched; ten new MP3s) |
| A second run changes nothing; going back restores the display fields | no migration exists (section 4) |

## Changed paths

PC player (`vanasync/`): `catalog.json`, `battle-pack.json`, `server.py`, `app/core.js`, `app/app.js`,
`app/index.html`, `package.json`, `CHANGELOG.md`, this report; new: `app/art/A008/cover.webp`,
`app/art/G001/profile-5.webp`, `app/art/G001/profile-6.webp`, the ten MP3s in `battle-pack/` named above (the bonus
is `Melodies Vol XX - Bonus - The First Experiment.mp3`), `tests/handoffs0190.test.js`,
`tests/browser-check-0190.mjs`; tests updated to the approved names: `afterhours0180`, `album0120`, `albums`,
`albums0171`, `melodies0130`, `music0100`, `music090`, `nox` (`.test.js`), `test_server.py`, `test_vanasync060.py`.

App: `src/vanasync/catalog.ts`, `src/vanasync/gilded.ts`, `src/vanasync/VanaSync.tsx`; new:
`assets/vanasync/A008/01.mp3` to `06.mp3` and `cover.webp`, `assets/vanasync/G001/20.mp3` to `23.mp3`,
`profile-5.webp`, `profile-6.webp`; tests: `tests/catalog.test.cjs`, `tests/session.test.cjs`,
`tests/render.test.cjs`.

In the app a song's number is the PC catalog's and names its file, so no G001 number changed there either. The
Battle Themes page lists its rows by volume (VI before XX, the bonus first in XX) and numbers them by their place.

## Not tested

- Listening. Every check is about which recording plays and what is shown, not how it sounds.
- Windows itself: the launcher's own VanaSync window (Edge WebView2), the Windows media panel, the in-game HUD.
- A real fight in the game: the page's simulator stood in for the add-on. Loops across a theme's end and the
  return to zone music were not run.
- The app on a phone and the website build of the app. No build was made.
- An update of a real install through the launcher.
- `tests/browser-check-0150.mjs` (0.15.0) was not run or updated; it names album ids from before 0.17.1.

## Questions

1. **Combined lines.** Do you want "Artist – Title | Album" wherever one line is shown, in place of the player's
   "Title — Artist" (with " | Album" added only where a menu mixes albums)? It is a contained change, but it
   reorders menus that sort by title.
2. **The NØX LP's name.** The player shows "また、ヴァナ・ディールで。｜See You Again in Vana’diel". Your list says
   "See You Again in Vana’diel". Which should the players show?
3. **The older spelling NOX is still on the tracks your list does not rename:** XP FARMING (Limit Break) and A
   Starlight to Remember are "J-NULL × NOX" (your YouTube title credits A STARLIGHT TO REMEMBER to DISSØNANCE);
   Choose to Fight, the Fishing, Venture, Mog House and mount themes and the station promos are "J-NULL & NOX"; so
   is the PC page's footer. Tell us the credit for each and they change with the next round.
4. **Dolph-In and Plume de Chocobo (Interlude)** are in your list under RESONANCE OF VANA'DIEL, but the player's
   album has 11 songs and XP FARMING. Are they YouTube only, or should they join the album (then send the files)?
5. **The bonus track in a fight.** Is it right that it plays from a slot only while Battle music is on Vol. I, like
   every hand assignment, and that a chosen volume always plays its own three themes?
6. **The bonus track in the app** is a row of the Battle Themes collection, so "Play all" and "Shuffle" of that
   collection include it. It is never in Radio. Should the app leave it out of "Play all"?
7. **The game's own music in the Battle music menu.** You wrote to keep the native choice first. It stands after
   the Melodies of Forever sets, where it has always been. Should it move to the top?
8. **The launcher's song list** (the launcher's own themes, not VanaSync's catalog) still credits J-NULL × NOX, for
   Straight Outta Vana'diel among others. Should the launcher follow the approved spelling too?

## Release status

Committed and pushed on 2026-12-27: the kit as `084f87e` ("VanaSync 0.19.0: Add The Dunes, Battle Themes Vol. VI and
a Vol. XX bonus track, and use J's approved titles") and the app as `56642ad`. Not published. The PC part goes out
with the next kit release (VanaSync 0.19.0; players have 0.18.0 with kit v0.5.8). The app part goes out with the
next app release (players have app 2.2.12). Hurami decides when.
