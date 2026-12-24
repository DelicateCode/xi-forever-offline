# VanaSync 0.17.1: final album numbering A001-A006 and the square Resonance cover (report for J and NØX)

Built 2026-12-24 from the DM handoff "VanaSync 0.17.0 — Response to integration report", revision 1.2
(`README_HURAMI_AI.md`, `album_id_migration.json`, `manifest.json`, `A001/cover.webp`). Both players were changed.
The version is 0.17.1, so that it cannot be mixed up with the 0.17.0 that this numbering replaces.
Automated tests pass on both. Nothing was looked at or listened to on a real PC or phone (see "Not tested").

## Where things stood before
- **Released to players:** kit v0.5.7 with VanaSync 0.16.1, app v2.2.11. There A004 is Launcher Themes (with A Starlight
  to Remember), A005 Gilded Empire, A006 the NØX LP (01-06).
- **Staged, never published:** 0.17.0 (A007 Holiday Specials, A004 empty). Only the team's machines have it.
So players go from the released state straight to the final ids. Both states are handled.

## 1. A001 cover
- `A001/cover.webp` matches the manifest: sha256 89bbafca...e825b0, 581,488 bytes, 1400 x 1400 WebP.
- Installed at `vanasync/app/art/A001/cover.webp` (PC) and `assets/vanasync/A001/cover.webp` (app). The old
  1199 x 1312 picture is gone from both (PC: replaced; app: `cover.jpg` removed).
- The PC player serves every picture with `Cache-Control: no-store`, so no old cover can be shown from a cache.
  In the app a cover is a bundled asset, replaced with the app build.

## 2. Final ids, both players

| Final id | Album | Was | Tracks |
|---|---|---|---|
| A001 | Resonance of Vana'diel | A001 | 12 |
| A002 | Straight Outta Vana'diel | A002 | 10 |
| A003 | Chains of Creation | A003 | 8 |
| A004 | Gilded Empire | A005 | 12 |
| A005 | また、ヴァナ・ディールで。｜See You Again in Vana’diel | A006 | 8 |
| A006 | Holiday Specials | A007 | 1 |

- The old Launcher Themes record is removed. Before removing it, it was checked to be empty in the staged catalog.
- No A007 anywhere: no record, no cover folder, no test fixture that treats it as current.
- L001, P001 and G001-G006 are untouched (ids, members, covers).
- No old id is served as an alias.

### How the catalog and covers were moved (README 3A)
- A snapshot of the old catalog was taken first (per set: name, track numbers, track ids, titles; per cover: sha256;
  the replacements). Every new record was built from that snapshot in one pass: A005->A004, A006->A005, A007->A006.
  Nothing was renamed on top of a live id.
- Checked against the snapshot afterwards: the same 84 track ids, each set's tracks in the same order under the
  moved id, no id twice, the two launcher replacements unchanged (by track id).
- Covers were read into memory from the old ids first, then written: final A004 has the bytes old A005 had
  (40cf32c2...), final A005 those of old A006 (868862e4...), final A006 those of old A007 (b333371f...). The old
  Launcher Themes cover and the A007 folder are gone. All other covers are byte for byte what they were.
- PC catalog revision: `"version": 4` in catalog.json (3 before).
- The 0.17.0 mechanism that tied Holiday Specials to Launcher Themes (`splitFrom`) is removed; the settings move
  below does that job now, and with A004 reused it would have pointed at Gilded Empire.

### Audio: nothing moved, nothing re-encoded
- PC: audio lives in `battle-pack/` under file names that never held an album id. Unchanged.
- App: all 94 MP3s have the same paths and the same sha256 as before the change.
- **One thing to know about the app:** its audio folders were named after the album id of the day
  (`assets/vanasync/A005/01.mp3` ...). Because the audio stays where it is, a folder is now only where a recording
  was first packaged, not its album: `A005/` holds Gilded Empire (album A004), `A006/` the NØX LP (album A005),
  `A004/01.mp3` A Starlight to Remember (album A006). Covers do follow the id (`<album id>/cover.webp`). This is
  written at the top of `catalog.ts` and pinned by a test. If you would rather have the folders follow the ids,
  say so: it is a rename with the same bytes, and the tests would catch a slip (a track's id is its file's hash).

## 3. Saved settings (README 3B)

### PC player
Audited every saved field. Four name an album: Radio's ticked albums (`radio`), the albums Radio was already
offered (`radioKnown`), the Playlist Mode album (`active: "set:..."`) and an album's shuffled order (`albumOrder`).
Everything else goes by song id (playlists, slots, zone choices, hidden songs, the NEW tracker, podcast places) and
is not touched. The host's `prefs.json` is a copy of the same settings; the server never reads album ids from it.

- **Marker:** `catalogVersion: 2` in the saved settings (`CATALOG_VERSION` in `app/core.js`). Settings without it
  are from before the renumbering.
- **The move** (`finalAlbums` in `app/core.js`) runs when settings are read, before anything else uses them. It
  reads the saved values and builds the new ones in one pass (A005->A004, A006->A005, A007->A006), never one
  replacement on top of another. The result carries the marker, and settings with the marker are never moved again.
- **Old A004 (Launcher Themes):** its Radio tick and its shuffled order go to final A006 (Holiday Specials), unless
  the settings already know Holiday Specials as A007 (the 0.17.0 state). Then the A007 value wins and the stale
  A004 entry is dropped. Playlist Mode on old A004 becomes Holiday Specials in either state. Old A004 is never
  mapped to final A004.
- **Which source state:** the settings had no revision before, so the two source states are told apart by
  whether A007 is known. The map for A005 and A006 is the same in both, so there is no case that needs a guess.
- **Atomic:** the settings are one JSON value, written whole (one `localStorage.setItem`; the host's copy through
  a temporary file and a rename). An interruption leaves the old value as it was, still unmarked, and the next
  start moves it again from that same value.
- **Backups:** the settings from before the move are kept once, in the window's storage as
  `vanasync.settings.v1.before-0.17.1` and beside the host's copy as `prefs.before-0.17.1.json`.
- **Rollback:** an older VanaSync reads album ids the old way, so going back means the older version together
  with those two kept copies. Ids alone must not be rolled back.
- **Limit:** if someone opens migrated settings with an older VanaSync and saves, the older player drops the marker
  while keeping the new ids. Opened again with 0.17.1 they would be moved a second time. Only a deliberate
  downgrade does this; the kept copies are the way back.

### App
No saved preference names an album: the app keeps song ids only (favourites, playlist, Radio exclusions,
history, last queue, podcast places). So there is nothing to move and no marker is needed. A test pins this, with
the note that a preference holding an album id would need a marker and a one-time move like the PC player's.

## 4. Tests
- PC: Node 146/146, Python 97 OK.
  - New file `tests/albums0171.test.js` (9 tests): the six albums and their names; cover hashes per final id; a
    settings fixture of the released player (Radio ticks, Playlist Mode on Gilded Empire, shuffled orders) lands on
    the same albums; unticked stays unticked; each old Playlist Mode id; the 0.17.0 state with a stale A004 entry;
    saving and loading again changes nothing; marked settings keep their ids; fresh installs and odd values;
    a listener who never had Launcher Themes.
  - Each of these was checked to fail when the move is broken on purpose (8 ways: no move, marker ignored, marker
    not written, old A004 dropped, stale A004 winning, Playlist Mode not moved, order not moved, a chained map).
  - Python: the albums run A001-A006 with their names, Starlight in A006 with its cover, an empty album is not
    listed, the host keeps the pre-move copy once.
- App: 78/78, `tsc --noEmit` clean. The catalog test resolves every packaged file, checks each track id against its
  file's hash, the cover hash per final id, and the audio folder of every Gilded Empire, NØX and Starlight track.

## Not tested
- The move on a real player's saved settings on a PC (the fixtures are built from the real catalog, but they are
  fixtures). Rollback on a real install.
- The covers on screen: PC lists, Now Playing, Windows media controls; the app on a phone and its media controls.
- Listening to the endings of 07 and 08 (EVERLIGHT past おかえり).
- The app has not been built or released with these changes.

## Release status
Committed and pushed in both repositories on 2026-12-24 (kit `ad3ef99`, app `ae700ff`). Not published: players get
it with the next kit publish and the next app release.
