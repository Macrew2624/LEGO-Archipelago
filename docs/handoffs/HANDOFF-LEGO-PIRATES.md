# Hand-off: LEGO Pirates of the Caribbean: The Video Game

Last updated 2026-12-22. The world generates and is installed in Archipelago, and the client builds and is installed in
Reloaded-II's `Mods` folder. **The client has never run in the game.**

## Tested

- 24 seeds after the compass slider was added: 16 with the Percentages goal, 4 default, 4 alongside the other LEGO games. Before
  that, with the same checks and logic, 60 seeds: 22 with default options, 8 Story Levels, 14 random Percentages, 6 Open Levels,
  4 with minimal accessibility, and 6 alongside the other five LEGO worlds. No failures. 468 checks.
- The client's detection code on a simulated save, in a 32-bit test program (6,841 assertions, no failures). Each check was
  found exactly once and only by its own flag, and level checks waited for their Level Unlock. Items changed only their
  own bytes. Nothing happened on the title screen, while loading or without a session. The simulation follows the layout
  below, so it cannot show that the layout itself is right.
- The shop patch found all nine calls in a copy of the running game's code, and refused altered code. Its replacement code
  was run for real in the test program, for every character. It has not run inside the game.
- Setting saves aside, on a made-up folder.

The layout comes from the running game's code, read-only at the title screen. There the levels, rooms, Extras and
characters matched the generated data, and the game's totals matched the list of checks (497 points, 85 Gold Bricks).

## Not tested in game

- Everything the client does, starting with whether the mod loads and connects.
- Every kind of check, and playing as a received character.
- That the "room is running" test (see "How the client works") holds in the port and in levels. It was only seen at the title
  screen. If the client connects but never reports or changes anything, look there first.
- The shop patch: that a received character can still be bought, that a bought one stays locked until received, and that
  characters still walk around the port.
- When minikits, compass items and Red Hats reach the save data: at once, or at the end of a level.
- What the save files look like. Only `SavedGames` with Steam's marker file has been seen.

## Extras as items (2026-12-22)

`randomize_extras`, on by default, makes the 20 Extras items (id base + 700). Buying one stays a check. The save's bits stay
as the game sets them, so the shop, the checks and the game's own completion are unaffected.

**Not tested in game.** Tested: the client's logic on simulated memory (2,701 assertions), the patched addresses
against the game's code, and seeds with the option on and off, alone and with all six games.
To test: receive an Extra without buying it and switch it on; then buy it; then buy one that was not received and check
that the pause menu does not offer it.

How it works (`ExtrasMenuPatch` in `GameState.cs`): the pause menu finds the bits of the Extras to offer (save `0x8080`)
through the pointer at `0xF7BD9C`. The client changes the menu's own reads of that pointer, in memory only, to a set it keeps with the
received Extras. It also switches off any Extra that was not received, at every poll. If the code is not the expected one, nothing is
patched, the log says so, and Extras work as in the normal game.

List positions equal the bought bits.
List of Extras: `[0xE1882C]` leads to the records' address, their count and the active flags. A record is 24 bytes, switched on at +`0x13`, active flags at list +`0x10`.
Menu functions: choose around `0x82265A`, list around `0x822982`. Read from a copy of the running game's image.

## Design

It follows `lego_clone_wars`. Choices made without asking the owner, so change them if they disagree:

- **Level Unlocks hold back checks; they don't lock levels**, so that a save can't be stranded. The five levels of the first
  film start open.
- **An Extra and its Red Hat are one check.** You pay for the hat, then pick it up, and the pickup sets both saved bits
  together. The game awards three points for that one event.
- **Compass items** are numbered by saved bit. The game's files only have the developers' names for them.
- The Percentages goal has a fifth slider here, for compass items; the owner asked for it on 2026-12-22.
- **The Ride** has one check, no Level Unlock, and needs everything in logic: its door takes 84 Gold Bricks, all there
  are outside it. The Story Levels goal leaves it out.
- The 36 story characters are items (except Captain Jack Sparrow and Will Turner) but have no check, as the game doesn't
  count them. The client keeps Jack and Will playable.
- Every collectible needs one character for each of 15 abilities, as the files don't say which puzzle needs what. Two of
  those rest on a single character: Ragetti's eyeball and Blackbeard's sword.
- The custom characters and the cheat code character are left as in the normal game.

## Facts about the install

- `E:\SteamLibrary\steamapps\common\LEGO® Pirates of the Caribbean The Video Game` (Steam app 311770), `.DAT` contents
  extracted.
- `LEGOPirates.exe` SHA-256 `B6847508B286E9C049675F07D5A44491ACA05842284DF17335DCAD223CB86DD0`, 32-bit, image base
  `0x400000`. It has a `.bind` section (SteamStub). `.data` is readable on disk.
- The game is in Reloaded-II, and the ASI Loader files are in the game folder, but the mod is **not enabled** yet.
- Settings and saves: `%APPDATA%\DisneyInteractiveStudios\LEGOPirates`.
- There is no `CHARS.TXT`. The character lists in `CHARS/PIRATES_*.APJ` give the save indices.

## Save layout

`[0xF7DB84]` (exe + `0xB7DB84`) points to the live save data, `0xB140` bytes.

| Offset | Meaning |
|---|---|
| `0x18 + room * 0x34`, byte +`0x2B` | Room (`LEVELS.TXT` index): `0x20` Gold Brick found, `0x10` Red Hat, `0x01` complete |
| `0x79F8 + area * 20` | Area record: the port 0, the levels 1 to 20, The Ride 21 |
| area record +4, +5 | True Pirate; either one counts |
| area record +7 | Minikits found, 0 to 10. Which ones is not kept, so the n-th found is "Minikit n" |
| area record +10 | `0x20` complete |
| area record +14 | Compass items, 8 bits |
| `0x8078`, `0x8080` | Red Hats collected and Extras owned, by Extra |
| `0x80A0` | Studs (uint64) |
| `0x80A8`, `0x80AA` | Completion points (uint16), Gold Bricks (byte) |
| `0xAD58` | One bit per character: the game itself unlocked it (purchase or story) |
| `0xADB0 + index` | Character playable (1). The game sets it together with the bit; items only change this byte |

Other addresses:

- `[0xF6CE1C] + 0x1D68`: what the game is doing. 9 and 10 are a running room, 11 leaves it, the rest load the next one.
- `0xF791B4` current room, `0xE0BDE8` current area (-1 for none). The title screen is room 439, but in area 1.
- `0xF7917C` and `0xE0BDEC` look like the current room and area too, but hold the ones just **left**.
- Tables: Extras `0xC8E948` (20 records of 24 bytes), rooms `[0xF79178]` (467 of `0x98` bytes).
- Functions: character playable? `0x7D0440`, unlock character `0x7D0530`, new save `0x89D120`, completion counter
  `0x89C1C0`, Red Hat pickup `0x72A5C0`.

The Ghidra project and the whole program decompiled (`pirates.c`, searched with `q.py`) are in
`build-output/ghidra-pirates`, which git ignores.

## How the client works

`client/LegoPirates/GameState.cs` polls every 250 ms while a room is running, except in the opening film, the title screen
and the credits. It reports checks, then writes characters and Studs. It never writes level progress.

**Shop:** the port refuses to sell a character that is playable. Once a session is ready, `HubShopPatch` redirects nine
calls to `0x7D0440` to a small function that reads the bit at `0xAD58` instead of the byte. The port then follows what
was bought, and everything else follows what was received. The patch first compares every call with what it expects. If
one differs, the client logs it and does nothing at all.

The game's own completion percentage counts playable characters, so it may not match the checks.

## Next steps

1. Enable the mod in Reloaded-II, then work through "Not tested in game".
2. Find which collectible needs which ability, to loosen the logic.
