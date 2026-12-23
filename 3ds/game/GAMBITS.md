# Gambits on the 3DS

In a Hub session open the main menu and use **L** or **R** to reach **Forever Offline**. Choose **Gambits** on the lower screen. You can pin it to a tab from the main menu.

The roster shows up to 18 of your own squadmates. **Out** means a mate is called. **Home** means they are waiting. Tap a row to highlight it and tap the highlighted row to open it. The D-pad and **A** work too. Use the arrows at the bottom to page through a long list. **B** goes back, **X** closes the menu and **Y** reloads the roster.

## Set up a mate

1. Open **Rule sets** to see the stock choices and the sets the Hub offers for that mate's job. **Read rules** shows priority, action and a short condition summary for a saved set. Advanced rules may appear as read-only rows. For a called mate, **Check against mate** lists compatibility issues reported by the Hub.
2. Choose **Assign** to pick an existing set, return to stock job rules or use stock alliance rules. Review the mate and set on the confirmation screen. **Cancel** is selected first. Read the server reply and reload the roster to check the assignment.
3. Open **Party role** to choose automatic, tank, melee, mage, ranged or healer. Choosing one role replaces any previous combination of roles.
4. On Hubs with member plans enabled, open **Member plan** to adjust distance, attack mode, the MP percentage for resting during combat, the wait in seconds or behavior after a raise. Each change requires confirmation. Reopen the plan to see the server's current values.
5. Open **Live rules** for a called mate to see the most recent decisions, including actions used and reasons an action was skipped. Open it again to take a fresh reading.

Use the desktop editor to create, edit or delete rule sets, combine multiple roles, or change alliance defaults. The handheld can inspect and assign existing sets. It displays at most 48 saved sets for a job and 48 rules per set. If the Hub does not support a request or a reply is incomplete, reload the roster. A timeout after confirmation means the outcome is unknown. Check the current value before trying again.

## Hub integration

The page uses the existing game connection and chat command queue. It requires the Hub's squad and Gambits modules. No direct database access or additional service is needed.

| Operation | Server command |
| --- | --- |
| Roster and sets | `!gsq mates`, `!gsq list`, `!gsq get` |
| Compatibility and decisions | `!gsq chk`, `!gsq rst` |
| Set assignment and role | `!squad ruleset`, `!gsq prs` |
| Member settings | `!squad plan ui members`, `!squad plan member` |

The client accepts data only while waiting for a reply from the local character on the expected system channel. GSQ replies also need a matching request number. Plan replies use the Hub's existing panel protocol without a request number. The client checks member name, kind and job when reading a plan. No response triggers a command. Command arguments come from validated slots, job codes, names, numeric identifiers and predefined choices.

The client blocks changes while earlier orders are queued or the roster is more than two minutes old. Reload after changing a mate, job or slot elsewhere. The Hub resolves the slot at command time. Rosters and changes are separate requests.

## Verification

Run `python -B tests/test_gambits.py PATH_TO_CLIENT` from this directory with a pinned or already patched client checkout. Omit the path to run the isolated native tests. The harness exercises all 18 slots, paging, plan edits, rule segments, compatibility, cancellation, stale rosters, spoofed messages and timeouts without sending any network traffic.

On Windows, add `--screens OUTPUT_DIRECTORY` to render preview PNGs using the native menu and Gambits drawing routines. The host supplies sample data, fonts, a cursor and a simplified backdrop. Hardware layout, touch response and live Hub behavior still need device testing.
