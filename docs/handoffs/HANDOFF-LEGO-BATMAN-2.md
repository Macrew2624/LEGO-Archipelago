# Hand-off: LEGO Batman 2: DC Super Heroes

Last updated 2026-12-24. The world generates and is installed in Archipelago, and the client builds and is installed in
Reloaded-II's `Mods` folder, but not enabled. **The client has never run in the game.** The game was started once, without the client, to
copy its decrypted code; no level was played and the save was not changed.

Where a fact comes from is marked like this:

- **[file]**: the unpacked game files. These were deleted from the install on 2026-12-24; what matters is in this document and in
  `worlds/lego_batman_2/*_data.py`.
- **[code]**: the decrypted executable, read with `objdump` and Ghidra.
- **[memory]**: a snapshot of the running game on its title screen.
- **[save]**: the owner's Slot 1 save file, read from a copy.

## Tested

- 70 seeds of this game alone: 25 default, 5 each for Story Levels, Percentages at 100, at 0 and at random, Open Levels, Extras not
  shuffled, no Bonus Level, minimal accessibility, and everything switched at once. 3 seeds with all thirteen games. No failures.
  474 checks, or 473 without the Bonus Level.
- The checks match the game's own total: 452 points and 250 Gold Bricks [code] [memory].
- The client's code on a simulated save, in a 32-bit test program (1,679 assertions, no failures). Each check was found
  only by its own flag, level checks waited for their Level Unlock, and setting everything sent all 474. Nothing was sent or
  saved on the title screen, while loading or without a session. Items changed only their own bytes.
- Every patched address matches the decrypted code, and altered code or an altered character table is refused. The
  replacement code was run for real, for every character index.
- **The save layout fits a real save.** It fits at exactly one place in the file (`0x2038`). It shows two finished levels with Super Hero and the
  citizen, and one Gold Brick from Gotham City. By the counter's rules that makes 15 points and 7 Gold Bricks, and the save holds those same numbers.
- Setting saves aside, on a made-up folder.

## Not tested in game

- Everything the client does, starting with whether the mod loads and connects.
- Every kind of check, and playing as a received character or vehicle.
- That the "is a save being played" test holds in Gotham City and in levels. If the client connects but never reports or
  changes anything, look there first.
- The shop: that a received character can still be bought, and that a bought one stays locked until received. It has four forms: Gold LEGO
  Doors, bosses, enemies met at random, and parked vehicles.
- Whether a boss or vehicle that was received but not bought still appears in Gotham City.
- What happens to a vehicle in use when the client locks it, just after it was bought.
- When minikits reach the save data: at once, or at the end of a level.
- Who opens the Riddler's boxes and the Joker's crates. Only the objects' names say so.
- Running together with the separate `LegoBatman2Dlc` mod. That one changes what the game reads from its archives, not its code, and the
  client allows for the 10 characters it adds at the end of the collection.

## Extras as items

`ExtrasMenuPatch`: the pause menu finds the bought Extras through the pointer at `0x13994CC` [code]. The menu's five reads of it
(`0x8F531B`, `0x8F5334`, `0x8F5489`, `0x8F54A3` for listing, `0x9B1B5A` for choosing) go to a set with the received Extras. The shop,
cheat codes (`0x9B14C9`), the checks and the game's completion still read the save.

List of Extras: `[0x11A2D18]` leads to the records' address, their count (21) and, at +`0x10`, the active flags. A record is 24 bytes,
switched on at +`0x16`. List positions equal the bought bits. Number 0, Friend Grab, is hidden and counts for nothing. No Extra has the
flag `0x2000000` that Batman's suit upgrades have, so all of them are listed [memory].

To test: receive an Extra without buying it, and switch it on. Then buy one that was not received; the menu must not offer it.

## Design

It follows `lego_lord_of_the_rings`. Choices made without asking the owner, so change them if they disagree:

- **Level Unlocks hold back checks; they don't lock levels**, so that a save can't be stranded. The first two levels start open.
- **Batman and Robin are never items.** The client keeps them unlocked.
- **The story's other heroes** (Superman, Green Lantern, Cyborg, The Flash, Wonder Woman) don't count towards 100%, so they are items without a
  check.
- **This game differs from the others in one point: a hero that the story gave stays playable, even if not received.** The story leads through
  Gotham City between levels, and its steps there may need those heroes, so locking them again could strand a save. The logic is not
  affected: like everywhere else, it counts only received items.
- **An Extra and its Red Brick are one check.** You pay for the brick in Gotham City, and that sets both saved bits together [code].
- **Everything that needs a Gold Brick total needs everything in logic**: the 16 characters behind Gold LEGO Doors and the Bonus Level.
  Gold Bricks are not spent.
- Every minikit, citizen, Red Brick and Gold Brick needs one character for each of nine abilities (see below), and so do bosses and aircraft.
  Enemies, cars and boats need nothing.
- The Percentages goal has six sliders. Citizens in levels and in Gotham City share one.
- The five vehicles and custom characters that levels give, the minikit vehicles, the other custom characters and the
  cheat code vehicle don't count and are left as in the normal game.

## Facts about the install

- `E:\SteamLibrary\steamapps\common\LEGO Batman 2` (Steam app 213330, build 19482212). The `.DAT` archives hold everything. To run the
  extractor again, unpack them first.
- `LEGOBatman2.exe` SHA-256 `D4C66368751FF99D21674CBC1D2F57CBA4B68241F848932EA77543BF701B43E4`, 32-bit, image base `0x400000`. Its code
  is encrypted on disk by Steam, so the game needs the ASI Loader, which is deployed.
- Saves: `%APPDATA%\Warner Bros. Interactive Entertainment\LEGO Batman 2\SavedGames\Slot<n>\GAME1.LEGOBatman2SaveGameData`, 97,336
  bytes. The save block starts at `0x2038` in the file [save]. Settings are outside `SavedGames`.
- The game is in Reloaded-II with only `LegoBatman2Dlc` enabled.

## What the game files hold

All [file]. The extractor reads these, and says so in its docstring.

| File | What it holds |
|---|---|
| `LEVELS/AREAS.TXT` | The areas, in the order of the save's area records. The block named `HUBbuilder` has no `area_start` and gets no record |
| `LEVELS/EPISODES.TXT` | The order of the 15 story levels |
| `CHARS/COLLECTION.TXT` | 115 characters and vehicles. `buy_in_shop <price>` marks the 69 that count. `story`, `area_complete`, `minikit` and `cheat_code_only` ones don't |
| `CHARS/<dir>/<file>.TXT` | A character's text label and abilities. `txt_file` inherits from another file |
| `LEVELS/GOTHAMCITY/BRICKPICKUPS.BINARY` | Text, despite its name: `GB=<number>,P=<x,y,z>,C=<price in thousands>`. 154 Gold Bricks (`GB`), 35 citizens (`PB`), 20 Red Bricks (`RB`, with `I=<Extra>`) |
| `LEVELS/GOTHAMCITY/AREAS/HUBGOLDDOOR<nn>` | The Gold LEGO Doors: `SPELLITCONTROLLERS.TXT` has the Gold Bricks needed, `AI/LEVEL.SF` the character |
| `LEVELS/GOTHAMCITY/**/*.SF` | Scripts. `SetGoldBrick="<number><text>"` links a Gold Brick to a race (`Race`) or to objects to smash (`Mult`) |
| `LEVELS/GOTHAMCITY/BOSSES`, `SCRIPTS/HUBBOSS.SF` | The 22 bosses, for sale once beaten |
| `STUFF/TEXT/TEXT.CSV` | English names, and hints (`HINT_*`) that say who can do what |

**Gotham City's numbering:** Gold Bricks are 0 to 136 and 172 to 188, citizens 137 to 171. Races 1 to 16 are bricks 129, 172 to 177, 179 to 186
and 56. Bricks for smashing objects are 58 to 72, 120, 121, 127, 128 and 130 to 136. `hub_data.py` has every position. The rest
have no names in the files, so the checks just count them.

**Gold LEGO Doors:** Policeman 15, Vicki Vale 20, Lois Lane 25, Commissioner Gordon 30, Alfred 35, Dick Grayson 40, Bruce Wayne 45, Huntress 50,
Hawkgirl 55, Hawkman 60, Batgirl 65, Aquaman 70, Clark Kent 100, Black Canary 150, Martian Manhunter 175, Supergirl 250. The Bonus Level: 175.

**Abilities that no suit of Batman or Robin has:**

| Ability | Keyword in the character files | Who has it |
|---|---|---|
| Flight | `addon FlyingHandlerAddon` | Superman, Green Lantern, Wonder Woman, Martian Manhunter, Hawkman, Hawkgirl, Supergirl, Sinestro, Killer Moth, Man-Bat, General Zod, Brainiac |
| Heat vision (gold LEGO) | `ability LaserVision` | Superman, Cyborg, Martian Manhunter, Supergirl, General Zod, Clark Kent |
| Green LEGO | `ability GreenLantern` | Green Lantern |
| Deconstructor (black LEGO) | `ability Deconstructor` | Lex Luthor |
| Rebuilding | `ability Constructor` | The Flash |
| Strength underwater | `full_underwater_movement` | Aquaman, Killer Croc |
| Flower beds | `ability CanUseSlurpTeleports` | Poison Ivy |
| Riddler's boxes | only the object `RiddlerBox` | The Riddler |
| Joker's crates | only the object `JokerCrate` | The Joker |

The suits cover strength, silver LEGO, glass, X-ray, electricity, ice, magnets, hazards, acrobatics, grapples and cameras.

## Save layout

`[0x1394764]` points to the live save data, `0xD1F8` bytes [code]. The offsets marked [save] were also confirmed in the real save.

| Offset | Meaning | Source |
|---|---|---|
| `0x1C + room * 0x34` | Room records | [code] |
| `0xA29C + area * 20` | Area records: Gotham City 0, hub cells 1, the levels 2 to 16, the Bonus Level 17 | [code] [save] |
| area record +4, +5 | Super Hero; either one counts | [code] [save] |
| area record +7 | Minikits found, 0 to 10. Which ones is not kept, so the n-th found is "Minikit n" | [code] [save] |
| area record +9 | `0x01` all minikits | [code] |
| area record +0xA | `0x20` complete, `0x80` citizen saved | [code] [save] |
| `0xA920`, `0xA92C` | Red Bricks and Extras bought, one bit for each Extra | [code] |
| `0xA948` | Studs (uint64) | [code] [save] |
| `0xA950`, `0xA952` | Completion points (uint16), Gold Bricks (byte) | [code] [save] |
| `0xCCB4` | One bit per character: available | [code] [save] |
| `0xCD28 + index` | Character playable (1); 900 bytes | [code] [save] |

Outside that block:

- `[0x11BD8EC]`: what is found in Gotham City. It exists from the game's start. Records of `0x10` bytes: slots 0 to 19 are the Red Bricks, slot 20 +
  number the Gold Bricks and citizens. In a record: x, y, z, then at +`0xC` the kind in bits 0 and 1 (1 brick, 2 citizen, 3 Red Brick), `0x4` collected,
  `0x8` hidden. All 209 positions match the file [memory]. `0x425470` counts the collected ones, and `0x425060` clears them when the title menu
  starts a new game [code]. How the save file stores them is not known; the client doesn't need it.
- `[0x139951C]`, count `[0x1399520]`: the collection table, in the order of `COLLECTION.TXT`, records of `0x20` bytes: save index +0, kind +2,
  area +3, price +4, flags +8 (`0x04` sold) and +9 (`0x02` counts). Save indices are given out while the game starts.
- `[0x1389EB8]`: the world manager. +`0xB0` world (+`0xB4` the next one), +`0x48` scene, +`0x4C8` room (+`0x464` is not 0 once there is one), +`0xC` the
  room's record in the table `[0x1399850]` (`0xE8` bytes each, count `[0x139985C]`), area at +`0x67`. `[0x1399868]` is the title screen's record,
  which is in the first level's area. It has flag `0x40000000` at +`0xD8` [code] [memory].
- Functions [code]: character unlocked? `0x8F6940`, unlock character `0x8F6A40`, completion total `0x8B75C0` and current `0x910AF0`, purchase prompt
  `0x481C30`, Red Brick `0x89E290`, Extra `0x8F4B70`, a level's characters `0x8F6CC0`, creating the save block `0x910660`, its pointers `0x9D5630`, starting a new game `0xA540D0`.

The completion counter [code] gives a level 4 points, 2 for Super Hero, 3 for all minikits and 1 for its citizen; the Bonus Level 4;
and 1 each for a sold character or vehicle, an Extra, a Red Brick, and a Gold Brick or citizen in Gotham City. Every one of these is a check.
A level's story, Super Hero, minikits and citizen are worth a Gold Brick each, and so are the Bonus Level and everything in Gotham City.

`build-output/batman2` has the decrypted code (`b2.exe`, disassembly `b2.asm`), the snapshot, the scripts to search them and a copy of the save.
`build-output/b2-test` has the test program. Git ignores both.

## How the client works

`client/LegoBatman2/GameState.cs` polls every 250 ms while a save is being played. It reports checks, then writes characters
and Studs, then the Extras menu. It never writes level progress.

**Characters:** a received one gets its bit and its byte. One that is sold but not received loses both. The bit alone would put it up for sale in
the character menu, without a check. Heroes and vehicles that the story gave are left alone.

**Shop** (`HubShopPatch`): Gotham City doesn't sell a character that is unlocked, and items unlock them. As in The LEGO Movie, the
shop's calls to "is it unlocked?" and the one inside the unlock function (`0x8F6AB4`) go to code that answers from the client's own set of
bought characters. The six calls are `0x442FFA` and `0x443104` (bosses on the map), `0x4821C8` (the purchase prompt), `0x4B305F`
(enemies met at random), `0xB33738` and `0xB33884` (the scripts' "Purchased" conditions). The set is filled from the checks already found, so it survives a
restart. All other callers choose or use a character, and still see the received ones.

If any of these seven places differs from what is expected, nothing is patched and the client does nothing at all.

## Next steps

1. Enable the mod in Reloaded-II, then work through "Not tested in game".
2. Find which part of Gotham City and which collectible needs which ability, to loosen the logic. `hub_data.py` has the positions.
