# VanaSync 0.17.0: NØX LP tracks 07-08 and one cover per collection (report for J and NØX)

Built 2026-12-23 from two DM handoffs of the same day: "NØX Solo LP, Final tracks 07-08" and "Collection Artwork
Integration Handoff". Both players were changed: the PC player (this folder) and the XIFO app.
Automated tests pass on both. Nothing was listened to or looked at on a real PC or phone yet (see "Not tested").

## 1. Tracks 07-08
- Both MP3s match the SHA-256 in integration_intent.json and decode to the end without errors
  (240.024 s and 184.440 s, 48 kHz stereo). Copied byte for byte.
  - battle-pack/07 - EMPTY MIRROR.mp3   id c4d64554ffeec24a1e3c85af55a2532f
  - battle-pack/08 - EVERLIGHT.mp3      id 433a89f3698067c89bf33972f50b4326  (title 灯火 (EVERLIGHT), the 3:04 recording)
- A006 keeps its id and name and now holds 01-08 in order; 01-06 are unchanged. Artist NØX for 05-08.
  虚ろな鏡 is a search alias of 07.
- Both are ordinary album songs, so they are in Radio with the normal shuffle, no-repeat, promo and hide rules, and
  they are marked NEW by the existing release tracker. Not in Game Sync, not commercials.
- The two track PNGs from this handoff were not imported: the artwork handoff sent later the same day says no song
  has its own picture.

## 2. One cover per collection
- All 13 covers match manifest.json (hash, 1400 x 1400, under 600 KB).
- Layout in both players: `<set id>/cover.webp`.
  - PC player: `vanasync/app/art/<id>/cover.webp`, served at `/art/<id>/cover.webp`. These are the only pictures the
    player serves. A set without the file shows no picture.
  - App: `assets/vanasync/<id>/cover.webp`.
- The cover is the set's picture and the picture of every one of its tracks: Library headings, Now Playing, and the
  picture given to Windows Now Playing (PC) or the phone's media controls (app).
- PC player: before, only A006 had pictures. Now A001-A003, A005-A007, L001, G001-G006 and P001 all show a cover.
  An "art" key on a track or set in catalog.json is ignored.
- No per-song art: the four NØX song pictures and the old A006 picture are no longer referenced anywhere.
- A001 and L001 keep the covers the app already had. On the PC they are the same pictures saved as WebP.
  **A001's existing cover is 1199 x 1312, not square.** It was not cropped, stretched or padded; both players show it
  whole. A square A001 cover from you would replace it with no other change.
- A004's new cover is installed in both players but not shown yet (see 3).

Image counts and bytes actually used:

| Player | Before | After |
|---|---|---|
| PC | 5 files, 10.5 MB (A006 only) | 15 covers, 7.6 MB |
| App | 12 files, 15.4 MB | 15 covers, 8.3 MB |

The old files leave the downloads with this change (they stay in git history): `vanasync/app/art/nox/` (5 files) on
the PC side; in the app the A002-A005 `cover.jpg`, A006 `cover.png`, `01.webp`, `02.png`, `05.png`, `06.png` and
`episode01.jpg` (10 files, 13.6 MB).

## 3. Holiday Specials
- New set **A007 "Holiday Specials"** (the next unused album id). Group album, so it is listed and behaves like
  any album.
- A Starlight to Remember moved from A004 to A007 with the same id (e50fabfc...), the same file and the same
  entry in `replacements`, so it is still listed once and the launcher's Starlight theme is untouched. Its cover is
  the Starlight Celebration Special one.
- A listener's choices follow the song: if Launcher Themes was unticked in Radio, Holiday Specials stays out of
  Radio; if it was ticked, Holiday Specials is in. Playlist Mode set to Launcher Themes now plays Holiday Specials.
  Playlists and hidden songs go by track id, so they are as they were.
- **A004 "Launcher Themes" has no song now** (Starlight was its only one). It stays in the catalog with its new
  cover, and neither player lists it until it has a song. The next ordinary launcher song goes there; the next
  holiday song goes to A007.
- L001 (Launcher Collection) is untouched: it never held the Starlight entry (the album record replaces it).

## 4. Gameplay music in the app
- The 24 songs of G001-G005 are in the app under the PC player's ids, as five collections: Battle Themes (19),
  Fishing, Ventures, Mog Houses, Mounts (2). They can be browsed and played. They are not in Radio and are not
  offered on the Radio page.
- One recording is packaged once: the mount theme Plume de Chocobo (Les Ailes de l'Envol) is byte for byte the
  Launcher Collection's Plume de Chocobo, so the two entries share one file.
- G006 station promos and the podcast show their collection cover.
- The app's download grows by about 108 MB for the game music, plus 15 MB for tracks 07-08.

## Tests
- PC: Node 138/138, Python 95 OK. New checks: 01-08 in order and complete; no "art" key anywhere in the catalog;
  every set has a valid cover file; every track shows its set's cover; only `/art/<id>/cover.webp` is served (the
  old `/art/nox/...` addresses and path tricks answer 404); Starlight is in A007 once with its old id; an empty album
  is not listed; the Radio and Playlist Mode carry-over.
- App: 77/77, tsc --noEmit clean. The catalog test resolves every packaged file and checks each id against the
  file's hash.

## Not tested
- Listening: the endings of 07 and 08 (EVERLIGHT past おかえり). The files are the supplied ones, unaltered.
- The covers on screen in the PC player, in Windows Now Playing, and in the app on a phone.
- The app has not been built or released with these changes.

## Open points for J and NØX
1. A square cover for A001, if you want one.
2. The holiday id is A007. Say so if you had another id in mind before it ships.
