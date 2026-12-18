# Purple Chocobo Journey

Run `python art-src/scripts/journey_art.py` from the kit root with Pillow installed.
It rebuilds the 11 theme sheets and the shared courier in `assets/loading/journey`.
The launcher reads these PNGs directly. No artwork needs to be generated on a player's PC.

The same Home reading drives the crystal and the ride. Bastok, Gustaberg,
Konschtat and the approach to Jeuno start at 0%, 25%, 50% and 75%. The
gate opens at confirmed startup. The foreground and stride keep moving
even when the reading stalls. Stop resets the ride.

For another theme, add a row to `THEMES` using its exact launcher key.
The dated filename suffix is omitted. The four VSR versions have their own
keys. Source panoramas have four horizontal rows in a 1536 by 1024 sheet.
The 1391 by 1131 rider source uses the registration points in
`journey_rider.py`. The runner and gate are built separately from the
background. Check changes with `python dev/launcher-tests/test_journey_widget.py`.
The original GIFs and `assets/loading/loading.json` remain available as fallbacks.

The built-in image generator created the rider from the two Chocobo references
supplied by the project owner, and the scenery from the route descriptions.
The Chocobo design and FINAL FANTASY XI names belong to Square Enix.
See the project's CREDITS.md.
