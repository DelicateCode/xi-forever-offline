# VanaSync 0.16.1: NØX solo LP tracks 04-06 (report for J and NØX)

Built 2026-12-22 from the three DM handoffs (Track04 The Road We Walked Together, Track05 CHASE THE WIND v6, Track06 CRYSTAL LINE).
Not yet committed or tried in the live game.

## What was done
- All six supplied files match the SHA-256 in each integration_intent.json. Copied byte for byte, no re-encoding.
  - battle-pack/04 - The Road We Walked Together.mp3   id bc73b7568819cd4a5724d552c0a8d8ce
  - battle-pack/05 - CHASE THE WIND.mp3                id 3b50b306462fdf3ce701f9d8dc874a49
  - battle-pack/06 - CRYSTAL LINE.mp3 (full 4:39)      id e7120f7cf29ab3810cfafacf41eaf9a3
  - app/art/nox/05_CHASE_THE_WIND.png, app/art/nox/06_CRYSTAL_LINE.png (track art only; served by server.py)
- catalog.json A006 keeps its id, so saved playlists, Radio choices and hidden tracks carry over.
  - Name reconciled to the bilingual title「また、ヴァナ・ディールで。｜See You Again in Vana’diel」; the old long name and THANK YOU VANA'DIEL! are kept as aliases.
  - Album artist NØX, with NOX as an artist alias. 01-04 keep their NOX credit, files, ids and art; 05-06 are credited NØX.
  - Track 04 has no separate art and shows the album cover (as 03 does). The shared album cover is unchanged.
- Radio: they are ordinary album songs (group album), so they join the Radio pool with the normal shuffle bag and no-repeat, promos, hide/restore rules.
- NEW badge: the existing release tracker marks them NEW on first start (one notice).
- Re-applying is idempotent: the ids come from the file hashes, so a second copy is the same record.
- Not touched: Game Sync, launcher themes and music, commercials, other albums, listener settings.

## XIFO app (companion)
The same three songs and the two artworks are in the app's A006 album (assets/vanasync/A006/04-06), with the album artist NØX. They reach players in the next app release.

## Tests
- Node 134/134 (nox.test.js now checks 1-6 in order, the NOX/NØX credits, one album, "6 of 8 tracks available", Radio with an opt-out).
- Python 93 OK (8 add-on tests skipped: no lupa on the PC). The server test checks the six titles, the art paths and serving both PNGs.
- App: tsc --noEmit clean.

## Not tested
Real playback on Windows (full 4:39 ending of CRYSTAL LINE, artwork in Windows Now Playing), and the app on a phone.
