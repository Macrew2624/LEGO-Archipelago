# Hand-off: LEGO Batman 3: Beyond Gotham

Last updated 2026-12-24. The world generates and is installed in Archipelago, and the client builds and is installed in
Reloaded-II's `Mods` folder. **The client has never run in the game**, and the game was never started for this work.

## Tested

- 48 seeds, no failures: 20 default, 3 Story Levels, 3 DLC goal, 3 with the DLC included, 3 Open Levels, 3 without Extras as
  items, 2 with the DLC goal, Open Levels and no Extras, 2 with minimal accessibility, 6 with Percentages (5 random, 1 with all
  at 0), and 3 with all ten LEGO games together. All of them were run again with the final version.
- **Any load address (2026-12-24).** Windows may load the executable somewhere other than `0x400000`, and the client used to stop when it did. It
  now adjusts every address (`IGameMemory.Base`, `At`). The same tests pass with the executable at `0x400000` and moved to
  `0x60000000` with its own relocations applied, where any address left unadjusted fails. Not seen in a running game.
- The client's code on a simulated game, in a 32-bit test program (4,463 assertions, no failures). Each check was sent only by its
  own flag, everything set sent all 834, and level checks waited for their Level Unlock. Nothing happened on the title
  screen, while a level loads, in a test area or without a session. It also works with no DLC installed.
- Every patched address matches the game's executable, and altered code or a wrong price is refused with nothing changed. The
  added code was run for real, against stand-ins for the game's functions. It has not run inside the game.
- **Names compared with real saves:** all 586 names of the base game are in the owner's save and in a downloaded 100% save. The
  12 names of the DLC levels are in the downloaded one, whose six DLC files each hold one story, one True Hero, ten Minikits and
  one Adam West.
- Setting saves aside, through a made-up Steam interface. Only the lookup of the real one at `0x1263444` was not run.

The layout of the live list in memory comes from the game's code only. No running game was compared with it.

## Not tested in game

- Everything the client does, starting with whether the mod loads and connects.
- The "is a level being played?" test (see "How the client works"). If the client connects but never reports or changes anything,
  look there first.
- Every kind of check, and playing as a received character.
- **The hubs during the story**, while characters the story has given are locked again because they were not received. It was
  not looked up whether a hub ever needs one of them to go on. If a save gets stuck, this is the place
  to look.
- The shop patch: that a received character still stands in a hub to be bought, that buying it sends the check, and that a bought one
  stays locked until received.
- Setting real saves aside through Steam, and putting them back.
- The DLC levels, and that DLC characters are left alone.

## Extras as items

`randomize_extras`, on by default, makes the 20 Extras items (id base + 700). Buying one stays a check, and so does finding its red
brick. Four are on sale from the start and have no red brick.

To test: receive an Extra without buying it and switch it on; then buy it; then buy one that was not received and check that the
pause menu does not offer it.

How it works (`ExtrasMenuPatch` in `GameState.cs`): the menu asks `0x1021600` whether each Extra was bought. Its two calls
(`0xF8EF2E` listing, `0xF8F292` choosing) go to a function that answers from the client's table of received Extras. The switch
(`0x1034470`, called at `0x1047549`) refuses an Extra that was not bought, so a wrapper marks it as bought during that one call. That is
why the client only reports a purchase it has seen in two polls. The shop's own question (`0x449A05`) still asks the save.

An Extra that was received and used before its red brick was found may be on sale early. No check is lost by that.

## Design

It follows `lego_movie`. The owner decided one thing, on 2026-12-24: **DLC is a goal of its own.** Choices made without asking the
owner, so change them if they disagree:

- **DLC does not count towards the game's 100%.** Every function that works out the percentage asks only for the base game's pack.
  So the six DLC levels' 78 checks are only in seeds with the DLC goal or with Include DLC, which is off by default. No other goal
  needs them. DLC characters are neither items nor checks.
- **Level Unlocks hold back checks; they don't lock levels**, so that a save can't be stranded. The first two levels start open.
- **Every collectible needs one character for each of 26 abilities**, as in the other games. Seven abilities rest on one
  character each. Suits don't count, except that Batman's and Robin's own are taken for granted for the abilities they cover.
- **Quests, Gold Bricks, races and VR Missions in the hubs are checks**, as they count towards 100%.
- A level's four own Gold Bricks (story, Minikits, True Hero, character tokens) and those of 17 VR Missions only repeat other
  checks, so they are not checks themselves. This accounts for all 250 Gold Bricks.
- The bonus level, its VR Missions and Adam West himself need everything in logic. How the bonus level opens was not looked up.
- The VR Missions need nothing in logic, as they open with the story and are played with their own characters.
- Minikits are numbered by how many of a level's were found.
- Batman and Robin are never items; the client keeps them unlocked.

The weights in the game's percentage were not found. Every type that it counts is a check. One type (`0x03AB292C`, 12 entries, all
about custom characters by the looks of it) was not identified and is not a check.

### For tighter logic later

The level files list the abilities that only matter in Free Play (`freeplayonly_abilities`). They say what a level uses, not which
collectible needs what. `FREE_PLAY_ABILITIES` in `worlds/lego_batman_3/level_data.py` has them, and nothing reads it yet.

## Facts about the install

- `E:\SteamLibrary\steamapps\common\LEGO Batman 3 Beyond Gotham` (Steam app 313690, build 18924960), `.DAT` contents extracted.
- `LEGOBatman3.exe` SHA-256 `5E2232F5070E6718AD0DE714F4BC1D138B2AB52042334AF074659E687C4EE6C8`, 32-bit, made for image base `0x400000`. It is
  **not** encrypted. `LEGOBatman3_DX11.exe` is 64-bit and not supported, so start the 32-bit one.
- **Saves are in Steam's cloud storage**, as `savedgames/slot1/game1.savegamedata`, with a `dlc<n>.savegamedata` for each pack. Steam's
  local copy is `Steam/userdata/<id>/313690/remote`. The client sets them aside through the game's own import of
  `SteamRemoteStorage` at `0x1263444` (interface version 006). Copies go to
  `%LOCALAPPDATA%/LEGO-Archipelago/batman-3-save-backups`.
- The DLC levels are in `__DLC1__`, `2`, `3`, `6`, `7` and `8`.
- The game has not been added to Reloaded-II yet.

## Collectables

Progress is not one block of data, as in the older games. The game keeps a list of objects, one for each thing that can be collected,
and saves each one's flags and state. Names are hashed: FNV-1, 32 bits, upper case (`hash = hash * 0x01000193 ^ character`, from
`0x811C9DC5`).

`[0x1C3FB84]` is the list. `+0x74` is the first type; in a type, `+8` is the next one, `+0xC` its hashed name and `+0x10` its first object.

| In an object | Meaning |
|---|---|
| `+0x04` | Next object of the type |
| `+0x0C`, `+0x10` | Level index, area index, or -1 |
| `+0x14` | Flags: `0x1` collected, `0x2` collected in a level not finished yet. The game counts either |
| `+0x1C` | DLC pack, 0 for the base game |
| `+0x20` | Definition |
| `+0x24` | Hashed name: `<level or area>_<name>`, or only the name if it belongs to neither |
| `+0x2C`, `+0x30` | State now, and state to save: hashed names |

In a definition, `+0x1C` leads to the list of states (count at +0, address of the hashes at +8), `+0x20` to an Extra's record (flags at +8) and
`+0x2C` to a character's record (index at +0 as int16, price at +8, sold at `+0x1C` bit `0x02`).

- Characters: Locked, Unlocked (for sale), Collected. Extras have a fourth state, switched on.
- Types and their hashes are in `TYPES` in `tools/extract_batman3_data.py`.
- A character's index is handed out while the game starts, so the client reads it from the record.

Other addresses:

- World manager `[0x1D9AD50]`: `+0xD4` world, `+0xD8` next world. World `+0x7C` scene; scene `+0x68C` loaded, `+0x714` room; room `+0xC` its level.
- Levels: blocks of 2,000 at `[0x1DD8E78 + 20 * block]`, `0x60` bytes each; name at `+0x40`, area at `+0x54`. Areas: blocks of 100 at
  `[0x1DCA7A8 + 20 * block]`, `0x2F0` bytes each, name at `+0x4C`. Area 0 loading, 1 the hub, 6 to 20 the levels, 21 the bonus level.
- The title screen is the level `Titles`, in the first level's area, so it is told apart by name.
- Studs: `[[0x1C3FC34] + 0x88]`, saved at `+0x18`, total at `+0x20` (both uint64), set flag at `+0x28`.
- Extras switched on: `[0x1C3FC40] + 0x88` (uint64).

The disassembly (`batman3.asm`), the executable and small readers for it (`x.py`, `callers.py`) are in `build-output/ghidra-batman3`,
which git ignores.

## How the client works

`client/LegoBatman3/GameState.cs` polls every 250 ms. Once a session is ready and the first world exists, it applies the shop patch. It does
the rest only while a level or hub is being played. It walks the whole list, reports checks, then writes characters, Studs and Extras. It
never writes level progress.

**Characters:** a received one gets the state Collected and its flag. One that was not received loses both, and goes back to Locked if it
was bought or given. One still to be bought keeps the game's own state. Six other forms, such as Clark Kent, follow their character.
Price and "sold" are compared with the client's data first; if anything differs it does nothing at all.

**Shop:** `HubShopPatch` sends four calls to "is this character unlocked?" (`0xF4C420`, at `0x109145A`, `0x10914CE`, `0x108B6CE`, `0x10828AD`)
to a function that answers from the client's own set of bought characters. The two calls to "unlock this character" (`0x10774E0`, at
`0x10775A8` and `0x107760C`) add the character to that set. The game charges only if the second answers true, so a character can't be
paid for twice.

**Characters given by the hubs** (Green Lantern, Martian Manhunter, Plastic Man, Adam West, Bat-Mite and three disguises) are noticed by
the same call. If that was missed, a completed level, all Adam Wests or all quests send their check too.

The game's own completion percentage counts unlocked characters, so it may not match the checks.

## Next steps

1. Add `LEGOBatman3.exe` to Reloaded-II and enable the mod, then work through "Not tested in game". Start with the "is a level being
   played?" test and the hubs during the story.
2. Find out how the bonus level opens, and tighten the logic with the lists under "For tighter logic later".
