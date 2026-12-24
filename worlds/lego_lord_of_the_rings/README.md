# LEGO The Lord of the Rings: Archipelago world

Built like `worlds/lego_movie`. `docs/handoffs/HANDOFF-LEGO-LORD-OF-THE-RINGS.md` has the current state, the save
layout and the next steps.

`level_data.py`, `character_data.py`, `extra_data.py` and `hub_data.py` are generated from the extracted game files. Don't edit
them by hand:

    python tools/extract_lotr_data.py "E:/SteamLibrary/steamapps/common/LEGO Lord of the Rings"

`names.py` builds the item and location tables from that data. After any change to names or data, run
`python tools/generate_lotr_client_data.py` and rebuild the client.

Build:

    python tools/build_apworld.py --world lego_lord_of_the_rings
