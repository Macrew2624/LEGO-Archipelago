# Hand-off: LEGO Indiana Jones: The Original Adventures

Last updated 2026-12-22. The world generates and the client builds and is installed in Reloaded-II's `Mods` folder.
First in-game run 2026-12-22: the client connected, and finishing The Lost Temple in a new game sent the right 10 checks
(Story, True Adventurer, artefact pieces 1-7, Jock unlock). Three characters and the Studs received were in the live save
and the save on disk. An Extra purchase sent its check too. Parcel, Star Wars, character purchase and bonus level checks are untested in game.

## Tested

62 seeds generated without a failure: 41 default solo, 4 alongside LEGO Batman and TCS, and 17 across Story Levels,
Percentages, Bundle Mode Unlocks, Open Levels and Bonus Levels off. 347 checks by default, 341 without Bonus Levels.

The client's own detection code was run on simulated save data: 200 single-byte cases gave exactly the expected
checks, everything set at once gave all 347, and the owner's save gave its real progress. Applying items changed only
the expected bytes. The running game's completion counter adds up to 315: levels 210, characters 81, Extras 24. Every
one of those is a check.

## Design

It follows LEGO Batman's design. Choices made without asking the owner, so change them if they disagree:
- All six Raiders levels start open (Batman opens Hero Chapter 1).
- True Adventurer can be reached in Story, but logic waits for a Treasure multiplier (owner's choice, 2026-12-23).
- Indiana Jones and Satipo are never items, as the game starts with them. They bring the whip and the shovel.
- The five hidden Star Wars characters are checks.
- Bonus Levels off also removes the checks that need Young Indy finished (Young Indy, Boy Scout, Fedora).

There are no Hint checks: the game's shop Hints table has 0 entries.

## Extras as items (2026-12-22)

`randomize_extras`, on by default, makes the 24 Extras items (id base + 700). Buying one stays a check. The save's bits stay
as the game sets them, so the shop, the checks and the game's own completion are unaffected.

**Not tested in game.** Tested: the client's logic on simulated memory (2,701 assertions), the patched addresses
against the game's code, and seeds with the option on and off, alone and with all six games.
To test: receive an Extra without buying it and switch it on; then buy it; then buy one that was not received and check
that the pause menu does not offer it.

How it works (`ExtrasMenuPatch` in `GameState.cs`): the pause menu finds the bits of the Extras to offer (save `0x9D4C`)
through the pointer at `0xACC2B8`. The client changes the menu's own reads of that pointer, in memory only, to a set it keeps with the
received Extras. It also switches off any Extra that was not received, at every poll. If the code is not the expected one, nothing is
patched, the log says so, and Extras work as in the normal game.

Position 0 is Adaptive Difficulty, so positions 1-24 equal the purchase bits.
List of Extras: `[0x9353F4]` leads to the records' address, their count and the active flags. A record is 24 bytes, switched on at +`0x14`, active flags (32 bits) at list +`0xC`.
Menu functions: choose `0x5DCAC0`, list around `0x5DCBF0`. Read from `build-output/indy-probe/LEGOIndy-memory.exe`, a copy of the running game's image.

## Facts about the install

- `D:\SteamLibrary\steamapps\common\LEGO Indiana Jones The Original Adventures`, `.DAT` contents already extracted.
- `LEGOIndy.exe` SHA-256 `C12F7348EC63AED61F56EB15D825F15B8340500668FA8C8DCF06C2F332E5E5FD`, image base `0x400000`.
  It has a `.bind` section (SteamStub), so expect to need the ASI Loader, as with TCS. `.data` is readable on disk.
- `LEGOIndy.exe` is set up in Reloaded-II with the mod enabled.
- Extras table: 53 records of 12 bytes (name pointer, state pointer, flags) from VA `0x9099E8`. Extras shop rows: 24
  bytes each from VA `0x90A2C0`, 24 rows in shop order (six without a Parcel, then one per level).

## Save layout

Found 2026-12-22 by reading the running game (read-only). The live copy of the save data never moves: save offset
X is at `0x9A3660 + X` (exe + `0x5A3660`). A second copy, `0x7F80` higher, is used for saving. "Code" means the game's own
code was read. Confirmed by playing: Story, True Adventurer, artefact count, character states and Treasure.

| Save offset | Meaning | Source |
|---|---|---|
| `0x9854 + area * 16` | Level record; area is the `AREAS.TXT` index (The Lost Temple = 1) | Code, owner's save |
| record +0, +1 | True Adventurer; either one counts | Code |
| record +2 | Unlocked | Code (new game setup), owner's save |
| record +3 | Complete, for story and bonus levels alike. Also what puts characters on sale | Code |
| record +5, +6 | Artefact pieces found; all ten found | Batman's layout and the owner's save (5); +6 from code |
| record +7 | Bit 0: Parcel posted | Code |
| record +12 | Float, 600.0 in story levels | Owner's save |
| `0x9D28` | Characters bought: bit = position among the 60 sold, in `COLLECTION.TXT` order | Code; ids and prices match the live table |
| `0x9D38` | Extras bought: bit = shop row. Row 0 is Adaptive Difficulty, so Extras are bits 1-24 | Code |
| `0x9D60` | Treasure (uint32) | Code |
| `0x9E4C + save index` | Character state; bit 0 and bit 1 set (3) = unlocked | Code, owner's save |
| `0x9FA4` | Star Wars characters found, bits 0-4: C-3PO, Luke, Chewbacca, R2-D2, Leia | Code; order from the live table |
| `0x9FA6` | Bit 0: all five found | Code |

Purchase function: `0x4EE500`; its checks before buying: `0x4EE6A0`. Completion counter: ends at `0x42F994`. Character sale conditions: `0x6154B0`. The exe's code
is encrypted on disk, so read it from the running game.

## How the client works

`client/LegoIndianaJones/GameState.cs` works like Batman's: every 250 ms it reports checks, then writes level unlocks,
Story completion (hidden until Free Play is unlocked), characters and Studs. Since 2026-12-23 it does nothing on the title
screen, where Studs were paid into an empty save and lost: `[0x933E94]+0x12C` is the current level's record and `[0xACC92C]` the
title screen's. Tested on a copy of the title screen's memory and with made-up levels, not in game.

**Shop:** the game silently refuses to sell a character that is already unlocked (`0x6156E0`), so a character received
first could never be bought and its check was lost (found by the owner with Major Toht, 2026-12-22). While the shop is open
(int at `0x9C498C` not 0) the client therefore locks received characters whose bought bit is not set, and unlocks them
again when it closes. In the shop such a character is on sale only once its level shows as complete, so after
that level's Free Play Unlock, as the logic expects. The owner confirmed in game on 2026-12-22 that Toht
shows as locked in the shop and is playable outside it. Buying a received character is still untested. Unlike in Batman, opening the shop does not mark received characters as bought.

## Next steps

1. Done 2026-12-22: Reloaded-II set up, The Lost Temple finished, 10 checks sent.
2. Test seed: `build-output/indy-test-seed`, solo, slot `Indy Test`. Serve it with
   `C:\ProgramData\Archipelago\ArchipelagoServer.exe --port 38281 <zip>`; the mod is already set to `localhost:38281`.
3. Done: the owner saw the received characters playable, Temple and Crusade locked, and no Free Play on The Lost Temple.
   Buying an Extra (Silhouettes) also sent its check.
4. Then test one of each: Parcel, Star Wars character, character purchase, Extra purchase, bonus level.
5. Buy a received character once its level's Free Play is unlocked (Major Toht: Into the Mountains) and check that it sends
   its purchase check.

## Logic guesses to check

- Explosives count only the Bazooka Troopers and Enemy Officers. Plain soldiers' files also list a bazooka, third.
- Extra names were matched to ids by meaning (`EXTRA_TEXT_IDS` in `tools/extract_indy_data.py`). Least certain: Super
  Scream (`sonardisable`), Fertiliser (`poo`) and Poo Treasure (`poomoney`).
