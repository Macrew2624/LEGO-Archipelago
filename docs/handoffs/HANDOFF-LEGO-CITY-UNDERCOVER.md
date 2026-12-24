# Hand-off: LEGO City Undercover

Last updated 2026-12-24. The world generates and is installed in Archipelago, and the client builds and is installed in
Reloaded-II's `Mods` folder. **The client has never run in the game**, and the game was never started for this work.

## Tested

- 50 seeds, no failures: 20 default, 3 each of Story Levels, Open Levels, Open Disguises, no Extras as items, no tokens, minimal
  accessibility, and all of those options together, 6 with random Percentages, and 3 with all eleven LEGO games. 1,455 checks.
- The client's code on a simulated save, in a 64-bit test program (4,958 assertions, no failures). Each check was sent only by its own
  flag, everything set sent all 1,455, and held-back checks waited for their unlock. Nothing happened on the title screen, while a
  world loads or without a session.
- The patches, on the bytes of the real executable. Only the expected instructions changed, and altered code or prices were refused
  with nothing changed. The game's own "is this unlocked?" function was run, patched, for every character index. The code put in
  front of the menu's functions ran too, but the menu itself did not.
- Setting saves aside, through a made-up Steam interface.

Part of the save layout was compared with a real one: the owner's own, nearly new save. Studs, points, Gold Bricks, and the
characters, tokens and Extras it had all matched. Read that save, never change it.

## Not tested in game

- Everything the client does, starting with whether the mod loads and connects in a 64-bit game.
- The "is a level or the city being played?" test (`IsPlaying`). If the client connects but never reports anything, look there first.
- Every kind of check. The owner's save has none of the city, story, station or level ones, so those offsets rest on the code alone.
- **Two saves in one launch:** whether the game clears the story steps and city objectives before another save counts as playing. If not,
  the first save's would be sent for the second. Until this is known, restart the game before changing saves.
- Disguise booths and call points offering exactly what was received, and the shops selling the rest. In the shop, a received character
  that was not bought may look unlocked, as part of the picture comes from the patched function.
- Using a character that was bought but not received when a save is loaded that was last played as that character.
- Setting real saves aside through Steam, and putting them back.

## Design

It follows `lego_pirates` and `lego_movie`. Choices made without asking the owner, so change them if they disagree:

- **Level Unlocks hold back checks**, as the story leads from level to level. The first two levels start open.
- **Disguise Unlocks are new.** The owner agreed on 2026-12-24 to keep them on by default. The story gives Chase six more disguises, and most of the 379 Gold Bricks in the city belong to one. Taking
  a disguise away could strand a save, so its unlock only holds back that disguise's 29 to 39 Gold Bricks. `open_disguises` turns this off.
  Without it almost the whole game would be open from the start. The police challenges, Super Builds, Free Runs, Time Trials, pigs, booths
  and ticket machines need no unlock.
- **Characters are looks**, not abilities: every robber can do what Chase's robber can. So no rule needs one, unlike in the other
  games, and the "one character per ability" rule has nothing to apply to.
- **LEGO City Hero** is this game's True status, so it needs a stud multiplier in logic. So do the 16 Gold Bricks on sale.
- **Not checks:** what a new game already has (plain-clothes Chase, his second player's two, the Squaddie, the Swooper and
  three ring tones), the "Game Complete" Extra, which the counter leaves out, and 20 bonus bricks kept by hashed name at `0xFA7C`,
  which are not in the total either.
- **Character tokens** don't count towards 100%. They are checks by default, as in both Harry Potters (`character_tokens`).
- **No DLC** was found. The `CUSTOM_` and two `2016_` entries of the collection are not counted by the game.
- **Story steps** have names made from the developers' variable names, as the game shows none. Some may read oddly.

### Completion counter

| What | Points | Gold Bricks |
|---|---|---|
| Level: story, LEGO City Hero, all four shield pieces | | 3 |
| Shield piece, 60 | 1 each | |
| City objective, 379 | | 1 each |
| Police Station: found 10, bought 16 | | 1 each |
| Character or vehicle, 425 | 1 each | |
| Extra bought, 39 | 2 each | |
| Story step, 66 | 1 each | |

That makes 450 Gold Bricks. Red Bricks are not counted by themselves, but the Extras need them.

## Facts about the install

- `E:\SteamLibrary\steamapps\common\LEGO City Undercover` (Steam app 578330), `.DAT` contents extracted.
- `LEGOLCUR_DX11.exe` SHA-256 `624FED07274BBD105D1D571ECB97A290DF6F6F0AFF76898C516890DA6D136F76`. **64-bit**, not encrypted, and loaded at a
  different address each launch. Every address below is an offset from there.
- Saves are in Steam's cloud storage, as `savedgames/slot1/game1...`, `options1...` and `feopts1...`. The client asks Steam through the game's
  import of `SteamRemoteStorage` at `0xC037C8` (interface version 012; the game's own calls confirm the positions). The owner had one
  save on 2026-12-24. In the file, the live data starts at `0x2038`.
- The game has not been added to Reloaded-II yet.

## Save layout

`[0x1C7F160]` points to the live save data, `0x62A70` bytes. "Save" means also seen in the owner's save; the rest comes from the code.

| Offset | Meaning | Source |
|---|---|---|
| `room * 0x34` | Room records; +`0x2A` bit `0x10`: Red Brick | code |
| `0xF3EC + area * 20` | Area records, in the order of `AREAS.TXT`: the levels are 1, 2 and 4 to 16 | code |
| area record +4, +5 | LEGO City Hero; either one counts | code |
| area record +9 | `0x02` Red Brick | code |
| area record +`0xA` | `0x0F` shield pieces, `0x20` story complete | code |
| `0xFA68` | Gold Bricks bought, 16 bits | code |
| `0xFA70` | Red Bricks by Extra, 64 bits | save |
| `0xFA78` | Gold Bricks found in the Police Station, 10 bits | code |
| `0xFA80` | Extras bought, 64 bits | save |
| `0xFB10` | Studs (uint64) | save |
| `0xFB18`, `0xFB1A` | Points, Gold Bricks | save |
| `0x122E0` | Characters and vehicles: a bit for each token | save |
| `0x12360 + index` | Character or vehicle bought or given (1) | save |

A Red Brick is in one of three places: the area record if `AREAS.TXT` gives the Extra to a level, a room record if a room does, or
the bits at `0xFA70`. The game's own test is `0x7EF800`. The client reads the Extras' records once and then checks all three.

Other data:

- **Collection table** `[0x11827B8]`, count (uint16) `0x11827C2`, `0x2C` bytes each, in the order of `COLLECTION.TXT`: save index +0 (int16,
  **given out while the game starts**), price +4.
- **City objectives:** `[[[0x17ECA28] + 0x978]]` is a list of bits, numbered by position in `SCANNER_OBJECTIVES.TXT`.
- **Script variables:** `[0x17ECA08] + 0xE0` has a pointer to the blocks and, at +8, their number. A block is 24 bytes: hash of its name, the
  address of a list of variables at +8, their number (uint16) at +`0x10`. A variable has its name's hash at +`0xC` and its value at +`0x10`. The hash
  is FNV-1 of the name in capitals. The story steps are the block `Flow_Setup.Flow_Completed`.
- **World:** `[0x1C6A768]`: +`0x178` world, +`0x180` and +`0x188` pending worlds. World +`0x98` scene; scene +`0xB18` loaded, +`0xBB0` room; room +`0x18` its
  record. Rooms `[0x1C7EB80]` (`0x188` bytes, area at +`0xAB`, title screen `0x40000000` at +`0x170`), count `0x1C7EB6C`. Number of areas `0x1C7D438`.

The disassembly, the readers for it (`x.py`, and `dec.sh` for Ghidra) and decompiled functions (`out/`) are in
`build-output/ghidra-undercover`, which git ignores.

## How the client works

`client/LegoCityUndercover/GameState.cs` polls every 250 ms. Once a session is ready and the game has read its characters, it applies the
character patch. It does the rest only while a level or the city is being played.

**Characters and vehicles** (`CharactersPatch`): the save's bytes keep meaning "bought", so the shops, tokens, checks and the game's 100% work
as they are.

- The function "is this unlocked?" (`0x88C020`) serves everything outside the menus. Its load of the save's block at `0x88C0B8` became a
  jump to code that uses the received items instead, for the 402 that are items.
- One menu (`0x25E4B0`) is the character shop, vehicle shop, call point, disguise booth, Red Brick shop and Gold Brick shop (kinds 0 to 5
  at +`0x14A4`), and reads the save's block itself, in 15 places (`MenuLoads`). Those now go through a pointer of the client's. The only
  call to the menu (`0x25E49F`) and the three to its counting function (`0x2653C0`) first set that pointer: to a copy with
  the received items for kinds 2 and 3, and to the save for the others.
- The new code and data must be within 2 GB of the executable. `ProcessMemory.AddData` looks for a free place near it.

## Extras as items

`randomize_extras`, on by default, makes the 36 Extras items (id base + 700). Buying one stays a check, and so does finding its Red Brick.

- Menu reads patched: `0x7F16AE` (choosing), `0x7F0C06` and `0x7F0D5B` (listing), all of the pointer `[0x1C7E850]`.
- List of Extras: `[0x11755F8]` leads to the records' address, their number at +8 and the active flags at +`0x18`. A record is 32 bytes: definition
  at +0 (its flags at +`0x10`), price +8, level's area +`0x13`, room +`0x14`, switched on +`0x1A`. List positions equal the bought bits.
- The shop can switch an Extra on right after selling it (`0x264C20`). The client switches it off again if it was not received.

## Next steps

1. Add the game to Reloaded-II and enable the mod, then work through "Not tested in game". Start with a new game and the first level.
2. Look at a save with some progress, to confirm the offsets marked "code".
