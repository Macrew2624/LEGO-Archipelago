# LEGO City Undercover: Archipelago world

Built like `worlds/lego_pirates`. `docs/handoffs/HANDOFF-LEGO-CITY-UNDERCOVER.md` has the current state, the save
layout and the next steps.

`level_data.py`, `character_data.py`, `extra_data.py` and `city_data.py` are generated from the extracted game files. Don't
edit them by hand:

    python tools/extract_undercover_data.py "E:/SteamLibrary/steamapps/common/LEGO City Undercover"

`names.py` builds the item and location tables from that data. After any change to names or data, run
`python tools/generate_undercover_client_data.py` and rebuild the client.

Build:

    python tools/build_apworld.py --world lego_city_undercover
