# LEGO Batman: The Videogame: Archipelago world

An Archipelago world for LEGO Batman: The Videogame, built like `worlds/lego_star_wars_tcs`. It generates,
including alongside TCS in one multiworld. The client (`client/LegoBatman`) doesn't detect checks or apply
items yet; that needs memory research with the game running. See `HANDOFF-LEGO-BATMAN.md` at the
repository root.

## Data

`level_data.py`, `character_data.py`, `extra_data.py` and `suit_data.py` are generated from the extracted
game files. Don't edit them by hand:

    python tools/extract_batman_data.py "D:/SteamLibrary/steamapps/common/Lego Batman"

The script's docstring lists which game file each value comes from. The game folder must hold the
extracted `.DAT` contents (`LEVELS/`, `CHARS/`, `STUFF/`) next to `LEGOBatman.exe`.

## Build

    python tools/build_apworld.py --world lego_batman --install C:/ProgramData/Archipelago/custom_worlds
