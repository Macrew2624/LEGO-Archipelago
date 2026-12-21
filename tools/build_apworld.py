"""Packs a world folder under worlds/ into an .apworld.

Usage: python tools/build_apworld.py [--world <name>] [--install <Archipelago custom_worlds folder>]

--world defaults to lego_star_wars_tcs. Writes build-output/<name>.apworld. Only the world's own files go in: its Python
modules, archipelago.json and docs/. Local generation folders and bytecode are left out.
With --install, the result is also copied into the given custom_worlds folder.
"""

import argparse
import pathlib
import shutil
import sys
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_WORLD = "lego_star_wars_tcs"


def world_files(world: pathlib.Path) -> list[pathlib.Path]:
    files = sorted(world.glob("*.py"))
    files.append(world / "archipelago.json")
    files += sorted(path for path in (world / "docs").rglob("*") if path.is_file())
    missing = [path for path in files if not path.is_file()]
    if missing or not (world / "__init__.py").is_file():
        sys.exit(f"Missing world files: {missing or ['__init__.py']}")
    return files


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--world", default=DEFAULT_WORLD, help="folder name under worlds/ (default: %(default)s)")
    parser.add_argument("--install", type=pathlib.Path, help="custom_worlds folder to copy the .apworld into")
    args = parser.parse_args()

    world = ROOT / "worlds" / args.world
    if not world.is_dir():
        sys.exit(f"No world folder: {world}")
    output = ROOT / "build-output" / f"{args.world}.apworld"
    output.parent.mkdir(exist_ok=True)
    files = world_files(world)
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path, pathlib.PurePosixPath(args.world, *path.relative_to(world).parts))
    print(f"Wrote {output} ({len(files)} files)")

    if args.install:
        if not args.install.is_dir():
            sys.exit(f"Not a folder: {args.install}")
        target = args.install / output.name
        shutil.copyfile(output, target)
        print(f"Installed to {target}")


if __name__ == "__main__":
    main()
