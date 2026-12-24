# Hand-off: LEGO Harry Potter: Years 5-7

Last updated 2026-12-23. The world generates, and the client builds and is installed in Reloaded-II's `Mods` folder.
**The client has never run in the game**, and no save has been made yet. The game was started once, without the mod, to
copy its memory at the title screen.

## Tested

- **Data:** compared with the tables in the running game's memory: names, prices, ids and "counts towards 100%" marks of all
  characters, prices and Red Brick rooms of all Extras, area names, and the rooms with a Gold Brick or Student in Peril. No differences.
- **100%:** the game's completion counter adds up to 699 points, and its Gold Bricks to 200. Everything it counts is a check.
- **Seeds:** 77 generated without a failure: 24 with default options, 8 each with Story Levels, random Percentages, Open
  Levels, Extras off, Bonus Levels off and all three of those switched together, and 5 with all seven games. 735 checks by
  default, 734 without the bonus level.
- **Seeds with a multiplier needed for True statuses (2026-12-23):** 304 more over all seven games, 20 of each with default options and
  20 of each Harry Potter game without tokens (535 checks here, 502 in Years 1-4). In the 268 with Extras as items, no
  playthrough had a True status before a multiplier.
- **Client logic:** 8,327 assertions on a simulated save, no failures. Each of the 559 save flags gave exactly its own check,
  and all of them with all purchases gave all 735. Level checks waited for their Level Unlock. Each of the 200 characters could be bought
  before, after and without being received, and worked only once received. Items changed only their own bytes. Nothing was written
  on the title screen, in the two film rooms or without a session.
- **Patches:** the nine patched addresses match a copy of the running game's code, and altered code is refused.

The simulation follows the layout below, so it cannot show that the layout itself is right.

## Not tested in game

Everything the client does. In the guide's order: connecting, a new game, the checks of one level, playing as a received
character, one of each purchase, an Extra, and the goal. In particular:

- **The character shop.** Receive a character, find its token, and check that the shop still sells it, takes the Studs and
  marks it as sold. Then buy one that was not received: it must stay locked.
- When the client starts working after a save is loaded (`IsPlaying`): the room pointer was only seen at the title screen.
- Lessons and bought spells, which are kept outside the save block.
- That a Gold Brick, Student in Peril or Red Brick found in another year's version of a room is saved on the room the
  check is named after.
- Setting old saves aside for a new seed. The folder's name comes from the executable, and the shape of a save in it has not been seen.
- Whether the ability list is complete. It comes from the character files, not from playing.

## Extras as items

`randomize_extras`, on by default, makes the 24 Extras items (id base + 700). Buying one stays a check. The save's bits stay
as the game sets them, so the shop, the checks and the game's own completion are unaffected.

To test: receive an Extra without buying it and switch it on; then buy it; then buy one that was not received and check
that the pause menu does not offer it.

How it works (`ExtrasMenuPatch` in `GameState.cs`): the pause menu finds the bits of the Extras to offer (save `0x1A50`)
through the pointer at `0x10575F4`. The client changes the menu's own reads of that pointer, in memory only, to a set it keeps
with the received Extras. It also switches off any Extra that was not received, at every poll. If the code is not the
expected one, the menu is not patched, the log says so, and Extras work as in the normal game.

- List positions equal the bought bits.
- List of Extras: `[0xEDE918]` leads to the records' address, their count, and at +`0x10` the active flags. A record is 24
  bytes, switched on at +`0x13`. The definition it points to has its flags at +8.
- Patched operands: choose `0x7A5FE4`; list `0x7A6322`, `0x7A633F`, `0x7A645D`, `0x7A647C`.

## Design

It follows Years 1-4. Choices made without asking the owner, so change them if they disagree:

- **Level Unlocks hold back checks; they don't lock levels**, and there are no Free Play Unlocks. The story leads from level to level
  here too.
- All six Year 5 levels start open.
- Harry, Hermione and Ron are never items, but their other outfits are. The player's custom characters are left out.
- Every collectible needs one character for each of 10 abilities, as the files don't say which puzzle needs what.
- Character tokens and bought spells are checks although they don't count towards 100%. The `character_tokens` option, on by
  default, can leave the tokens out (owner's choice, 2026-12-23).
- Logic waits for a Score multiplier before any True Wizard (owner's choice, 2026-12-23).
- The bonus level, collecting 1,000,000 Studs, needs everything in logic. It has no name in the game's texts, so the check is
  "Bonus Level - 1,000,000 Studs Completion".
- The second half of Year 7 is "Year 7 Part 2" in the names. The game's files number it 8.

The game counts a character towards its own 100% by the byte that makes it playable. So while the client runs, the
game's percentage follows the received characters, not the bought ones.

## Facts about the install

- `E:\SteamLibrary\steamapps\common\LEGO Harry Potter Years 5-7` (Steam app 204120), `.DAT` contents already extracted. The
  drive is slow to search; read single files. `LHPCR` beside it is the remastered collection, another game.
- `harry2.exe` SHA-256 `D933F68E1F7CF738933390AA070166123C27958656AC72D6BD03706FF47A74F0`, 32-bit, image base `0x400000`. It has a
  `.bind` section (SteamStub): the code can only be read from the running game.
- Saves: `%APPDATA%\WB Games\LEGO Harry Potter 2\SavedGames`, not created yet.
- It is **not set up in Reloaded-II yet**: add the game, enable the mod and deploy the ASI Loader.
- There is no `CHARS.TXT`. The character ids in `tools/hp2_character_ids.py` were read from the running game's memory.
- `LEVELS.TXT` is in another order than the game's room table; `room_index` in the extractor converts it.

Copies of the running game, not in git: `build-output/hp2-memory.exe`, and Ghidra's output in `build-output/ghidra-hp2`
(`hp2.c`, searched with `q.py`).

## Save layout

`[0x1054554]` (exe + `0xC54554`) points to the live save data; `0x54158` bytes. All from the game's code, except where noted.

| Offset | Meaning |
|---|---|
| `0x18 + room * 12` | Room record; room is the game's own index |
| room record +2 | `0x01` complete, `0x10` Red Brick, `0x20` Gold Brick, `0x40` Student in Peril |
| `0x13C8 + area * 20` | Area record; area is the `AREAS.TXT` index (Dark Times = 0, bonus level = 28) |
| area record +4, +5 | True Wizard; either one counts |
| area record +10 | Low 4 bits: crest pieces; `0x20` complete; `0x80` Student in Peril |
| `0x1A40` | Gold Bricks bought, 16 bits |
| `0x1A50` | Extras bought, by index in the Extras table |
| `0x1A70` | Studs (uint64) |
| `0x1A78`, `0x1A7A` | Completion points and Gold Bricks, as last counted |
| `0x3774` | Character tokens found, one bit per character id (`0x74` bytes) |
| `0x37E8 + id` | Character unlocked (1). Buying one sets this same byte; there is no separate bought mark |

**Lessons and bought spells are not in this block.** They are 64 bits at `0xF06AB0`, by index in the spell table. A new game
sets some other bits there, none of which are checks.

`[0x105B33C]` points to the current room's record, with its index (2 bytes) at +`0x64`. It is 0 until a room is loaded. Room 402
is the title screen; 0 and 1 are the logos and the credits. A new game unlocks Harry (327), Hermione (328) and Ron (623).

Functions: buy character `0x408700`, draw the character shop `0x488A60` and `0x42F000`, buy Extra `0x4088C0`, buy Gold Brick
`0x408F90`, buy spell `0x42FD40`, completion counter `0x732060` (maximum) and `0x732670` (current), new game `0x732FE0`.
The shop at `0x738FB0` looks like the older games' but nothing uses it.

## How the client works

`client/LegoHarryPotter2/GameState.cs` polls every 250 ms: it reports checks, then writes characters and Studs. It never
writes level progress.

**Shop** (`CharacterShopPatch`): the game refuses to sell a character that is already unlocked, and keeps no other mark of a purchase. The
shop finds the tokens and the unlocked bytes through the pointer at `0x10546E4`. The client changes the shop's own reads of it (operands
`0x42F49B`, `0x488B74`, `0x488C54`, `0x40876E`), in memory only, to a copy it keeps: the save's tokens, and a byte for each *bought*
character. A purchase sets its byte in that copy, which is how the client notices it. The save's bytes only follow received
characters, so nothing has to be locked while the shop is open, as in Years 1-4.

If that code is not the expected one, the client logs it and does nothing at all in the game, because received characters
could no longer be bought.

A character bought before the client has connected is locked again once it has, and can be bought again to send its check.

## Next steps

1. Set the game up in Reloaded-II, then work through "Not tested in game".
2. Find which collectible needs which ability, to loosen the logic.
