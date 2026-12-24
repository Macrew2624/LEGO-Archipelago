# Hand-off: LEGO Marvel's Avengers

Last updated 2026-12-24. The world generates and is installed in Archipelago, and the client builds and is installed in Reloaded-II's
`Mods` folder, but not enabled. **The client has never run in the game**, and the game was not started for this work.

Where a fact comes from is marked like this:

- **[file]**: the unpacked game files.
- **[code]**: the executable, which is not encrypted, read with `objdump` and Ghidra.

**There is no save of this game on the owner's computer**, so unlike in Jurassic World, no name or state was compared with a real save.

All addresses are for the image base the executable was made for, `0x400000`. Windows may load it elsewhere; see "How the client works".

## Tested

- 41 generation runs: 20 default, and 2 each for Story Levels, Percentages (at 100, at random and at 0), Open Levels, Extras not
  shuffled, the DLC goal, DLC included, everything switched at once and minimal accessibility. 1 run with all sixteen games. No failures.
  943 checks, or 1,021 with the DLC levels.
- The names of the hubs' 151 tokens, 170 Gold Bricks and 20 Stan Lees agree between the rooms' `.TXC` lists and `COLLECTABLES/RULES*.TXT`.
- The game's 250 Gold Bricks add up: 60 for the levels, 170 in the hubs and 20 for the hubs' Stan Lees.
- The client's code on a simulated game, in a 32-bit test program (7,363 assertions, no failures), with the executable at `0x400000`, at
  `0x1D0000` and at `0x2A10000`. Each check was found only by its own collectable, level checks waited for their Level Unlock,
  and setting everything sent all 1,021. Nothing was sent or changed on the title screen, while loading, in the credits or without a
  session. Items changed only the states of their own characters.
- Every patched address matches the executable, and altered code or an altered price is refused. The replacement code was run
  for real, with stand-ins for the game's functions.
- Setting saves aside, on a made-up Steam storage.

## Not tested in game

- Everything the client does, starting with whether the mod loads and connects.
- **That the names are right.** They come from the game's own lists and its own way of building them [file, code], but no save has
  confirmed them. If a whole kind of check never arrives, look at its names first. Finding a level's Stan Lee, a token and a quest covers the most.
- Every kind of check, and playing as a received character or vehicle.
- That the "is a save being played" test holds in the hubs and in levels. If the client connects but never reports or
  changes anything, look there first.
- Setting real saves aside through Steam. The positions of Steam's functions come from the game's own calls. The owner's
  `steam_api.dll` is not the original one, so its cloud storage may behave differently.
- The shop: that a received character is still sold in the hubs, and that a bought one stays locked until received.
- Switching received Extras on and off.
- Whether all six DLC levels are installed and open. Their files are there.

## What is a check

| Kind | Number | Counts towards 100%? |
|---|---|---|
| Story Completion, True Avenger, Red Brick, Stan Lee in Peril | 15 each | Yes |
| Minikits | 150 | Yes |
| Tokens | 196: 45 in levels, 151 in the hubs | Yes |
| Characters given by the game | 56: 47 by levels, 9 by the story | Yes |
| Character purchases, Extra purchases | 200, 18 | Yes |
| Gold Bricks and Stan Lees in the hubs | 170, 20 | Yes |
| Quests | 73 | No |
| DLC levels, off by default | 78 | No |

- "Counts" is what the `.TXC` lists say: some of their entries are marked as not adding points. **The completion counter's own weights were not
  found**, so the total was not compared point by point.
- The hubs' 40 races are not checks: they are marked as not counting, and each only leads to a token, which is one.
- Two quests are left out. "One Horse Rage" (Barton's Farm) was cut, and "Phone Call Fiasco" (South Africa) has no quest in its room's list.

## Extras as items

As in Jurassic World, "on" is one of an Extra's saved states, above "bought" [code]. So `ExtrasPatch` keeps "offered" and "on" in a
table of the client's, and sends these calls there:

| Function | Calls | Goes to |
|---|---|---|
| Is it bought? `0x11F31E0` | the pause menu's, `0x113BEFE`, `0x113C262` | "offered": the received ones |
| Is it on? `0x11F3210` | the pause menu's, `0x113BF0C`, `0x113C292` | "on" |
| Is it on, by name? `0x120A400` | all eight | "on" |
| Switch by name `0x120A4A0` | the only one, `0x113BFCD` | changes the table, then calls the function that a change of state calls (`0x120A170`), and puts the active flags together |

The active flags (`[0x2166C64] + 0xA0`, 64 bits) are what most Extras work by. The client sets them again at each poll. The shop, the
checks and the game's completion still read the save. **Which Extras are on is not kept across restarts.** With Extras not
shuffled, nothing is patched.

To test: receive an Extra without buying it, switch it on, off and on again, and change levels in between. Then buy one that was not received; the
menu must not offer it.

## Design

It follows `lego_batman_3` for tokens, DLC and options, and `lego_jurassic_world` for the client. Choices made without asking the owner, so change them if they disagree:

- **Level Unlocks hold back checks; they don't lock levels**, so that a save can't be stranded. The first two levels start open.
- **Eight characters are never items**: Black Widow, Bruce Banner, Captain America, Hawkeye, Hulk, Iron Man (Mark 43), Thor and Tony Stark, as they
  are in level 1. The client keeps them unlocked.
- **Characters the game gave stay playable, even if not received.** The logic counts only received items.
- **A token and buying its character are two checks**, as in Batman 3.
- **Quests are checks although they don't count towards 100%.** They share a slider with the hubs' Gold Bricks.
- **Linked forms have no item of their own.** The client unlocks each with the character it belongs to (`LinkedCharacters`).
- **The DLC is a goal of its own**, with its checks off by default, which is the owner's rule from Batman 3.
- **DLC characters are neither items nor checks**, as in Batman 3. The client leaves them alone.
- Every minikit, token, Stan Lee and thing in the hubs needs one character for each of ten abilities that the starting characters lack, as the
  files don't say which needs what.
- Characters made in the customiser are left alone.
- `LEGOMARVELAvengers_DX11.exe`, the 64-bit version, is not supported.

## Facts about the install

- `E:\SteamLibrary\steamapps\common\LEGO Marvel's Avengers` (Steam app 405310). The `.DAT` archives are unpacked.
- `LEGOMARVELAvengers.exe` SHA-256 `BC7E7AD08C92DFB8D285A7E5C67AF8A0BFE767EB6651A3D5D8AD9DF20C927367`, 32-bit, not encrypted. It has a
  dynamic base and relocations, so Windows may load it at any address.
- Saves are in Steam's cloud storage as `savedgames/slot<n>/...` [code]. Steam's local copy should be under
  `userdata\<account>\405310\remote`.
- The game is not in Reloaded-II yet.

## What the game files hold

All [file]. The extractor reads these, and says so in its docstring.

| File | What it holds |
|---|---|
| `LEVELS/**/*.TXC` | **What can be collected in each room**: type, name, level, and whether it adds points. Text files, left over from the makers' tools |
| `LEVELS/AREAS.TXT`, `ADDITIONALCONTENT/<pack>/LEVELS/AREAS.TXT` | The levels, and the DLC levels |
| `CHARS/COLLECTION.TXT` | 256 characters and vehicles, with price and how each is unlocked |
| `CHARS/**/*.TXT`, `CHARS/ITEMS_TXT`, `ABILITIES` | Each character's text label and abilities |
| `COLLECTABLES/CHEATS.TXT`, `RULES*.TXT` | The Extras, and what puts things in the hubs |
| `STUFF/TEXT/TEXT.CSV` | English names |

## Save layout

Progress is a list of collectables, each found by hashed names, as in Jurassic World and Batman 3. The hash is FNV-1, 32 bits, over
upper-case text. A full name is `<room>_<name>`, or `<area>_<name>` if the `.TXC` gives no room, or just the name for characters and Extras. All [code].

- Registry `[0x2166BE4]`: first type at +`0x80`. A type: next +8, name hash +`0xC`, first object +`0x14`, count +`0x1C`.
- Collectable: next +4, definition +`0x18`, **full name +`0x1C`**, level index +`0x24`, area index +`0x28` (-1: none), "is set" +`0x40`,
  **pending state +`0x48`**, **state +`0x50`**.
- Definition: index of the first state that counts as collected, +`0x20`; list of states +`0x24` (count +0, address of the hashes +8);
  an Extra's record +`0x28` (flags +8); a character's record +`0x30`.
- Character's record: index +0 (given out while the game starts), flags +4, price +`0xA0`.

| Type | States, with the first that counts in bold |
|---|---|
| Story | Locked, Unlocked, BeenTo, **Complete** |
| Gold Brick, Red Brick, Minikit, True Avenger, Stan Lee, token, character | as the game's list says; the client reads which one counts |
| Extra | Locked, Unlocked (on sale), **Collected**, CheatOn |
| Quest | NotSpokenTo, SpokenTo, **Complete** |

Other places, all [code]:

- World manager `[0x224A57C]`: world +`0xCC`, next world +`0xD0`; world → scene +`0x84`; scene: loaded +`0x684`, room +`0x728`; room → level +`0x10`.
- Areas in blocks of 100 at `0x2277800` (`0x240` bytes each, name at +`0x54`), levels in blocks of 2,400 at `0x2286488` (`0x60` bytes each, area +`0x54`, name object
  +`0x40`). A block's address is every 20 bytes. The title screen's levels start with "Titles".
- Studs: `[[0x2166CA8] + 0xA0]`: "is set" +`0x40`, saved +`0x48`, total +`0x50` (uint64 each).
- Steam's `SteamRemoteStorage` import: `0x14D04C8`.
- The names of the types and states: `0x1D104D8` to `0x1D105B0`.

`build-output/avengers` has the disassembly, the scripts to search it and copies of the files the extractor reads (`g`). `build-output/avengers-test`
has the test program (`run.sh`), and `build-output/avengers-seeds` the seeds. Git ignores all three.

## How the client works

`client/LegoMarvelAvengers/GameState.cs` polls every 250 ms while a save is being played: in a level, a DLC level or a hub, which it knows by the
area's name. It reports checks, then writes characters and Studs, then the Extras. It never writes level progress.

**Any image base:** every address in the client counts from `0x400000`, and `At` moves it to where the executable really is.

**Characters:** a received one gets the state Collected. A sold one that was bought but not received becomes Locked. A sold one that was not
bought keeps the game's state. One that the game gives is only ever unlocked.

**Shop** (`HubShopPatch`, as in Jurassic World): the questions "is this character unlocked?" (`0x1119600`) that the hubs' shop asks (`0x127D810`, `0x127D891`,
`0x11FD09B`, `0x126DDFD`) and the three calls that unlock one (`0x1261E70`, three arguments; at `0x1261FCA`, `0x1262024`, `0x126203F`) go to code that keeps its own
set of bought characters. The set is filled from the checks already found, so it survives a restart.

If any of these seven places differs from what is expected, nothing is patched and the client does nothing at all.

## Next steps

1. Add the game to Reloaded-II and enable the mod, then work through "Not tested in game".
2. Once there is a save, compare the names in it with `GameData.cs`, as was done for Jurassic World.
