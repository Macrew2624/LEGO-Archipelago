# LEGO Star Wars III: The Clone Wars: Archipelago world

Built like `worlds/lego_harry_potter`. `HANDOFF-LEGO-CLONE-WARS.md` at the repository root has the current state,
the save layout and the next steps.

`level_data.py`, `character_data.py` and `extra_data.py` are generated from the extracted game files. Don't edit
them by hand:

    python tools/extract_clone_wars_data.py "E:/SteamLibrary/steamapps/common/Lego Star Wars III - The Clone Wars"

`names.py` builds the item and location tables from that data. After any change to names or data, run
`python tools/generate_clone_wars_client_data.py` and rebuild the client.

Build:

    python tools/build_apworld.py --world lego_clone_wars
