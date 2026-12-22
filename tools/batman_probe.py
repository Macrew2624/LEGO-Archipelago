"""Snapshot and compare LEGO Batman save files and process memory, to find where progress is stored.

Read-only: it copies the save files and reads the running game's memory; it never writes to either.

    python tools/batman_probe.py snap NAME          save file + game memory (if running) as snapshot NAME
    python tools/batman_probe.py snap NAME --save   save file only
    python tools/batman_probe.py diff A B           what changed between snapshots A and B
    python tools/batman_probe.py diff A B C ...     bytes that changed at every step A->B->C..., and nowhere else
    python tools/batman_probe.py block NAME         only the live save block (fast; see below)
    python tools/batman_probe.py list

The game keeps its save file's progress data in memory as an exact, live copy: save offsets 0x2030 to the
end match memory starting at [exe+0x6B08B0] - 0x9BF8 (that pointer leads to the stud counter, save offset
0x9BF8). "block" snapshots read just that copy, and diffs report changes as save-file offsets.

Snapshots go to build-output/batman-probe (git-ignored; override with BATMAN_PROBE_DIR). Memory
diffs report addresses as module-relative ("exe+0x...") when they fall inside LEGOBatman.exe, since heap
addresses change between launches but the exe's static data does not.
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import json
import os
import shutil
import sys
from pathlib import Path

import numpy as np

SAVE_DIR = Path(os.environ["LOCALAPPDATA"]) / "Warner Bros. Interactive Entertainment" / "LEGO Batman" / "Saved Games"
PROBE_DIR = Path(os.environ.get("BATMAN_PROBE_DIR", Path(__file__).resolve().parent.parent / "build-output" / "batman-probe"))
PROCESS_NAME = "legobatman.exe"
MAX_REPORTED_RUNS = 200
STUD_POINTER_RVA = 0x6B08B0   # exe-relative address of a pointer to the stud counter
STUD_SAVE_OFFSET = 0x9BF8     # the stud counter's offset in the save file
SAVE_SIZE = 0x9E48
BLOCK_START = 0x2030          # the first save offset the live copy holds; earlier bytes are left as zeros

PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_VM_READ = 0x0010
MEM_COMMIT = 0x1000
PAGE_GUARD = 0x100
WRITABLE = {0x04, 0x08, 0x40, 0x80}  # READWRITE, WRITECOPY, EXECUTE_READWRITE, EXECUTE_WRITECOPY
TH32CS_SNAPPROCESS = 0x2
TH32CS_SNAPMODULE = 0x8 | 0x10  # MODULE | MODULE32 (the game is 32-bit)


class MEMORY_BASIC_INFORMATION(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_void_p), ("AllocationBase", ctypes.c_void_p),
                ("AllocationProtect", wt.DWORD), ("PartitionId", wt.WORD), ("RegionSize", ctypes.c_size_t),
                ("State", wt.DWORD), ("Protect", wt.DWORD), ("Type", wt.DWORD)]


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
kernel32.CreateToolhelp32Snapshot.restype = wt.HANDLE
kernel32.VirtualQueryEx.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.POINTER(MEMORY_BASIC_INFORMATION), ctypes.c_size_t]
kernel32.VirtualQueryEx.restype = ctypes.c_size_t
kernel32.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
                                       ctypes.POINTER(ctypes.c_size_t)]


def find_process() -> int | None:
    snapshot = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    entry = PROCESSENTRY32W()
    entry.dwSize = ctypes.sizeof(entry)
    try:
        ok = kernel32.Process32FirstW(snapshot, ctypes.byref(entry))
        while ok:
            if entry.szExeFile.lower() == PROCESS_NAME:
                return entry.th32ProcessID
            ok = kernel32.Process32NextW(snapshot, ctypes.byref(entry))
    finally:
        kernel32.CloseHandle(snapshot)
    return None


def find_exe_module(pid: int) -> tuple[int, int]:
    snapshot = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPMODULE, pid)
    entry = MODULEENTRY32W()
    entry.dwSize = ctypes.sizeof(entry)
    try:
        ok = kernel32.Module32FirstW(snapshot, ctypes.byref(entry))
        while ok:
            if entry.szModule.lower() == PROCESS_NAME:
                return entry.modBaseAddr, entry.modBaseSize
            ok = kernel32.Module32NextW(snapshot, ctypes.byref(entry))
    finally:
        kernel32.CloseHandle(snapshot)
    return 0x400000, 0


def dump_memory(pid: int, target: Path) -> dict:
    handle = kernel32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
    if not handle:
        raise OSError(f"OpenProcess failed ({ctypes.get_last_error()}); try running as the same user as the game.")
    regions = []
    try:
        address, info = 0, MEMORY_BASIC_INFORMATION()
        with open(target / "memory.bin", "wb") as out:
            while address < 0x1_0000_0000 and kernel32.VirtualQueryEx(handle, address, ctypes.byref(info), ctypes.sizeof(info)):
                base, size = info.BaseAddress or 0, info.RegionSize
                if info.State == MEM_COMMIT and info.Protect in WRITABLE and not info.Protect & PAGE_GUARD:
                    buffer = ctypes.create_string_buffer(size)
                    read = ctypes.c_size_t()
                    if kernel32.ReadProcessMemory(handle, base, buffer, size, ctypes.byref(read)) and read.value == size:
                        out.write(buffer.raw)
                        regions.append([base, size])
                address = base + size
    finally:
        kernel32.CloseHandle(handle)
    exe_base, exe_size = find_exe_module(pid)
    return {"pid": pid, "exe_base": exe_base, "exe_size": exe_size, "regions": regions}


def read_live_block(pid: int) -> bytes:
    handle = kernel32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
    if not handle:
        raise OSError(f"OpenProcess failed ({ctypes.get_last_error()}).")
    try:
        def read(address: int, size: int) -> bytes:
            buffer, done = ctypes.create_string_buffer(size), ctypes.c_size_t()
            if not kernel32.ReadProcessMemory(handle, address, buffer, size, ctypes.byref(done)) or done.value != size:
                raise OSError(f"Could not read {size} bytes at 0x{address:08X}.")
            return buffer.raw
        exe_base, _size = find_exe_module(pid)
        studs = int.from_bytes(read(exe_base + STUD_POINTER_RVA, 4), "little")
        return bytes(BLOCK_START) + read(studs - STUD_SAVE_OFFSET + BLOCK_START, SAVE_SIZE - BLOCK_START)
    finally:
        kernel32.CloseHandle(handle)


def cmd_block(name: str) -> None:
    target = PROBE_DIR / name
    if target.exists():
        sys.exit(f"Snapshot '{name}' already exists in {PROBE_DIR}.")
    pid = find_process()
    if not pid:
        sys.exit("LEGOBatman.exe is not running.")
    block = read_live_block(pid)
    target.mkdir(parents=True)
    (target / "LiveBlock.bin").write_bytes(block)
    (target / "meta.json").write_text(json.dumps({"saves": ["LiveBlock.bin"], "pid": pid}))
    studs = int.from_bytes(block[STUD_SAVE_OFFSET:STUD_SAVE_OFFSET + 4], "little")
    print(f"Block snapshot '{name}': studs {studs}.")


def cmd_snap(name: str, save_only: bool) -> None:
    target = PROBE_DIR / name
    if target.exists():
        sys.exit(f"Snapshot '{name}' already exists in {PROBE_DIR}.")
    target.mkdir(parents=True)
    saves = sorted(SAVE_DIR.glob("SaveGame*")) if SAVE_DIR.exists() else []
    for save in saves:
        shutil.copy2(save, target / save.name)
    meta: dict = {"saves": [save.name for save in saves]}
    pid = None if save_only else find_process()
    if pid:
        meta["memory"] = dump_memory(pid, target)
        size = sum(size for _, size in meta["memory"]["regions"])
        print(f"Memory: {len(meta['memory']['regions'])} regions, {size / 2**20:.0f} MiB (pid {pid}).")
    elif not save_only:
        print("LEGOBatman.exe is not running; saved the save files only.")
    (target / "meta.json").write_text(json.dumps(meta))
    print(f"Snapshot '{name}': {len(saves)} save file(s) -> {target}")


def load(name: str) -> tuple[dict, Path]:
    target = PROBE_DIR / name
    if not (target / "meta.json").exists():
        sys.exit(f"No snapshot '{name}' in {PROBE_DIR}.")
    return json.loads((target / "meta.json").read_text()), target


def runs(indices: np.ndarray) -> list[tuple[int, int]]:
    """Groups sorted byte offsets into (start, length) runs, joining gaps of up to 3 bytes."""
    if indices.size == 0:
        return []
    breaks = np.where(np.diff(indices) > 4)[0]
    starts = np.concatenate(([0], breaks + 1))
    ends = np.concatenate((breaks, [indices.size - 1]))
    return [(int(indices[s]), int(indices[e] - indices[s] + 1)) for s, e in zip(starts, ends)]


def describe_run(arrays: list[np.ndarray], start: int, length: int) -> str:
    return "  ".join(bytes(array[start:start + length]).hex(" ") for array in arrays)


def diff_saves(snapshots: list[tuple[dict, Path]]) -> None:
    names = set(snapshots[0][0]["saves"])
    for meta, _ in snapshots[1:]:
        names &= set(meta["saves"])
    for save in sorted(names):
        arrays = [np.fromfile(path / save, dtype=np.uint8) for _, path in snapshots]
        if len({array.size for array in arrays}) != 1:
            print(f"{save}: sizes differ {[array.size for array in arrays]}")
            continue
        changed = changed_every_step(arrays)
        print(f"{save}: {changed.size} byte(s) changed at every step")
        for start, length in runs(changed)[:MAX_REPORTED_RUNS]:
            print(f"  0x{start:05X} (+{length}): {describe_run(arrays, start, length)}")


def changed_every_step(arrays: list[np.ndarray]) -> np.ndarray:
    mask = np.ones(arrays[0].size, dtype=bool)
    for before, after in zip(arrays, arrays[1:]):
        mask &= before != after
    return np.nonzero(mask)[0]


def memory_view(meta: dict, path: Path) -> tuple[np.ndarray, dict[int, int]]:
    data = np.fromfile(path / "memory.bin", dtype=np.uint8)
    offsets, offset = {}, 0
    for base, size in meta["memory"]["regions"]:
        offsets[base] = offset
        offset += size
    return data, offsets


def diff_memory(snapshots: list[tuple[dict, Path]]) -> None:
    if any("memory" not in meta for meta, _ in snapshots):
        if any("memory" in meta for meta, _ in snapshots):
            print("Memory: not every snapshot has a memory dump.")
        return
    if len({meta["memory"]["pid"] for meta, _ in snapshots}) != 1:
        print("Memory: snapshots come from different game launches; heap addresses will not line up.")
    views = [memory_view(meta, path) for meta, path in snapshots]
    common = set(views[0][1])
    sizes = {base: size for base, size in snapshots[0][0]["memory"]["regions"]}
    for meta, _ in snapshots[1:]:
        common &= {base for base, size in meta["memory"]["regions"] if sizes.get(base) == size}
    exe_base = snapshots[0][0]["memory"]["exe_base"]
    exe_end = exe_base + snapshots[0][0]["memory"]["exe_size"]
    reported, total = 0, 0
    for base in sorted(common):
        arrays = [data[offsets[base]:offsets[base] + sizes[base]] for data, offsets in views]
        changed = changed_every_step(arrays)
        total += changed.size
        for start, length in runs(changed):
            if reported >= MAX_REPORTED_RUNS:
                continue
            address = base + start
            label = f"exe+0x{address - exe_base:06X}" if exe_base <= address < exe_end else f"0x{address:08X}"
            if length <= 16:
                print(f"  {label} (+{length}): {describe_run(arrays, start, length)}")
            else:
                print(f"  {label} (+{length})")
            reported += 1
    print(f"Memory: {total} byte(s) changed at every step in {len(common)} common regions.")


def cmd_diff(names: list[str]) -> None:
    snapshots = [load(name) for name in names]
    diff_saves(snapshots)
    diff_memory(snapshots)


def main(argv: list[str]) -> None:
    if len(argv) >= 2 and argv[0] == "snap":
        cmd_snap(argv[1], "--save" in argv)
    elif len(argv) >= 3 and argv[0] == "diff":
        cmd_diff(argv[1:])
    elif len(argv) >= 2 and argv[0] == "block":
        cmd_block(argv[1])
    elif argv[:1] == ["list"]:
        for path in sorted(PROBE_DIR.glob("*/meta.json")):
            print(path.parent.name)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
