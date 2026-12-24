# Hand-off: LEGO Indiana Jones 2: The Adventure Continues

Last updated 2026-12-23. The world generates and is installed in Archipelago, and the client builds and is installed in
Reloaded-II's `Mods` folder. **The client has never run in the game.**

## Tested

- 64 seeds, no failures: 30 with default options, 3 Story Levels, 6 Percentages, 22 with on/off options switched the other
  way, and 3 alongside the seven other LEGO games. 346 checks.
- The client's code in a 32-bit test program (9,866 assertions, no failures). It ran on a copy of the running game's memory from
  the title screen, holding a real save or a made-up one. Each check was found by its own flag and no other, and level checks waited
  for their Level Unlock. Nothing happened at the title screen, while loading or without a session.
- The real save from this computer gave the expected checks (Hangar Havoc completed with True Adventurer, and the Janitor bought).
- The patch found all ten calls in that copy of the game's code, and refused altered code. Its replacement code was run for real in the test
  program, for every character. It has not run inside the game.
- The progress file, the options, and setting saves aside, on a made-up folder.

The rooms, characters, prices and Extras in the running game matched the generated data. Hub, story and treasure rooms were
simulated from the game's own tables: the game was only seen at its title screen.

## Not tested in game

- Everything the client does, starting with whether the mod loads and connects.
- Every kind of check, and playing as a received character.
- Closing characters in a hub (`ApplyHubCharacters`): that nobody can switch to or board one that was not received, that it
  opens when received, and that a closed one can still be **bought**.
- The party the game picks for treasure levels, with few or no characters received.
- That the "playing" test (see "How the client works") holds in hubs and levels.
- Whether 252 Level Creator objects can be bought in one save. The game has 510 object ids, but not all may be for sale.

## Extras as items

`randomize_extras`, on by default, makes the 18 Extras items (id base + 700). Buying one stays a check.

This game keeps two separate marks, so no code is patched. The bought Extras are at `0x10610B0`, by purchase bit. The hub bricks, their
counters and the save read those. The Extras the pause menu offers are the bits at save `0x20FAC`, by position in the Extras list.
The client only changes the second, and leaves Adaptive Difficulty (position 0) alone. It also switches off any Extra that was not
received, at every poll.

The Extras list: `[0xECB440]` leads to the records' address, their count and, at +`0x10`, the active flags. A record is
28 bytes, switched on at +`0x18`. The game's own completion percentage may count usable Extras instead of bought ones.

**Not tested in game.** To test: receive an Extra without buying it and switch it on; then buy it; then buy one that was not
received and check that the pause menu does not offer it.

## Design

It follows `lego_pirates`. Choices made without asking the owner, so change them if they disagree:

- **Level Unlocks hold back checks; they don't lock levels.** Each covers a story level and the treasure level with the same
  number. Bonus and super bonus levels have none. The first Crystal Skull hub's five levels start open.
- **Level Creator checks:** the game counts the four tutorials and the objects bought for the creator. The objects give one check for
  every 21, up to 252. The `level_creator` option (on by default) can leave these 16 checks out.
- **A character sold in several hubs is a check in each**, but a single item.
- **A received character must still be bought in a hub before you can switch to it there.** Until then it stands there for sale, and the
  client leaves it so, because the purchase is a check.
- Seven characters are never items: both of Indy's outfits, Jock, Willie, Sallah (Fez), Indiana Jones (Crystal Skull) and
  Mac, who are free in the hubs from the start. Mac's purchase is still a check.
- Logic is by hub, as the files don't say which puzzle needs what: see the player docs in `worlds/lego_indiana_jones_2/docs`.

## Facts about the install

- `D:\SteamLibrary\steamapps\common\Lego Indiana Jones 2` (Steam app 32450), `.DAT` contents extracted.
- `LEGOIndy2.exe` SHA-256 `B3D3A7871187DBB6BD5D357E93A8153585AC68FBE3A302BAE7E4CCB372D74EDE`, 32-bit, image base
  `0x400000`, encrypted on disk (SteamStub).
- Saves: `%APPDATA%\LucasArts\LEGO® Indiana Jones™ 2\SavedGames\SaveGame<n>.LEGO®_Indiana_Jones™_2_SavedGame`, 537,600 bytes.
  The live data starts at `0x2028` in the file. Steam's marker file in that folder is left alone.
- The game's room table skips the `test_level` rooms of the files; without them the order is the same.

## Save layout

`[0xF08080]` points to the live save data, `0x813D0` bytes.

| Offset | Meaning | Known from |
|---|---|---|
| `0x1C + room * 0x14C` | Room record | code, real save |
| room +`0x141`, +`0x142` | True Adventurer; either one counts | code, real save |
| room +`0x143` | `0x01` complete | code, real save |
| `0x20FAC` | Usable Extras, a bit per list position | code |
| `0x20FC8` | Studs (uint64) | code, real save |
| `0x259B0 + character` | Bought: a bit for each hub, 0 to 5 | code, real save |
| `0x3D5E4` | Level Creator objects bought: 64 bytes, bits 1 to `0x1FE` | code |
| `0x3D624` | Bought Extras, copied from `0x10610B0` when the game saves | code |

Other addresses:

- `0x105B598` current room, `[0x1059E0C] + 0x130` pointer to its entry in the room table `[0x105B564]` (236 of `0x510` bytes, flags at
  +`0x6C`: `0x40` hub, `0x8000000` treasure level). The title screen is room 51.
- Characters placed in a room: `[0x1055A44]`, count `[0x1055A40]`, `0x22D0` bytes each. +`0x4C`: `0x1` active, `0x100` played.
  +`0x1CFC`: `0x80` not swappable. +`0x1EC8`: character (int16). +`0x86C`: `0x1` for sale.
- Functions: owned? `0x8C2C40` (character, hub), buying in a hub `0x5AC820`, Extra bought? `0x8F8C60`, Extra usable? `0x86F730`, completion
  counter `0x47EB60`.

The decompiled program (`indy2.c`, searched with `q.py`) is in `build-output/ghidra-indy2`, which git ignores. The seed and
client tests are in `build-output/indy2-probe`.

## How the client works

`client/LegoIndianaJones2/GameState.cs` polls every 250 ms. It counts as playing when the current room matches the loaded one and is
neither the title screen, a logo nor the credits. It reports checks, then applies Studs, characters and Extras. It never writes level
progress or purchases.

**Characters in hubs:** the game never switches to, or boards, an object with the `0x80` mark. No code in the game sets that
mark, as far as the decompiled program shows. In hubs, the client sets it on characters and vehicles that were not received, except one
that is being played, and clears it when they arrive. The for-sale mark is separate.

**Playable characters** (`PlayablePatch`): ten calls to "owned?" pick who can be played. They are sent to a small function that
answers from the received items in hubs and treasure levels, and asks the game everywhere else. The shop and the counters still
read the save. If one call isn't as expected, nothing is patched, the client logs it and does nothing at all.

## Next steps

1. Add the game to Reloaded-II with the ASI Loader, enable the mod, then work through "Not tested in game".
2. Find what each hub needs, to loosen the logic.
