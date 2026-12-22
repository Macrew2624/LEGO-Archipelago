# Hand-off: LEGO Star Wars III: The Clone Wars

Last updated 2026-12-22. The world generates, and the client builds and is installed in Reloaded-II's `Mods` folder.
**The client has never run in the game.**

## Tested

- 54 seeds generated without a failure: 20 with default options, 8 Story Levels, 14 random Percentages, 7 Open Levels,
  and 5 alongside the other four LEGO worlds. 469 checks.
- The client's detection code on a simulated save (10,799 assertions, no failures). Each save flag gave exactly its own
  check, and level checks waited for their Level Unlock. Items changed only their own bytes. Nothing happened on the title
  screen, while loading or without a session. The simulation follows the layout below, so it cannot show that the layout
  itself is right.
- The replacement code for the hub shop was run for real in a 32-bit test program, for every character. It has not run
  inside the game.
- Setting saves aside, on a made-up folder. Steam Cloud's `steam_autocloud.vdf` stays.

The layout comes from the running game's code, read-only at the title screen. There the level list, planets, Extras and
the 153 characters and their prices matched the generated data.

## Not tested in game

- Everything the client does, starting with whether the mod loads and connects.
- Every kind of check, and playing as a received character.
- The hub shop patch: that a received character can still be bought, that a bought one stays locked until received, and
  that characters you own still walk around the hub.
- That the space mission and assault bits are loaded with the save before the client first reads them.
- Where the game puts its save files. Only the empty `SavedGames` folder has been seen.
- How the hub opens Castle of Doom and Hostage Crisis, and how 14 characters come on sale (Nute Gunray, Whorm Loathsom,
  Chancellor Palpatine, Grand Moff Tarkin and ten vehicles). Logic asks for all abilities there, and for everything for
  the Stealth Ship, which is behind the 130 Gold Brick door.

## Design

It follows `lego_harry_potter`. Choices made without asking the owner, so change them if they disagree:

- **Level Unlocks hold back checks; they don't lock levels**, so that a save can't be stranded.
- The Prologue and the six Ventress levels start open.
- Characters given by completing a level are items but have no purchase check, as they are never sold. Cad Bane and
  Count Dooku are the exceptions: they go on sale after the Prologue. If their bonus level gives them first, that counts
  as the purchase.
- Anakin and Obi-Wan are never items. The client keeps them playable, as a new game does not always start with both.
- Savage Opress (preorder) and characters that count for nothing are left as in the normal game.
- Every collectible needs one character for each of 14 abilities, as the files don't say which puzzle needs what.
- Bounty hunter missions need their target's level and all abilities.

The game's completion counter adds up to 478 points: levels 242, characters 154, Extras 18, bounty hunter missions 16,
planets 48. Its Gold Bricks add up to 130. Everything counted is a check, except that characters given by a level are
covered by that level's check. It counts 154 characters because Obi-Wan is listed twice.

## Facts about the install

- `E:\SteamLibrary\steamapps\common\Lego Star Wars III - The Clone Wars` (Steam app 32510), `.DAT` contents extracted.
- `LEGOCloneWars.exe` SHA-256 `716F836DA4898230464E72E76F5935C738B3BD35177A91020E3B08FE3461A9E0`, 32-bit, image base
  `0x400000`. It has a `.bind` section (SteamStub), so expect to need the ASI Loader. `.data` is readable on disk.
- It is **not set up in Reloaded-II yet**: add the game, enable the mod and deploy the ASI Loader.
- Settings and saves: `%APPDATA%\LucasArts\LEGOStarWarsIII`.
- All 18 Red Bricks are in the hub.

## Save layout

`[0xFBD8BC]` (exe + `0xBBD8BC`) points to the live save data, `0xB5C0` bytes. It moves between launches.

| Offset | Meaning |
|---|---|
| `0x5B84 + area * 20` | Area record; the area index is in `level_data.py` (hub 0, Geonosian Arena 1) |
| area record +4, +5 | True Jedi; either one counts |
| area record +7 | Minikits found, 0 to 10. Which ones is not kept, so the n-th found is "Minikit n" |
| area record +10 | `0x20` complete |
| `0x6208` | Red Bricks found, by Extra |
| `0x6210` | Extras bought, by Extra |
| `0x6230` | Studs (uint64) |
| `0x6238`, `0x623A` | Completion points (uint16), Gold Bricks (byte) |
| `0xB234 + mission` | Bounty hunter mission complete |
| `0xB248` | One bit per `CHARS.TXT` index: the game itself unlocked this character (purchase or level) |
| `0xB294 + index` | Character playable (1). The game sets it together with the bit; items only change this byte |

`[0xE906C0]` points to the planets' progress: `+0x4A4` space missions, `+0x4A8` Republic assaults, `+0x4AC` Separatist
assaults, 16 bits each in the order of `PLANETS`.

`[0xFB4A20]` points to the current world, 0 while loading. `+0x218` is the area index: -1 on the title screen, 0 in the
hub.

Tables: Extras `0xCE4000` (18 records of 24 bytes). Functions: character playable? `0x8EAB50`, unlock character
`0x8EAC20`, new save `0x9297B0`, Republic assault won `0x403220`, Separatist assault won `0x403280`.

## How the client works

`client/LegoCloneWars/GameState.cs` polls every 250 ms: it reports checks, then writes characters and Studs. It never
writes level progress.

**Hub shop:** characters are sold by walking up to them in the hub, and the game refuses to sell one that is playable. There
is no open menu to watch for, unlike in Harry Potter. So once a session is ready, `HubShopPatch` redirects 11 calls to
`0x8EAB50` to a small function that reads the bit at `0xB248` instead of the byte. The hub then follows what was bought,
and everything else follows what was received. A purchase check is simply the bit. The patch first compares every call with
what it expects. If one differs, the client logs it and does nothing at all.

The game's own completion percentage counts playable characters, so it won't match the checks.

## Next steps

1. Set the game up in Reloaded-II, then work through "Not tested in game".
2. Find which collectible needs which ability, to loosen the logic.
