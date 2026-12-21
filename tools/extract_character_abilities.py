"""Generates worlds/lego_star_wars_tcs/ability_data.py from the game's extracted CHARS folder.

Usage: python tools/extract_character_abilities.py "<game folder>/CHARS"

Save indices are positions of the active (not ;-commented) entries in CHARS/CHARS.TXT. Each entry
names a definition file <dir>/<file>.TXT. A definition may start with txt_file="<base>", inheriting
every keyword of <dir>/<base>.TXT; its own keywords are added on top. Only the header before the
first anim_start holds ability keywords.

Ability rules are deliberately conservative: a character only counts as a provider when its
keywords make the ability certain. Missing a real provider only delays logic; counting a false
one could make a location required that the player cannot reach.
"""

import importlib.util
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORLD = ROOT / "worlds" / "lego_star_wars_tcs"
OUTPUT = WORLD / "ability_data.py"

# Imperial panel access and Sith panel access have no reliable keyword, so both come from the LEGO
# Games wiki's lists for The Complete Saga (2026-12-21). The wiki's Extra-toggle characters
# (Imperial Engineer, AT-AT Driver, Scout Trooper) are not randomized items. clone_ep3_sand is
# Commander Cody (name_id 171 in STUFF/TEXT/ENGLISH.TXT). Han and Luke in stormtrooper disguise
# are not on the wiki's list, so they are left out.
IMPERIAL_PROVIDERS = {
    "clone_ep3_sand", "darthvader", "clone", "clone_ep3", "clone_ep3_pilot", "clone_ep3_swamp",
    "clone_ep3_walker", "disguisedclone", "stormtrooper", "imperialshuttlepilot", "sandtrooper",
    "beachtrooper", "deathstartrooper", "tiefighterpilot", "imperialofficer", "grandmofftarkin",
    "snowtrooper", "imperialguard", "theemperor",
}
SITH_PROVIDERS = {"darthvader", "darthmaul", "countdooku", "theemperor"}


def load_module(name: str):
    spec = importlib.util.spec_from_file_location(name, WORLD / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_save_table(chars: pathlib.Path) -> list[tuple[str, str]]:
    table, entry, commented = [], None, False
    for raw in (chars / "CHARS.TXT").read_text(encoding="latin-1").splitlines():
        line = raw.strip()
        if "char_start" in line:
            entry, commented = {}, line.startswith(";")
        elif "char_end" in line:
            if entry is not None and not commented:
                table.append((entry["dir"], entry["file"]))
            entry = None
        elif entry is not None:
            match = re.match(r';?\s*(dir|file)\s+"([^"]+)"', line)
            if match:
                entry[match.group(1)] = match.group(2)
    return table


def definition_path(chars: pathlib.Path, directory: str, name: str) -> pathlib.Path:
    for path in (chars / directory.upper()).glob("*.TXT"):
        if path.stem.lower() == name.lower():
            return path
    raise FileNotFoundError(f"No definition for {directory}/{name}")


def read_definition(path: pathlib.Path, seen: tuple[str, ...] = ()) -> tuple[set[str], dict[str, str]]:
    keywords, values, base = set(), {}, None
    for raw in path.read_text(encoding="latin-1").splitlines():
        line = re.sub(r"//.*", "", raw).strip()
        if line.startswith("anim_start"):
            break
        if re.fullmatch(r"[a-z_0-9]+", line):
            keywords.add(line)
        match = re.fullmatch(r'([a-z_0-9]+)\s*=\s*"?([^"]*)"?', line)
        if match:
            if match.group(1) == "txt_file":
                base = match.group(2)
            else:
                values[match.group(1)] = match.group(2)
    if base and base.lower() not in seen:
        base_keywords, base_values = read_definition(
            definition_path(path.parent.parent, path.parent.name, base), seen + (path.stem.lower(),))
        keywords |= base_keywords
        values = {**base_values, **values}
    return keywords, values


def character_abilities(item_id: str, keywords: set[str], values: dict[str, str]) -> set[str]:
    abilities = set()
    if "jedi" in keywords and "no_force" not in keywords:
        abilities.add("jedi")
    if item_id in SITH_PROVIDERS:
        abilities.add("sith")
    if "zipup" in keywords:
        abilities.add("grapple")
    for keyword in ("astromech", "protocol", "bounty_hunter", "high_jump"):
        if keyword in keywords:
            abilities.add(keyword)
    if "crawl_speed" in values:
        abilities.add("short")
    if keywords & {"jetpack", "hover_wings"} or "hover_time" in values:
        abilities.add("hover")
    if item_id in IMPERIAL_PROVIDERS:
        abilities.add("imperial")
    return abilities


def vehicle_abilities(keywords: set[str], values: dict[str, str]) -> set[str]:
    abilities = set()
    if "can_drag_bombs" in keywords:
        abilities.add("tow")
    if values.get("variant") == "tie":
        abilities.add("tie")
    return abilities


def main() -> None:
    chars = pathlib.Path(sys.argv[1])
    table = read_save_table(chars)
    characters = load_module("character_data").CHARACTER_SAVE_INDICES
    vehicles = load_module("vehicle_data").VEHICLE_SAVE_INDICES
    missing = (IMPERIAL_PROVIDERS | SITH_PROVIDERS) - characters.keys()
    if missing:
        sys.exit(f"Unknown character ids in provider lists: {sorted(missing)}")
    result: dict[str, list[str]] = {}
    for item_id, index in {**characters, **vehicles}.items():
        directory, name = table[index]
        keywords, values = read_definition(definition_path(chars, directory, name))
        abilities = (vehicle_abilities(keywords, values) if item_id in vehicles
                     else character_abilities(item_id, keywords, values))
        result[item_id] = sorted(abilities)

    lines = [
        '"""Abilities of each randomized character and vehicle.',
        "",
        "Generated by tools/extract_character_abilities.py from the game's CHARS definitions; regenerate",
        "rather than editing by hand. Characters and vehicles without a listed ability are omitted.",
        '"""',
        "",
        "ITEM_ABILITIES = {",
    ]
    lines += [f"    {item_id!r}: {tuple(abilities)!r}," for item_id, abilities in result.items() if abilities]
    lines.append("}")
    OUTPUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {sum(1 for a in result.values() if a)} entries to {OUTPUT}")


if __name__ == "__main__":
    main()
