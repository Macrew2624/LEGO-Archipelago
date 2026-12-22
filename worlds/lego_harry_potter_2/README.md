# LEGO Harry Potter: Years 5-7: Archipelago world

Built like `worlds/lego_harry_potter`. `HANDOFF-LEGO-HARRY-POTTER-2.md` at the repository root has the current state,
the save layout and the next steps.

`level_data.py`, `character_data.py` and `extra_data.py` are generated from the extracted game files and `harry2.exe`. Don't edit
them by hand:

    python tools/extract_hp2_data.py "E:/SteamLibrary/steamapps/common/LEGO Harry Potter Years 5-7"

`names.py` builds the item and location tables from that data. After any change to names or data, run
`python tools/generate_hp2_client_data.py` and rebuild the client.

Build:

    python tools/build_apworld.py --world lego_harry_potter_2
