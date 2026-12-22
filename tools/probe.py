"""Snapshot and compare a LEGO game's save files and process memory, to find where progress is stored.

Read-only: it copies the save files and reads the running game's memory; it never writes to either.

    python tools/probe.py GAME snap NAME          save files + game memory (if running) as snapshot NAME
    python tools/probe.py GAME snap NAME --save   save files only
    python tools/probe.py GAME diff A B           what changed between snapshots A and B
    python tools/probe.py GAME diff A B C ...     bytes that changed at every step A->B->C..., and nowhere else
    python tools/probe.py GAME block NAME         only the live save data (fast; see below)
    python tools/probe.py GAME check              compare the live save data with the newest save file
    python tools/probe.py GAME list

The games keep their save file's data in memory as a live copy with the same layout. "block" snapshots read
just that copy, and diffs report changes as save-file offsets. Where it is for each game is in lego_games.py.
Run "check" right after the game saves: a correct location gives few or no differences.

Snapshots go to build-output/GAME-probe (git-ignored). Memory diffs report addresses as module-relative
("exe+0x...") when they fall inside the game's exe, since heap addresses change between launches but the exe's
static data does not.
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import json
import shutil
import sys
from pathlib import Path

import numpy as np

from lego_games import ROOT, GameProcess, GameProfile, find_process, kernel32, pick_game, require_block

MAX_REPORTED_RUNS = 200
MEM_COMMIT = 0x1000
PAGE_GUARD = 0x100
WRITABLE = {0x04, 0x08, 0x40, 0x80}  # READWRITE, WRITECOPY, EXECUTE_READWRITE, EXECUTE_WRITECOPY


class MEMORY_BASIC_INFORMATION(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_void_p), ("AllocationBase", ctypes.c_void_p),
                ("AllocationProtect", wt.DWORD), ("PartitionId", wt.WORD), ("RegionSize", ctypes.c_size_t),
                ("State", wt.DWORD), ("Protect", wt.DWORD), ("Type", wt.DWORD)]


kernel32.VirtualQueryEx.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.POINTER(MEMORY_BASIC_INFORMATION), ctypes.c_size_t]
kernel32.VirtualQueryEx.restype = ctypes.c_size_t


def probe_dir(game: GameProfile) -> Path:
    return ROOT / "build-output" / f"{game.key}-probe"


def new_snapshot(game: GameProfile, name: str) -> Path:
    target = probe_dir(game) / name
    if target.exists():
        sys.exit(f"Snapshot '{name}' already exists in {probe_dir(game)}.")
    return target


def save_files(game: GameProfile) -> list[Path]:
    return sorted(path for path in game.save_dir.glob("SaveGame*") if path.is_file())


def dump_memory(process: GameProcess, target: Path) -> dict:
    regions = []
    address, info = 0, MEMORY_BASIC_INFORMATION()
    with open(target / "memory.bin", "wb") as out:
        while address < 0x1_0000_0000 and \
                kernel32.VirtualQueryEx(process.handle, address, ctypes.byref(info), ctypes.sizeof(info)):
            base, size = info.BaseAddress or 0, info.RegionSize
            if info.State == MEM_COMMIT and info.Protect in WRITABLE and not info.Protect & PAGE_GUARD:
                try:
                    out.write(process.read(base, size))
                    regions.append([base, size])
                except OSError:
                    pass  # The region went away or cannot be read.
            address = base + size
    return {"pid": process.pid, "exe_base": process.exe_base, "exe_size": process.exe_size, "regions": regions}


def cmd_block(game: GameProfile, name: str) -> None:
    layout = require_block(game)
    target = new_snapshot(game, name)
    with GameProcess(game) as process:
        block, pid = process.read_block(), process.pid
    target.mkdir(parents=True)
    (target / "LiveBlock.bin").write_bytes(block)
    (target / "meta.json").write_text(json.dumps({"saves": ["LiveBlock.bin"], "pid": pid}))
    studs = int.from_bytes(block[layout.studs:layout.studs + 4], "little")
    print(f"Block snapshot '{name}': studs {studs}.")


def cmd_check(game: GameProfile) -> None:
    layout = require_block(game)
    saves = save_files(game)
    if not saves:
        sys.exit(f"No save files in {game.save_dir}.")
    newest = max(saves, key=lambda path: path.stat().st_mtime)
    saved = np.frombuffer(newest.read_bytes(), dtype=np.uint8)
    if saved.size != layout.size:
        sys.exit(f"{newest.name} is {saved.size} bytes, not the expected {layout.size}.")
    with GameProcess(game) as process:
        if not process.is_known_build():
            print("Warning: this is not the game build these addresses belong to.")
        live = np.frombuffer(process.read_block(), dtype=np.uint8)
    different = np.nonzero(saved[layout.start:] != live[layout.start:])[0] + layout.start
    print(f"{newest.name}: {different.size} of {layout.size - layout.start} bytes differ from the live save data.")
    for start, length in runs(different)[:20]:
        shown = min(length, 16)
        print(f"  0x{start:05X} (+{length}): {describe_run([saved, live], start, shown)}")


def cmd_snap(game: GameProfile, name: str, save_only: bool) -> None:
    target = new_snapshot(game, name)
    target.mkdir(parents=True)
    saves = save_files(game)
    for save in saves:
        shutil.copy2(save, target / save.name)
    meta: dict = {"saves": [save.name for save in saves]}
    if not save_only and find_process(game):
        with GameProcess(game) as process:
            meta["memory"] = dump_memory(process, target)
        size = sum(size for _, size in meta["memory"]["regions"])
        print(f"Memory: {len(meta['memory']['regions'])} regions, {size / 2**20:.0f} MiB (pid {meta['memory']['pid']}).")
    elif not save_only:
        print(f"{game.process} is not running; saved the save files only.")
    (target / "meta.json").write_text(json.dumps(meta))
    print(f"Snapshot '{name}': {len(saves)} save file(s) -> {target}")


def load(game: GameProfile, name: str) -> tuple[dict, Path]:
    target = probe_dir(game) / name
    if not (target / "meta.json").exists():
        sys.exit(f"No snapshot '{name}' in {probe_dir(game)}.")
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


def cmd_diff(game: GameProfile, names: list[str]) -> None:
    snapshots = [load(game, name) for name in names]
    diff_saves(snapshots)
    diff_memory(snapshots)


def main(argv: list[str]) -> None:
    game, args = pick_game(argv, __doc__)
    if len(args) >= 2 and args[0] == "snap":
        cmd_snap(game, args[1], "--save" in args)
    elif len(args) >= 3 and args[0] == "diff":
        cmd_diff(game, args[1:])
    elif len(args) == 2 and args[0] == "block":
        cmd_block(game, args[1])
    elif args == ["check"]:
        cmd_check(game)
    elif args == ["list"]:
        for path in sorted(probe_dir(game).glob("*/meta.json")):
            print(path.parent.name)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
