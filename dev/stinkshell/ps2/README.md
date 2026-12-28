# PS2 StinkShell host service

## Local Play

Reopen the updated launcher and press **Play** or **Start World**. It starts the worker in the background after the local map starts, using the configured server folder. There is no extra window or command to run. Look for "PS2 StinkShell ready" in the launcher log. Use **/say !ps2** in game and choose **StinkShell** to opt in. Starting the world makes no relay connection by itself.

The worker stays available when a game client leaves a waiting world. It shuts down on world cleanup, launcher exit or map exit. Play There skips it. An already-running standalone worker keeps ownership until you stop that worker yourself. The desktop Ashita chat option is independent.

For the development shortcut, reopen **FFXI Solo**. For packaged users, build a new launcher with the updated launcher_gui.pyw and include the worker in the kit. The old Windows helper Start-Local-Chat.cmd is a manual fallback for older launchers using C:\ffxi-local\server.

## Standalone host without the GUI launcher

For a separately managed Hub or headless server, use Python 3.9 or later with system TLS support. No extra packages, game client, database connection or listening port are needed.

1. Install the matching Lua changes. Place `ps2_stinkshell.py` outside the game directory. Run it as the same nonadministrative account as `xi_map`.
2. Pass the absolute path to `ps2chat` under the map server's working directory. Use a separate private directory per world. Only the map and worker accounts should have access. On Windows restrict folder access using NTFS permissions.
3. Keep the entire `ps2chat/` tree out of release packages, source control, public backups, web roots, file sync and world exports. The worker writes a local `.gitignore` before creating keys. Archive tools can ignore Git exclusions. Preserve `ps2chat/keys/` privately across upgrades so names and moderation stay attached to each character.

Example for a Windows console

```powershell
python -B C:\XIFO-tools\ps2_stinkshell.py --spool C:\ffxi-local\server\ps2chat
```

Example Linux systemd unit. Replace the account and both paths to match the host. Install only on worlds whose host opts in.

```ini
[Unit]
Description=PS2 StinkShell chat
After=network-online.target

[Service]
User=ffxi
UMask=0077
ExecStart=/usr/bin/python3 -B /opt/xifo-tools/ps2_stinkshell.py --spool /srv/ffxi/server/ps2chat
Restart=on-failure
RestartSec=5
NoNewPrivileges=true
PrivateTmp=true

[Install]
WantedBy=multi-user.target
```

Run one worker per spool. Its `ready.txt` timestamp refreshes every five seconds and indicates that the worker is running. Startup discards requests left over from previous runs. Relay availability is checked only when a character joins.

## Character identity and privacy

The matching Lua module writes five fields in each request, `epoch|verb|name|generation|text`. It persists the nonsecret marker `COOP_PS2_CHAT_ID` in the world's `char_vars` for the lifetime of that character. This positive one-to-nine-digit value distinguishes characters when the Hub reuses a character ID. Each request must match the name and generation of the current join.

The relay key lives only in `ps2chat/keys/<charid>-<generation>-<name>.key`. No key is stored in `char_vars`. A replacement character receives a separate key even if the ID and name match. Mailbox cleanup leaves all keys intact. Update Lua and the worker together. Older four-field requests are ignored.

## What leaves the world

An explicit join from `!ps2 chat` or `!ps2 join public` sends the character name and a random per-character identity key to `https://chat.xiforever.com`. Wait for the assigned screen name. **Confirmed controller quick messages, `!sl message` and `!ps2 say message` are public** across worlds, web, mobile and Discord. Regular game chat stays in the game. The Lua side accepts up to 100 printable ASCII characters, excluding pipes and leading command markers. The worker starts polling at the relay's join cursor and discards initial room history. It displays accepted messages via the relay echo and respects bans, mutes and rate limits. It never retries an uncertain send.

`!sl leave` stops chat. Unsent messages are discarded. A request already sent may still complete. The relay expires online presence after roughly 70 seconds. A worker heartbeat over 15 seconds old or missing character keepalives for 45 seconds ends the session. A restart, lost connection or new login requires a fresh join. The worker retries busy mailbox files in order. It allows 32 active characters per world. During bursts it skips older lines after 64 queued responses and gives a busy notice.

## Offline check

Run `python -B test_ps2_stinkshell.py -v` in this folder. In a patched kit checkout also run `python -B test_ps2_play.py -v`. The tests use temporary mailboxes with HTTP disabled. They need neither the server nor network access. For a later supervised integration check, verify the assigned name, one echo per message, no pre-join history, and no delivery after leaving with two consenting test players.
