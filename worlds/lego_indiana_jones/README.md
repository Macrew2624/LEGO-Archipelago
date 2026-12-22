# LEGO Indiana Jones: The Original Adventures: Archipelago world

Built like `worlds/lego_batman`. It generates, and the client (`client/LegoIndianaJones`) has been tested in the game on the first level. `HANDOFF-LEGO-INDIANA-JONES.md`
at the repository root has the current state, the save layout and the next steps.

`level_data.py`, `character_data.py` and `extra_data.py` are generated from the extracted game files. Don't edit
them by hand:

    python tools/extract_indy_data.py "D:/SteamLibrary/steamapps/common/LEGO Indiana Jones The Original Adventures"

`names.py` builds the item and location tables from that data. After any change to names or data, run
`python tools/generate_indy_client_data.py` and rebuild the client.

Build:

    python tools/build_apworld.py --world lego_indiana_jones
