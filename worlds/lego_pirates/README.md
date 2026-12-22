# LEGO Pirates of the Caribbean: Archipelago world

Built like `worlds/lego_clone_wars`. `HANDOFF-LEGO-PIRATES.md` at the repository root has the current state, the save
layout and the next steps.

`level_data.py`, `character_data.py` and `extra_data.py` are generated from the extracted game files. Don't edit
them by hand:

    python tools/extract_pirates_data.py "E:/SteamLibrary/steamapps/common/LEGO® Pirates of the Caribbean The Video Game"

`names.py` builds the item and location tables from that data. After any change to names or data, run
`python tools/generate_pirates_client_data.py` and rebuild the client.

Build:

    python tools/build_apworld.py --world lego_pirates
