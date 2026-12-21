"""Packs worlds/lego_star_wars_tcs into an .apworld.

Usage: python tools/build_apworld.py [--install <Archipelago custom_worlds folder>]

Writes build-output/lego_star_wars_tcs.apworld. Only the world's own files go in: its Python
modules, archipelago.json and docs/. Local generation folders and bytecode are left out.
With --install, the result is also copied into the given custom_worlds folder.
"""

import argparse
import pathlib
import shutil
import sys
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORLD_NAME = "lego_star_wars_tcs"
WORLD = ROOT / "worlds" / WORLD_NAME
OUTPUT = ROOT / "build-output" / f"{WORLD_NAME}.apworld"


def world_files() -> list[pathlib.Path]:
    files = sorted(WORLD.glob("*.py"))
    files.append(WORLD / "archipelago.json")
    files += sorted(path for path in (WORLD / "docs").rglob("*") if path.is_file())
    missing = [path for path in files if not path.is_file()]
    if missing or not (WORLD / "__init__.py").is_file():
        sys.exit(f"Missing world files: {missing or ['__init__.py']}")
    return files


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--install", type=pathlib.Path, help="custom_worlds folder to copy the .apworld into")
    args = parser.parse_args()

    OUTPUT.parent.mkdir(exist_ok=True)
    files = world_files()
    with zipfile.ZipFile(OUTPUT, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path, pathlib.PurePosixPath(WORLD_NAME, *path.relative_to(WORLD).parts))
    print(f"Wrote {OUTPUT} ({len(files)} files)")

    if args.install:
        if not args.install.is_dir():
            sys.exit(f"Not a folder: {args.install}")
        target = args.install / OUTPUT.name
        shutil.copyfile(OUTPUT, target)
        print(f"Installed to {target}")


if __name__ == "__main__":
    main()
