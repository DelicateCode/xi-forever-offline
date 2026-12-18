# VanaSync 0.15.0: Windows Media Controls (revision 3) and Gilded Empire 01-06, 2026-12-17

For J. Built on 0.14.1 (Gilded Empire 6 of 12). Everything below marked PASS was run with automated tests and a
headless Chrome run of the real player against the real host. **No real keyboard, headset, Bluetooth device, Stream
Deck or Windows media panel was used, and nothing was tried in the game.** Those rows say NOT TESTED and are for a
person at the PC.

## 1. What was already there
- The player is a web page. Its window is Microsoft Edge in app mode (standard window) or Edge WebView2 through
  pywebview (themed window). Audio is two HTML audio players (music and ambience) that crossfade.
- No Windows media integration existed. Because the page plays HTML audio, the browser already registered a media
  session with Windows by itself, with no rules: a media key could pause whatever was playing, **Game Sync included**.
  That is the main thing this version fixes.
- Minimum system: whatever runs current Edge / WebView2 (Windows 10 and 11).

## 2. How it is done
- The browser's Media Session API. Edge and WebView2 hand a page's session to Windows System Media Transport Controls,
  so keys reach the player while FFXI has the focus. One page, one session: crossfades cannot make a second one.
- No helper program, no GetForWindow bridge, no global key hook. Windows alone decides which app the keys go to. The
  player never asks for the session back (no timer, no refresh, no reconnect handling does that).
- `app/media.js` holds the rules (pure code, tested alone). `app/app.js` reads the player's state, tells the browser,
  and presses the player's own buttons. A key therefore does exactly what the button on the screen does.

## 3. Rules as built
| Mode | Play / Pause / Stop | Next / Previous | Shown to Windows |
|---|---|---|---|
| Playlist | yes | yes, when the list has more than one playable song | title, artist, album |
| Podcasts | yes | Next unless on the last episode, Previous unless on the first | episode title, artist, series |
| Radio | yes | Next from the rotation; Previous once something was heard | title, artist, album |
| Game Sync, Fishing, Venture, Mount | handlers that do nothing | not offered | nothing |

- Every command is checked against the mode again at the moment it runs. A press made in one mode is refused in any
  other, and still refused after returning to the first mode.
- The same command twice within a quarter second counts once (held keys, devices that report a press twice).
- Stop pauses and keeps the place: the player has no Stop of its own.
- Before the music is started, and after "Game music" (F8), nothing answers.

## 4. Settings > Media controls
| Switch | Default | Off means |
|---|---|---|
| Enable hardware media controls | on | keys do nothing; on-screen buttons still work |
| Windows Now Playing integration | on | no title, artist, album or play state is published |
| Remember podcast position | on | no place is saved or restored; kept places are cleared |
| Control VanaSync volume independently | off | (on: three shortcuts you choose change only the player's volume) |

All four take effect at once and are kept after a restart. Existing settings are untouched.

## 5. Podcast places
- Each episode keeps its own place by its stable id (the audio's id), saved every ten seconds while it plays and at
  pause, skip, mode change and when the window closes.
- An unfinished episode goes on from its place. **Start over** plays it from the beginning and forgets the place.
- The first 5 seconds keep no place; the last 10 seconds mean it is finished; an episode heard to its end is cleared.
- A place that is missing, not a number or out of range starts at the beginning.
- Opening the player never starts a podcast: Podcasts waits for Play.
- Kept per PC (with the player's other settings). There are no listener profiles in the player, so not per profile.

## 6. Results
Simulated = the handler the page gave the browser was called, which is what the browser does on a key press.

| Check | Result |
|---|---|
| Game Sync in a fight: Pause, Stop, Play, Next, Previous all leave the battle theme playing | PASS (simulated) |
| Game Sync: Next / Previous not offered, nothing published | PASS (simulated) |
| Playlist: title, artist, album published; all five commands | PASS (simulated) |
| Playlist: Next and Previous one item per press; two reports of one press move one item | PASS (simulated) |
| Pause keeps the place; Play goes on from it; Pause while paused does nothing; Stop pauses | PASS (simulated) |
| A Playlist press arriving in Game Sync does nothing, and is refused after returning to Playlist | PASS (simulated) |
| Radio: Previous not offered before anything was heard; Next; Previous returns to the song before; Next goes on | PASS (simulated) |
| Podcasts: place kept, restored after reopening only when Play is pressed, Start over | PASS (simulated) |
| Podcasts: Next / Previous between episodes | NOT TESTED (only one episode exists; the rule is unit-tested) |
| Each switch alone, both Windows switches off, mixed, kept after restart | PASS (simulated) |
| Remember podcast position off: nothing kept, starts at the beginning after restart | PASS (simulated) |
| Own volume shortcuts: up, down, mute and back; nothing in Game Sync; nothing when switched off | PASS (simulated, keys typed into the player window) |
| No errors on the page | PASS |
| Multimedia keyboard keys with FFXI focused | NOT TESTED |
| Bluetooth headphones / earbuds, gaming headset buttons, Stream Deck | NOT TESTED |
| Disconnect and reconnect a device while playing, paused, and in Game Sync | NOT TESTED |
| Spotify or YouTube open at the same time; switching the active session back and forth | NOT TESTED |
| Windows media panel shows and clears the text as described | NOT TESTED |
| The themed (WebView2) window behaves like the standard one | NOT TESTED |
| In game: zone changes, combat, Fishing, Venture, mounting with keys pressed before, during, after | NOT TESTED |
| System volume and mute in every mode leave the player's slider alone | NOT TESTED (nothing in the player listens to them) |
| PC restart with an episode half heard | NOT TESTED (page reload tested) |

Automated: Node 131 pass, Python 90 pass, headless Chrome `tests/browser-check-0150.mjs` 46 of 46 and
`tests/browser-check-0120.mjs` 40 of 40 (its restart check now presses Play, as the new rule asks).

## 7. Limits, and the smallest next step for each
- **A page cannot give its media session back while it makes sound.** In Game Sync Windows may still list the player by
  its window name, and if Windows picks it, a media key goes to the player and does nothing (it is not passed on to
  Spotify or another app). Next step if that matters in practice: a small native helper that owns the session, which
  is a different architecture.
- **Play and Pause cannot be hidden from Windows** for a page that plays audio; in Game Sync they are present and do
  nothing. Next and Previous really are withdrawn.
- **No artwork** is published: the player holds no cover files. Next step: add covers to the catalog, then publish them.
- **The volume shortcuts need the player's window to have the focus.** A page cannot see keys typed into the game.
  In game, the VanaSync icon's own volume control does this already.
- **Radio's history is per session** (50 songs), so Previous is not offered right after a restart.
- With Now Playing switched off, Windows may still show the player's name while it makes sound. That part belongs to
  the browser.

## 8. Gilded Empire 01-06
- Installed 01-04 matched your SHA-256 list, so only 05 Borrowed Monsters — Blue Mage and 06 Loaded Dice — Corsair
  were added (both hashes match). One album, 12 rows, six playable, six Upcoming. Reads "6 of 12 tracks available".
- Headless Chrome: 01 to 06 play in order, Strings Attached into Borrowed Monsters into Loaded Dice; Next after 06
  goes to 01 and never to 07-12; each of the six is in Radio's rotation once. Running the import again changes nothing
  (the catalog is rebuilt from the same list each start).
- NOT TESTED: listening to the tracks, shuffle and repeat at the end of 06 by ear.
- Not done: act headings in the album list (the acts are in the catalog's notes).

## 9. Switching it off and going back
- Switch off: Settings > Media controls, untick the first two boxes. The keys then do nothing in the player and nothing
  is published.
- Roll back the code: copy each `*.before-vanasync0150` file back (app/app.js, app/core.js, app/index.html, server.py,
  package.json, CHANGELOG.md, tests/podcast0120.test.js, tests/browser-check-0120.mjs) and delete app/media.js,
  tests/media0150.test.js and tests/browser-check-0150.mjs. Saved settings need no change: the older player ignores
  the new ones.
