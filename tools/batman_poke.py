"""Changes progress in the running LEGO Batman game, for research and testing only.

    python tools/batman_poke.py unlock-characters     every character and vehicle unlocked (not marked bought)
    python tools/batman_poke.py set OFFSET VALUE      one byte at a save offset (hex), e.g. set 0x982B 1

It writes to the game's live copy of the save data (see tools/batman_probe.py); the game keeps the change
and writes it to the save file the next time it saves. Back up the save file first.
"""
import ctypes
import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import batman_probe as probe  # noqa: E402

PROCESS_VM_OPERATION = 0x0008
PROCESS_VM_WRITE = 0x0020
CHARACTER_TABLE_OFFSET = 0x9CEC  # one byte per CHARS.TXT save index; 3 = unlocked
UNLOCKED = 3
probe.kernel32.WriteProcessMemory.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
                                              ctypes.POINTER(ctypes.c_size_t)]


def load_characters():
    path = Path(__file__).resolve().parent.parent / "worlds" / "lego_batman" / "character_data.py"
    spec = importlib.util.spec_from_file_location("character_data", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.CHARACTERS


def open_save_block():
    """Returns (process handle, memory address of save offset 0). Close the handle when done."""
    pid = probe.find_process()
    if not pid:
        sys.exit("LEGOBatman.exe is not running.")
    handle = probe.kernel32.OpenProcess(
        probe.PROCESS_QUERY_INFORMATION | probe.PROCESS_VM_READ | PROCESS_VM_OPERATION | PROCESS_VM_WRITE, False, pid)
    if not handle:
        sys.exit(f"OpenProcess failed ({ctypes.get_last_error()}).")
    try:
        exe_base, _size = probe.find_exe_module(pid)
        pointer = ctypes.c_uint32()
        read = ctypes.c_size_t()
        if not probe.kernel32.ReadProcessMemory(handle, exe_base + probe.STUD_POINTER_RVA, ctypes.byref(pointer), 4,
                                                ctypes.byref(read)):
            sys.exit("Could not read the save-data pointer.")
        return handle, pointer.value - probe.STUD_SAVE_OFFSET
    except BaseException:
        probe.kernel32.CloseHandle(handle)
        raise


def write_byte(handle, address: int, value: int) -> None:
    byte, done = ctypes.c_uint8(value), ctypes.c_size_t()
    if not probe.kernel32.WriteProcessMemory(handle, address, ctypes.byref(byte), 1, ctypes.byref(done)):
        sys.exit(f"Write failed at 0x{address:08X} ({ctypes.get_last_error()}).")


def set_byte(offset: int, value: int) -> None:
    if not probe.BLOCK_START <= offset < probe.SAVE_SIZE or not 0 <= value <= 255:
        sys.exit("Offset must lie in the live save block and value in 0-255.")
    handle, block = open_save_block()
    try:
        write_byte(handle, block + offset, value)
        print(f"Save offset 0x{offset:05X} = {value}.")
    finally:
        probe.kernel32.CloseHandle(handle)


def unlock_characters() -> None:
    handle, block = open_save_block()
    try:
        table = block + CHARACTER_TABLE_OFFSET
        characters = load_characters()
        for _id, save_index, *_rest in characters:
            write_byte(handle, table + save_index, UNLOCKED)
        print(f"Unlocked {len(characters)} characters and vehicles.")
    finally:
        probe.kernel32.CloseHandle(handle)


if __name__ == "__main__":
    if sys.argv[1:] == ["unlock-characters"]:
        unlock_characters()
    elif len(sys.argv) == 4 and sys.argv[1] == "set":
        set_byte(int(sys.argv[2], 16), int(sys.argv[3], 0))
    else:
        sys.exit(__doc__)
