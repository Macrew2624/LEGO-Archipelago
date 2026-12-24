# Hand-off: LEGO Marvel Super Heroes

Last updated 2026-12-24. This is the first game, not LEGO Marvel Super Heroes 2. The world generates and is installed in Archipelago, and
the client builds and is installed in Reloaded-II's `Mods` folder, but not enabled. **The client has never run in the game**, and the game was
not started for this work.

Where a fact comes from is marked like this:

- **[file]**: the unpacked game files.
- **[code]**: the executable, which is not encrypted, read with `objdump` and Ghidra.
- **[save]**: the owner's two save files, read from copies.

All addresses are for the image base the executable was made for, `0x400000`. Windows may load it elsewhere; see "How the client works".

## Tested

- 122 seeds of this game alone: 50 default, 8 each for Story Levels, Percentages at 100, at 0 and at random, Open Levels, Extras not
  shuffled, no Bonus Level, minimal accessibility, and everything switched at once. 5 seeds with all fourteen games. No failures.
  590 checks, or 589 without the Bonus Level.
- The checks give the game's own total of 250 Gold Bricks [code].
- The client's code on a simulated save, in a 32-bit test program (1,797 assertions, no failures), once with the executable at `0x400000` and
  once moved to `0xF2A0000`. Each check was found only by its own flag, level checks waited for their Level Unlock, and setting
  everything sent all 590. Nothing was sent or saved on the title screen, while loading or without a session. Items changed only
  their own bytes.
- Every patched address matches the executable, and altered code or an altered character table is refused. The
  replacement code was run for real, for every character index.
- **The save layout fits both real saves.** Slot 1 shows level 1 finished with True Believer, Stan Lee and two minikits, 21 points and 3 Gold
  Bricks; slot 2 the same level with True Believer, 15 points and 2 Gold Bricks. By the counter's rules those numbers add up. The client's
  code finds exactly these level checks in them.
- Setting saves aside, on a made-up Steam storage, including a copy that fails.

## Not tested in game

- Everything the client does, starting with whether the mod loads and connects.
- Every kind of check, and playing as a received character or vehicle.
- That the "is a save being played" test holds in Manhattan and in levels. If the client connects but never reports or
  changes anything, look there first. The title screen's record and flag come from the code alone.
- Setting real saves aside through Steam. The positions of Steam's functions come from the game's own calls.
- The character grid as a shop: that a received character still shows its price in Manhattan, and that a bought one stays locked until
  received.
- That tokens of received characters still appear in Manhattan and can be collected.
- Quests, races, photo quests and Gold Bricks are read from an object that exists only while Manhattan is loaded. Whether it already holds the
  save's data as soon as it exists is not known; until then nothing would be reported, which is harmless.
- Whether a character given by the story still arrives normally when it was received before.
- When minikits reach the save data: at once, or at the end of a level.
- The 9 characters whose entry only has a cheat code (Captain America, Mister Fantastic, Hawkeye, Black Widow, Cyclops, Jean Grey, Invisible
  Woman, Deadpool, Stan Lee). The game's scripts give them, but when is not known.
- How the Bonus Level opens, and how many Gold Bricks the door of House Party Protocol takes.

## Extras as items

`ExtrasMenuPatch`: the pause menu finds the bought Extras through the pointer at `0x19AF8C4` [code]. The menu's two reads of it (`0xBEE714`
for listing, `0xCA6747` for choosing) go to a set with the received Extras. Choosing only switches an Extra on or off; it never buys. The
purchase itself (`0xCA64A0`), the cheat that unlocks all (`0xCC3C10`), the scripts' condition (`0xD0A5F0`), the checks and the game's
completion (`0xC62B57`) still read the save.

List of Extras: `[0x14F9FB0]` leads to the records' address, their count (15) and, at +`0x10`, the active flags. A record is 24 bytes: its
definition, price +`4`, area +`0xF`, room +`0x10`, switched on +`0x16`. List positions equal the bought bits. An Extra without an area or room is on
sale from the start: Studs x2, Disguises, Festive Hats and Extra Hearts.

To test: receive an Extra without buying it, and switch it on. Then buy one that was not received; the menu must not offer it.

## Design

It follows `lego_batman_2`. Choices made without asking the owner, so change them if they disagree:

- **Level Unlocks hold back checks; they don't lock levels**, so that a save can't be stranded. The first two levels start open.
- **Iron Man (Mark 6), Hulk and Spider-Man are never items.** The client keeps them unlocked. They are the heroes of level 1, and their "Level
  Completion - Unlock" checks exist because the game counts them.
- **Characters the game gave stay playable, even if not received**, as in Batman 2. The logic counts only received items.
- **The 15 characters from the story count towards 100%**, so each is a check. Another 19 have no price and don't count, so they are items
  without a check: Captain America, Doctor Doom, Loki, Venom and so on.
- **A Red Brick and its Extra are two checks**, as the game counts both. The Red Bricks are found in the 11 missions.
- **Missions have no Level Unlock**, as they are not part of the story. Logic asks for everything, because their doors take 5 to 200 Gold
  Bricks. The same holds for the Bonus Level.
- Every minikit, Stan Lee, token and thing in Manhattan needs one character for each of 18 abilities. In particular that holds
  for all 157 things in Manhattan, some of which need nothing.
- **Character tokens are not checks.** They don't count. A sold character's token is part of its purchase.
- The Percentages goal has nine sliders. Stan Lees in levels, missions and Manhattan share one, and so do quests and photo quests.
  The missions' own completion has none.
- **In Manhattan, a received character that is on sale must be bought before it can be picked there.** The grid is both picker and shop, and
  otherwise its check would be lost.
- The characters of the two DLC packs don't count and are left as in the normal game.

## Facts about the install

- `E:\SteamLibrary\steamapps\common\LEGO Marvel Super Heroes` (Steam app 249130, build 329428). The `.DAT` archives are unpacked.
- `LEGOMARVEL.exe` SHA-256 `08B7018182EDF6CD0AB13EC337368FEBFAF0713E3B58BF04D2C6D87626C25856`, 32-bit, not encrypted. Its
  `DllCharacteristics` are `0x8140` and it has relocations, so Windows may load it at any address.
- Saves are in Steam's cloud storage as `savedgames/slot<n>/game1.legomarvelsuperheroessavegamedata`, 97,336 bytes. The save block starts at
  `0x2038` in the file [save]. Steam's local copy is under `userdata\<account>\249130\remote`.
- The game is not in Reloaded-II yet.

## What the game files hold

All [file]. The extractor reads these, and says so in its docstring.

| File | What it holds |
|---|---|
| `LEVELS/AREAS.TXT` | The areas, in the order of the save's area records. The game drops an area whose rooms are not in `LEVELS.TXT` (`ManhattanDistricts`), so the later ones move up by one |
| `LEVELS/EPISODES.TXT` | The order of the 15 story levels |
| `LEVELS/MANHATTAN/BRICKPICKUPS.BINARY` | Text: 54 Gold Bricks (`GB`), 48 quests (`QB`), 24 Stan Lees (`PB`), 10 photo quests (`PH`), 21 races (`RC`), and the tokens |
| `LEVELS/MANHATTAN/GOLDBRICKDOORS` | The Gold Bricks each mission's door takes |
| `CHARS/COLLECTION.TXT` | 258 characters and vehicles, with price and how each is unlocked. DLC ones are `no_progress` |
| `CHARS/<dir>/<file>.TXT`, `CHARS/ABILITIES` | Each character's text label and abilities |
| `STUFF/TEXT/TEXT.CSV` | English names, and hints (`HINT_*`) that say who can do what |

`level_data.py`, `character_data.py`, `extra_data.py` and `hub_data.py` have the results, with every position in Manhattan. Quests 41 to 45 are on
the Helicarrier.

## Save layout

`[0x19ADD78]` points to the live save data [code]. The offsets marked [save] were also confirmed in the real saves.

| Offset | Meaning | Source |
|---|---|---|
| `0x28 + room * 0x34` | 300 room records. +2: `0x40` Stan Lee saved in that room, `0x10` its Red Brick | [code] |
| `0x3D18 + area * 24` | Area records: Manhattan 0, its Stan Lees 1, missions 5 to 15, levels 16 to 30, the Bonus Level 31 | [code] [save] |
| area record +4, +5 | True Believer; either one counts | [code] [save] |
| area record +7 | Minikits found, 0 to 10. Which ones is not kept, so the n-th found is "Minikit n" | [code] [save] |
| area record +9 | `0x01` all minikits, `0x02` Red Brick | [code] |
| area record +0xA | `0x20` complete, `0x80` Stan Lee saved | [code] [save] |
| `0x44C4` | Extras bought, one bit each | [code] |
| `0x44F8` | Studs (uint64) | [code] [save] |
| `0x4500`, `0x4502` | Completion points, Gold Bricks (uint16 each) | [code] [save] |
| `0x13DEC` | One bit per character: given, token found or on sale | [code] [save] |
| `0x13E6C + index` | Character playable (1); 1,000 bytes | [code] [save] |

Outside that block, all [code]:

- `[0x19AF76C]`: area definitions, `0x2AC` bytes each. +`0x60`: the save's numbers of its rooms (int16), +`0x159` how many. Area 1 has one room for each Stan
  Lee in Manhattan, in the order of their numbers.
- `[0x181BD04]`: what is found in Manhattan; null when it is not loaded. Records of 40 bytes, a list for each kind: Gold Bricks at +`0x40`, quests +`0x8B0`
  (59 places, 48 used), Stan Lees +`0x11E8`, photo quests +`0x15A8`, races +`0x1738`, tokens +`0x1A80`. Flags at +`0x1C`: the kind in `0x380` (`0x80` Gold
  Brick, `0x200` quest, `0x280` photo quest, `0x300` race), `0x400` collected.
- `[0x19AF90C]`, count `[0x19AF910]`: the collection table, in the order of `COLLECTION.TXT`, records of `0x30` bytes: save index +0, kind +4, area +5, price +8, flags
  +`0xD` (`0x08` sold, `0x10` no progress), +`0xE` (`0x04` counts, `0x10` token). Save indices are given out while the game starts.
- `[0x19938AC]`: the world manager. +`0xB8` world (+`0xBC` the next one), +`0x30` scene, +`0x630` room (+`0x5C4` is not 0 once there is one), +`0x10` the
  room's record in the table `[0x19AFC0C]` (`0x48` bytes each, count `[0x19AFC18]`), area at +`0x3B`, save room at +`0x38`. `[0x19AFC24]` is the title screen's
  record. A title room also has flag `0x40` at `[record + 0x28] + 0x28`.
- Functions: character unlocked? `0xBEF790`, unlock character `0xBEF8E0`, the custom ones linked to it `0xBEFEA0`, buying in the grid `0xB4C910`.

The completion counter [code] gives a level or mission 6 points, 6 for True Believer, 6 for Stan Lee, 10 for all minikits and 4 for a Red Brick; 6 for an Extra;
6 for a Stan Lee in Manhattan; and 1 each for a counted character or vehicle and a Gold Brick, quest, photo quest or race in Manhattan. Every
one of these is a check. A level has 4 Gold Bricks (60), a mission 3 (33) and Manhattan 157.

`build-output/marvel` has the disassembly, the scripts to search it and copies of the saves. `build-output/marvel-test` has the test
program. Git ignores both.

## How the client works

`client/LegoMarvel/GameState.cs` polls every 250 ms while a save is being played. It reports checks, then writes characters
and Studs, then the Extras menu. It never writes level progress.

**Any image base:** every address in the client counts from `0x400000`, and `At` moves it to where the executable really is. The addresses
inside the game's instructions are moved by Windows too, so the comparison before patching allows for that.

**Characters:** a received one gets its playable byte. One that is sold but not received loses it. The other mark, the bit, is left alone, because
collected tokens depend on it. One exception: the game doesn't put a character on sale that is already playable when its level or mission is
completed, so the client sets the bit then.

**Shop** (`HubShopPatch`): in Manhattan the character grid sells a character that has the bit but not the byte. Its two reads of the marks
(`0xB51AED` for the prompt, `0xB5359E` for the entry) go to the client's copy, in which the byte means "bought in this seed". The unlock function's own
question (`0xBEF954`) goes to code that answers from the same copy and notes the purchase. The five questions about tokens (`0x41B2D9`, `0x43504D`, `0x4354DC`,
`0x435976`, `0x4DE19F`) get the same answer, so that a received character's token is not taken for collected. The copy is filled from
the checks already found, so it survives a restart.

If any of these eight places differs from what is expected, nothing is patched and the client does nothing at all.

## Next steps

1. Add the game to Reloaded-II and enable the mod, then work through "Not tested in game".
2. Find which part of Manhattan and which collectible needs which ability, to loosen the logic. `hub_data.py` has the positions.
