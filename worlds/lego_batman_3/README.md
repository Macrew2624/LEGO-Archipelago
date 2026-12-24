# LEGO Batman 3: Beyond Gotham: Archipelago world

Built like `worlds/lego_movie`. `HANDOFF-LEGO-BATMAN-3.md` at the repository root has the current state, the memory
layout and the next steps.

`level_data.py`, `character_data.py`, `extra_data.py` and `hub_data.py` are generated from the extracted game files.
Don't edit them by hand:

    python tools/extract_batman3_data.py "E:/SteamLibrary/steamapps/common/LEGO Batman 3 Beyond Gotham"

Add the path of a save slot's folder (`savedgames/slot1`) to compare every name with a real save.

`names.py` builds the item and location tables from that data. After any change to names or data, run
`python tools/generate_batman3_client_data.py` and rebuild the client.

Build:

    python tools/build_apworld.py --world lego_batman_3
