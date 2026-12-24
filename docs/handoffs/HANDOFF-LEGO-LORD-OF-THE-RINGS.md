# Hand-off: LEGO The Lord of the Rings

Last updated 2026-12-24. The world generates and is installed in Archipelago, and the client builds and is installed in
Reloaded-II's `Mods` folder, but not enabled. **The client has never run in the game**, and the game was not started for this work.

## Tested

- 65 seeds of this game alone: 25 default, 5 each for Story Levels, Percentages at 100, at 0 and at random, Open Levels, Extras not
  shuffled, minimal accessibility, and everything switched at once. 3 seeds with all twelve games. No failures. 581 checks.
- **Any load address (2026-12-24).** Windows may load the executable somewhere other than `0x400000`, and the client used to stop when it did. It
  now adjusts every address (`IGameMemory.Base`, `At`). The same tests pass with the executable at `0x400000` and moved to
  `0x60000000` with its own relocations applied, where any address left unadjusted fails. Not seen in a running game.
- The client's code on a simulated save, in a 32-bit test program (1,666 assertions, no failures). Each check was found
  only by its own flag, level checks waited for their Level Unlock, and setting everything sent all 581. Nothing was sent or
  saved on the title screen, while loading or without a session.
- Every patched address matches the code in `LEGOLOTR.exe`, and altered code or an altered character table is refused. The
  replacement code was run for real, for every character index.
- Setting saves aside, on a made-up folder.

The simulation follows the layout below, so it cannot show that the layout itself is right. That layout comes only from
reading the executable. The game's own total of points and Mithril Bricks was worked out from the code (250 bricks, which is also
what forging everything costs), not seen on screen.

## Not tested in game

- Everything the client does, starting with whether the mod loads and connects.
- Every kind of check, and playing as a received character.
- That the "is a save being played" test holds in Middle-earth and in levels. If the client connects but never reports or
  changes anything, look there first.
- The shop: that a received character can still be bought, that a bought one stays locked until received, and that
  characters for sale still walk around. The Blacksmith is the odd one, as no level puts him on sale.
- Whether the story in Middle-earth ever needs a character that the client has locked. Scripts put the story's party there, but
  only play can show it. If someone gets stuck, this is the first suspect, and it matters most, as it could strand a save.
- That the owned treasures and Mithril items are read correctly. It has the longest chain of pointers.
- When minikits and treasures reach the save data: at once, or at the end of a level.
- What the save files look like. No save has been seen yet.
- Running together with the separate `LegoLotrDlc` mod. They change different code, and the client allows for its extra characters
  and items.

## Design

It follows `lego_movie`. Choices made without asking the owner, so change them if they disagree:

- **Level Unlocks hold back checks; they don't lock levels**, so that a save can't be stranded. The six levels of the first
  film start open.
- **Frodo, Sam and Arwen (Ranger) are never items.** The collection file marks them as the story's, and no level gives them.
- **An Extra and its Red Brick are one check.** You pay for the brick in Middle-earth, and that sets both saved bits together.
- **Treasures, designs and Mithril items are checks, not items.** Making them items could be a later option. Some have useful
  powers, but the client would have to edit the backpack, and quests take treasures from it.
- **Forging needs everything in logic.** Mithril Bricks are spent, and forging all 30 items takes all 250 in the game. If logic
  expected one early, a player who had spent their bricks on others could be stuck. The cost is 30 checks at the very end.
- **The Bonus Level** has one check and no Level Unlock, and needs everything in logic, as it opens after the last level. It gives
  Sauron and the Mouth of Sauron. The Story Levels goal leaves it out.
- Everything in Middle-earth needs one character for each of nine abilities, like the levels' collectibles. A quest also needs the
  Level Unlock of the level that holds its item.
- "Super strength" is not an ability here, although the levels list it: no character has it, only Calcium Armour, the Mithril
  Boxing Gloves and perhaps the Ent Draught.
- The Percentages goal has nine sliders. The bricks in Middle-earth and the quests have separate ones.
- The custom characters and the cheat code character are left as in the normal game.

## Facts about the install

- `E:\SteamLibrary\steamapps\common\LEGO Lord of the Rings` (Steam app 214510), `.DAT` contents extracted.
- `LEGOLOTR.exe` SHA-256 `B8ADDDB3682029FE234A0D9FD91780377F475757CBC7025868C6BE393A4C7A1D`, 32-bit, made for image base
  `0x400000`. It is not encrypted, so it can be read directly, and the game needs no ASI Loader.
- Settings and saves: `%APPDATA%\Warner Bros. Interactive Entertainment\LEGO The Lord of the Rings`. The code names the save
  folder `SavedGames`, with `Slot<n>\SaveGameData` in it.
- The game is in Reloaded-II with only `LegoLotrDlc` enabled.

## Save layout

`[0x15B86A0]` points to the live save data, `0xD3A0` bytes.

| Offset | Meaning |
|---|---|
| `0x28 + room * 0x34` | Room records |
| `0xA2A8 + area * 24` | Area records: Middle-earth 0, the levels 1 to 18, the Bonus Level 19 |
| area record +4, +5 | True Adventurer; either one counts |
| area record +7 | Minikits found, 0 to 10. Which ones is not kept, so the n-th found is "Minikit n" |
| area record +9 | `0x01` all minikits |
| area record +0xA | `0x20` complete |
| area record +0xF, +0x10 | Treasures: how many, and one bit for each |
| area record +0x11 | `0x01` design found |
| `0xAA48` | `0x01` the Trowel's design, which the blacksmith gives; `0x02` the Whistle Sword's, also pickup 10 below |
| `0xAA50`, `0xAA5C` | Red Bricks and Extras bought, by Extra |
| `0xAA80` | Studs (uint64) |
| `0xAA88`, `0xAA8A` | Completion points (uint16), Mithril Bricks (byte) |
| `0xCDEC` | One bit per character: given or on sale |
| `0xCE6C + index` | Character playable (1); 1,000 bytes |

Outside that block:

- `[0x13CAA94]`: what was picked up in Middle-earth. It exists only while Middle-earth is loaded (its first word is then `0xE1F37C`).
  Records of `0x40` bytes: Red Bricks at `+0x18`, 130 Mithril Bricks at `+0x558`, 30 quests at `+0x25D8`, 11 designs at `+0x2D58`.
  In a record, +`0x18` has the kind in bits 7 to 9 (1 brick, 2 design, 3 Red Brick, 4 quest) and `0x400` for collected.
- `[[0x13CB62C] + 0x70]`: the backpack's treasures and Mithril items, 96 slots of an item type's number and an owned byte.
  The numbers depend on the loaded files, so the client looks up the names from `[0x15BCC18]`, as `0x9B8370` does.
- `[0x15BC6A4]`, count `[0x15BC6A8]`: the collection table, in the order of `COLLECTION.TXT`, records of `0x30` bytes: save index
  +0, kind +4, area +5, price +8, flags +`0xC` (`0x04` sold) and +`0xD` (`0x02` counts). Save indices are given out while the game starts.
- `[0x15AE0A0]`: the world manager. +`0xB8` world (+`0xBC` the next one), +`0x48` scene, +`0x500` room, +`0x10` the room's record in
  the table `[0x15BCC28]` (`0xE0` bytes each, count `[0x15BCC34]`), area at +`0x5B`. `[0x15BCC40]` is the title screen's record, which is in the
  Prologue's area. Title screens also have flag `0x40000000` at +`0xD0`.
- Tables: treasures and designs per level `0x121DD38`, map regions `0x121D1EC`, Extras `0x121E538`.
- Functions: character unlocked? `0x9DFBC0`, unlock character `0x9DFD10`, completion counter `0xA60100`, Red Brick purchase `0x435EF0`,
  put a level's characters on sale `0x9861B0`.

The completion counter gives one point for each character, 6 for a level, 4 for its minikits, 2 for True Adventurer, 1 for each treasure
and Mithril item, 2 for a design, 3 for an Extra, and 1 for a Red Brick, a Mithril Brick and a quest. Every one of these is a check.

The disassembly and the scripts to search it are in `build-output/ghidra-lotr`, and the test program in `build-output/lotr-test`. Git
ignores both.

## How the client works

`client/LegoLotr/GameState.cs` polls every 250 ms while a save is being played. It reports checks, then writes characters
and Studs, then the Extras menu. It never writes level progress.

**Shop** (`HubShopPatch`): Middle-earth doesn't sell a character that is unlocked, and items unlock them. As in The LEGO Movie, four
calls to "is it unlocked?" and the one inside the unlock function go to code that answers from the client's own set of
bought characters. This game's shop also reads the save's marks directly in three places (`0x4A3B82`, `0xC50456`, `0xC5403B`), so those
read a copy that the client keeps. The set is filled from the checks already found, so it survives a restart.

If any of these eight places differs from what is expected, nothing is patched and the client does nothing at all.

## Extras as items

`ExtrasMenuPatch`: the pause menu finds the bought Extras through the pointer at `0x15BC658`. The menu's five reads of it
(`0x9DCC5B`, `0x9DCC74`, `0x9DCDC9`, `0x9DCDE3` for listing, `0xAAC9BA` for choosing) go to a set with the received Extras. The shop, the
checks and the game's completion still read the save. List of Extras: `[0x13AD678]` leads to the records' address, their count and, at
+`0x10`, the active flags. A record is 24 bytes, switched on at +`0x16`. List positions equal the bought bits.

## Next steps

1. Enable the mod in Reloaded-II, then work through "Not tested in game".
2. Find which part of Middle-earth and which collectible needs which ability, to loosen the logic. `hub_data.py` has each
   brick's Map Stone, and whether it only appears at night.
