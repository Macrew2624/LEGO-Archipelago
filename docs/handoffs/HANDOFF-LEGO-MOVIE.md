# Hand-off: The LEGO Movie Videogame

Last updated 2026-12-24. The world generates and is installed in Archipelago, and the client builds and is installed in
Reloaded-II's `Mods` folder. **The client has never run in the game**, and the game was never started for this work.

## Tested

- 44 seeds, no failures: 20 default, 3 Story Levels, 3 Open Levels, 3 without Extras as items, 3 with Open Levels, Story Levels
  and no Extras, 3 with minimal accessibility, 6 with random Percentages (3 of them without Extras), and 3 with all nine
  LEGO games together. Ten more, one or more of each kind, with the final version. 266 checks.
- **Any load address (2026-12-24).** Windows may load the executable somewhere other than `0x400000`, and the client used to stop when it did. It
  now adjusts every address (`IGameMemory.Base`, `At`). The same tests pass with the executable at `0x400000` and moved to
  `0x60000000` with its own relocations applied, where any address left unadjusted fails. Not seen in a running game.
- The client's code on a simulated save, in a 32-bit test program (2,142 assertions, no failures). Each check was sent only by its
  own flag, everything set sent all 266, and level checks waited for their Level Unlock. A received character changed only its own
  byte and bit. Nothing happened on the title screen, while a room loads, in the credits or without a session.
- Every patched address matches the game's executable, and altered code or tables are refused with nothing changed. The shop
  patch's replacement code was run for real, for every character index. It has not run inside the game.
- Setting saves aside, through a made-up Steam interface. Only the lookup of the real one at `0x104A3CC` was not run.

The simulation follows the layout below, so it cannot show that the layout itself is right. Unlike for the other games, no running
game or save file was compared with it: everything comes from reading the executable and the game's data files.

## Not tested in game

- Everything the client does, starting with whether the mod loads and connects.
- The "is a room being played?" test (see "How the client works"). If the client connects but never reports or changes anything,
  look there first.
- Every kind of check, and playing as a received character.
- The shop patch: that a received character still walks around a hub to be bought, that buying it sends the check, and that a bought
  one stays locked until received.
- Setting real saves aside through Steam, and putting them back.
- When pages, pants and red bricks reach the save data: at once, or at the end of a level.
- With DLC installed, that its extra characters are left alone.

## Extras as items

`randomize_extras`, on by default, makes the 20 Extras items (id base + 700). Buying one stays a check, and so does finding its red
brick. The save's bits stay as the game sets them, so the shop, the checks and the game's own completion are unaffected.

To test: receive an Extra without buying it and switch it on; then buy it; then buy one that was not received and check that the
pause menu does not offer it.

How it works (`ExtrasMenuPatch` in `GameState.cs`): the pause menu finds the bought Extras (save `0x7834`) through the pointer at
`0x1AEAF00`. The client points the menu's own two reads of it, in memory only, at a set it keeps with the received Extras. It also
switches off any Extra that was not received, at every poll. If the code is not the expected one, nothing is patched and the log says so.

- Reads patched: `0xDA8C01` (choosing, in `0xDA8B20`) and `0xDA8F80` (listing, in `0xDA8DB0`). A third read, in `0xD88860`, belongs to
  an icon and was left alone.
- List of Extras: `[0x16085B4]` leads to the records' address, their count at +4 and the active flags at +`0x10`. A record is 24 bytes:
  definition at +0 (its flags at +8), switched on at +`0x16`. List positions equal the bought bits. None of the 20 has the flag
  (`0x8000000`) that the menu skips.

## Design

It follows `lego_pirates`. Choices made without asking the owner, so change them if they disagree:

- **Level Unlocks hold back checks; they don't lock levels**, so that a save can't be stranded. The first two levels start open.
- **Collectibles:** instruction pages (5 a level), Disco Pants (1 a level) and red bricks (20) each have their own slider in the
  Percentages goal. Pages and Bonus Room bricks are numbered by how many were found, as the save's count is what matters.
- **The Special** is this game's True status, so it needs a stud multiplier in logic.
- **A red brick and its Extra are two checks**, as the game counts both and sells the Extra separately.
- **The Bonus Room** has 10 checks, no Level Unlock, and needs everything in logic. It opens after the credits. One of its bricks takes
  1,000,000 studs and another needs all the studs found in a vehicle.
- The characters that levels give have a "Level Completion - Unlock X" check, as the game counts them. Emmet and Wyldstyle are never
  items; the client keeps them playable.
- **Every collectible needs one character for each of 16 abilities.** The owner asked on 2026-12-24 to keep this the same as in the
  other games for now, instead of using the lists below. Four abilities rest on one character each.
- Instruction pages and quests in the hubs don't count towards the game's 100%, so they are not checks.
- DLC characters are left as in the normal game.

### For tighter logic later

The level files list the abilities that only matter in Free Play (`freeplayonly_abilities`). They say what a level uses, not which
collectible needs what. `FREE_PLAY_ABILITIES` in `worlds/lego_movie/level_data.py` has them, and nothing reads it yet. The names are the
developers'; many, such as `High_Jump`, `DrillShock` and `CanUseLedges`, may be covered by the starting characters or be aliases of our 16.

| Level | Free Play abilities |
|---|---|
| Bricksburg Construction | High_Jump, InstructionBuild, DrillShock, FixIt, Wrench, RainbowBuild, RainbowSmash, AcquireBusinessLegs, Boomerang, CanUseLedges, Wall_Climbing, MasterBuildIt, Grapples, DummyGun |
| Escape From Bricksburg | Hacking, High_Jump, WallRun, Wall_Climbing, BlindCourage, WallHug, DummyCanPlugTwirlPoles, InstructionBuild, DrillShock, FixIt, RainbowBuild, RainbowSmash, CanUseLedges, MasterBuildIt, Grapples, LaserShootingPlusWallCutting |
| Flatbush Gulch | DummySilverLego, CanMakeFire, High_Jump, SecretKnock, DrillShock, FixIt, Wrench, Boomerang, CanUseLedges, Wall_Climbing, MasterBuildIt, Grapples, LaserShootingPlusWallCutting, DummyGun |
| Flatbush Rooftops | DummySilverLego, High_Jump, BlindCourage, WallHug, SecretKnock, DummyCanPlugTwirlPoles, InstructionBuild, DrillShock, FixIt, RainbowBuild, RainbowSmash, Boomerang, CanUseLedges, Wall_Climbing, MasterBuildIt, Grapples, DummyGrappleAscend |
| Escape From Flatbush | High_Jump, BlindCourage, WallHug, SecretKnock, InstructionBuild, DrillShock, FixIt, RainbowBuild, RainbowSmash, Boomerang, CanUseLedges, Wall_Climbing, MasterBuildIt, Grapples, LaserShootingPlusWallCutting, GreenBuild, Flying |
| Cloud Cuckoo Land | High_Jump, BlindCourage, WallHug, SecretKnock, DummyCanPlugTwirlPoles, InstructionBuild, DrillShock, FixIt, RainbowBuild, RainbowSmash, Boomerang, CanUseLedges, Wall_Climbing, MasterBuildIt, Grapples, LaserShootingPlusWallCutting |
| Attack on Cloud Cuckoo Land | DummyCanPlugTwirlPoles, High_Jump, Twirl, Wall_Climbing, SecretKnock, DrillShock, Grapples, MasterBuildIt, RainbowBuild, RainbowSmash, Boomerang, FireExtinguisher, LaserShootingPlusWallCutting, DummySilverLego, GreenBuild |
| Escape From Cloud Cuckoo Land | Hacking, Grapples, High_Jump, Twirl, Wall_Climbing, DrillShock, RainbowBuild, RainbowSmash, Boomerang, DummySilverLego, GreenBuild, LaserShootingPlusWallCutting, Flying, MasterBuildIt, DummyGrappleAscend |
| The Depths | Hacking, High_Jump, SecretKnock, InstructionBuild, DrillShock, FixIt, Boomerang, CanUseLedges, Wall_Climbing, MasterBuildIt, Grapples, LaserShootingPlusWallCutting, Flying, AcquireBusinessLegs, DummyGun |
| Infiltrate The Octan Tower | DummySilverLego, CanMakeFire, Wrench, Hacking, High_Jump, Twirl, SecretKnock, BlindCourage, InstructionBuild, DrillShock, FixIt, RainbowBuild, RainbowSmash, Boomerang, CanUseLedges, Wall_Climbing, MasterBuildIt, Grapples, LaserShootingPlusWallCutting, Flying, DummyGun, DummyGrappleAscend |
| Put the Thing on the Thing | Hacking, High_Jump, BlindCourage, WallHug, SecretKnock, InstructionBuild, DrillShock, FixIt, RainbowBuild, RainbowSmash, Boomerang, CanUseLedges, Wall_Climbing, MasterBuildIt, Grapples, LaserShootingPlusWallCutting, DummyGrappleAscend |
| Broadcast News | Hacking, High_Jump, InstructionBuild, DrillShock, FixIt, RainbowBuild, RainbowSmash, Boomerang, CanUseLedges, Wall_Climbing, MasterBuildIt, Grapples, LaserShootingPlusWallCutting, Flying, AcquireBusinessLegs, DummyGun |
| Back from Reality | High_Jump, InstructionBuild, DrillShock, FixIt, RainbowBuild, RainbowSmash, Boomerang, CanUseLedges, Wall_Climbing, MasterBuildIt, Grapples, LaserShootingPlusWallCutting, FireExtinguisher, AcquireBusinessLegs |
| Bricksburg Under Attack | High_Jump, RainbowBuild, RainbowSmash, Boomerang, CanUseLedges, Wall_Climbing, MasterBuildIt, Grapples, LaserShootingPlusWallCutting, GreenBuild, Flying, FireExtinguisher, AcquireBusinessLegs |
| The Final Showdown | DummyEmmetMech, DummySuperman, DummySilverLego, RainbowBuild, RainbowSmash, Flying, DummyGun |

### Completion counter

The client's checks cover everything in the total (setup `0xDB6100`, counting `0xDB6640`, adding points `0xD8BCB0`; weights set around
`0x4B9AC4`): 711 points and 70 Gold Bricks.

| What | Points | Gold Bricks |
|---|---|---|
| Counted character, 96 | 1 each | |
| Level complete, 15 | 6 | 1 |
| All five pages of a level | 10 | 1 |
| The Special | 6 | 1 |
| Disco Pants | 1 | 1 |
| Extra bought, 20 | 6 each | |
| Red brick found, 20 | 4 each | |
| Bonus Room brick, 10 | 1 each | 1 each |

## Facts about the install

- `E:\SteamLibrary\steamapps\common\The LEGO Movie - Videogame` (Steam app 267530), `.DAT` contents extracted.
- `LEGOEMMET.exe` SHA-256 `A64E6D974915F511687B246DC92394603993D9F8C074710D3D9038947C85F01D`, 32-bit, made for image base `0x400000`. It is **not**
  encrypted, so the ASI Loader may not be needed, and the code can be read from the file.
- **Saves are in Steam's cloud storage**, as `SavedGames/Slot1/...`. Steam's local copy is `Steam/userdata/<id>/267530/remote`. None existed on
  2026-12-24. Deleting them on disk would not work, so the client asks Steam, through the game's own import of `SteamRemoteStorage` at
  `0x104A3CC` (interface version 006). Copies go to `%LOCALAPPDATA%/LEGO-Archipelago/movie-save-backups`.
- The game has not been added to Reloaded-II yet.

## Save layout

`[0x1AE9FE8]` (exe + `0x16E9FE8`) points to the live save data, about `0xCE90` bytes. All of it comes from the game's code.

| Offset | Meaning |
|---|---|
| `0x28 + room * 0x60` | Room records |
| `0x70A8 + area * 24` | Area record: hubs 0 to 3, The Prophecy 4, the levels 5 to 19, the Bonus Room 20 |
| area record +4, +5 | The Special; either one counts |
| area record +7 | bit `0x01`: red brick |
| area record +8 | `0x20` complete |
| area record +`0xE` | `0x02` Disco Pants found |
| area record +`0x14`, +`0x15` | Instruction pages found, 0 to 5; `0x02` all of them |
| `0x7828` | Red bricks found, by Extra (uint64) |
| `0x7830` | Bonus Room bricks, 10 bits |
| `0x7834` | Extras bought, 20 bits |
| `0x7870` | Studs (uint64) |
| `0x7878`, `0x787A` | Completion points, Gold Bricks |
| `0xC920` | One bit per character: a level gave it or put it on sale |
| `0xC9A0 + index` | Character playable (1) |

There is **no mark for "bought"**. A character is for sale when its bit is set and its byte is not.

**Character indices are handed out while the game starts.** `[0x1AEAF3C]` points to the collection table and `[0x1AEAF40]` is its count. It has
48-byte records in the order of `COLLECTION.TXT`, DLC after the first 115: index at +0 (int16), area at +5, price at +8, sold in a shop at
+`0xD` (`0x08`), counted at +`0xE` (`0x04`).

Other addresses:

- World manager `[0x1ABE740]`: +`0xB8` world, +`0xBC` next world. World +`0x30` scene; scene +`0x63C` loaded, +`0x6A0` room; room +`0xC` its record.
- Rooms `[0x1AEB3D0]` (`0x54` bytes each, area at +`0x47`), count `[0x1AEB3DC]`. `[0x1AEB3E8]` is the title screen's record, which is in the
  area of The Prophecy. Areas `[0x1AEAE4C]` (`0x2BC` bytes each).
- Functions: character unlocked? `0xDAAC20`, unlock character `0xDAAD70`, buying on foot in a hub `0xEA7E90`.

The disassembly (`movie.asm`), the executable and a small reader for it (`x.py`) are in `build-output/ghidra-movie`, which git ignores.
Ghidra did not finish decompiling this game.

## How the client works

`client/LegoMovie/GameState.cs` polls every 250 ms. Once a session is ready and the game has read its characters, it applies the shop
patch. It does the rest only while a room is being played: the world is loaded, no other is pending, and the room is not the title
screen and is in area 0 to 20. It reports checks, then writes characters and Studs. It never writes level progress.

**Characters:** the client looks up each index in the collection table and compares price, area and "sold" with its own data. If anything
differs it does nothing at all. The playable byte follows what was received. The bit at `0xC920` is cleared for a character that was bought
or given by a level but not received, so that nothing sells it a second time.

**Shop:** a hub sells a character only while it is not unlocked, and received ones are. `HubShopPatch` sends four calls to `0xDAAC20`
(`0xECB96C`, `0xECB9DE`, `0xEBA8EC`, `0xEA84A8`) to a function that answers from the client's own set of bought characters, for the 71 that
are sold. A fifth call (`0xDAADE4`), inside the function that unlocks a character, also adds the character to that set. The set starts from
the purchase checks already sent. A sold character that is playable without having been received counts as bought too, which covers a
purchase saved just before the game closed.

The game's own completion percentage counts playable characters, so it may not match the checks.

## Next steps

1. Add the game to Reloaded-II and enable the mod, then work through "Not tested in game". Start with the "is a room being played?" test.
2. Tighten the logic with the lists under "For tighter logic later".
