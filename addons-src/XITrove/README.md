# Trove

Account-wide item storage for XI: Forever Offline. The storage lives on the server; this addon is its window.

**Status: development build (M2).** Not for characters you care about yet: the launcher switch and the backup and
restore protection are not part of this build, and the server keeps Trove switched off unless it is turned on by hand.

## Using it

| Command | What it does |
|---|---|
| `/trove` | show or hide the window |
| `/trove refresh` | ask the server again |
| `/trove button` | Trove's own small Trove button on or off (0.6.0; 0.6.1: it looks like the Squads launcher, in its theme) |

(0.6.1) When the server's limit on add-on packets drops a deposit (it allows one every 200 ms, and the Squads menu uses
the same packet), the server confirms it never received it and Trove sends the very same request again by itself, at
most twice; Store all waits for it and goes on. A lost chat line, or a transfer noted before a restart, still waits for
you (Send again / Cancel), as before.

(0.6.2) **Store all**, **Store everything** and **Withdraw all** send up to 12 stacks in one request (a server from
before this answers that it cannot, and Trove goes on one stack at a time). On the server each stack is still its own
transfer with its own request id, so a lost answer, a resend or a cancellation works exactly as for one stack. A squad
bag still moves one stack per request.

(0.6.3) **Pick several stacks** as in a spreadsheet: Ctrl+click picks a stack or unpicks it, Shift+click picks every
stack from the last one clicked to this one (a closed group line counts as all its stacks; an equipped item cannot be
picked). Drag any picked stack to the other list and they all go, several to a request. A plain click, Esc, or
another bag or place shown ends the picking. Picked stacks go between the two lists only; moving to a squad mate's
bag stays one stack at a time. `/trove perf` now also shows the requests of several stacks, the last run as a whole
and what each timeout was.

(0.6.4) While picked stacks are dragged, the details below the lists say how many go; `/trove perf reset` also starts
the line counters over.

(0.7.0) **Craft tab.** Beside the ordinary Trove tab there is a Craft tab for crafting materials and crystals, shared by the
account like the trove. Each material is one row with its total, and it takes no room in the trove: the only ceiling is
4,294,967,295 of one material. A symbol per craft shows what that craft uses (a material used by several is under each of
them, and once under All). **Store all materials** stores every material in your inventory; **Move materials from the
Trove tab** moves those already in the trove. Signed or augmented items, weapons, armor and furnishings are not kept there.

(0.7.0) **Sell several items at once**, from the Trove tab or the Craft tab: pick them (Ctrl+click, Shift+click) and press
**Sell on AH**. A table takes the place of the lists, with a line per item and its prices filled in from recent sales; change
them, leave items out with **x**, then **Put up**. From Craft you choose how many of each; from the Trove the picked stacks go
whole. An item without a price is not put up, and what the auction house does not take stays where it is. **Stop** ends a sale
under way. At most 990 listings of one item go up in one sale.

(0.7.0) **Auto-store drops**, off until you switch it on, per character: **Crystals** and **Craft materials** go to the
Craft tab, **Everything else** to the ordinary Trove tab. Who gets a drop does not change: only the drops you win go there.
It works in combat, with a full inventory, and for a Rare item you already have. What cannot be stored (the trove is
full, the item has charges) goes to your inventory as always.

(0.8.0) **Recipes.** The button beside Trove and Craft shows every synthesis and desynthesis recipe of the world, and makes
them straight out of storage: nothing has to be taken out first. **Can craft now** lists what your materials (Craft, Trove
and inventory together) and your skill allow, with how many; **Missing materials** and **Show all** list the rest. The row of
pictures picks a craft and shows your skill; the search finds results and materials. A recipe shows what it needs and where
that lies, the chance to succeed, the chance of high quality and whether it can still raise your skill. Choose how many and
press **Craft**: one craft every 30 seconds, as by hand. You can walk, change area and close the window meanwhile; **Stop**
ends it after the craft under way. Skill-ups, breaks and lost materials follow the world's own rules.
Materials are taken from Craft first, then the Trove, then your inventory. Equipment a recipe uses up is named, and only
plain pieces are used: nothing worn, signed, augmented or in your bazaar. The result goes to Craft (a material) or the Trove,
or to your inventory when you untick it. Guild support, rings, crafting gear and key items count as in the game, and (0.9.0, with a server that has it) so does food:
success, high quality, skill-ups and the materials a break loses, also what advanced guild support saves. The odds shown follow.

(0.7.0) The part below the lists grows with what it asks (Store all, Merge stacks), so its buttons are in view.

(0.8.1) An item your game files have no name for (it shows as "." in the game's data, for instance XI: Forever Offline's
own Ferrywake or Forever Whistle when the launcher's entries did not reach the files Ashita reads) gets the server's name
and category instead, so it is no longer blank or under "Other". Servers from before this keep the old look.

- **Left:** your inventory. **Right:** your whole trove (it is read from the server when the window opens; a large
  trove takes a moment, and the list says how far it is).
- Select an item, set the quantity, press **Deposit** or **Withdraw**.
- Or **drag** it (0.5.1): drag a row from your inventory onto the list on the right to store it, or a stored row onto
  your inventory to take it out. A **double-click** on a row sends the whole stack to the other side. While a stored
  row is dragged and the squad bags are shown, a strip below the lists names the other places: drop it on one to move it
  there. A drop does exactly what the buttons do (one transfer at a time, the same checks); if you had selected that
  stack and lowered its quantity first, that quantity is moved. (0.6.1) A grouped line ("+ Copper Ore x24") can be
  dragged without opening it: each drag moves one of its stacks.
- **Search** by name, pick a **category** (weapons, armor, consumables, scrolls, crystals, materials, furnishings,
  other: the game's own item types) and an **order** (as stored, name, quantity, category) for each list.
- **Gear for a job** (0.5.9): under the search, pick a **job** and a **slot** to see only the weapons and armor that
  job can wear in that slot. **My job** is your main job, up to its level ("My job (THF 37)"). It works on the trove,
  your bags and a squad mate's bag; for a mate, pick the mate's job by name.
- Stacks of the same plain item are shown as **one line** with their sum ("Dhalmel Meat x24"). Click the line to see
  the stacks. This is a way of showing them only: nothing is merged, and a deposit or a withdrawal is always for the
  one stack you selected. A signed or augmented item, a charged item, and anything in use is always its own line.
- Items have the game's own pictures.
- **Theme:** Classic, Squad or Crimson, the same three as the Squads menu and Gambits. The theme you pick in any of
  them is used by all of them for that character.
- Characters on the same account share one trove. A second account (dualbox) has its own.
- **Buttons** (0.6.0): the Squads | Gambits launcher of the Squads menu gets a **Trove** half while Trove is loaded
  (Options there: Show Trove shortcut). Trove can also have a small button of its own: tick **Own button** in the
  window or type `/trove button`; drag it to move it. Both are lit while the window is shown.
- **Room grows with your nation rank** (servers from 2026-12-16 on): the trove holds 1200 stacks at rank 1 and 200 more
  per rank, 3000 at rank 10; a squad mate's bag holds 150 at first and 500 at rank 10. The highest rank your account
  ever reached counts, in any nation: changing nation or starting a character over never takes room away. Stacks above
  the size are never lost; only new ones wait.- In combat you can look and **use** items (0.9.0), but not move, sell or discard them.
- While you visit a friend's world, your trove stays at home.

## What it does and does not do

- It only shows things and sends requests (`/say !trove ...`, hidden from your chat log). The server decides and carries
  out every transfer. The addon never changes an item, a slot or a packet.
- One transfer at a time. If the server's answer does not arrive, the addon does **not** send the transfer again: it
  asks the server what became of it and waits. Only when the server says it has not received it can you send it again
  (the very same request) or cancel it. Cancelling is done by the server: it writes the request down as cancelled and
  refuses it from then on, so a line that arrives late cannot move the item after all.
- A small note about a transfer that is still being checked is kept in `config/addons/XITrove/`, so reloading the addon
  or restarting the game cannot lose track of it. The note belongs to one world and one character: the server names both,
  and a character of the same name in another world or on another account never sees it.
- It works on its own: it needs neither Gambits nor FFXIPort, and reads none of their files.

## Files

| File | Role |
|---|---|
| `XITrove.lua` | Ashita events, game data, files |
| `client.lua` | requests, answers, the state the window shows (no game or ImGui code: tested on its own) |
| `protocol.lua` | the chat protocol (reference: the server's `modules/custom/lua/xitrove.lua`) |
| `ui.lua` | the window |
| `view.lua` | search, categories, order, stacks shown as one line (no game or ImGui code: tested on its own) |
| `craftlist.lua` | which crafts use which item, made from the server's recipes by `dev/make_xitrove_craftlist.py` |
| `recipes.lua` | recipes, what can be made, and a run of crafts (no game or ImGui code: tested on its own) |
| `recipes_ui.lua` | the Recipes view of the window |
| `recipelist.lua` | the server's recipes, made by `dev/make_xitrove_recipes.py` |
| `icons.lua` | the game's item pictures and Trove's own, made once and kept |
| `icons/` | the crafts' pictures, made by `dev/make_xitrove_craft_icons.py` |
| `theme.lua` | pushes the theme for Trove's own window |
| `xifo_ui.lua` | the shared look of the XI: Forever Offline windows: Trove's own identical copy of the file in the Squads menu and Gambits, so Trove loads alone |

## Credits

The palettes are those of FFXIPort 1.2.0 (`ffxiport/ui/theme.lua`, Copyright (C) 2026 wildthing, GPL-3.0-only), as
the Squads menu and Gambits use them (`xifo_ui.lua`). Trove is part of XI: Forever Offline and is distributed under the kit's licence.

## Protocol 2 (M3)

The addon and the server must be of the same generation. From M3 every request that moves or cancels something
(`put`, `take`, `void`) or asks what became of one (`stat`) carries the *scope* the server named in its last `info`
answer: 16 hex characters that stand for the world's epoch, where its database runs, the character and the time the
character was created. The server compares it with its own value and answers `epoch` when they differ - after the
launcher restored the whole world, in a copy of the world elsewhere, or for another character that got the same id.
The addon then asks the server who it is again and repeats nothing by itself; a note from before is left where it
was and never sent again. An addon and a server of different protocol versions answer each other with "version", and
nothing is moved.

The launcher copies this addon into Ashita but never loads it. Switch Trove on on the launcher's RULES page first,
then load the addon (XITrove on the Addons page, or `/addon load XITrove`).

## Merge stacks

The **Merge stacks** button in the Trove heading joins stored stacks of the same item so that they take fewer slots
(2 and 8 of an item become one stack of 10). The server does it, in one step, and says how many slots it freed.
Before that the window asks, with an estimate made from the list it shows; the server's own rules decide, so the
result can be smaller than the estimate. Signed, augmented and charged stacks, full stacks and items that cannot be
divided are never joined. The button is there only when the server can merge, and usable once the whole trove has
been read and something can be joined.

## Squad bags (0.5.0)

Every squad mate of your character can have a bag of its own, kept by the server beside your trove.

- **Squad bags** (a button beside Refresh) asks the server for your mates. After that a **Show** selector lets the list
  on the right show your trove or the bag of one mate. Players who never press it send nothing extra.
- With a bag shown, **Deposit** puts the selected inventory stack into that bag and **Withdraw** takes a stack out of it,
  exactly as with the trove (the same safety, the same recovery after a lost line).
- **Move to** (below Withdraw, once the bags are known) sends the selected stored stack straight to another place: from
  the trove to a bag, from a bag to the trove, or from one bag to another, without going through your inventory.
- `/trove bag <slot>` opens the window on the bag of the mate in that squad slot. The Squads menu's **Bag** button on a
  mate's card sends this.
- Merge stacks works on the trove only.

Squad bags are level 3 of a choice made in the launcher for the whole world (1 = no trove, 2 = trove, 3 = trove and
squad bags; not released yet). At level 3 mates eat, drink and take medicine only out of their own bags and nothing is
free. Below level 3 the window shows nothing about bags at all (the server says so in its `info` answer); what is in
the bags waits untouched until the world is at level 3 again. A server from before squad bags simply does not offer
them.

(0.8.2) **A called squad mate's own bags.** An enlisted squad mate (a recruit: a character of its own) keeps its things
in its own inventory and Mog Wardrobes, shown in its bag's place. Until now they could only change while it was away.
With a server that allows it they change while it is called too: Deposit, Withdraw and Move to work as for a mate at
home, and a piece it wears comes off first. Not while it fights ("That squad mate is fighting") or is busy casting,
using an item, trading or knocked out; you yourself must be out of combat as always. An older server still answers that
the mate must be away.

(0.8.5) **From one squad mate straight to another.** Move takes a stack from a mate's bag to another mate's bag in one
step, also while they are called (it needs a server with this change; an older one says to go by the Trove). A piece the
first one wears comes off. The details name the bag a stack lies in, and a refusal names the squad mate's bag.

(0.9.0) **Use.** Select a medicine, food or another item you use on yourself in the Trove tab and press **Use**: the server takes
one out and starts the game's own item use, with its cast time and its checks. It needs a free inventory slot; if you are
interrupted the item stays in your inventory. What the game would refuse (a Hi-Potion at full HP) stays in the Trove. It works in
combat too. A **Rare** item can be used once per kind and fight, whether the first came from the Trove or from your bags: the
fight is over when nothing has been after you for ten seconds. Not in a Mog House.

(0.9.0) **Discard.** **Discard 1** and **Discard all** throw away the selected item, **Discard picked** everything you picked
(Ctrl+click, Shift+click), from the Trove tab or Craft. You are always asked first, with a list of what goes. It is gone for
good. Not in combat, and not from a squad mate's bag.

(0.8.6) **What an item is, on hover.** Point at an item in any of the lists (your inventory, the Trove, crafting materials, a
squad mate's bag), in the details, in the sale table or in Recipes (the result, each material, and what high quality gives) to
see its kind, the game's own help text with its stats, its level and its jobs. Augments are not shown as stats: a stack with data
of its own says so.