"""Generates the LEGO Batman world's data modules from the game's extracted files.

Usage: python tools/extract_batman_data.py "<game folder>"

The game folder must hold the extracted .DAT contents (LEVELS/, CHARS/, STUFF/) next to LEGOBatman.exe.
Writes worlds/lego_batman/level_data.py, character_data.py, extra_data.py, hint_data.py and
suit_data.py.

Sources:
- LEVELS/EPISODES.TXT: the three hero and three villain chapters and their five levels each.
- LEVELS/AREAS.TXT: every area in save order (the area index is the position of its area_start), with
  its English name (name_id), vehicle type, Red Brick extra and super-bonus flag.
- LEVELS/<dir>/<file>.TXT: the characters each level gives the player in Story ("character ... player").
- STUFF/GAME.TXT: supercounter 0 lists one pickup per non-vehicle level. CHARS/COLLECTION.TXT unlocks Hush
  with supercounter_complete 0, which is taken to be the Citizens in Peril (one per level).
- CHARS/CHARS.TXT: character save indices (positions of the active char_start entries).
- CHARS/COLLECTION.TXT: which characters and vehicles are collectable, and how each one unlocks.
- CHARS/<dir>/<file>.TXT: name_id and ability keywords (header before the first anim_start; txt_file="x"
  inherits x's keywords).
- LEVELS/<dir>/<sublevel>/<sublevel>.GIZ: the Suit Swappers ("Signal" gizmos) and the suit each one gives.
- STUFF/TEXT/ENGLISH.TXT: English names by text id.
- LEGOBatman.exe: the Extras table (16-byte records: name pointer, state pointer, flags, extra). A Red
  Brick's extra is named in AREAS.TXT by its id; its position in this table is its Extra index.
"""

import pathlib
import re
import unicodedata
import struct
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORLD = ROOT / "worlds" / "lego_batman"

# Ability keywords from character headers that can gate a puzzle. Logic is conservative: a Free Play
# location needs one unlocked provider of every ability here, because per-collectible ability data does not
# exist. Batman and Robin are always available and are not items, so their own keywords (zipup,
# got_batarang, wall_jump...) need no provider and are left out.
CHARACTER_ABILITIES = (
    "super_strength", "high_jump", "glide_anytime", "can_electrocute", "mind_control", "swimmer",
    "has_whip", "techno", "sonar", "can_zap", "choke", "hazard_protection",
    "security_access LoveHearts",
    "transformatron Transform_Plant", "transformatron Transform_Freeze",
)
VEHICLE_ABILITIES = (
    "can_use_cable", "get_torpedos", "diver", "helicopter", "can_flatten", "freeze_flash", "can_deflect_bolts",
)
VALUE_KEYWORDS = {"security_access", "transformatron"}
# Riddler, Scarecrow and Mad Hatter carry security_access "NoDoor", which reads as "opens no door", so it is
# not treated as an ability.

# Batman's and Robin's special suits: STUFF/TEXT/ENGLISH.TXT text ids 331-334 and 336-339 (330 Batsuit and
# 335 Robin Suit are the default suits, worn from the start).
SUIT_TEXT_IDS = {"batman": (331, 332, 333, 334), "robin": (336, 337, 338, 339)}
# The suit code in a Suit Swapper record to the suit's text id. Glide, Demolition, Technology and Magnet match
# the owner's saves after Hero 1-1 and 1-2. Swapper names give Heat Protection (signal_HEAT) and Attract
# (R_ATTRACTSIG); SEWERS_A's script gives Water (LOC_ROB_WETSUIT); Sonic is the one left over.
SWAPPER_SUITS = {"bi": 331, "ba": 332, "bc": 333, "bh": 334, "rw": 336, "rt": 337, "rm": 338, "rd": 339}

# Red Brick extra ids (AREAS.TXT redbrick_extra, which is also the exe table's name) to English names.
# STUFF/TEXT/ENGLISH.TXT lists the names (600-625 Extras, 640-656 Suit Upgrades) without the ids, so the
# pairs are matched by meaning here. Area Effect (sonar360), Sonic Pain (sonardisable), Faster Pieces
# (attractospeed), Fast Walk (magnetmove), Piece Detector (sharddetector) and Slam (glideslam) are the
# least certain pairs; check them against the in-game Extras menu.
EXTRA_NAMES = {
    "fastgrapple": "Fast Grapple", "fastbatarangs": "Fast Batarangs",
    "morebatarangtargets": "More Batarang Targets", "flamingbatarangs": "Flaming Batarang",
    "glideslam": "Slam", "moredetonators": "More Detonators", "armourplating": "Armour Plating",
    "sonardisable": "Sonic Pain", "sonar360": "Area Effect", "sonarbats": "Bats",
    "freezingbatarangs": "Freeze Batarang", "technodecoy": "Decoy", "magnetmove": "Fast Walk",
    "attractospeed": "Faster Pieces", "sharddetector": "Piece Detector",
    "scorex2": "Score x2", "scorex4": "Score x4", "scorex6": "Score x6", "scorex8": "Score x8",
    "scorex10": "Score x10", "coinmagnet": "Stud Magnet", "characterstuds": "Character Studs",
    "minikitdetector": "Minikit Detector", "powerbrickdetector": "Power Brick Detector",
    "alwaysscoremultiply": "Always Score Multiply", "fastbuild": "Fast Build",
    "immunetofreeze": "Immune To Freeze", "regenerate": "Regenerate Hearts", "extrahearts": "Extra Hearts",
    "invincibility": "Invincibility",
}
# The Extras the shop sells without a Red Brick (texts 601-604 and 621).
SHOP_EXTRA_NAMES = {"silhouettes": "Silhouettes", "beepbeep": "Beep Beep", "icerink": "Ice Rink",
                    "disguises": "Disguise", "extratoggle": "Extra Toggle"}


def strip_comment(line: str) -> str:
    return re.split(r";|//", line, maxsplit=1)[0].strip()


def read_text(game: pathlib.Path) -> dict[int, str]:
    text = {}
    for raw in (game / "STUFF" / "TEXT" / "ENGLISH.TXT").read_text(encoding="utf-8-sig").splitlines():
        match = re.match(r'(\d+)\s+"([^"]*)"?', raw.strip())
        if match:
            # ASCII names are easier to type in hints and YAML: "Rā’s al Ghūl" becomes "Ra's al Ghul".
            name = unicodedata.normalize("NFKD", match.group(2).strip().replace("\u2019", "'"))
            text[int(match.group(1))] = name.encode("ascii", "ignore").decode()
    return text


def read_blocks(path: pathlib.Path, start: str, end: str, encoding: str = "latin-1") -> list[list[str]]:
    """Returns the active (not commented-out) blocks of a TXT file as lists of comment-free lines."""
    blocks, block = [], None
    for raw in path.read_text(encoding=encoding).splitlines():
        line = strip_comment(raw)
        if line == start:
            block = []
        elif line == end:
            if block is not None:
                blocks.append(block)
            block = None
        elif block is not None and line:
            block.append(line)
    return blocks


def quoted(lines: list[str], key: str) -> list[str]:
    return [m.group(1) for line in lines if (m := re.match(rf'{key}\s+"([^"]*)"', line, re.I))]


def number(lines: list[str], key: str) -> int | None:
    for line in lines:
        match = re.match(rf'{key}[\s=]+(\d+)', line, re.I)
        if match:
            return int(match.group(1))
    return None


def read_areas(game: pathlib.Path, text: dict[int, str]) -> list[dict]:
    areas = []
    for index, lines in enumerate(read_blocks(game / "LEVELS" / "AREAS.TXT", "area_start", "area_end")):
        flags = {line.split()[0].lower() for line in lines}
        vehicle = next((kind for kind in ("driving", "floating", "flying") if f"{kind}_vehicle_area" in flags), None)
        name_id = number(lines, "name_id")
        areas.append({
            "index": index, "dir": quoted(lines, "dir")[0], "file": quoted(lines, "file")[0],
            "name": text.get(name_id) if name_id else None, "vehicle": vehicle,
            "sublevels": quoted(lines, "level"),
            "red_brick_extra": (quoted(lines, "redbrick_extra") or [None])[0],
            "super_bonus": "super_bonus_area" in flags,
        })
    return areas


def read_story_players(game: pathlib.Path, area: dict) -> list[str]:
    path = game / "LEVELS" / area["dir"].replace("\\", "/") / f"{area['file']}.TXT"
    players = []
    for raw in path.read_text(encoding="latin-1").splitlines():
        match = re.match(r'character\s+"([^"]+)"\s+player\b', strip_comment(raw), re.I)
        if match:
            players.append(match.group(1).lower())
    return players


def read_swapper_suits(game: pathlib.Path, area: dict) -> set[int]:
    """Returns the text ids of the suits that the level's Suit Swappers give."""
    header = b"\x06\0\0\0Signal"
    suits = set()
    for sublevel in area["sublevels"]:
        path = game / "LEVELS" / area["dir"].replace("\\", "/") / sublevel / f"{sublevel}.GIZ"
        if not path.is_file():  # Status screens have none.
            continue
        data = path.read_bytes()
        assert data.count(header) == 1, path
        start = data.index(header) + len(header)
        size, version, count = struct.unpack_from("<3I", data, start)
        assert version == 7, (path, version)
        # Record: name (16), position (12), suit code (2), angle (2), flags (2), position (12), a zero byte,
        # then a counted list of length-prefixed names.
        offset, end = start + 12, start + 4 + size
        for _ in range(count):
            suits.add(SWAPPER_SUITS[data[offset + 28:offset + 30].decode("latin-1")])
            offset += 47
            name_count = data[offset]
            offset += 1
            for _name in range(name_count):
                offset += 1 + data[offset]
        assert offset == end, path
    return suits


def read_citizen_areas(game: pathlib.Path) -> list[str]:
    blocks = read_blocks(game / "STUFF" / "GAME.TXT", "supercounter_start", "supercounter_end")
    return [m.group(1).lower() for line in blocks[0] if (m := re.search(r'in_area\s+"([^"]+)"', line, re.I))]


def read_char_table(game: pathlib.Path) -> list[tuple[str, str]]:
    return [(quoted(lines, "dir")[0], quoted(lines, "file")[0])
            for lines in read_blocks(game / "CHARS" / "CHARS.TXT", "char_start", "char_end")]


def find_char_file(game: pathlib.Path, directory: str, name: str) -> pathlib.Path:
    folder = game / "CHARS" / directory.replace("\\", "/")
    for candidate in folder.glob("*.TXT"):
        if candidate.stem.lower() == name.lower():
            return candidate
    raise FileNotFoundError(f"No definition {directory}/{name}.TXT")


def read_char_header(game: pathlib.Path, directory: str, name: str) -> tuple[set[str], int | None]:
    keywords, name_id = set(), None
    for raw in find_char_file(game, directory, name).read_text(encoding="latin-1").splitlines():
        line = strip_comment(raw)
        if line.lower().startswith("anim_start"):
            break
        base = re.match(r'txt_file\s*=\s*"([^"]+)"', line, re.I)
        if base:
            inherited, inherited_id = read_char_header(game, directory, base.group(1))
            keywords |= inherited
            name_id = name_id or inherited_id
            continue
        if re.match(r'name_id\s*=', line, re.I):
            name_id = int(line.split("=")[1])
            continue
        match = re.match(r'([A-Za-z_]+)\s*(.*)', line)
        if match and "=" not in line:
            key = match.group(1).lower()
            keywords.add(f"{key} {match.group(2).strip(chr(34))}" if key in VALUE_KEYWORDS else key)
    return keywords, name_id


def read_collection(game: pathlib.Path) -> list[tuple[str, str]]:
    entries = []
    for raw in (game / "CHARS" / "COLLECTION.TXT").read_text(encoding="utf-8-sig").splitlines():
        match = re.match(r'collect\s+"([^"]+)"\s*(.*)', strip_comment(raw))
        if match:
            entries.append((match.group(1).lower(), match.group(2)))
    return entries


def unlock_rule(terms: str) -> tuple:
    if (m := re.search(r'area_complete\s+"([^"]+)"', terms)):
        return ("area_complete", m.group(1).lower())
    for rule in ("any_hero_episode_complete", "all_hero_episodes_complete", "100_percent"):
        if rule in terms:
            return (rule,)
    if (m := re.search(r'supercounter_complete\s+(\d+)', terms)):
        return ("supercounter_complete", int(m.group(1)))
    if re.search(r'\bstory\b', terms):
        return ("story",)
    return ("start",)


def read_exe_tables(exe: pathlib.Path) -> tuple[list[str], list[tuple[str, int, int]], list[tuple]]:
    """Reads from the executable the Extras table's id strings, in table order, and the Extras the shop sells
    without a Red Brick, in shop order: (id, index in the Extras table, price), and the paid Hints that count
    towards 100%: (shop position, text id, price, area file of the level that must be complete or None)."""
    data = exe.read_bytes()
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    section_count = struct.unpack_from("<H", data, pe + 6)[0]
    optional_size = struct.unpack_from("<H", data, pe + 20)[0]
    image_base = struct.unpack_from("<I", data, pe + 24 + 28)[0]
    sections = []
    for i in range(section_count):
        offset = pe + 24 + optional_size + i * 40
        virtual_address, raw_size, raw_offset = struct.unpack_from("<I", data, offset + 12)[0], \
            *struct.unpack_from("<II", data, offset + 16)
        sections.append((image_base + virtual_address, raw_offset, raw_size))

    def to_va(file_offset):
        return next(va + file_offset - ro for va, ro, rs in sections if ro <= file_offset < ro + rs)

    def to_offset(va):
        return next((va - sva + ro for sva, ro, rs in sections if sva <= va < sva + rs), None)

    def string_at(va):
        offset = to_offset(va)
        if offset is None:
            return None
        end = data.find(b"\0", offset)
        raw = data[offset:end]
        return raw.decode() if raw and raw.isalnum() and raw.islower() else None

    # The table's last record names "armourplating"; walk back to its first record.
    name_offset = data.find(b"\0armourplating\0") + 1
    last = data.find(struct.pack("<I", to_va(name_offset)))
    assert last > 0 and data.find(struct.pack("<I", to_va(name_offset)), last + 1) == -1
    first = last
    while string_at(struct.unpack_from("<I", data, first - 16)[0]):
        first -= 16
    table = [string_at(struct.unpack_from("<I", data, record)[0]) for record in range(first, last + 16, 16)]

    # The shop's own table has 28-byte rows: Extras record pointer, price, cheat code (7), Red Brick level (1,
    # 0xFF for none), and at +16 the row's name. These rows are named shopextra01 to shopextra05, in shop order.
    shop_extras = []
    while (name_offset := data.find(f"\0shopextra{len(shop_extras) + 1:02}\0".encode())) >= 0:
        row = data.find(struct.pack("<I", to_va(name_offset + 1))) - 16
        record, price = struct.unpack_from("<II", data, row)
        assert data[row + 15] == 0xFF, "this Extra needs a Red Brick"
        index, remainder = divmod(to_offset(record) - first, 16)
        assert remainder == 0 and 0 <= index < len(table)
        shop_extras.append((table[index], index, price))
    assert len(shop_extras) == 5

    # Hints: 12-byte rows (text id, condition, level variable pointer, price), ended by a text id of -1. Another
    # table pairs level names with those variables. Condition 1 needs that level complete; 3 and 4 need 100%.
    start = data.find(struct.pack("<hBB", 860, 0, 0xFF))
    assert start > 0 and data.find(struct.pack("<hBB", 860, 0, 0xFF), start + 1) == -1
    hints = []
    for slot in range(64):
        text_id, condition, _unused, variable, price = struct.unpack_from("<hBBII", data, start + slot * 12)
        if text_id == -1:
            break
        if price == 0 or condition in (3, 4):
            continue
        assert condition in (0, 1), condition
        area = None
        if condition == 1:
            pairs = []
            at = -1
            while (at := data.find(struct.pack("<I", variable), at + 1)) >= 0:
                name_offset = to_offset(struct.unpack_from("<I", data, at - 4)[0])
                if name_offset is not None:
                    raw = data[name_offset:data.find(b"\0", name_offset)]
                    if raw and raw.replace(b"_", b"").isalnum():
                        pairs.append(raw.decode().lower())
            assert len(pairs) == 1, pairs
            area = pairs[0]
        hints.append((slot, text_id, price, area))
    return table, shop_extras, hints


def unique_names(entries: list[tuple[str, str]]) -> dict[str, str]:
    """Maps ids to display names, adding the id where two entries share an English name."""
    counts = {}
    for _id, name in entries:
        counts[name] = counts.get(name, 0) + 1
    return {item_id: (f"{name} ({item_id})" if counts[name] > 1 else name) for item_id, name in entries}


def write_module(path: pathlib.Path, docstring: str, assignments: list[tuple[str, object]],
                 script: str = "extract_batman_data.py") -> None:
    lines = [f'"""{docstring}', "", f'Generated by tools/{script}; do not edit by hand."""', ""]
    for name, value in assignments:
        if isinstance(value, (list, tuple)):
            lines.append(f"{name} = (")
            lines.extend(f"    {item!r}," for item in value)
            lines.append(")")
        else:
            lines.append(f"{name} = {value!r}")
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    game = pathlib.Path(sys.argv[1])
    text = read_text(game)
    areas = read_areas(game, text)
    by_file = {area["file"].lower(): area for area in areas}
    citizen_areas = set(read_citizen_areas(game))

    # Story levels in episode order: (side, chapter, level number) from EPISODES.TXT.
    levels = []
    episodes = read_blocks(game / "LEVELS" / "EPISODES.TXT", "episode_start", "episode_end")
    chapter_counts = {"hero": 0, "villain": 0}
    for lines in episodes:
        side = "hero" if "hero_episode" in lines else "villain"
        chapter_counts[side] += 1
        playable = [area for area in quoted(lines, "area") if not by_file[area.lower()]["file"].lower().endswith("_outro")]
        assert len(playable) == 5, playable
        for number_in_chapter, area_file in enumerate(playable, start=1):
            area = by_file[area_file.lower()]
            assert area["name"] and area["red_brick_extra"], area
            levels.append((
                side, chapter_counts[side], number_in_chapter, area["name"], area["file"].lower(), area["index"],
                area["vehicle"], area["red_brick_extra"], area["file"].lower() in citizen_areas,
                tuple(read_story_players(game, area)),
            ))
    assert len(levels) == 30 and sum(level[8] for level in levels) == len(citizen_areas) == 25
    bonus_levels = [(area["name"], area["file"].lower(), area["index"]) for area in areas if area["super_bonus"]]
    assert len(bonus_levels) == 2

    # Characters and vehicles.
    char_table = read_char_table(game)
    save_index = {file.lower(): index for index, (_dir, file) in enumerate(char_table)}
    collection = [(item_id, terms) for item_id, terms in read_collection(game)
                  if "debug" not in terms and not item_id.startswith("weirdo")]
    entries = []
    for shop_order, (item_id, terms) in enumerate(collection):
        index = save_index[item_id]
        directory, file = char_table[index]
        keywords, name_id = read_char_header(game, directory, file)
        vehicle = next((kind for kind, key in (("floating", "floating_vehicle"), ("flying", "flying_vehicle"),
                                               ("driving", "car_wheels")) if key in keywords), None)
        abilities = tuple(sorted(k for k in keywords if k in (VEHICLE_ABILITIES if vehicle else CHARACTER_ABILITIES)))
        price = re.search(r'buy_in_shop\s+(\d+)', terms)
        entries.append({"id": item_id, "save_index": index, "name": text.get(name_id) or item_id,
                        "vehicle": vehicle, "abilities": abilities, "unlock": unlock_rule(terms),
                        "price": int(price.group(1)) if price else None, "collection_index": shop_order})
    names = unique_names([(entry["id"], entry["name"]) for entry in entries])
    characters = tuple(
        (e["id"], e["save_index"], names[e["id"]], e["vehicle"], e["abilities"], e["unlock"], e["price"],
         e["collection_index"])
        for e in entries)
    story_players = {player for level in levels for player in level[9]}
    for e in entries:
        if e["unlock"] == ("story",):
            assert e["id"] in story_players, f"Story unlock {e['id']} is not a Story player in any level"

    # Red Brick extras, indexed by their position in the exe's Extras table.
    extra_table, shop_extra_rows, hints = read_exe_tables(game / "LEGOBatman.exe")
    shop_extras = tuple((SHOP_EXTRA_NAMES[extra_id], extra_id, index, price)
                        for extra_id, index, price in shop_extra_rows)
    extras = tuple((EXTRA_NAMES[level[7]], level[7], extra_table.index(level[7]), level[4]) for level in levels)

    write_module(WORLD / "level_data.py",
                 "LEGO Batman story levels and bonus levels, from LEVELS/EPISODES.TXT and LEVELS/AREAS.TXT.\n\n"
                 "LEVELS: (side, chapter, level in chapter, English name, area file, area index, vehicle type or None,\n"
                 "Red Brick extra id, has a Citizen in Peril, Story player character ids). The area index is the\n"
                 "position in AREAS.TXT, which the client uses for the save-data array.\n"
                 "BONUS_LEVELS: (English name, area file, area index).",
                 [("LEVELS", tuple(levels)), ("BONUS_LEVELS", tuple(bonus_levels))])
    write_module(WORLD / "character_data.py",
                 "LEGO Batman characters and vehicles, from CHARS/CHARS.TXT, CHARS/COLLECTION.TXT and the character files.\n\n"
                 "CHARACTERS: (id, save index in CHARS.TXT, unique English name, vehicle type or None, ability keywords,\n"
                 "unlock rule from COLLECTION.TXT, shop price or None, COLLECTION.TXT order). Batman and Robin unlock at\n"
                 "the start; debug entries and the customiser are left out.",
                 [("CHARACTERS", characters), ("CHARACTER_ABILITIES", CHARACTER_ABILITIES),
                  ("VEHICLE_ABILITIES", VEHICLE_ABILITIES)])
    write_module(WORLD / "extra_data.py",
                 "LEGO Batman Extras, from LEVELS/AREAS.TXT and the Extras tables in LEGOBatman.exe.\n\n"
                 "RED_BRICK_EXTRAS: (English name, extra id, index in the exe's Extras table, area file of its Red Brick).\n"
                 "SHOP_EXTRAS: the ones sold without a Red Brick, in shop order: (English name, extra id, index in the exe's\n"
                 "Extras table, price).",
                 [("RED_BRICK_EXTRAS", extras), ("SHOP_EXTRAS", shop_extras)])
    assert len(hints) == 40 and all(hint[3] is None or hint[3] in by_file for hint in hints)
    write_module(WORLD / "hint_data.py",
                 "LEGO Batman shop Hints that count towards 100%, from the Hints table in LEGOBatman.exe.\n\n"
                 "HINTS: (shop position from 0, text id in ENGLISH.TXT, price, area file of the level that must be complete\n"
                 "or None). The position is also the Hint's bought bit. Left out: three free Hints, and eleven sold only at 100%.",
                 [("HINTS", hints)])
    # Each suit is introduced by the first level, in story order, with a Suit Swapper for it.
    swapper_suits = [(level[4], read_swapper_suits(game, by_file[level[4]])) for level in levels]
    suits = tuple((text[text_id], owner, next(file for file, found in swapper_suits if text_id in found))
                  for owner, ids in SUIT_TEXT_IDS.items() for text_id in ids)
    write_module(WORLD / "suit_data.py",
                 "LEGO Batman special suits, named from STUFF/TEXT/ENGLISH.TXT.\n\n"
                 "SUITS: (English name, wearer, area file of the level that introduces it). The default Batsuit and Robin Suit are not items.",
                 [("SUITS", suits)])
    print(f"{len(levels)} levels, {len(bonus_levels)} bonus levels, {len(characters)} characters/vehicles, "
          f"{len(extras)} Red Brick extras, {len(shop_extras)} other shop extras, {len(hints)} Hints")


if __name__ == "__main__":
    main()
