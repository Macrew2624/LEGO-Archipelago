# LEGO Archipelago

Archipelago worlds and Reloaded II clients for LEGO games, so several of them can be randomized together in one multiworld. Each game has its own `.apworld` and its own Reloaded II mod.

[docs/CHECKS.md](docs/CHECKS.md) lists every check in every game, and which settings change it.

To add another game, follow [docs/ADDING-A-GAME.md](docs/ADDING-A-GAME.md).

## Project layout

| Game | World | Client | Status |
|---|---|---|---|
| LEGO Star Wars: The Complete Saga | `worlds/lego_star_wars_tcs/` | `client/LegoStarWarsTCS/` | Playable |
| LEGO Indiana Jones: The Original Adventures | `worlds/lego_indiana_jones/` | `client/LegoIndianaJones/` | First level tested in game; see [hand-off](docs/handoffs/HANDOFF-LEGO-INDIANA-JONES.md) |
| LEGO Batman: The Videogame | `worlds/lego_batman/` | `client/LegoBatman/` | Playable, partly tested in game; see [hand-off](docs/handoffs/HANDOFF-LEGO-BATMAN.md) |
| LEGO Indiana Jones 2: The Adventure Continues | `worlds/lego_indiana_jones_2/` | `client/LegoIndianaJones2/` | Not tested in game yet; see [hand-off](docs/handoffs/HANDOFF-LEGO-INDIANA-JONES-2.md) |
| LEGO Harry Potter: Years 1-4 | `worlds/lego_harry_potter/` | `client/LegoHarryPotter/` | First level tested in game; see [hand-off](docs/handoffs/HANDOFF-LEGO-HARRY-POTTER.md) |
| LEGO Star Wars III: The Clone Wars | `worlds/lego_clone_wars/` | `client/LegoCloneWars/` | Not tested in game yet; see [hand-off](docs/handoffs/HANDOFF-LEGO-CLONE-WARS.md) |
| LEGO Pirates of the Caribbean: The Video Game | `worlds/lego_pirates/` | `client/LegoPirates/` | Not tested in game yet; see [hand-off](docs/handoffs/HANDOFF-LEGO-PIRATES.md) |
| LEGO Harry Potter: Years 5-7 | `worlds/lego_harry_potter_2/` | `client/LegoHarryPotter2/` | Not tested in game yet; see [hand-off](docs/handoffs/HANDOFF-LEGO-HARRY-POTTER-2.md) |
| LEGO Batman 2: DC Super Heroes | `worlds/lego_batman_2/` | `client/LegoBatman2/` | Not tested in game yet; see [hand-off](docs/handoffs/HANDOFF-LEGO-BATMAN-2.md) |
| LEGO The Lord of the Rings | `worlds/lego_lord_of_the_rings/` | `client/LegoLotr/` | Not tested in game yet; see [hand-off](docs/handoffs/HANDOFF-LEGO-LORD-OF-THE-RINGS.md) |
| LEGO City Undercover | `worlds/lego_city_undercover/` | `client/LegoCityUndercover/` | Not tested in game yet; see [hand-off](docs/handoffs/HANDOFF-LEGO-CITY-UNDERCOVER.md) |
| LEGO Marvel Super Heroes | `worlds/lego_marvel/` | `client/LegoMarvel/` | Not tested in game yet; see [hand-off](docs/handoffs/HANDOFF-LEGO-MARVEL-SUPER-HEROES.md) |
| The LEGO Movie Videogame | `worlds/lego_movie/` | `client/LegoMovie/` | Not tested in game yet; see [hand-off](docs/handoffs/HANDOFF-LEGO-MOVIE.md) |
| LEGO Batman 3: Beyond Gotham | `worlds/lego_batman_3/` | `client/LegoBatman3/` | Not tested in game yet; see [hand-off](docs/handoffs/HANDOFF-LEGO-BATMAN-3.md) |
| LEGO Jurassic World | `worlds/lego_jurassic_world/` | `client/LegoJurassicWorld/` | Not tested in game yet; see [hand-off](docs/handoffs/HANDOFF-LEGO-JURASSIC-WORLD.md) |
| LEGO Marvel's Avengers | `worlds/lego_marvel_avengers/` | `client/LegoMarvelAvengers/` | Not tested in game yet; see [hand-off](docs/handoffs/HANDOFF-LEGO-MARVELS-AVENGERS.md) |

- `tools/` — data extractors that generate world data from extracted game files, and `build_apworld.py` (`--world <name>`).
  `probe.py <game>` snapshots and compares a game's saves and memory, and `poke.py <game>` edits live progress for testing.
  Both work with `batman`, `tcs`, `indy`, `hp`, `cw`, `pirates`, `hp2`, `indy2`, `movie`, `lotr`, `batman2`, `marvel`, `batman3`, `jurassic`, `avengers` and `undercover` (the last four: snapshots only). Add games in `lego_games.py`.
- `docs/` — how to add a game, the check lists (`CHECKS.md`, `checks/`) and a hand-off file per game (`handoffs/`).

The sections below describe LEGO Star Wars: The Complete Saga.

## Current status

The Python world exposes Story Completion, 12 Free Play collectible, and Challenge Completion checks per chapter, plus 89 Characters shop purchases (including Indiana Jones), 44 Extras shop purchases, 55 Story/Anakin's Flight character/vehicle unlock checks, the Indiana Jones Trailer check, and the All Minikits Slave I check, for 694 base checks; options add bonus-level (on by default), episode-bonus and Extras content. The level completion checks come from characters and vehicles declared as playable in the extracted chapter scripts and collectible as Story unlocks (plus Anakin's Flight for Naboo Starfighter). Story, Free Play, and Challenge unlocks, 124 character unlocks, and 21 selectable vehicle unlocks are shuffled among the checks. Episode I Chapter 1 is the starting chapter; the goal requires every check, including all 36 Challenge Completion checks. Random colored stud items (`Silver Stud` 10, `Gold Stud` 100, `Blue Stud` 1,000, `Purple Stud` 10,000) fill remaining locations, and no Gold Brick locations are added.

The C# client can connect and authenticate with an Archipelago room, continuously process server messages, send location checks, track server-acknowledged checks, and persist local checks, item cursor, and unlock state under the user's Local AppData directory. It retries dropped connections and replays saved checks after reconnecting. The opt-in detector reports Story, Free Play collectibles, Challenge, both shop purchase categories, Story/Anakin's Flight/All-Minikits unlock checks, and the Indiana Jones Trailer check. Once the slot's chosen goal is met (for all checks, every location the server lists for the slot), it sends Archipelago's goal status. Chapter and mode unlock items gate access; character and vehicle items unlock their mapped save entries; colored stud items add 10, 100, 1,000, or 10,000 to the saved wallet (and generic `Studs` items pick randomly among those four values).

The detector uses addresses from the Archipelago TCS reference client and is gated by the recognized Steam executable hash, 32-bit process, and expected image base. Negotiations and Invasion of Naboo were verified live through tally detection, location reporting, and the server's item response. Story and Challenge mode guards were also observed working.

## Build the client

Build with .NET 9 and set `RELOADEDIIMODS` to the desired Reloaded II Mods output folder:

```powershell
$env:RELOADEDIIMODS = 'C:\path\to\Reloaded-II\Mods'
dotnet build .\client\LegoStarWarsTCS\LegoStarWarsTCS.csproj
```

World development requires an Archipelago source checkout or compatible development installation. A seed was generated with Archipelago 0.6.9; broader logic validation has not yet been run.
