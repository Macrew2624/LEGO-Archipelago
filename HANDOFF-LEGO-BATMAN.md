# Hand-off: LEGO Batman: The Videogame

Written 2026-12-21, at the end of the LEGO Star Wars: The Complete Saga (TCS) work. Session 2's status
(the world now generates) is in the next section. The rest is the original note.

## Status after session 2 (2026-12-21)

- **Extraction:** the owner had already extracted the `.DAT`s into the game folder (`LEVELS/`, `CHARS/`,
  `STUFF/`, `SCRIPTS/`...). How they did it is still unrecorded; ask, and note it in `local-setup`.
- **Data:** `tools/extract_batman_data.py "<game folder>"` writes `worlds/lego_batman/level_data.py`,
  `character_data.py`, `extra_data.py` and `suit_data.py`. Its docstring lists the source file for every value.
- **Design agreed with the owner:** checks are Story completion, Free Play collectibles (10 Minikits, Red
  Brick, Citizen in Peril), True Hero, Characters shop purchases, Red Brick Extras purchases, Story
  character unlocks and two bonus levels (option). Items are Level Unlocks (hero and villain in one pool,
  with all of Hero Chapter 1 open at the start), Free Play Unlocks, the 8 special suits, and every character and vehicle except
  Batman and Robin. The goals and options mirror TCS. True Hero counts as reachable in Story, and Hero Chapter 1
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
  - Arkham Asylum's lever needs a complete chapter (text 380), so villain levels and all shop purchases
    wait for one complete hero chapter.
  - The client may hide Story completion until Free Play is unlocked (the TCS trick).
  - Bonus-level unlock conditions are unknown, so logic needs everything.
  - In Free Play, suits are only available once their item arrives.
  - Whether the shop sells villain entries only in Arkham is also unknown.
- **Not done:**
  - The client: memory research needs the owner playing.
  - Randomized Extras as items.
  - The Extras that aren't Red Brick Extras (Disguise, Beep Beep, Ice Rink...), probably cheat-code only.
  - Two suit upgrades with no Red Brick (Heat Aura, More Batarang Damage).

## Goal

Add **LEGO Batman: The Videogame** (2008, PC/Steam) as a second game, so it can share a multiworld with TCS.
The owner's aim is to randomize several LEGO games together. They won't playtest TCS on its own, only
together with at least one more LEGO game, so Batman is what unlocks real playtesting.

Ground rules the owner set:
- Each game gets its **own `.apworld`** and its **own Reloaded-II mod**. No shared mod, no combined world.
- Follow TCS's conventions: data generated from the game files by scripts in `tools/` (never typed in by
  hand), conservative logic, and every player option sent to the client in slot_data.

## What exists now

| Path | State |
|---|---|
| `worlds/lego_batman/` | Skeleton world. Game name `LEGO Batman: The Videogame`, `BASE_ID = 1_234_667_000` (clear of TCS's `1_234_567_000`–`1_234_575_xxx`), empty item/location tables, empty options dataclass, docs page, test `generation-player/player.yaml`. `create_regions` raises on purpose: **don't install it into custom_worlds** until it can generate. |
| `client/LegoBatman/` | Reloaded-II mod skeleton copied from the TCS project's template parts (`Template/`, `Config.cs`, csproj, publish scripts), renamed to the `LegoBatman` namespace. `ModConfig.json` targets `legobatman.exe`. `Mod.cs` only checks the exe hash and logs. Builds cleanly into `$RELOADEDIIMODS/LegoBatman`. |
| `tools/build_apworld.py` | Now takes `--world <folder>` (default `lego_star_wars_tcs`). |
| `.gitignore` | `worlds/*/generation-output/` now covers every world. |
| `README.md` | Lists both games. |

**Not committed:** this skeleton, plus TCS work still in the working tree: player options (goal,
percentage sliders, bundled mode unlocks), bonus-level, episode-bonus and randomized-Extras options with
their client support (`SlotOptions.cs`, `options.py`), logic_version 21. Commit the TCS work on its own
before Batman work, so the two histories stay separate. The owner pushes by hand (git can't show a login prompt in
Claude's shell).

## Facts about the owner's install

- Game folder: `D:\SteamLibrary\steamapps\common\Lego Batman` (Steam app 21000).
- `LEGOBatman.exe`: SHA-256 `F9EF801CC39DF83CAC5F9C8F35B6724CD0587F8DF6754A9601BE7C35AA960716`, 32-bit
  (i386), image base `0x00400000`, the same as TCS. Also has a `testapp.exe` (not the game).
- Data is still packed: `GAME.DAT`, `HERO1-3.DAT`, `VILLAIN1-3.DAT`. TCS work depended on extracted files
  (`CHARS/`, `LEVELS/AREAS.TXT`, `STUFF/TEXT/ENGLISH.TXT`). **Ask the owner how they extracted the TCS
  `.DAT`s** and do the same here. LEGO Batman is TT Games' next engine after TCS, so the file formats
  should be close, but check that.
- Reloaded-II lives at `C:\Users\MrMac\Desktop\Reloaded-II`, with `RELOADEDIIMODS` pointing at its `Mods`. TCS
  needed the **ASI Loader deployed** (Edit Application → Deploy ASI Loader) because of Steam DRM. Expect the
  same here: add `LEGOBatman.exe` as an application in Reloaded-II and deploy the ASI Loader.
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
- **Shops:** a vanilla purchase flag is the check; the item is applied separately. While the shop cursor
  is on an item that's been received but not bought, it's shown as locked so it can still be bought. See
  `EnforcePlayableUnlocks` and `EnforceExtraUnlocks`.

## Suggested plan

1. **Extract the `.DAT`s** (ask the owner for the method). Look for equivalents of `CHARS/CHARS.TXT`,
   `CHARS/COLLECTION.TXT`, `LEVELS/AREAS.TXT` and the English text table.
2. **List the content from the files, not from memory.** As far as I know (verify every point against the
   files): 3 hero chapters and 3 villain chapters of 5 levels each (30 levels), the Batcave and Arkham
   Asylum hubs, 10 minikits per level, a red brick per level, a "True Hero" stud target, citizens in peril,
   and character/extra shops. Write extractor scripts in `tools/` that generate `worlds/lego_batman/*_data.py`.
3. **Design the world with the owner:** which checks (Story, Free Play collectibles, shop), which items
   (level unlocks, characters, suits, mode unlocks?), the starting state, the goal. Match TCS's options
   where they make sense, since the owner liked them: goal choice, percentage sliders, bundled mode
   unlocks.
4. **Memory research with the owner:** the current-level id, game state (playing / status screen / hub),
   the save-data array, character unlock bytes, shop purchase flags, and the stud wallet. Write findings
   into `research/` the way TCS did (`research/chapter-detection.md`).
5. **Client:** copy the connection and check store, then build a probe like TCS's: detect checks, apply
   items, enforce unlocks. Wire `SlotOptions` the same way.
6. **Test generation** together with TCS in one multiworld (two YAMLs in one players folder).
7. **Then the owner playtests both games together.** That's the real milestone.

## Open questions for the owner

- How were the TCS `.DAT` files extracted?
- Which content should be checks, and what should be randomized (characters, suits, levels, extras)?
- Hero and villain stories: independent unlock chains, or one pool?
- Should Batman's goal be separate from TCS's (each game has its own goal in Archipelago anyway)?

## Loose ends left in TCS (not blocking Batman)

- The item "Clone Trooper (Episode III)" is really Commander Cody. Rename it before long seeds start
  (a rename breaks seeds already in progress).
- `worlds/lego_star_wars_tcs.apworld` (a stale build) and `worlds/lego_star_wars_tcs/generation-player/`
  are tracked in git. Builds now go to `build-output/`, so the tracked `.apworld` can probably be removed.
- Untested in game: the goal for the `story_chapters` and `percentages` options, bundled mode unlocks, bonus-level and
  episode-bonus detection, and randomized Extras (three hand-converted addresses).
- Bounty Hunter missions aren't checks yet: nobody knows where the game stores their completion.
