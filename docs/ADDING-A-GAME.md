# Adding a LEGO game

How to add the next game so that it works like the other sixteen. Last updated 2026-12-24.

- **Copy from Pirates** (`worlds/lego_pirates`, `client/LegoPirates`). It is the simplest. If the new game has
  something Pirates lacks, look at the game named in the tables below.
- **Don't copy from The Complete Saga.** It came first and has an older structure.
- Pirates' client has never run in the game, nor have those of Harry Potter 5-7, Indiana Jones 2, The LEGO
  Movie, Batman 3, City Undercover, The Lord of the Rings, Batman 2, Marvel Super Heroes, Jurassic World and Marvel's Avengers, which are newer.
  Their design is the one to follow, but their behaviour is unproven.
- If a game needs to break a rule here, write the reason under "Design" in its hand-off file.

## Rules that never change

The owner decided the first three.

1. **Whatever counts towards the game's 100% is a check.** Find the game's own completion counter and compare its total
   with the check list, point by point. Things that don't count can be checks too, but don't have to be. For example,
   Pirates' story characters don't count, so they are items without a check.
2. **Extras are items, on by default** (`randomize_extras`). Buying one is always a check.
3. **The Percentages goal never removes checks.** It only sets how many are needed.
4. **Buying something sends its check. Receiving it makes it usable.** Neither does the other's job: a bought character stays
   locked until received, and a received one can still be bought.
5. **The client never writes to game files, and never does anything that could strand a save.**
6. **Nothing is called tested in game until it was.** Every hand-off file lists what was not.

## Decisions for each game

| Question | Rule | Example |
|---|---|---|
| Can a level be locked safely? | If the story leads from level to level, a Level Unlock only **holds back that level's checks** until it arrives. Lock levels only if they are picked freely from a hub and locking has been tried. | Held back: both Harry Potters, Clone Wars, Pirates, Indiana Jones 2, The LEGO Movie, Batman 3, City Undercover, The Lord of the Rings, Batman 2, Marvel Super Heroes, Jurassic World, Marvel's Avengers. Locked: Batman, Indiana Jones |
| Free Play Unlock items? | Only in games that lock levels. Those games also get the Bundle Mode Unlocks option. | Batman, Indiana Jones |
| Which levels start open? | The first chapter, film or year, so that a solo seed can fill. | Pirates: all of film 1 |
| Which characters are never items? | Only those the game starts with. The client keeps them unlocked. | Jack and Will |
| What if the story may need a character it gave, between levels? | Leave it playable once given, so that no save is stranded. Its item only makes it playable earlier, and logic counts only the item. | Batman 2, Marvel Super Heroes, Jurassic World, Marvel's Avengers |
| Character given by a level? | If it counts towards 100%, add "Level Completion - Unlock X", sent when a level that gives X is complete. | Clone Wars, Batman, The LEGO Movie, Batman 3, The Lord of the Rings, Marvel Super Heroes, Jurassic World, Marvel's Avengers |
| What if one thing unlocks several characters? | One item for all of them, and what unlocks them is the check. | Jurassic World's dinosaurs |
| Which collectible needs which ability? | The files rarely say. So every collectible needs one character for each ability the starting characters lack. | Every game but City Undercover |
| When does logic expect True <title>? | Once the level is open **and** a stud multiplier (x2 to x10) was received. With Extras not items, once one can be bought (`has_multiplier`). | All sixteen games |
| What if the story gives the abilities, not the characters? | Never take them away. An unlock item for each holds back that ability's checks, like a Level Unlock (`Disguise Unlock: <disguise>`, with an `open_disguises` option). Then no rule needs a character. | City Undercover |
| What if something is hidden behind a Gold Brick total? | Logic asks for everything unless the count is known to be safe. | Pirates' The Ride, Batman 2's Gold LEGO Doors, Marvel Super Heroes' missions |
| What if something is paid for with collectibles that run out? | Logic asks for everything, so that no order of spending can leave a player short. | The Lord of the Rings' Mithril items |
| What about DLC? | Owner's decision, 2026-12-24: it is a goal of its own, with its checks behind an option that is off by default. No other goal needs it. First check in the completion counter that it doesn't count towards 100%. | Batman 3, Marvel's Avengers |

A check must never be lost because its item came first. Detect it from the purchase bit or the level's completion, not from
the character's unlocked byte, which items also change. If the game has no separate mark, see the
`CharacterShopPatch` of Harry Potter 5-7.

## Names

Players see these, so keep them the same. Changing one breaks seeds already in progress.

| What | Name |
|---|---|
| Items | `Level Unlock: <level>`, `Free Play Unlock: <level>`, `Character: <name>`, `Vehicle: <name>`, `Extra: <name>` |
| Filler | `Silver Stud` 10, `Gold Stud` 100, `Blue Stud` 1,000, `Purple Stud` 10,000 |
| Level checks | `<level> - Story Completion`, `<level> - Minikit 1`, `<level> - True <game's own title>` |
| Purchases | `Purchase <character>`, `Purchase Extra: <name>` (Batman and Indiana Jones lack `Extra: `; leave those as they are) |
| Other checks | `Level Completion - Unlock <name>`, `Bonus Level - <name> Completion` |

Use the English names shown in the game, not the developers' names from its files.

## Ids

Each game has its own block of 100,000. **The next free `BASE_ID` is `1_236_167_000`.** Update this line when you take it.

| Game | `BASE_ID` | | Game | `BASE_ID` |
|---|---|---|---|---|
| The Complete Saga | `1_234_567_000` | | Harry Potter 1-4 | `1_234_867_000` |
| Batman | `1_234_667_000` | | Clone Wars | `1_234_967_000` |
| Indiana Jones | `1_234_767_000` | | Pirates | `1_235_067_000` |
| Harry Potter 5-7 | `1_235_167_000` | | Indiana Jones 2 | `1_235_267_000` |
| The LEGO Movie | `1_235_367_000` | | Batman 3 | `1_235_467_000` |
| City Undercover | `1_235_567_000` | | The Lord of the Rings | `1_235_667_000` |
| Batman 2 | `1_235_767_000` | | Marvel Super Heroes | `1_235_867_000` |
| Jurassic World | `1_235_967_000` | | Marvel's Avengers | `1_236_067_000` |

Within a block, all fifteen newer games agree on these. The rest is free. Items and locations are numbered separately.

| Items | | Locations | |
|---|---|---|---|
| +1 to +4 | Studs | +2,000 | Story Completion |
| +100 | Level Unlocks | +4,000 | Character purchases |
| +200 | Free Play Unlocks | +5,000 | Extras purchases |
| +700 | Extras | | |
| +1,000 | Characters | | |

Build ids from the game's own numbers, such as the save index, so that adding an entry later doesn't move the others.

## Options

| Option | Key | Default |
|---|---|---|
| Goal | `goal`: `all_checks`, `story_levels`, `percentages` | All Checks |
| Percentages | `<collectible>_percentage`, `true_<title>_percentage`, `characters_shop_percentage`, `extras_shop_percentage` | 100 |
| Open Levels | `open_levels` | Off |
| Randomize Extras | `randomize_extras` | On |
| Bundle Mode Unlocks | `bundle_mode_unlocks`, only with Free Play Unlocks | Off |
| Bonus Levels | `bonus_levels`, only if there are any | On |
| Character Tokens | `character_tokens`, only if tokens are checks | On |
| Level Creator | `level_creator`, only if the game counts one | On |

- Give each large set of collectibles its own slider, as Pirates has for compass items.
- The world sends every option in `fill_slot_data`, plus `logic_version`, `starting_levels`, `level_count` and `total_checks`.
- Each percentage group needs `ceil(percentage x size / 100)` checks. World and client must count the same way.
- The client reads a **missing on/off key as off**, even if the option is on by default. Older seeds don't have its items.
  For an option that only removes checks, such as `bonus_levels`, `character_tokens` or `level_creator`, a missing key means on.
- With Open Levels, the Level Unlocks are starting items, so the client needs no special handling.

## The parts

| Part | Where | Notes |
|---|---|---|
| Data extractor | `tools/extract_<game>_data.py` | Writes `worlds/lego_<game>/*_data.py` from the extracted `.DAT` files. Its docstring says where each value comes from. |
| Names and ids | `worlds/lego_<game>/names.py` | The only source of names and ids. No Archipelago imports. Keep the `assert`s on unique ids and on the numbers quoted in `options.py`. |
| World | `__init__.py`, `options.py`, `archipelago.json`, `docs/en_<game name>.md` | A character or Level Unlock that a rule reads is progression. Other characters and Extras are useful. Studs are filler. |
| Client data | `tools/generate_<game>_client_data.py` | Writes `client/Lego<Game>/GameData.cs`. Never edit that file by hand. |
| Client | `client/Lego<Game>/` | See below. |
| Live save tools | `tools/lego_games.py` | Add a `GameProfile`, so `probe.py` and `poke.py` work. |
| Hand-off | `docs/handoffs/HANDOFF-LEGO-<GAME>.md` | See below. |
| Check lists | `tools/generate_check_lists.py` | Add the game to `GAMES`, then run it to update `docs/CHECKS.md` and `docs/checks/`. Run it again after any change to checks or options. |
| Project list | `README.md` | Add a row to the table, and the key to the list of tools. |

Raise `LOGIC_VERSION` whenever checks, items or logic change, then run the generator again.

### Client files

| File | What to change |
|---|---|
| `ArchipelagoConnection.cs`, `Config.cs` | Only the namespace. They are the same in all fifteen newer clients. If you fix one, fix all fifteen. |
| `GameExecutableIdentity.cs` | The executable's SHA-256. |
| `GameSaveResetter.cs` | Where the saves are and what they look like. The LEGO Movie, Batman 3, City Undercover, Marvel Super Heroes, Jurassic World and Marvel's Avengers keep them in Steam's cloud storage, not in a folder, so their clients go through Steam (`SteamStorage`). |
| `CheckStore.cs` | The progress file's name and the session prefix (`pirates-v1`). Both must be unique. |
| `SlotOptions.cs`, `Mod.cs` | The game's options, its goal groups and its log lines. |
| `GameState.cs` | Everything about the game's memory. Most of the work is here. |
| `ModConfig.json`, `.csproj`, `README.md` | Ids, names and paths. |

### What `GameState.cs` must do

- Do nothing unless the executable is the inspected one **and** a session was prepared in this launch.
- Do nothing on the title screen or while a save loads.
- Every 250 ms: report checks first, read the received state again, then apply items. Put the Extras menu last, so that its
  failure can't hold up anything else.
- Reach memory only through `IGameMemory`, so that tests can replace it.
- Before patching code, compare every address with the bytes you expect. If one differs, change nothing and log it.
- Patch in memory only. Fill any new data before pointing the game at it.
- Do nothing on the title screen. It holds an empty save that can look like a loaded one, and Studs paid into it are lost when
  a real save loads. This happened in Batman (2026-12-23).

## Finding the save layout

The Steam executables are often encrypted on disk (a `.bind` section), so read the code from the running game. The LEGO Movie's,
Batman 3's, City Undercover's, The Lord of the Rings', Marvel Super Heroes', Jurassic World's and Marvel's Avengers' are not, so those files can be read directly, without starting the game.

1. **Ask the owner before starting a game.** Their mods connect on launch, and a new seed moves their saves aside. Check the
   mod's server settings first, and close only what you started.
2. Copy the running game's image, read-only, and load it in Ghidra or `objdump`. `build-output/dumpimg.py <process.exe> <out.exe>`
   does the copying. `build-output` is not in git, so on another machine it has to be written again.
3. Find the live save data, then the level records, collectibles, characters, purchases, Extras and Studs.
4. Find the completion counter. It shows what counts towards 100%, and often where each part is saved.
5. Compare the tables in memory with the extracted data. Every level, character and price should match.
   Batman 3 has no such block: its progress is a list of objects found by hashed names (`Collectables`). Jurassic World and Marvel's Avengers work the same
   way, but a thing's state is a hashed name from a list that differs by type: read the list and the index that counts as collected from the
   game, and give simulated games each type's real list. Marvel's Avengers also has a `.TXC` file for every room, which lists what can be
   collected there by type and name, and whether it counts for points. Look for these first: they give every name without a save or
   the level files.
6. Check that a character's index is fixed. The LEGO Movie, City Undercover, The Lord of the Rings, Batman 2, Marvel Super Heroes, Jurassic World and Marvel's Avengers hand them out while they start, so their clients look them up in the
   game's own table (`CharacterTable`).
7. Write each offset in the hand-off file, and say whether it comes from code, from a live save or from a guess.
   If the owner has a save, look for the place in a copy of it where the layout fits, and compare its points with the counter's rules (Batman 2, Marvel Super Heroes).

### The character shop

A LEGO shop won't sell a character that is already playable. Without a fix, receiving one makes its purchase check impossible.

| Fix | Used by |
|---|---|
| Send the shop's own "is it playable?" calls to code that reads the purchase bit (`HubShopPatch`). Best if the game has a purchase bit. | Clone Wars, Pirates |
| Send the shop's own reads of the unlocked characters to a copy that the client keeps, which holds the bought ones (`CharacterShopPatch`). Works without a purchase bit, if the shop reads them through a pointer. | Harry Potter 5-7 |
| Send the shop's "is it unlocked?" calls, and the one inside the function that unlocks a character, to code that keeps the client's own set of bought characters. Works without a purchase bit. | The LEGO Movie, Batman 3, Batman 2, Jurassic World, Marvel's Avengers |
| The same, and the shop's direct reads of the save's marks go to a copy that the client keeps. For a shop that does both. | The Lord of the Rings, Marvel Super Heroes |
| Leave the purchase bytes alone, and answer "is it unlocked?" for everything outside the shop from the received items (`CharactersPatch`). If one menu is both shop and picker, choose what it reads by its kind. | City Undercover |
| Leave the purchase bits alone and close characters that were not received. For a game where bought characters stand in a hub to be picked: mark their objects as not swappable, and send the calls that choose the party to code that reads the received items (`ApplyHubCharacters`, `PlayablePatch`). A received character must then still be bought in the hub. | Indiana Jones 2 |
| Lock received but unbought characters while the shop is open. | Batman, Indiana Jones, Harry Potter 1-4 |

**Executables that Windows may move:** look at the PE header's `DllCharacteristics`. If it has `0x40` (dynamic base) and the file still has its
relocations, Windows may load even a 32-bit game somewhere other than `0x400000`. Then slide every address by the real base, and expect
the absolute addresses inside the game's instructions to be moved too. Marvel Super Heroes, The LEGO Movie, Batman 3, The Lord of the
Rings, Jurassic World and Marvel's Avengers do this (`IGameMemory.Base`, `At`). Don't forget the game's functions that added code jumps to, and pointers to its
type tables. Test with the executable moved too.

**64-bit games** (City Undercover is the first): the executable is loaded at a different address each launch, so write addresses as
offsets from it. Instructions reach only 2 GB, so new code and data must be near the executable (`ProcessMemory.AddData`). Copy the
client from City Undercover, as the others assume 32 bits. `poke.py` and `probe.py block` do too.

Check how the game saves that an Extra is on. In Jurassic World and Marvel's Avengers "on" is a state above "bought", so switching on a received Extra would count
as buying it. Their clients keep "offered" and "on" in a table of their own and send every question about them there (`ExtrasPatch`).

Also check whether opening the shop marks unlocked characters as bought. Batman's did, so its client patches that.

### The Extras menu

First check whether the game marks an Extra as bought and as usable in two places, as Indiana Jones 2 does. Then only the
usable mark has to follow the items, and nothing needs patching.

Otherwise, the pause menu's code is nearly the same in eleven of the other newer games, so search for its shape: a bit test (`sar reg,5`, then
`and` with a shifted 1) through a global pointer that is written only once.

1. Find that pointer, and every place that reads it.
2. Separate the menu's reads (choosing an Extra, and listing them) from those of the shop and the completion counter.
3. Give `ExtrasMenuPatch` only the menu's reads. The rest must keep reading the save.
4. Find the list of Extras, and in a record its size and its "switched on" byte. These differ between games.
5. Check whether purchase bits and list positions match. They don't in Batman (`MenuPosition`).
6. Check the menu's code for Extras it skips. Batman never lists its suit upgrades (definition flag `0x2000000`), so its client
   switches received ones on itself.

Batman 3's menu asks a function about each Extra instead. Its client answers for the menu, and has the switch accept an Extra
that was not bought.

Each hand-off file lists its game's addresses under "Extras as items".

## Testing before you call it done

- [ ] The check list matches the game's completion counter.
- [ ] The generator runs, and the client builds without errors or warnings.
- [ ] Seeds generate alone with default options, each goal, Open Levels, and every on/off option switched the other way. Run
      at least 20 with default options, as solo seeds can fail to fill.
- [ ] A seed generates with all the games together.
- [ ] On a simulated save, each flag sends exactly its own check, and setting everything sends all of them.
- [ ] Items change only their own bytes. Nothing changes on the title screen or without a session.
- [ ] A received character or Extra can still be bought, and a bought one doesn't work until received.
- [ ] Every patched address matches a copy of the real code, and altered code is refused.

A simulated save follows the layout you wrote down. It can't show that the layout is right; only the game can.

**First run in the game**, in this order: the mod connects, a new game starts, one level sends the right checks, a received
character is playable, one of each purchase, an Extra received and switched on, then the goal.

## Installing

The installed copies should always match the repository. Close the game first, and never install a world whose client can't
handle its items yet.

```powershell
python tools/build_apworld.py --world lego_<game> --install C:/ProgramData/Archipelago/custom_worlds
```

```powershell
$env:RELOADEDIIMODS = 'C:\path\to\Reloaded-II\Mods'; dotnet build client/Lego<Game>
```

In Reloaded-II, add the game, enable the mod for it, and deploy the ASI Loader. Without that, the mod may not load, because of
Steam's encryption.

## The hand-off file

Same sections, in this order, in every new one:

1. A first paragraph with the date and whether the client has run in the game.
2. **Tested**, with numbers.
3. **Not tested in game**.
4. **Extras as items**: how it works, addresses, how to test it.
5. **Design**: the choices made without asking the owner.
6. **Facts about the install**: folder, Steam app id, SHA-256, where the saves are.
7. **Save layout** and other addresses.
8. **How the client works**.
9. **Next steps**.
