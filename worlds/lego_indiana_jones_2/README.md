# LEGO Indiana Jones 2: Archipelago world

Built like `worlds/lego_pirates`. `HANDOFF-LEGO-INDIANA-JONES-2.md` at the repository root has the current state, the save
layout and the next steps.

`level_data.py`, `character_data.py` and `extra_data.py` are generated from the extracted game files. Don't edit
them by hand:

    python tools/extract_indy2_data.py "D:/SteamLibrary/steamapps/common/Lego Indiana Jones 2"

`tools/indy2_abilities.py` holds each character's abilities, read from the running game because the files don't state them.

`names.py` builds the item and location tables from that data. After any change to names or data, run
`python tools/generate_indy2_client_data.py` and rebuild the client.

Build:

    python tools/build_apworld.py --world lego_indiana_jones_2
