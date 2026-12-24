# LEGO Batman 2: DC Super Heroes: Archipelago world

Built like `worlds/lego_lord_of_the_rings`. `docs/handoffs/HANDOFF-LEGO-BATMAN-2.md` has the current state, the save
layout and the next steps.

`level_data.py`, `character_data.py`, `extra_data.py` and `hub_data.py` are generated from the extracted game files. Don't edit
them by hand. The extracted files were deleted from the owner's install on 2026-12-24, so extract the `.DAT` files again first:

    python tools/extract_batman2_data.py "E:/SteamLibrary/steamapps/common/LEGO Batman 2"

`names.py` builds the item and location tables from that data. After any change to names or data, run
`python tools/generate_batman2_client_data.py` and rebuild the client.

Build:

    python tools/build_apworld.py --world lego_batman_2
