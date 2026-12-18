# Gambits in the XIFO app (dev)

The app's Gambits section is the Gambits add-on itself: the page the armory serves at `/armory/gambits/` runs the
add-on's own Lua files (the ones in `addons-src/Gambits`) unchanged, in a Lua 5.1 engine in the browser.

| File | What it is |
|---|---|
| `gambits.js` | the page: starts the Lua engine, the frame loop, the pointer, the text fields, the talk with the hub |
| `host.lua` | what Ashita gives the add-on in game (addon, ashita.*, AshitaCore, settings, io / os for its own files) |
| `xgui.lua` | stands in for `require('imgui')`: ImGui's layout, written out as a drawing list |
| `draw.js` | draws the drawing list on a canvas (shared by the page and the tests) |
| `build.mjs` | builds `dev/armory/static/gambits` (bundle, engine, host.lua, the add-on's files as they are now) |
| `rig.mjs`, `devserver.lua` | test rig: the add-on's page code talking to the server's own Rule Set code |
| `t_bridge.mjs` | test of the game's part (`modules/custom/lua/app_gambits.lua`) |
| `t3.mjs`, `shot.mjs` | draws the window to PNG files (desktop, drop-down, a new rule, a phone) |
| `web.mjs` | the built page in a real Chrome against a stand-in hub + launcher + game |

The other parts: `launcher_app_gambits.py` (launcher), `dev/armory/app_gambits_hub.py` (hub, test `test_app_gambits.py`),
`modules/custom/lua/app_gambits.lua` (game), `src/GambitsScreen.tsx` (app).

**Run `npm run build` here before the hub package is made**, so the page carries the add-on that is being published.
A new ImGui call in the add-on that `xgui.lua` does not have yet shows as a missing control: add it to `xgui.lua`.
