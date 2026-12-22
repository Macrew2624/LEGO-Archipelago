# LEGO Batman: The Videogame: Archipelago world

An Archipelago world for LEGO Batman: The Videogame, built like `worlds/lego_star_wars_tcs`. It generates,
including alongside TCS in one multiworld. The client (`client/LegoBatman`) detects checks and applies items
in the game, though not every kind has been tested there. `HANDOFF-LEGO-BATMAN.md` at the repository root
lists what has.

## Data

`level_data.py`, `character_data.py`, `extra_data.py`, `hint_data.py` and `suit_data.py` are generated from the extracted
game files. Don't edit them by hand:

    python tools/extract_batman_data.py "D:/SteamLibrary/steamapps/common/Lego Batman"

The script's docstring lists which game file each value comes from. The game folder must hold the
extracted `.DAT` contents (`LEVELS/`, `CHARS/`, `STUFF/`) next to `LEGOBatman.exe`.

`names.py` builds the item and location tables from that data. The client's id table comes from it, so after
any change to names or data, run this and rebuild the client:

    python tools/generate_batman_client_data.py

## Build

    python tools/build_apworld.py --world lego_batman --install C:/ProgramData/Archipelago/custom_worlds
