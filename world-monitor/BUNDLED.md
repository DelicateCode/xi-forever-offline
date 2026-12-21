# World Monitor in XI Forever Offline

This kit includes [kenny-wong's XIFO World Monitor 2.80.3](https://github.com/kenny-wong/xifo-world-monitor/releases/tag/v2.80.3)
from commit 9e489105706a1d65fe20c3f0d57fb4f405c85bb6 under GNU GPL v3. See [LICENSE](LICENSE),
[the upstream README](README.md#license) and [Atlas map credits](atlas/source/README.md).
The kit includes the Python program, UI, tools, server add-on and all of atlas/public.
The full source at the tag also includes tests, artwork, screenshots and Atlas build inputs.
The kit keeps its !newyear help and adjusts the default command examples for Forever Offline.

Both switches are off by default under OPTIONS > Addons. Enable the worldmonitor add-on for /wm,
or select "Run the World monitor with the world" for the local page at http://127.0.0.1:8870/
and the app's Wiki > World on this PC. Start the world again to load new server feeds.

The server records travel, knockouts and party kills locally while the world runs, including
when the page is closed. Turn off both switches and restart the world to pause the two new
writers installed by the launcher. Independent server modules and standalone installs are
managed separately. The launcher keeps your history and leaves logs/atlas and logs/stats out
of troubleshooting reports. For data locations and retention, see the upstream README.
