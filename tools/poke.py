"""Changes progress in a running LEGO game, for research and testing only.

    python tools/poke.py GAME unlock-characters     every character and vehicle unlocked (not marked bought)
    python tools/poke.py GAME set OFFSET VALUE      one byte at a save offset (hex), e.g. batman set 0x982B 1

It writes to the game's live copy of the save data (see tools/probe.py); the game keeps the change and writes
it to the save file the next time it saves. Back up the save file first. With the Archipelago client running,
the client puts back the bytes it controls. Only the exact game build the addresses came from is accepted.
"""
from __future__ import annotations

import sys

from lego_games import GameProcess, GameProfile, pick_game, require_block


def open_for_writing(game: GameProfile) -> GameProcess:
    process = GameProcess(game, write=True)
    if not process.is_known_build():
        sys.exit(f"{process.exe_path} is a different build from the one these addresses belong to; nothing written.")
    return process


def set_byte(game: GameProfile, offset: int, value: int) -> None:
    block = require_block(game)
    if not block.start <= offset < block.size or not 0 <= value <= 255:
        sys.exit(f"The offset must be 0x{block.start:X} to 0x{block.size - 1:X}, and the value 0 to 255.")
    with open_for_writing(game) as process:
        address = process.block_address() + offset
        before = process.read(address, 1)[0]
        process.write(address, bytes([value]))
        print(f"Save offset 0x{offset:05X}: {before} -> {value}.")


def unlock_characters(game: GameProfile) -> None:
    block = require_block(game)
    if not game.character_indices:
        sys.exit(f"{game.title}: its characters have no fixed places in the save data, so this does not work for it.")
    indices = game.character_indices()
    with open_for_writing(game) as process:
        table = process.block_address() + block.characters
        for index in indices:
            process.write(table + index, bytes([block.unlocked]))
    print(f"Unlocked {len(indices)} characters and vehicles.")


def main(argv: list[str]) -> None:
    game, args = pick_game(argv, __doc__)
    if args == ["unlock-characters"]:
        unlock_characters(game)
    elif len(args) == 3 and args[0] == "set":
        set_byte(game, int(args[1], 16), int(args[2], 0))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
