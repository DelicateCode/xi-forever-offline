# World Monitor in XI Forever Offline

This kit includes [kenny-wong's XIFO World Monitor 2.97.0](https://github.com/kenny-wong/xifo-world-monitor/releases/tag/v2.97.0)
from commit 80aa91197241e22d771d94b1404d01fec8e961ff under GNU GPL v3. See [LICENSE](LICENSE),
[the upstream README](README.md#license) and [Atlas map credits](atlas/source/README.md).
The kit includes the Python program, UI, tools, server add-on and all of atlas/public.
The full source at the tag also includes tests, artwork, screenshots and Atlas build inputs.
The kit keeps its !newyear help and adjusts the default command examples for Forever Offline.
The kit also changes `world_monitor.py` in one place (27 December 2026): the quest guide's "how to get this item" asked the
database for monster drops, and Phoenix moved the drop lists into the zone data in December 2026 (the tables mob_droplist
and mob_groups are gone), which failed the guide of every quest that needs an item. On a server without those tables the
kit's copy takes the drops from `atlas/public/game/drops.json`. Drop this change once upstream has its own.

Both switches are off by default under OPTIONS > Addons. Enable the worldmonitor add-on for /wm,
or select "Run the World monitor with the world" for the local page at http://127.0.0.1:8870/
and the app's Wiki > World on this PC. Start the world again to load new server feeds.

The server records travel, knockouts and party kills locally while the world runs, including
when the page is closed. Turn off both switches and restart the world to pause the two new
writers installed by the launcher. Independent server modules and standalone installs are
managed separately. The launcher keeps your history and leaves logs/atlas and logs/stats out
of troubleshooting reports. For data locations and retention, see the upstream README.

Live Players (2.91.0) is off until the player turns sharing on in the page. Sharing sends the name they chose (or none),
job, levels, area, a position rounded to 10 yalms and what they are doing to kenny-wong's service at
xifo-world-monitor.pages.dev. The launcher neither turns it on nor sends anything itself; its choice is kept in the kit's
logs/online/settings.json, which troubleshooting reports leave out.
