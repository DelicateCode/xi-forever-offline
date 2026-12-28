# VanaSync 0.20.0: Boss Chronicles pilot (report for J-NULL and NØX)

Built 2026-12-27 from `VanaSync_Boss_Chronicles_Pilot_Handoff_v1.3.zip` (v1.1 is replaced by it). Kit base `71de680`, server
`40b77d733e`. VanaSync 0.19.1 -> 0.20.0, add-on 0.7.1 -> 0.8.0. **Built and tested without the game. Neither fight has been
played with it, and nobody has listened to it in the game.** Off by default. No recording was added.

## The ids, from this server's own data

| Boss | Zone | Server ids | Battlefield |
|---|---|---|---|
| Shadow Lord, first form | 165 Throne Room | 17453057, 17453058, 17453059 (one per area) | SHADOW_LORD_BATTLE |
| Shadow Lord, second form | 165 | 17453060, 17453061, 17453062 (same areas) | |
| Guivre | 174 Kuftal Tunnel | 17490234 | none |

Source: `data/zones/throne_room/mobs.yaml`, `data/zones/kuftal_tunnel/mobs.yaml`, `shadow_lord_battle.lua`. Not yet read in a
live game. No server file was changed.

## How a fight is known (addons-src/vanasync/boss.lua, read only)

- **Shadow Lord:** you have the Battlefield status AND one of those exact ids stands near by, alive. No drawing, target or HP.
  The first form falling is an intermission, never a victory. Once the cutscene begins the game keeps the music until the
  second form's own id stands there and the cutscene is over. Victory is the second form's death status, never 0% HP (he
  stands on at 0% until his last move).
- **Difference from your brief:** the client cannot see event 32004 or the battlefield's WON flag. The event is taken from the
  game's cutscene state, the second phase from the second form's id. If you want the server's own signals, that is a server
  change for Hurami to decide.
- **Guivre:** the same rule as battle music: you are drawn on him, or he fights your party while you are drawn (with
  `/vanasync battle aggro`, also undrawn). One second after the last contact it is over.
- `/vanasync boss` shows part, state, HP and id. `/vanasync debug` writes every change with its time: the log you asked for.
- HP goes to the host apart from the state (`/api/game`, `bossHp`), null when not known. Nothing acts on it; no HP rules.

## What the player does

- Game Sync > Boss Encounter Melodies: on/off, a choice for every boss, and for each boss Same / the game's own / VanaSync
  version / Custom selection, a whole-fight track and Part I / Part II, Listen, reset one, reset all.
- It is an overlay inside the one place that chooses music (`select()` in core.js). It works in Game Sync, and in a playlist
  or Radio set to switch to battle music. It writes nothing outside its own `bosses` settings.
- The same track for both parts carries on after the cutscene. After the fight no ordinary battle theme starts.
- The skull follows the badge rules there were: shown in Game Sync, hidden with "one small badge" off. Four looks, drawn here.

## To release your three recordings

Send the masters with title, artist and album. Each goes into the catalog like any track; its id is then written in one place
(`BOSSES` in `app/core.js`, `tracks`). "VanaSync version" uses the game's own music until then. Markers and outros are not
built: parts change with the player's crossfade, or start directly after the cutscene.

## The 62 tests

| Part | Automated | In the real game |
|---|---|---|
| SL01-SL18 | PASS on made-up reports (all three areas) | NOT RUN |
| SL19, SL20 | - | NOT RUN (needs the recordings and a real fight) |
| GV01-GV06 | PASS on made-up reports | NOT RUN |
| UI01-UI06 | PASS; re-linking a missing file and switching profile NOT RUN (the player has one profile) | NOT RUN |
| UI07 | Listen refuses while your music or a fight is on | NOT RUN |
| A01-A03 | repeat is the player's own loop; no markers or outro exist | NOT RUN |
| A04 | a missing file gives the game's music: PASS | NOT RUN |
| R01-R05 | PASS (R05: one registered boss per zone, so two cannot meet) | NOT RUN |
| R06 | the app was not changed | - |
| HUD01-HUD05, HP01-HP05 | PASS on the add-on's own code | NOT RUN |
| COMP01-COMP06 | PASS: with the feature off, or outside a registered fight, the plan and the add-on's messages are identical | NOT RUN |
| COMP07, COMP08, QA01 | - | NOT RUN (your review, on Windows) |

Runs: 189 Node tests, the Python tests, and a page check in headless Chrome with real files (`tests/browser-check-0200.mjs`).
From the add-on's report to sound: Part I about 0.3 s, Part II about 0.3 s, on Linux.
