# Hand-off: LEGO Jurassic World

Last updated 2026-12-24. The world generates and is installed in Archipelago, and the client builds and is installed in Reloaded-II's
`Mods` folder, but not enabled. **The client has never run in the game**, and the game was not started for this work.

Where a fact comes from is marked like this:

- **[file]**: the unpacked game files.
- **[code]**: the executable, which is not encrypted, read with `objdump` and Ghidra.
- **[save]**: the owner's save, read from a copy.

All addresses are for the image base the executable was made for, `0x400000`. Windows may load it elsewhere; see "How the client works".

## Tested

- 55 seeds of this game alone: 29 default, 4 each with Extras not shuffled, no Bonus Levels, random percentages and everything
  switched at once, and 2 each for Story Levels, Percentages at 100 and at 0, Open Levels and minimal accessibility. 2 seeds with
  all fifteen games. No failures. 672 checks, or 660 without the bonus levels.
- **All 541 names the client looks for are in the owner's save**, in which every collectable starts with its name's hash.
- The client's code on a simulated game, in a 32-bit test program (6,256 assertions, no failures), with the executable at `0x400000`, at
  `0x1D0000` and at `0x2A10000`. Each check was found only by its own collectable, level checks waited for their Level Unlock,
  and setting everything sent all 672. Nothing was sent or changed on the title screen, while loading, in the credits or without a
  session. Items changed only the states of their own characters.
- Every patched address matches the executable, and altered code or an altered price is refused. The replacement code was run
  for real, with stand-ins for the game's functions.
- **The owner's save, put into the simulated game**, gives the completion, the True Survivor and the five characters of level 1, which is
  what it holds. Its 4 minikits were left out, as the simulation has made-up minikit names.
- Setting saves aside, on a made-up Steam storage.

## Not tested in game

- Everything the client does, starting with whether the mod loads and connects.
- Every kind of check, and playing as a received character, vehicle or dinosaur.
- That the "is a save being played" test holds on the islands and in levels. If the client connects but never reports or
  changes anything, look there first.
- Setting real saves aside through Steam. The positions of Steam's functions come from the game's own calls. The owner's
  `steam_api.dll` is not the original one, so its cloud storage may behave differently.
- The shop: that a received character is still sold on the islands, and that a bought one stays locked until received.
- Switching received Extras on and off, above all those that work by being told (Compy Mode, the disguises, 8-Bit Music, Helium Voices).
- Whether locking a dinosaur just after its Amber Brick was found disturbs the level.
- When the skeleton of a dinosaur arrives in the normal game. Probably with the level's ten minikits. The client treats it as a form of the
  dinosaur in any case.
- How the Tyrannosaurus Rex Pursuit and Indominus Rex Pursuit bonus levels open.
- How the InGen Scientist goes on sale. The other hub characters were matched to a worker in peril.

## Extras as items

In this game, "on" is one of an Extra's saved states: 0 Locked, 1 Unlocked (on sale), 2 Collected (bought), 3 on [code]. So a received Extra
that is switched on would count as bought. `ExtrasPatch` therefore keeps "offered" and "on" in a table of the client's, and sends these calls there:

| Function | Calls | Goes to |
|---|---|---|
| Is it bought? `0x11584A0` | the pause menu's, `0x10C73EF`, `0x10C7752` | "offered": the received ones |
| Is it on? `0x11584D0` | the pause menu's, `0x10C73FD`, `0x10C7782` | "on" |
| Is it on, by name? `0x116C9F0` | all nine | "on" |
| Is it on, by place in the list of cheats? `0x116C980` | the only one, `0xFCB469` | "on" |
| Switch by name `0x116CA90` | the only one, `0x10C74E6` | changes the table, then calls the function that a change of state calls (`0x116C710`), and puts the active flags together |

The active flags (`[0x1F24790] + 0x98`, 64 bits) are what most Extras work by. The game puts them together from the save when one is loaded or an
Extra is bought, so the client sets them again at each poll. The shop, the checks and the game's completion still read the save.

**Which Extras are on is not kept across restarts**, as the save doesn't have it. With Extras not shuffled, nothing is patched.

To test: receive an Extra without buying it, switch it on, off and on again, and change levels in between. Then buy one that was not received; the
menu must not offer it.

## Design

It follows `lego_marvel` for the rules and `lego_batman_3` for the client. Choices made without asking the owner, so change them if they disagree:

- **Level Unlocks hold back checks; they don't lock levels**, so that a save can't be stranded. The first two levels start open.
- **Alan Grant and Ellie Sattler as they are in Montana are never items.** The client keeps them unlocked. They are the characters of level 1,
  and their "Level Completion - Unlock" checks exist because the game counts them.
- **Characters the game gave stay playable, even if not received**, as in Marvel Super Heroes. The logic counts only received items.
- **One item for each dinosaur, with all its forms.** The game also gives them together. The check is the Amber Brick.
- **The adult Triceratops and its skeleton are left as the game has them**: unlocked from the start.
- **A Red Brick and its Extra are two checks**, as the game counts both.
- Every minikit, Amber Brick and thing on the islands needs one character for each of 35 abilities. Seven of these have a single
  provider (six dinosaurs' abilities and the Gyrosphere), so most checks come late in the logic. `FREE_PLAY_ABILITIES` in `level_data.py` has what the game lists for
  each level's Free Play, which could loosen this.
- **The bonus levels need everything**, as do Mr. D.N.A. and Steven Spielberg, who go on sale once every film is complete.
- The Percentages goal has seven sliders. All Gold Bricks on the islands share one.
- Characters made in the customiser are left alone.
- `LEGOJurassicWorld_DX11.exe`, the 64-bit version, is not supported.

## Facts about the install

- `E:\SteamLibrary\steamapps\common\LEGO Jurassic World` (Steam app 352400, build 711465). The `.DAT` archives are unpacked.
- `LEGOJurassicWorld.exe` SHA-256 `946EDB4F67F47931702FE92410CC6DC33004C7BBD7B60CAA929CE224D31C7367`, 32-bit, not encrypted. It has a
  dynamic base and relocations, so Windows may load it at any address.
- Saves are in Steam's cloud storage as `savedgames/slot<n>/game1.savegamedata`. Steam's local copy is under
  `userdata\<account>\352400\remote`.
- The game is not in Reloaded-II yet.

## What the game files hold

All [file]. The extractor reads these, and says so in its docstring.

| File | What it holds |
|---|---|
| `LEVELS/AREAS.TXT` | The areas, in the order of the area indices: 7 bonus areas, the 4 islands, the shop they share, the 20 levels, the credits, then the makers' tests |
| `CHARS/COLLECTION.TXT` | 247 characters, vehicles and forms of dinosaurs, with price and how each is unlocked |
| `CHARS/**/*.TXT`, `CHARS/ITEMS_TXT` | Each character's text label and abilities. Several folders have a file of the same name, and tools pass on abilities with `reference` |
| `ABILITIES/CUSTOMISER/CUSTOM_DINO_*.TXT` | The further forms that an Amber Brick unlocks |
| `COLLECTABLES/CHEATS.TXT`, `STORY.TXT`, `POINTS.TXT` | The Extras, how bonus levels open, and the points of the completion counter |
| `STUFF/TEXT/TEXT.CSV` | English names. `CHEAT_SCOREX2` is there twice; the later one, "Studs x2", is from an older game |

The names of the Amber, Red and Gold Bricks are in the extractor itself: they came from the level files, and were compared with the hashes in the save.

## Save layout

Progress is not a block but a list of collectables, each found by hashed names, as in Batman 3. The hash is FNV-1, 32 bits, over upper-case text. A
full name is `<area file or room>_<name>`, or just the name for characters and Extras. All [code], and the save has the same names and states [save].

- Registry `[0x1F2474C]`: first type at +`0x7C`. A type: next +8, name hash +`0xC`, first object +`0x10`, count +`0x18`.
- Collectable, `0xA0` bytes: next +4, type +`0x18`, definition +`0x24`, **full name +`0x28`**, level index +`0x30`, area index +`0x34` (-1: none), "is set" +`0x50`,
  **pending state +`0x58`**, **state +`0x60`**.
- Definition: index of the first state that counts as collected, +`0x20` (`0xFFFF`: none); list of states +`0x24` (count +0, address of the hashes +8);
  an Extra's record +`0x28` (flags +8); a character's record +`0x30`.
- Character's record: index +0 (given out while the game starts), price +8, flags +`0x1C` (2 = sold).

| Type | Hash | States, with the first that counts in bold | Number |
|---|---|---|---|
| StoryComplete | `0x60AD7021` | Locked, Unlocked, BeenTo, **Complete** | 26 |
| TrueHero | `0x1BBDBDF5` | NotCollected, **Collected** | 26 |
| Minikit | `0x331B6C77` | NotCollected, **Collected** | 200 |
| Amber Brick | `0xD9C8511C` | NotCollected, **Collected** | 20 |
| Red Brick | `0xCA088DCC` | NotCollected, **Collected** | 20 |
| Gold Brick | `0x646F2CD1` | Locked, Unlocked, **Collected** | 275: 203 on the islands, 72 that repeat a level's or bonus level's own checks |
| Character | `0x774D4F35` | Locked, Unlocked (on sale), **Collected** | 247 |
| Extra | `0xEF3A5C65` | Locked, Unlocked (on sale), **Collected**, CheatOn | 20 |

Other places, all [code]:

- World manager `[0x2017118]`: world +`0xC8`, next world +`0xCC`; world → scene +`0x84`; scene: loaded +`0x678`, room +`0x704`; room → level +`0x10`.
- Areas in blocks of 100 at `0x203CE10` (`0x324` bytes each, name at +`0x50`), levels in blocks of 2,000 at `0x204B4A8` (`0x64` bytes each, area +`0x58`, name object
  +`0x44` with text +`0x14` and length +`0x1A`). A block's address is every 20 bytes. The title screen's levels start with "Titles".
- Studs: `[[0x1F24868] + 0x98]`: "is set" +`0x50`, saved +`0x58`, total +`0x60` (uint64 each).
- Steam's `SteamRemoteStorage` import: `0x13DC510`.

`COLLECTABLES/POINTS.TXT` gives a level's story 30 points, True Survivor 30, a minikit 4, an Amber or Red Brick 19, a Gold Brick 4, a worker in peril 10 and a
character 4 [file]. Every one of these is a check.

`build-output/jurassic` has the disassembly, the scripts to search it and a copy of the save. `build-output/jurassic-test` has the test
program (`run.sh`). Git ignores both.

## How the client works

`client/LegoJurassicWorld/GameState.cs` polls every 250 ms while a save is being played: in one of the 20 levels, the bonus levels or the
islands, which it knows by the area's name. It reports checks, then writes characters and Studs, then the Extras. It never writes level progress.

**Any image base:** every address in the client counts from `0x400000`, and `At` moves it to where the executable really is.

**Characters:** a received one, or every form of a received dinosaur, gets the state Collected. A sold one that was bought but not received becomes
Locked, and so does a dinosaur that was not received. A sold one that was not bought keeps the game's state. One that a level gives is only ever
unlocked.

**Shop** (`HubShopPatch`, as in Batman 3): the four questions "is this character unlocked?" (`0x1089290`) that the islands' shop asks (`0x11CEB21`, `0x11CEBA3`, `0x11CB681`,
`0x11C52FC`) and the three calls that unlock one (`0x11BA1B0`; buying `0x11BA238`, given `0x11BA28C`, `0x11BA2A5`) go to code that keeps its own set of bought characters.
The set is filled from the checks already found, so it survives a restart.

If any of these seven places differs from what is expected, nothing is patched and the client does nothing at all.

## Next steps

1. Add the game to Reloaded-II and enable the mod, then work through "Not tested in game".
2. Use `FREE_PLAY_ABILITIES` to loosen the logic for the levels.
