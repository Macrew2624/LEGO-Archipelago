# Hand-off: LEGO Harry Potter: Years 1-4

Last updated 2026-12-22. The world generates, and the client builds and is installed in Reloaded-II's `Mods` folder.
First in-game run 2026-12-22: the owner finished The Magic Begins in a new game. The client connected and sent the right
6 checks: Story, True Wizard, Student in Peril, two House Crest pieces, and the Gold Brick in Year 1 Gryffindor. They match
the live save. The character received (Hufflepuff Boy) was unlocked in the live save. What is still untested is below.

## Tested

65 seeds generated without a failure: 12 each with default options, Story Levels, random Percentages, Open Levels and
Bonus Levels off, and 5 alongside LEGO Batman, LEGO Indiana Jones and TCS. 669 checks by default, 668 without the
bonus level.

The client's detection code was run on a simulated save (6,927 assertions, no failures): each of the 526 save flags
gave exactly its own check; level checks waited for their Level Unlock; all 167 characters went through receive,
lock in the open shop, buy and unlock again; nothing was read or written on the title screen or without a session. The simulation
follows the layout below, so it cannot show that the layout itself is right.

The layout comes from the running game's code, read-only at the title screen. There, its room table matched
`LEVELS.TXT` for every room used, and Harry, Hermione and Ron were the unlocked characters among those collectable.

## Not tested in game

- Every other kind of check: character tokens, Red Bricks, hub Students, lessons, purchases, Builder levels, big builds
  and the bonus level. Also playing as a received character, holding back checks from a locked level, and the goal.
- Buying a character. The purchase is recognised by the character's byte and the price leaving the wallet.
- That received characters lock when the character shop opens and come back when it closes. This was read from code.
- Free Play character selection in the Leaky Cauldron with received characters.
- Setting old saves aside for a new seed. Saves are in `SavedGames/Slot<n>/` in `%APPDATA%/WB Games/LEGO® Harry Potter™`.
- That a Gold Brick, Student in Peril or Red Brick found in a later year's version of a room is saved on the room the
  check is named after.

## Extras as items (2026-12-22)

`randomize_extras`, on by default, makes the 24 Extras items (id base + 700). Buying one stays a check. The save's bits stay
as the game sets them, so the shop, the checks and the game's own completion are unaffected.

**Not tested in game.** Tested: the client's logic on simulated memory (2,701 assertions), the patched addresses
against the game's code, and seeds with the option on and off, alone and with all six games.
To test: receive an Extra without buying it and switch it on; then buy it; then buy one that was not received and check
that the pause menu does not offer it.

How it works (`ExtrasMenuPatch` in `GameState.cs`): the pause menu finds the bits of the Extras to offer (save `0x1A58`)
through the pointer at `0xF723F8`. The client changes the menu's own reads of that pointer, in memory only, to a set it keeps with the
received Extras. It also switches off any Extra that was not received, at every poll. If the code is not the expected one, nothing is
patched, the log says so, and Extras work as in the normal game.

List positions equal the bought bits.
List of Extras: `[0xE278F8]` leads to the records' address, their count and the active flags. A record is 20 bytes, switched on at +`0x12`, active flags at list +`0x10`.
Menu functions: choose around `0x74DB00`, list `0x74E390`. Read from `build-output/hp-memory.exe`, a copy of the running game's image.

## Design

It follows the other worlds. Choices made without asking the owner, so change them if they disagree:

- **Level Unlocks hold back checks; they don't lock levels.** The game leads the player from level to level through
  Hogwarts, and the same "complete" flag drives the story, the year choice and the level map. Clearing or setting it could
  skip lessons or strand a save. So the client reports nothing from a level until its unlock arrives, then everything
  at once, while that save is loaded.
- **No Free Play Unlocks**, for the same reason: hiding a level's completion would affect the year choice.
- All six Year 1 levels start open.
- True Wizard can be reached in Story, but logic waits for a Score multiplier (owner's choice, 2026-12-23).
- Harry, Hermione and Ron are never items. The player's custom characters are left out.
- Every collectible needs one character for each of 10 abilities, as the files don't say which puzzle needs what.
- Character tokens and bought spells are checks although they don't count towards 100%. The `character_tokens` option, on by
  default, can leave the tokens out (owner's choice, 2026-12-23).

The game's completion counter adds up to 688 points, and its Gold Bricks to 200. Everything they count is a check, though
two that share a check (True Wizard in Story and in Free Play) count once. The "year" points are the four big builds;
that name comes from the code near the flag (`iSUPER_SPELL_...`) and the labels `SUPERKIT1` to `SUPERKIT4`.

## Facts about the install

- `E:\SteamLibrary\steamapps\common\LEGO Harry Potter` (Steam app 21130), `.DAT` contents already extracted.
- `LEGOHarryPotter.exe` SHA-256 `6EE3DC4C3062972545F9FF4C3F6707E5D493A42E8E15FAF1452ABBE509854B00`, 32-bit, image base
  `0x400000`. It has a `.bind` section (SteamStub), so expect to need the ASI Loader. `.data` is readable on disk.
- It is **not set up in Reloaded-II yet**: add the game, enable the mod and deploy the ASI Loader.
- English names are in `STUFF/TEXT/TEXT.CSV` and `__PATCH__/STUFF/TEXT/PATCH.CSV`. `ENGLISH.TXT` is left over from
  LEGO Batman.
- `LEVELS.TXT` matches the game's room table up to room 348. After that the game skips some entries.

## Save layout

The live save data moves between launches. `[0xF15080]` (exe + `0xB15080`) points to it; `0x5E130` bytes. All from the
game's code.

In a save file the same data starts at file offset `0x2034`.

| Offset | Meaning |
|---|---|
| `0x1C + room * 12` | Room record; room is the `LEVELS.TXT` index |
| room record +3 | `0x01` Builder level complete, `0x10` Red Brick, `0x20` Gold Brick, `0x40` Student in Peril |
| `0x13CC + area * 20` | Area record; area is the `AREAS.TXT` index (The Magic Begins = 1) |
| area record +4, +5 | True Wizard; either one counts |
| area record +10 | Low 4 bits: crest pieces; `0x10` unlocked; `0x20` complete; `0x80` Student in Peril |
| `0x1A48` | Gold Bricks bought, 12 bits |
| `0x1A58` | Extras bought, by index in the Extras table |
| `0x1A78` | Studs (uint64) |
| `0x6ABC` | Character tokens found, one bit per `CHARS.TXT` index |
| `0x6B14 + index` | Character unlocked (1). Buying one sets this same byte; there is no separate bought mark |
| `0x6DD8` | Lessons and bought spells, by index in the spell table |
| `0xE0E4` | The four big builds, bits 0-3 |

`[0xF72448]` points to the current room object; `+0x220` is the room index and `+0x224` the area index. Room 57 is the title
screen, and -1 means no room is loaded, as between rooms (`0x755490`). The client waits while it is -1.

Tables: Extras `0xE061B0` (24 records of 20 bytes), spells `0xE0F8D8` (`0x28` bytes each). Functions: buy character
`0x51D690`, unlock character `0x7DFC60`, buy spell `0x51A7A0`, buy Gold Brick `0x51F630`, buy Extra `0x51B980`,
completion counter `0x430800`, area complete `0x435B90`, year choice `0x797380`, level map `0x51C380`.

## How the client works

`client/LegoHarryPotter/GameState.cs` polls every 250 ms: it reports checks, then writes characters and Studs. It never
writes level progress.

**Shop:** the game refuses to sell a character that is already unlocked. While the character shop is open, the client
therefore keeps only bought characters unlocked. Otherwise only received ones are. `[world + 0x4F74]` is the room's shop object
(world = `[0xF72448]`); its `+0x8` is the open section, set just before the menu opens (`0x519550`) and cleared when it
closes (`0x51B660`), and `+0x10` is the characters section. The first version locked them in all of Diagon Alley, which
could have made collectibles there and in Knockturn Alley need a bought character. A purchase is a byte that turns
up set while the price leaves the wallet, so a save being loaded is not taken for one.

## Next steps

1. Set the game up in Reloaded-II, then work through "Not tested in game".
2. Look for a safe way to lock levels, if holding checks back turns out to feel wrong.
3. Find which collectible needs which ability, to loosen the logic.
