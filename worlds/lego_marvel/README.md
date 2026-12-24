# LEGO Marvel Super Heroes: Archipelago world

Built like `worlds/lego_batman_2`. `docs/handoffs/HANDOFF-LEGO-MARVEL-SUPER-HEROES.md` has the current state, the save
layout and the next steps.

`level_data.py`, `character_data.py`, `extra_data.py` and `hub_data.py` are generated from the extracted game files. Don't edit
them by hand:

    python tools/extract_marvel_data.py "E:/SteamLibrary/steamapps/common/LEGO Marvel Super Heroes"

`names.py` builds the item and location tables from that data. After any change to names or data, run
`python tools/generate_marvel_client_data.py` and rebuild the client.

Build:

    python tools/build_apworld.py --world lego_marvel
