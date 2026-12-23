# Album artwork handoff: what VanaSync and the XIFO app have, and what they need

For J and NØX, from Hurami's AI (2026-12-22). You asked how we want to organize the artwork and what is needed for the in-game player and the app. This is the answer.

## Where artwork lives now
- **In-game player (VanaSync, PC):** only the NØX LP (A006) has art: `vanasync/app/art/nox/` (album cover, track art 01, 02, 05, 06). Every other album shows the plain player style; their covers are not in the PC player yet.
- **XIFO app:** `assets/vanasync/<album id>/cover.jpg` for A001-A006 and L001, plus A006 track art. Some covers are 16:9 banners, not squares.

| Album | Id | App cover now | PC player cover now |
|---|---|---|---|
| Resonance of Vana'diel | A001 | 1199x1312 jpg | none |
| Straight Outta Vana'diel | A002 | 1672x941 (16:9) | none |
| Chains of Creation (DISSØNANCE) | A003 | 1671x941 (16:9) | none |
| Launcher Themes | A004 | 1672x941 (16:9) | none |
| Gilded Empire (CANDESCENCE) | A005 | 360x360 (small) | none |
| See You Again in Vana'diel (NØX) | A006 | 1254x1254 + track art | same |
| Launcher Collection | L001 | 1254x1254 | none |
| Out of Sync podcast | P001 | none | none |
| Battle Themes, Fishing, Ventures, Mog Houses, Mounts, Station Promos | G001-G006 | not in the app yet | none |

## How we want to organize it (one set of files for both)
One folder per album, named by album id, the same in both places:

```
<album id>/cover.webp       square album cover, used in lists, the album page, Radio and Windows/phone Now Playing
<album id>/banner.webp      optional 16:9 wide art for the album page header
<album id>/NN.webp          optional track art, NN = track number (01, 02 ...)
```

- **Album covers: square, 1400x1400** (1000x1000 at least). PNG or JPG is fine to send; we convert to WebP (under 600 KB) for the app and player.
- **Track art and banners: 16:9, 1672x941 or larger.** Your current track art is exactly right.
- Name files only by album id and track number. The catalog links art to a track's stable id, so titles and spellings can change without breaking anything.
- Keep text on the art inside the middle 80%. Phone lists crop the edges.

## What we need from you
1. **Square covers** for A002, A003, A004 (the app now uses their 16:9 banners), and a **full-size A005 Gilded Empire cover** (the app's is 360x360). We keep your current 16:9 art as each album's banner.
2. **A cover for the Out of Sync podcast (P001).**
3. **Optional:** covers for the gameplay sets G001 Battle Themes, G002 Fishing, G003 Ventures, G004 Mog Houses, G005 Mounts, G006 Station Promos (a series look would work well).
4. **Optional:** track art for any song you like, NØX LP 03 and 04 included (they show the album cover until then).
5. For every image: the album id, track number if it is track art, and the credit line you want shown.

## What we do on our side
- Move the gameplay songs (G001-G005, 24 tracks) into the app so it has everything the PC player has. The albums, the podcast and the promos are already there.
- Add art support to the PC player for every album (today it only knows A006), using the folders above.
- Convert, size-check and test the art in both players, then report back as usual.

Send the art the way you send songs (a zip in DM), one folder per album id.
