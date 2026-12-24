# Hand-off: LEGO Batman: The Videogame

Last updated 2026-12-22. "Current state" is the up-to-date part and wins over anything older below it.

## Current state (2026-12-22, read this first)

The world generates, and the client works in the game for Hero 1-1, Hero 1-2 and Villain 2-3: they
sent Story, suit unlock, True Hero, Minikit and vehicle unlock checks, and the items came back. Every other kind of check is still untested there.

### What has been tested

| Part | Status |
|---|---|
| World generation, alone and with TCS | Tested. Default solo seeds failed to fill in 3 of 40 tries; none failed with Open Levels on or alongside TCS. With the suit unlock checks added (2026-12-22), 40 of 40 default solo seeds and 6 of 6 with TCS generated. After relaxing the villain level rule: 40 of 40 solo, and 6 of 6 each for the other two goals, Bundle Mode Unlocks, Open Levels and TCS. |
| Loading through Reloaded-II, connecting, reading options | Works in game. |
| New seed moves the old save to a backup folder | Works in game. |
| Starting state | Confirmed from live memory: exactly Hero 1-1 to 1-5 open (2-1 and 3-1 locked), only Batman and Robin, base suits only. |
| Sending a check, receiving its item, reconnecting | Tested with a console harness against a local server, not in game. |
| Story completion and suit unlock checks | Work in game (Hero 1-1 and 1-2, 2026-12-22). |
| True Hero, Minikit and Story vehicle unlock checks | Work in game (Villain 2-3 in Story, 2026-12-22: 6 Minikits, both vehicles). |
| Detecting Red Brick, Citizen, shop, Extras and bonus level checks in game | **Not tested.** |
| Receiving a suit | Works in game: live memory showed the Water Suit on, and the vanilla Demolition and Technology unlocks held back. |
| Receiving Studs | Works in game: the owner saw the total go up. |
| Receiving a level | Works in game: the owner played Villain 2-3 after its item arrived. |
| Receiving Free Play and characters | **Not tested through the client.** The same bytes were changed by hand and the game reacted. |
| Goal reporting | **Not tested.** |

### Fixed 2026-12-23: lost Studs, and suit upgrades that did nothing

Found while the owner played an eight-game seed. Both fixes are tested on a copy of the running game's memory, **not in game**.

- **Studs:** the title screen holds an empty save in which Batman and Robin are unlocked, so the client took it for a loaded one
  and paid waiting Studs into it. Loading a game then replaced it. The client now does nothing on the title screen:
  `[0x960894]+0x12C` is the current level's record and `[0xACA8A8]` the title screen's. Studs received while playing were never lost.
- **Suit upgrades:** 15 of the 35 Extras (list positions 21-35, definition flag `0x2000000`) never appear in the pause menu.
  The game switches them on when they are bought. The client now switches received ones on itself.
- An upgrade still needs its suit: Flaming Batarang works with the Heat Protection Suit, Freeze Batarang with Robin's Water
  Suit (suit records at `0x937608`, 0x50 bytes each, abilities at +`0x14`: `1` flames, `0x10` freezes). Logic is unaffected.

To test: receive Studs with the game closed, then load a save; receive Freeze Batarang and the Water Suit and throw one at an enemy.

### Extras as items (2026-12-22)

`randomize_extras`, on by default, makes the 35 Extras items (id base + 700). Buying one stays a check. The save's bits stay
as the game sets them, so the shop, the checks and the game's own completion are unaffected.

**Not tested in game.** Tested: the client's logic on simulated memory (2,701 assertions), the patched addresses
against the game's code, and seeds with the option on and off, alone and with all six games.
To test: receive an Extra without buying it and switch it on; then buy it; then buy one that was not received and check
that the pause menu does not offer it.

How it works (`ExtrasMenuPatch` in `GameState.cs`): the pause menu finds the bits of the Extras to offer (save `0x9BE0`)
through the pointer at `0xABE2C0`. The client changes the menu's own reads of that pointer, in memory only, to a set it keeps with the
received Extras. It also switches off any Extra that was not received, at every poll. If the code is not the expected one, nothing is
patched, the log says so, and Extras work as in the normal game.

Purchase bits and list positions differ: bits 0-19 are positions 1-20 and bits 128-142 (`0x9BD0`) are 21-35. Position 0 is Adaptive Difficulty.
A saved purchase confirmed it: bit 129 and position 22 were both set.
List of Extras: `[0x960AF4]` leads to the records' address, their count and the active flags. A record is 28 bytes, switched on at +`0x18`, active flags at list +`0x10`.
Menu functions: choose `0x5CEEB0`, list `0x5CF0A0`. Read from the exe on disk, which is not encrypted.

### Fixed 2026-12-22: lost Story character checks

"Level Completion - Unlock X" was lost if X's item arrived first, because the client watched X's unlock byte.
It now sends the check once the Story check of any level X is played in is saved (`STORY_UNLOCK_LEVELS` in
`names.py`, used by both logic and client). Checks missed earlier are sent too. Tested by running
`ReportChecksAsync` on a fake save block for all 30 levels, item first and check first; not tested in game.

### Added 2026-12-22: suit unlock checks (owner's request)

Eight checks, "Level Completion - Unlock <suit>", sent when the Story check of the level that introduces the
suit is saved: Hero 1-1 (Demolition, Technology), 1-2 (Glide, Magnet), 1-4 (Heat Protection, Sonic, Attract),
2-3 (Water). `extract_batman_data.py` reads this from the Suit Swapper ("Signal") records in the levels' `.GIZ`
files. The owner reports that both players can swap suits freely inside a level. Ids are `BASE_ID + 7000` on,
and `LOGIC_VERSION` is now 2: seeds made before this don't have these checks. Hero 1-1's and 1-2's work in game;
the rest were tested on a fake save block.

### Fixed 2026-12-22: Citizen and Extras purchase numbering

Both were assumed to be numbered by level. The running game's code shows otherwise (see "Save layout"), so from
Hero 1-4 on citizens would have sent the wrong check or none, and villain Extras would never have been detected.
The bits are now generated per level (`LevelInfo.CitizenBit`, `ExtraBit`). They match the game's live tables for all
30 levels, and `ReportChecksAsync` gave the right check for every bit on a fake save block; no citizen rescue or
Extras purchase has been tried in game with it. Ids and logic are unchanged, so existing seeds stay valid.

### Added 2026-12-22: five more Extras checks (logic version 3)

Silhouettes, Beep Beep, Ice Rink, Disguise and Extra Toggle: sold for 10,000 to 50,000 studs with no Red Brick needed
(the shop's code tests only the price for them). 536 checks by default. Logic waits for a complete hero chapter,
as for the Characters shop. They count towards the Extras percentage (now 35). Older seeds still work: they just
don't have these checks, and the client counts only the Extras the seed has. Six seeds generated (two with TCS) and
detection passed on a fake save block; not tried in game. The code at `0x4EE6C0` (probably cheat codes) also sets
the bought bit and the Red Brick, so entering an Extra's cheat code would likely send its checks.

### Changed 2026-12-22: character purchases need a real purchase

While building the shop list (`0x4E73FB`), the game sets the bought bit of each unlocked character, so received
characters sent their purchase check for free. The client now changes the `je` at `0x4E7406` (`74 4D`) to `jmp` (`EB 4D`), in memory
only and only after connecting. If the original bytes are not there it changes nothing and sends no character purchases.
The game also refuses to sell an unlocked character (`0x4E8484`), so while the shop is open (int at
`0x9CCD14`, set at `0x49F7A6`, cleared at `0x4B4ABD`) received, unbought characters are locked, as in Indiana Jones.

World, ids and logic are unchanged (the checks were removed and restored the same day, never committed), so older seeds
still work. Marks the game already set in an existing save still count. **Not tested in game**: tested on simulated
save data and on a copy of the instruction from the exe.

### Added 2026-12-22: 40 Hints (logic version 4), and what 100% needs

The game's own completion counter (`0x434630`) adds up to 486 points: levels 336 (Story 6, all Minikits 2, True
Hero 2, Red Brick 1 each; bonus levels 3 each), characters and vehicles 75, Extras 35, Hints 40. All of them are now
checks (576 by default). `HINTS` in `hint_data.py` holds the 40; option Hint Purchases, on by default. Hints 14-43
are each sold only once a Hero Chapter 3 level is complete (condition test at `0x5D5150`). Seven seeds
generated, and detection passed on a fake save block; not tried in game. The counter also confirms that a bonus level's +3
byte marks it complete, which the client had assumed.

TCS's counter (`0x42B080`) also includes the 12 episode bonus levels, so its Episode Bonuses option is now on by
default (760 checks). With it on, TCS covers everything that counter reads.

### Next steps

1. Play Hero 1-3. Expect Story, Batmobile and Batcycle checks. True Hero gives the Free Play Unlock for Hero 1-2.
2. Test each remaining check and item type. `!getitem` or the server console's `/send "Batman Test" <item>` gives items
   without playing for them.
3. Settle the guesses in `GameState.cs`:
   - Bonus levels are assumed to use byte +3 of their record.
4. Test the shop before a hero chapter is complete. Villain levels now need only their Level Unlock (owner's
   decision, after playing Villain 2-3 with only Hero 1-1 and 1-2 finished), but shop purchases still wait for a
   complete hero chapter. Unknown: whether Arkham is always open or opens with the first villain unlock.
   Minikits can also be collected in Story, while logic waits for Free Play; that is only cautious.
5. The rare solo fill failures look gone: 0 of 80 default solo seeds since the suit checks, was 3 of 40.
6. Play Batman and TCS together, which is the owner's real milestone.

### Behaviour to know about

- **Shop:** opening the character shop marks every unlocked character as bought, unless
  the client has stopped it (see "Character purchases need a real purchase").
- **Save safety:** progress in a save loaded before connecting to a new seed is sent as checks. Always start a
  new game. The client only touches the game after it has connected in that launch.
- **Story completion is hidden** until the level's Free Play Unlock arrives, because that byte opens Free Play.
- `LogGameStateDiagnostics` in the mod settings does nothing in this client.
- The game crashed once on 2026-12-21 without the mod (access violation at exe+0x1D7A5C). No confirmed fix.
  Suggested: V-Sync or a 60 FPS cap, and Enhanced Graphics off.

### Test setup

- Newer seed with the suit checks: `build-output/batman-test-seed-suits/AP_73307343493771742492.zip`, solo, slot
  `Batman Test`, defaults. It has a spoiler log. This is the seed in use.
- Older seed, without the suit checks: `build-output/batman-test-seed/AP_35931773795037525048.zip` (git-ignored), solo, slot `B4`, defaults.
- Server: `C:\ProgramData\Archipelago\ArchipelagoServer.exe --port 38299 <zip>`. It has to be running before the
  game connects. It was stopped on 2026-12-22; start it again to continue.
- The mod settings in Reloaded-II already point at `localhost:38299`, slot `Batman Test`, Connect on launch on.
- Client progress: `%LOCALAPPDATA%/LEGO-Archipelago/lego-batman-progress.json`.
- Reloaded-II logs: `%APPDATA%/Reloaded-Mod-Loader-II/Logs`.
- The owner's clean save from August 2025: `build-output/batman-probe/baseline-old-save`. The
  `ArchipelagoBackup-...` folder beside the live saves holds a later copy with hand-edited progress.

### Tools

| Command | Use |
|---|---|
| `python tools/extract_batman_data.py "<game folder>"` | Regenerates `worlds/lego_batman/*_data.py`. |
| `python tools/generate_batman_client_data.py` | Regenerates the client's `GameData.cs`. Run it after any change to names or data. |
| `python tools/build_apworld.py --world lego_batman --install C:/ProgramData/Archipelago/custom_worlds` | Builds and installs the world. |
| `dotnet build -c Release` in `client/LegoBatman` | Builds into the Reloaded-II Mods folder. Close the game first. |
| `python tools/probe.py batman block NAME`, then `diff A B` | Snapshots and compares the live save data. Read-only. |
| `python tools/poke.py batman set OFFSET VALUE` | Writes one byte of the live save data. The client puts back the bytes it controls within 250 ms. |

### Git

The Batman client, suit unlock checks and relaxed villain level rule are on `main` (`52f5aa1`, 2026-12-22).

## Status after session 2 (2026-12-21)

- **Extraction:** the owner had already extracted the `.DAT`s into the game folder (`LEVELS/`, `CHARS/`,
  `STUFF/`, `SCRIPTS/`...). How they did it is still unrecorded; ask, and note it in `local-setup`.
- **Data:** `tools/extract_batman_data.py "<game folder>"` writes `worlds/lego_batman/level_data.py`,
  `character_data.py`, `extra_data.py` and `suit_data.py`. Its docstring lists the source file for every value.
- **Design agreed with the owner:** checks are Story completion, Free Play collectibles (10 Minikits, Red
  Brick, Citizen in Peril), True Hero, Characters shop purchases, Red Brick Extras purchases, Story
  character unlocks and two bonus levels (option). Items are Level Unlocks (hero and villain in one pool,
  with all of Hero Chapter 1 open at the start), Free Play Unlocks, the 8 special suits, and every character and vehicle except
  Batman and Robin. The goals and options mirror TCS. True Hero can be reached in Story, but logic waits for a Score multiplier (2026-12-23), and Hero Chapter 1
  starts open (owner's choices: with only Hero 1-1 open, solo seeds often failed to fill).
- **Generation:** works alongside TCS (10 of 10 seeds) and alone. `lego_batman.apworld` is installed in
  `C:\ProgramData\Archipelago\custom_worlds`.
- **Content found in the files:**
  - Area indices are positions in `AREAS.TXT`: hero levels 4-22, villain levels 24-38, Wayne Manor 39,
    Arkham Asylum 40.
  - Character save indices are positions in `CHARS.TXT`. Item ids are `BASE_ID + 1000 + save index`.
  - `STUFF/GAME.TXT` supercounter 0 has one pickup in each of the 25 non-vehicle levels. Hush unlocks
    with `supercounter_complete 0`, so it's taken to be the Citizens in Peril.
  - Suits are not character files: they live inside `BATMAN.TXT` and `ROBIN.TXT` as animations and layers.
  - `LEGOBatman.exe` has a 71-record Extras table of 16-byte records (name pointer, state pointer, flags,
    extra) starting at VA `0x936F10`, file offset `0x536F10`. It also holds TCS leftovers. Red Brick
    Extras are records 13-70, and each one's index is its Extras purchase location id offset. The English
    names were paired with ids by meaning; six pairs are unsure (see `EXTRA_NAMES` in the script).
- **Unverified assumptions that logic plays safe on:**
  - (Out of date: villain levels no longer wait.) Arkham Asylum's lever needs a complete chapter (text 380), so villain levels and all shop purchases
    wait for one complete hero chapter.
  - The client may hide Story completion until Free Play is unlocked (the TCS trick).
  - Bonus-level unlock conditions are unknown, so logic needs everything.
  - In Free Play, suits are only available once their item arrives.
  - Whether the shop sells villain entries only in Arkham is also unknown.
- **Not done:**
  - (Done 2026-12-22: randomized Extras as items, see "Extras as items".)
  - (Done 2026-12-22: Silhouettes, Beep Beep, Ice Rink, Disguise and Extra Toggle are checks.)
  - Two suit upgrades with no Red Brick (Heat Aura, More Batarang Damage).

## Goal

Add **LEGO Batman: The Videogame** (2008, PC/Steam) as a second game, so it can share a multiworld with TCS.
The owner's aim is to randomize several LEGO games together. They won't playtest TCS on its own, only
together with at least one more LEGO game, so Batman is what unlocks real playtesting.

Ground rules the owner set:
- Each game gets its **own `.apworld`** and its **own Reloaded-II mod**. No shared mod, no combined world.
- Follow TCS's conventions: data generated from the game files by scripts in `tools/` (never typed in by
  hand), conservative logic, and every player option sent to the client in slot_data.

## What existed at the start (2026-12-21, out of date)

| Path | State |
|---|---|
| `worlds/lego_batman/` | Skeleton world. Game name `LEGO Batman: The Videogame`, `BASE_ID = 1_234_667_000` (clear of TCS's `1_234_567_000`–`1_234_575_xxx`), empty item/location tables, empty options dataclass, docs page, test `generation-player/player.yaml`. `create_regions` raises on purpose: **don't install it into custom_worlds** until it can generate. |
| `client/LegoBatman/` | Reloaded-II mod skeleton copied from the TCS project's template parts (`Template/`, `Config.cs`, csproj, publish scripts), renamed to the `LegoBatman` namespace. `ModConfig.json` targets `legobatman.exe`. `Mod.cs` only checks the exe hash and logs. Builds cleanly into `$RELOADEDIIMODS/LegoBatman`. |
| `tools/build_apworld.py` | Now takes `--world <folder>` (default `lego_star_wars_tcs`). |
| `.gitignore` | `worlds/*/generation-output/` now covers every world. |
| `README.md` | Lists both games. |

## Facts about the owner's install

- Game folder: `D:\SteamLibrary\steamapps\common\Lego Batman` (Steam app 21000).
- `LEGOBatman.exe`: SHA-256 `F9EF801CC39DF83CAC5F9C8F35B6724CD0587F8DF6754A9601BE7C35AA960716`, 32-bit
  (i386), image base `0x00400000`, the same as TCS. Also has a `testapp.exe` (not the game).
- The `.DAT` contents are extracted in the game folder. How the owner did it is still unrecorded.
- Reloaded-II lives at `C:\Users\MrMac\Desktop\Reloaded-II`, with `RELOADEDIIMODS` pointing at its `Mods`. TCS
  needed the **ASI Loader deployed** (Edit Application → Deploy ASI Loader) because of Steam DRM. LEGO Batman
  now loads the mod through Reloaded-II too.
- Archipelago: `C:\ProgramData\Archipelago` (`ArchipelagoGenerate.exe`, `custom_worlds\`). Test
  generations: `--player_files_path` / `--outputpath` pointed at scratch folders.
- .NET SDK 9; build from a normal terminal. VS Code's C# Dev Kit wants .NET 10 and fails. Keep `net9.0`.
- No existing LEGO Batman Archipelago world turned up in a web search (2026-12-21). Asking in the
  Archipelago Discord could still turn one up, or a list of memory addresses.

## What TCS teaches (read before designing)

- **Client structure to copy** from `client/LegoStarWarsTCS/`:
  - `ArchipelagoConnection.cs`: generic WebSocket protocol code. Only `GameName` is TCS-specific. It requests
    slot_data and returns the server's full location list.
  - `CheckStore.cs`: saves checks, the item index and received unlocks per slot+seed. Keep the slot+seed
    identity: archipelago.gg changes ports when a room idles.
  - `Mod.cs`: the connect/reconnect loop, applying received items, deciding the goal.
  - `GameStateProbe.cs`: polls game memory, reports checks, enforces unlocks. All of it is game-specific.
  - `SlotOptions.cs`: reads slot_data. Its defaults must match seeds generated before an option existed.
  - Copying the first two and changing `GameName` is fine. If a third game comes, pull the shared code
    into a library both mods reference.
- **Getting addresses was the hard part.** Every TCS address came from a reference project
  (Mysteryem/Archipelago-TCS, GOG addresses converted to Steam) or from memory research. Batman has no
  reference project, so plan for live memory scanning with the owner: they play, you read memory with the
  game paused at known states (Cheat Engine–style diffing on save data while finishing a level, buying an
  item, collecting a minikit).
- **Save data** in TCS is a per-area array of fixed-size records (12 bytes: unlocked, complete, True Jedi
  ×2, minikit gold brick, minikit count, power brick, challenge). Batman probably has something similar;
  find the record base and stride first, because most checks come out of it.
- **Logic must be conservative.** TCS Free Play checks need a character for every ability, because
  per-collectible ability data doesn't exist. In LEGO Batman, abilities come largely from **suits**
  (Batman's and Robin's suit swaps), plus villain abilities. Find out early how suits unlock and whether
  they can be randomized items.
- **Client-side enforcement replaces patching.** TCS locks things by rewriting memory every tick (chapter
  availability, character unlock bytes, mode flags), and hides a chapter's completion flag until its mode
  unlock arrives. That last trick has knock-on effects: TCS shop entries and Gold Brick doors read the
  same flag, and the logic has to account for that (`has_counted_story_completion` in the TCS world).
- **Shops:** a vanilla purchase flag is the check; the item is applied separately. While the character
  shop is open, every character that's been received but not bought is shown as locked so it can still be bought
  (changed 2026-12-22 to match Indiana Jones; before, only the one under the cursor. Not tested in game). Extras
  still lock only the one under the cursor. See `EnforcePlayableUnlocks` and `EnforceExtraUnlocks`.

## Loose ends left in TCS (not blocking Batman)

- The item "Clone Trooper (Episode III)" is really Commander Cody. Rename it before long seeds start
  (a rename breaks seeds already in progress).
- `worlds/lego_star_wars_tcs.apworld` (a stale build) and `worlds/lego_star_wars_tcs/generation-player/`
  are tracked in git. Builds now go to `build-output/`, so the tracked `.apworld` can probably be removed.
- Untested in game: the goal for the `story_chapters` and `percentages` options, bundled mode unlocks, bonus-level and
  episode-bonus detection, and randomized Extras (three hand-converted addresses).
- Bounty Hunter missions aren't checks yet: nobody knows where the game stores their completion.

## Status after session 3 (2026-12-21): client connection, probe tool

- `worlds/lego_batman/names.py` now holds the item and location tables (moved out of `__init__.py`, no
  Archipelago imports). `tools/generate_batman_client_data.py` writes `client/LegoBatman/GameData.cs` from it.
  Rerun the generator after any data or name change.
- The client (`client/LegoBatman`) connects, reads slot_data (`SlotOptions.cs`) and records every received item
  in `%LOCALAPPDATA%/LEGO-Archipelago/lego-batman-progress.json` (`CheckStore.cs`). The item is saved in the
  same write as the item index that follows it. Studs wait in `PendingStuds` until they can be paid out.
  `Mod.ReportLocationCheckAsync` saves and sends a check and reports the goal.
  A new seed moves the save files aside (`GameSaveResetter.cs`).
- Tested against a local server with a console harness, not in game:
  - connect, the five starting Level Unlocks, a sent check that brings an item back;
  - a reconnect with no repeated items and no reset.
- Save file: `%LOCALAPPDATA%/Warner Bros. Interactive Entertainment/LEGO Batman/Saved Games/SaveGame<N>.LEGO
  Batman_SavedGame`. 40,520 bytes, "HMGR" header, then UTF-16 strings (publisher, .DAT names, key bindings).
- `tools/probe.py batman snap NAME` (then named `batman_probe.py`) copies the save files and dumps the game's writable memory, read-only.
  `diff A B [C...]` lists the bytes that changed at every step. Snapshots go to `build-output/batman-probe`.
  `block NAME` reads only the live save data.

### Save layout (found 2026-12-21, with the owner playing)

The game keeps the save file's data in memory as an exact live copy. Save offset X lives at
`[exe+0x6B08B0] - 0x9BF8 + X`. The pointer at exe+0x6B08B0 leads to the stud counter, and it survived a
game restart. Copy contents match from offset 0x2030 to the end (0x9E48). Offsets below are save offsets.
- Level records: 12 bytes each at `0x97F4 + area × 12`, where area is the AREAS.TXT index (Hero 1-1 = 4).
  - +0 and +1: True Hero (the game shows it if either is set; probably Story and Free Play).
  - +2: unlocked. Writing it opens or locks the level; both tested.
  - +3: Story complete. Free Play is offered only when this is set; tested by clearing it.
  - +5: minikit count.
  - +7: Red Brick found; tested by setting it.
  - +8: a float, 600.0.
- Collected minikit names per sub-level: 10 × 8-byte names plus a count, from 0x2624. Not needed.
- `0x9BA8`: Hint bought bits, by shop position. 3-42 are checks, 0-2 are free, 43-53 are sold only at 100%.
- `0x9BB0`: Characters shop bought bits. Bit = position of the entry among the 53 shop entries sorted by
  COLLECTION.TXT index (Freeze Girl 19, Riddler Goon 21). Opening the shop sets the bit of every character
  whose unlock byte is 3. The client now stops that.
- `0x9BD0`: hero levels' Red Brick Extras bought, bits 0-14 in level order.
- `0x9BC0`: the other Extras list. Bits 0-4 are the five Extras that need no Red Brick (`SHOP_EXTRAS`); bits 5-19 are
  the villain levels' Red Brick Extras in level order.
- `0x9BDC` (16 bits): suits.
  - Bit 0 = Batsuit, bits 1–4 = Heat Protection, Glide, Demolition, Sonic.
  - Bit 5 = Robin suit, bits 6–9 = Water, Technology, Magnet, Attract.
  - Tested: setting all bits gave all suits; clearing bit 1 removed only Heat Protection.
- `0x9BF8`: studs (uint32). `0x9BFC`: a counter that rises with progress. `0x9C04`: Citizens rescued total
  (the "x/25" display); a re-rescue did not raise it.
- `0x9CEC + CHARS.TXT save index`: character state, 3 = unlocked. Writing 3 unlocks a character.
- `0x9E38`: Citizen in Peril rescued bits. Bit 1 = Hero 1-2: clearing it made the citizen appear again.
  Bits count only the 25 citizen levels, in GAME.TXT supercounter order (Hero 1-4 is bit 2). Bit 0 of `0x9E3C` means all rescued.
- Not found yet: the Arkham lever, bonus level completion, and the shop-open flag.
  - Candidates for the shop-open flag: exe+0x5CCC90, exe+0x5CCCA4, exe+0x5CCD14 and exe+0x59E384, each 0
    when closed and 1 when open.
  - Character shop cursor: exe+0x5CCD34, holding the shop position.

### How the client uses it

`client/LegoBatman/GameState.cs` polls the live save block every 250 ms. It reports checks first, then applies
received items: level unlocked (+2), Story complete (+3, shown only with Free Play access), suits, characters
and Studs.
