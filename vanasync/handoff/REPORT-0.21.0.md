# VanaSync 0.21.0: Boss Chronicles Vol. 01 (27 December 2026)

Built from J-NULL and NØX's *Boss Chronicles Vol. 01* delivery and the Pilot Handoff v1.4. Add-on 0.8.1, companion app album A009.

## What plays when

| Fight | Track | Id |
|---|---|---|
| Guivre | The Tunnels Have Teeth \| BOSS-001 | `2b190d9a7646adcb2a7902a1fa92cf22` |
| Shadow Lord, first form (nation mission 5-2) | A Throne Built on Sorrow \| BOSS-002A | `a8fb0eb71cb8e3d150e5f6e3c315616b` |
| Shadow Lord, second form | When the Crown Breaks \| BOSS-002B | `5f2fa97a978bb7917a386ba7e0e00bd6` |
| Victory (off by default) | VanaSync Boss Victory Fanfare \| FAN-001 | `73d37f318716d69c13e26110a5c93d6e` |

- Album: *Melodies of Forever — Boss Chronicles Vol. 01*, artist J-NULL × NØX, id **A009**, in J's listening order. MP3s unchanged; the 512 x 512 cover is stored without loss as WebP.
- **Never on Radio**, in the player and in the companion app: not offered, not listed, never shuffled in, whatever is saved.
- Manual listening: Playlist Mode, a playlist or a menu in the player; the album's page in the companion app.
- HUD: J's crown skull in all four looks (standard, Crystal, Crayon NOX, VSR) while a boss theme has the music.
- Boss Encounter Melodies and the Fanfare are both off until the player turns them on.
- Fanfare: a confirmed win only, once per fight, 2.5 seconds after it (the player can set the wait). Not after zoning out, a loss or a restart; then the usual music.

## Tested (all passed)

- 197 player tests, the VanaSync host's Python tests, and the companion app's tests.
- A real browser against the real host with a made-up game state: the boss theme ends 0.5 s after the win, the fanfare is heard about 2.7 s after it and plays whole (8.45 s), a set wait is kept, and no fanfare comes after leaving the area.
- Radio does not list the album; Playlist Mode does, in order.

## Not tested

- A real fight in the game, on Windows, with someone listening. J and Hurami still have to do this one.

## Limits

- FINAL FANTASY XI's own level-up fanfare is shown as not available: VanaSync has no way to play it that is known to be safe.
- The fanfare only plays in Game Sync.
