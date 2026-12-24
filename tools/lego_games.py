"""The LEGO games that probe.py and poke.py know, and how to read their processes. Not a command by itself.

To add a game, add a GameProfile. A process name and save folder are enough for "probe.py snap" and "diff";
"block" and poke.py also need a SaveBlock, which says where the game keeps its live copy of the save file.
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import hashlib
import importlib.util
import os
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOCAL = Path(os.environ["LOCALAPPDATA"])
ROAMING = Path(os.environ["APPDATA"])


@dataclass(frozen=True)
class SaveBlock:
    """The live copy of the save file's data. Offsets are save-file offsets; RVAs are relative to the exe."""
    size: int                   # size of the save file
    studs: int                  # the stud counter (4 bytes)
    characters: int             # one byte per CHARS.TXT save index
    exe_sha256: str             # the build these addresses belong to; poke.py refuses any other
    start: int = 0x2030         # the first offset the live copy holds
    base_rva: int | None = None           # where save offset 0 would be, when that never moves
    studs_pointer_rva: int | None = None  # or a pointer to the stud counter, when it does
    block_pointer_rva: int | None = None  # or a pointer to save offset 0
    unlocked: int = 3           # the value of an unlocked character's byte


@dataclass(frozen=True)
class GameProfile:
    key: str
    title: str
    process: str
    save_dir: Path
    block: SaveBlock | None = None
    character_indices: Callable[[], list[int]] | None = None  # save indices of every character and vehicle


def steam_remote_dir(app_id: str) -> Path:
    """Steam's local copy of a game's cloud saves. Its place depends on the Steam account."""
    steam = Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")) / "Steam"
    found = sorted(steam.glob(f"userdata/*/{app_id}/remote"), key=lambda path: path.stat().st_mtime)
    return found[-1] if found else steam / "userdata" / "0" / app_id / "remote"


def load_world_module(world: str, name: str):
    """Loads a world's data module without running the world's Archipelago-only __init__."""
    spec = importlib.util.spec_from_file_location(name, ROOT / "worlds" / world / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def batman_characters() -> list[int]:
    return [entry[1] for entry in load_world_module("lego_batman", "character_data").CHARACTERS]


def tcs_characters() -> list[int]:
    return [*load_world_module("lego_star_wars_tcs", "character_data").CHARACTER_SAVE_INDICES.values(),
            *load_world_module("lego_star_wars_tcs", "vehicle_data").VEHICLE_SAVE_INDICES.values()]


def indy_characters() -> list[int]:
    return [entry[1] for entry in load_world_module("lego_indiana_jones", "character_data").CHARACTERS]


def hp_characters() -> list[int]:
    return [entry[1] for entry in load_world_module("lego_harry_potter", "character_data").CHARACTERS]


def hp2_characters() -> list[int]:
    return [entry[1] for entry in load_world_module("lego_harry_potter_2", "character_data").CHARACTERS]


def clone_wars_characters() -> list[int]:
    return [entry[1] for entry in load_world_module("lego_clone_wars", "character_data").CHARACTERS]


def pirates_characters() -> list[int]:
    return [entry[1] for entry in load_world_module("lego_pirates", "character_data").CHARACTERS]


def indy2_characters() -> list[int]:
    return [entry[1] for entry in load_world_module("lego_indiana_jones_2", "character_data").CHARACTERS]


GAMES = {game.key: game for game in (
    GameProfile(
        "batman", "LEGO Batman: The Videogame", "LEGOBatman.exe",
        LOCAL / "Warner Bros. Interactive Entertainment" / "LEGO Batman" / "Saved Games",
        SaveBlock(size=0x9E48, studs=0x9BF8, characters=0x9CEC, studs_pointer_rva=0x6B08B0,
                  exe_sha256="F9EF801CC39DF83CAC5F9C8F35B6724CD0587F8DF6754A9601BE7C35AA960716"),
        batman_characters),
    # Found by lining up two save files with the TCS client's addresses (GameStateProbe.cs): the area records,
    # stud counter, shop purchases and characters all sit at the same distance.
    GameProfile(
        "tcs", "LEGO Star Wars: The Complete Saga", "LEGOStarWarsSaga.exe",
        LOCAL / "LucasArts" / "LEGO Star Wars - The Complete Saga" / "SavedGames",
        SaveBlock(size=0x9E7C, studs=0x9C3C, characters=0x9D20, base_rva=0x4648A0,
                  exe_sha256="085688E73561C61F4619FCF1F3006C56425CA365E80EA5FC0175BAB334CEC671"),
        tcs_characters),
    # Found by searching the running game for the save file's bytes. A second copy, 0x7F80 higher, is only used
    # for saving; the game's code reads and writes this one.
    GameProfile(
        "indy", "LEGO Indiana Jones: The Original Adventures", "LEGOIndy.exe",
        LOCAL / "LucasArts" / "LEGOIndianaJones" / "SavedGames",
        SaveBlock(size=0x9FB0, studs=0x9D60, characters=0x9E4C, base_rva=0x5A3660,
                  exe_sha256="C12F7348EC63AED61F56EB15D825F15B8340500668FA8C8DCF06C2F332E5E5FD"),
        indy_characters),
    # Found by reading the running game's code. The block moves between launches. Its size is the game's own; no save
    # file has been seen yet, so whether the file has the same layout is not known.
    GameProfile(
        "hp", "LEGO Harry Potter: Years 1-4", "LEGOHarryPotter.exe",
        ROAMING / "WB Games" / "LEGO\u00ae Harry Potter\u2122" / "SavedGames",
        SaveBlock(size=0x5E130, studs=0x1A78, characters=0x6B14, studs_pointer_rva=0xB7181C, start=0, unlocked=1,
                  exe_sha256="6EE3DC4C3062972545F9FF4C3F6707E5D493A42E8E15FAF1452ABBE509854B00"),
        hp_characters),
    # Found by reading the running game's code. As with "hp", no save file has been seen yet. "characters" are the ones
    # that can be played; which ones were bought is saved apart from it.
    GameProfile(
        "cw", "LEGO Star Wars III: The Clone Wars", "LEGOCloneWars.exe",
        ROAMING / "LucasArts" / "LEGOStarWarsIII" / "SavedGames",
        SaveBlock(size=0xB5C0, studs=0x6230, characters=0xB294, block_pointer_rva=0xBBD8BC, start=0, unlocked=1,
                  exe_sha256="716F836DA4898230464E72E76F5935C738B3BD35177A91020E3B08FE3461A9E0"),
        clone_wars_characters),
    # Found in the same way as "cw", and "characters" means the same.
    GameProfile(
        "pirates", "LEGO Pirates of the Caribbean", "LEGOPirates.exe",
        ROAMING / "DisneyInteractiveStudios" / "LEGOPirates" / "SavedGames",
        SaveBlock(size=0xB140, studs=0x80A0, characters=0xADB0, block_pointer_rva=0xB7DB84, start=0, unlocked=1,
                  exe_sha256="B6847508B286E9C049675F07D5A44491ACA05842284DF17335DCAD223CB86DD0"),
        pirates_characters),
    # Found in the same way as "cw". Buying a character with the client running does not change "characters".
    GameProfile(
        "hp2", "LEGO Harry Potter: Years 5-7", "harry2.exe",
        ROAMING / "WB Games" / "LEGO Harry Potter 2" / "SavedGames",
        SaveBlock(size=0x54158, studs=0x1A70, characters=0x37E8, block_pointer_rva=0xC54554, start=0, unlocked=1,
                  exe_sha256="D933F68E1F7CF738933390AA070166123C27958656AC72D6BD03706FF47A74F0"),
        hp2_characters),
    # Found in the same way as "cw". The character bytes have a bit for each hub that sold the character, so unlocking one here
    # counts as buying it in all six, and a connected client sends those checks.
    GameProfile(
        "indy2", "LEGO Indiana Jones 2", "LEGOIndy2.exe",
        ROAMING / "LucasArts" / "LEGO\u00ae Indiana Jones\u2122 2" / "SavedGames",
        SaveBlock(size=0x813D0, studs=0x20FC8, characters=0x259B0, block_pointer_rva=0xB08080, start=0, unlocked=0x3F,
                  exe_sha256="B3D3A7871187DBB6BD5D357E93A8153585AC68FBE3A302BAE7E4CCB372D74EDE"),
        indy2_characters),
    # Found by reading the executable, which is not encrypted. The characters have no fixed indices, as the game hands them out
    # while it starts, so poke.py cannot unlock them. The saves are in Steam's cloud storage; this is Steam's local copy, for
    # whichever account used the game last.
    GameProfile(
        "movie", "The LEGO Movie Videogame", "LEGOEMMET.exe", steam_remote_dir("267530") / "SavedGames",
        SaveBlock(size=0xCE90, studs=0x7870, characters=0xC9A0, block_pointer_rva=0x16E9FE8, start=0, unlocked=1,
                  exe_sha256="A64E6D974915F511687B246DC92394603993D9F8C074710D3D9038947C85F01D")),
    # Its live progress is a list of objects instead of a copy of the save, so there is no block to edit.
    GameProfile("batman3", "LEGO Batman 3: Beyond Gotham", "LEGOBatman3.exe", steam_remote_dir("313690") / "savedgames"),
    # The first 64-bit game. Its live save block is known, but poke.py and "block" only read 32-bit pointers.
    GameProfile("undercover", "LEGO City Undercover", "LEGOLCUR_DX11.exe", steam_remote_dir("578330") / "savedgames"),
    # Found by reading the executable, which is not encrypted. As in "movie", the characters have no fixed indices.
    GameProfile(
        "lotr", "LEGO The Lord of the Rings", "LEGOLOTR.exe",
        ROAMING / "Warner Bros. Interactive Entertainment" / "LEGO The Lord of the Rings" / "SavedGames",
        SaveBlock(size=0xD3A0, studs=0xAA80, characters=0xCE6C, block_pointer_rva=0x11B86A0, start=0, unlocked=1,
                  exe_sha256="B8ADDDB3682029FE234A0D9FD91780377F475757CBC7025868C6BE393A4C7A1D")),
    # Found by reading the running game's code, and confirmed in a save file, where the block starts at 0x2038. As in "movie",
    # the characters have no fixed indices.
    GameProfile(
        "batman2", "LEGO Batman 2: DC Super Heroes", "LEGOBatman2.exe",
        ROAMING / "Warner Bros. Interactive Entertainment" / "LEGO Batman 2" / "SavedGames",
        SaveBlock(size=0xD1F8, studs=0xA948, characters=0xCD28, block_pointer_rva=0xF94764, start=0, unlocked=1,
                  exe_sha256="D4C66368751FF99D21674CBC1D2F57CBA4B68241F848932EA77543BF701B43E4")),
    # Found by reading the executable, which is not encrypted, and confirmed in save files, where the block starts at 0x2038.
    # As in "movie", the characters have no fixed indices. Windows may load this executable at any address.
    GameProfile(
        "marvel", "LEGO Marvel Super Heroes", "LEGOMARVEL.exe", steam_remote_dir("249130") / "savedgames",
        SaveBlock(size=0x14254, studs=0x44F8, characters=0x13E6C, block_pointer_rva=0x15ADD78, start=0, unlocked=1,
                  exe_sha256="08B7018182EDF6CD0AB13EC337368FEBFAF0713E3B58BF04D2C6D87626C25856")),
    # As in "batman3", its live progress is a list of objects, so there is no block to edit.
    GameProfile("jurassic", "LEGO Jurassic World", "LEGOJurassicWorld.exe", steam_remote_dir("352400") / "savedgames"),
    # The same here.
    GameProfile("avengers", "LEGO Marvel's Avengers", "LEGOMARVELAvengers.exe", steam_remote_dir("405310") / "savedgames"),
)}


def pick_game(argv: list[str], usage: str) -> tuple[GameProfile, list[str]]:
    """Splits the game's key off the arguments."""
    if not argv or argv[0] not in GAMES:
        games = "\n".join(f"    {game.key:8}{game.title}{'' if game.block else ' (snap and diff only)'}"
                          for game in GAMES.values())
        sys.exit(f"{usage}\nGames:\n{games}")
    return GAMES[argv[0]], argv[1:]


def require_block(game: GameProfile) -> SaveBlock:
    if not game.block:
        sys.exit(f"{game.title}: its live save data has not been located, so only snap, diff and list work.")
    return game.block


PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_VM_OPERATION = 0x0008
PROCESS_VM_READ = 0x0010
PROCESS_VM_WRITE = 0x0020
TH32CS_SNAPPROCESS = 0x2
TH32CS_SNAPMODULE = 0x8 | 0x10  # MODULE | MODULE32 (the games are 32-bit)


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ProcessID", wt.DWORD),
                ("th32DefaultHeapID", ctypes.c_void_p), ("th32ModuleID", wt.DWORD), ("cntThreads", wt.DWORD),
                ("th32ParentProcessID", wt.DWORD), ("pcPriClassBase", wt.LONG), ("dwFlags", wt.DWORD),
                ("szExeFile", wt.WCHAR * 260)]


class MODULEENTRY32W(ctypes.Structure):
    _fields_ = [("dwSize", wt.DWORD), ("th32ModuleID", wt.DWORD), ("th32ProcessID", wt.DWORD),
                ("GlblcntUsage", wt.DWORD), ("ProccntUsage", wt.DWORD), ("modBaseAddr", ctypes.c_void_p),
                ("modBaseSize", wt.DWORD), ("hModule", wt.HMODULE), ("szModule", wt.WCHAR * 256),
                ("szExePath", wt.WCHAR * 260)]


kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
kernel32.OpenProcess.restype = wt.HANDLE
kernel32.CloseHandle.argtypes = [wt.HANDLE]
kernel32.CreateToolhelp32Snapshot.restype = wt.HANDLE
for _name in ("Process32FirstW", "Process32NextW"):
    getattr(kernel32, _name).argtypes = [wt.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
for _name in ("Module32FirstW", "Module32NextW"):
    getattr(kernel32, _name).argtypes = [wt.HANDLE, ctypes.POINTER(MODULEENTRY32W)]
for _name in ("ReadProcessMemory", "WriteProcessMemory"):
    getattr(kernel32, _name).argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
                                         ctypes.POINTER(ctypes.c_size_t)]


def _find_entry(flags: int, pid: int, entry, first, following, field: str, name: str):
    snapshot = kernel32.CreateToolhelp32Snapshot(flags, pid)
    entry.dwSize = ctypes.sizeof(entry)
    try:
        ok = first(snapshot, ctypes.byref(entry))
        while ok:
            if getattr(entry, field).lower() == name.lower():
                return entry
            ok = following(snapshot, ctypes.byref(entry))
    finally:
        kernel32.CloseHandle(snapshot)
    return None


def find_process(game: GameProfile) -> int | None:
    entry = _find_entry(TH32CS_SNAPPROCESS, 0, PROCESSENTRY32W(), kernel32.Process32FirstW,
                        kernel32.Process32NextW, "szExeFile", game.process)
    return entry.th32ProcessID if entry else None


class GameProcess:
    """An open handle to the running game. Use it as a context manager."""

    def __init__(self, game: GameProfile, write: bool = False):
        self.game = game
        pid = find_process(game)
        if not pid:
            sys.exit(f"{game.process} is not running.")
        self.pid = pid
        module = _find_entry(TH32CS_SNAPMODULE, pid, MODULEENTRY32W(), kernel32.Module32FirstW,
                             kernel32.Module32NextW, "szModule", game.process)
        if not module:
            sys.exit(f"Could not find {game.process} in its own process; try again once it has started.")
        self.exe_base, self.exe_size, self.exe_path = module.modBaseAddr, module.modBaseSize, module.szExePath
        access = PROCESS_QUERY_INFORMATION | PROCESS_VM_READ
        if write:
            access |= PROCESS_VM_OPERATION | PROCESS_VM_WRITE
        self.handle = kernel32.OpenProcess(access, False, pid)
        if not self.handle:
            sys.exit(f"OpenProcess failed ({ctypes.get_last_error()}); run as the same user as the game.")

    def __enter__(self) -> GameProcess:
        return self

    def __exit__(self, *_exc) -> None:
        kernel32.CloseHandle(self.handle)

    def read(self, address: int, size: int) -> bytes:
        buffer, done = ctypes.create_string_buffer(size), ctypes.c_size_t()
        if not kernel32.ReadProcessMemory(self.handle, address, buffer, size, ctypes.byref(done)) or done.value != size:
            raise OSError(f"Could not read {size} bytes at 0x{address:08X}.")
        return buffer.raw

    def write(self, address: int, data: bytes) -> None:
        done = ctypes.c_size_t()
        if not kernel32.WriteProcessMemory(self.handle, address, data, len(data), ctypes.byref(done)) \
                or done.value != len(data):
            raise OSError(f"Could not write {len(data)} bytes at 0x{address:08X}.")

    def is_known_build(self) -> bool:
        return hashlib.sha256(Path(self.exe_path).read_bytes()).hexdigest().upper() == require_block(self.game).exe_sha256

    def block_address(self) -> int:
        """The memory address of save offset 0."""
        block = require_block(self.game)
        if block.base_rva is not None:
            return self.exe_base + block.base_rva
        if block.block_pointer_rva is not None:
            address = int.from_bytes(self.read(self.exe_base + block.block_pointer_rva, 4), "little")
            if not address:
                sys.exit("The game has not set up its save data yet.")
            return address
        studs = int.from_bytes(self.read(self.exe_base + block.studs_pointer_rva, 4), "little")
        if studs < 0x10000:
            sys.exit("The game has not set up its save data yet; load a save first.")
        return studs - block.studs

    def read_block(self) -> bytes:
        """The live save data, laid out like the save file. The bytes before block.start are zeros."""
        block = require_block(self.game)
        return bytes(block.start) + self.read(self.block_address() + block.start, block.size - block.start)
