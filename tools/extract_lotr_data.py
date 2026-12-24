"""Generates the LEGO The Lord of the Rings world's data modules from the game's extracted files.

Usage: python tools/extract_lotr_data.py "<game folder>"

The game folder must hold the extracted .DAT contents (LEVELS/, CHARS/, STUFF/) next to LEGOLOTR.exe. Writes
worlds/lego_lord_of_the_rings/level_data.py, character_data.py, extra_data.py and hub_data.py.

Sources:
- LEVELS/AREAS.TXT: the levels and their text labels, in the order that numbers the save data's area records.
- LEVELS/EPISODES.TXT: the three films and the order of their levels.
- LEVELS/LEVELSTXT.PAK: the item types: the treasures, and the design and Mithril Brick cost of each Mithril item.
- LEVELS/MIDDLEEARTH/BRICKPICKUPS.BINARY: the Mithril Bricks, Red Bricks, quests and designs in Middle-earth.
- CHARS/COLLECTION.TXT: the characters, which ones are sold and for how much. The game numbers its collection table in this
  file's order. It gives out the characters' save indices while it starts, so the client reads those from that table.
- CHARS/<dir>/<file>.TXT: each character's text label, items and ability keywords.
- STUFF/TEXT/TEXT.CSV: English names.
- LEGOLOTR.exe: the Extras table, the map regions, and which treasures are in which level.
"""

import pathlib
import re
import struct
import sys

from extract_batman_data import unique_names, write_module
from extract_clone_wars_data import read_marked
from extract_hp_data import Exe, strip, value, values
from extract_movie_data import Characters
from extract_pirates_data import read_english

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORLD = ROOT / "worlds" / "lego_lord_of_the_rings"
SCRIPT = "extract_lotr_data.py"

# The characters that COLLECTION.TXT marks "story": no level gives them.
STARTING = ("frodobaggins", "samwise", "arwen_evenstarranger")
# Abilities that Frodo, Sam and Arwen lack, by the character files' keywords. The levels only list which abilities they need
# as a whole, not which collectible needs which, so logic asks for all of them. They also list "super_strength", which no
# character has: two items, Calcium Armour and the Mithril Boxing Gloves, lend it to anyone.
ABILITIES = ("fishing", "bucket", "tracking", "magic", "dwarf", "bow", "narsil", "gollum", "explosives")
KEYWORD_ABILITIES = {"merry": "fishing", "pippin": "bucket", "tracking": "tracking", "wizzard": "magic", "dwarf": "dwarf",
                     "targetting": "bow", "narsil": "narsil", "gollum": "gollum", "silver": "explosives"}

# Virtual addresses.
EXTRAS_TABLE, EXTRA_COUNT, EXTRA_SIZE = 0x121E538, 20, 24
REGIONS_TABLE, REGION_COUNT = 0x121D1EC, 16
# For each level: a pointer to its area, its three treasures in the order of their saved bits, and the design's object.
LEVEL_TABLE, LEVEL_SIZE = 0x121DD38, 20


def read_items(game: pathlib.Path, english: dict[str, str]) -> dict[str, dict]:
    """The treasure item types by lower-case id: English name, Mithril Brick cost and where the design is."""
    text = (game / "LEVELS" / "LEVELSTXT.PAK").read_bytes().decode("latin-1")
    items = {}
    for block in re.split(r'item_type\s+"', text)[1:]:
        item_id = block[:block.index('"')]
        info = re.search(r"BackPackInfo[^\r\n]*", block)
        if not info or not re.search(r"type\s*=\s*treasure", info[0], re.I) or item_id.lower() in items:
            continue
        number = {key: re.search(rf'{key}[\s=]+"?(\w+)', info[0], re.I) for key in
                  ("MithrilCost", "SchematicArea", "HubID", "HubExtraID")}
        items[item_id.lower()] = {
            "id": item_id, "name": english[re.search(r'Name\s*=\s*"([^"]+)"', info[0], re.I)[1].upper()],
            **{key: match and match[1] for key, match in number.items()}}
    return items


def read_pickups(game: pathlib.Path) -> dict[str, list[tuple[int, int, bool, int]]]:
    """Middle-earth's pickups by kind: (number, map region, only at night, price in Studs). Lines after "WiiPatch"
    repeat earlier ones."""
    text = (game / "LEVELS" / "MIDDLEEARTH" / "BRICKPICKUPS.BINARY").read_bytes().decode("latin-1").split("WiiPatch")[0]
    pickups = {"GB": [], "RB": [], "QB": [], "PB": []}
    for line in text.splitlines():
        if not (match := re.match(r"(GB|RB|QB|PB)=(\d+),", line)):
            continue
        fields = dict(re.findall(r"\b([TLC])=(\d+)", line))
        pickups[match[1]].append((int(match[2]), int(fields["L"]), fields["T"] == "2", int(fields.get("C", 0)) * 1000))
    return {kind: sorted(rows) for kind, rows in pickups.items()}


def main() -> None:
    game = pathlib.Path(sys.argv[1])
    english = read_english(game)
    characters = Characters(game)
    exe = Exe(game / "LEGOLOTR.exe")
    items = read_items(game, english)
    pickups = read_pickups(game)

    areas = [(value(lines, "name"), value(lines, "file"), lines) for lines in read_marked(game / "LEVELS" / "AREAS.TXT", "area")]
    area_index = {}
    for index, (_name, file, _lines) in enumerate(areas):
        area_index.setdefault(file.lower(), index)
    levels = []
    films = read_marked(game / "LEVELS" / "EPISODES.TXT", "episode")
    for film, episode in enumerate(films, 1):
        for number, file in enumerate(values(episode, "area"), 1):
            index = area_index[file.lower()]
            name, _file, lines = areas[index]
            assert {"true_hero", "has_treasures", "has_schematic"} < set(lines) and "no_completion_points" not in lines, file
            levels.append((f"Film {film}-{number}", english[name.split()[0].upper()], file.lower(), index))
    assert [level[3] for level in levels] == list(range(1, 19)), levels
    level_index = {level[2]: index for index, level in enumerate(levels)}
    bonus_level = (english["LOC_BONUSROOM"], area_index["bonusme"])
    assert "no_completion_points" not in areas[bonus_level[1]][2]

    treasures = []
    for index in range(len(levels)):
        pointers = struct.unpack("<5I", exe.read(LEVEL_TABLE + index * LEVEL_SIZE, LEVEL_SIZE))
        assert exe.string(pointers[4]).startswith("Over_")
        for bit, pointer in enumerate(pointers[1:4]):
            item = items[exe.string(pointer).lower()]
            treasures.append((index, bit, item["id"], item["name"]))
    assert len({treasure[2] for treasure in treasures}) == len(treasures) == 54

    # The quests: the game links quest n to the item FetchQuest<n + 1>.
    treasure_level = {treasure[2]: treasure[0] for treasure in treasures}
    quests = tuple((number, items[f"fetchquest{number + 1}"]["name"], treasure_level[f"FetchQuest{number + 1}"], region)
                   for number, region, _night, _price in pickups["QB"])

    mithril = []
    for item in items.values():
        if item["MithrilCost"] and (item["SchematicArea"] or item["HubID"] or item["HubExtraID"]):
            level = level_index[item["SchematicArea"].lower()] if item["SchematicArea"] else -1
            # Middle-earth's designs: 0 to 9 and 10 are saved as pickups; the blacksmith gives the Trowel's, 11 here.
            design = int(item["HubID"]) if item["HubID"] else {"1": 11, "2": 10}[item["HubExtraID"]] if level < 0 else -1
            mithril.append((item["id"], item["name"], int(item["MithrilCost"]), level, design))
    mithril.sort(key=lambda item: (item[3] < 0, item[3], item[4]))
    assert sorted(item[3] for item in mithril if item[3] >= 0) == list(range(18))
    assert sorted(item[4] for item in mithril if item[3] < 0) == list(range(12))
    # Forging everything takes every Mithril Brick in the game: five a level, the ones in Middle-earth and one a quest.
    bricks = tuple((number, region, night) for number, region, night, _price in pickups["GB"])
    assert sum(item[2] for item in mithril) == 5 * len(levels) + len(bricks) + len(quests) == 250
    for kind, first, count in (("GB", 0, 130), ("RB", 1, 20), ("QB", 0, 30), ("PB", 0, 11)):
        assert [row[0] for row in pickups[kind]] == list(range(first, first + count)), kind

    regions = tuple(english[exe.string(struct.unpack("<I", exe.read(REGIONS_TABLE + index * 8, 4))[0]).upper()]
                    for index in range(REGION_COUNT))

    entries, position = [], -1
    for line in (game / "CHARS" / "COLLECTION.TXT").read_text("latin-1").splitlines():
        if not (match := re.match(r'\s*collect\s+"([^"]+)"(.*)', strip(line), re.I)):
            continue
        position += 1  # In the game's own table.
        char_id, terms = match.group(1).lower(), match.group(2)
        area = re.search(r'(?:after_story_area|area_complete)\s+"([^"]+)"', terms, re.I)
        price = re.search(r"buy_in_shop\s+(\d+)", terms, re.I)
        # The rest are a character for a cheat code and the custom ones, which count for nothing.
        if not area and not price and "story" not in terms.split():
            continue
        level = level_index.get(area.group(1).lower(), len(levels)) if area else -1
        assert level < len(levels) or area.group(1).lower() == "bonusme"
        character = characters.read(char_id)
        entries.append((char_id, position, english[character["name"]],
                        tuple(ability for ability in ABILITIES if ability in
                              {KEYWORD_ABILITIES.get(keyword) for keyword in character["abilities"]}),
                        int(price.group(1)) if price else 0, level))
    names = unique_names([(entry[0], entry[2]) for entry in entries])
    character_rows = tuple((*entry[:2], names[entry[0]], *entry[3:]) for entry in entries)
    assert {entry[0] for entry in entries if entry[5] == -1 and not entry[4]} == set(STARTING)
    assert not any(entry[3] for entry in entries if entry[0] in STARTING)

    extras = []
    for index in range(EXTRA_COUNT):
        pointer, price = struct.unpack_from("<II", exe.read(EXTRAS_TABLE + index * EXTRA_SIZE, EXTRA_SIZE))
        label = exe.string(struct.unpack("<I", exe.read(pointer, 4))[0])
        # Red Brick n sells Extra n - 1.
        _number, region, _night, brick_price = pickups["RB"][index]
        extras.append((english[label.upper()], label, index, brick_price, region))

    WORLD.mkdir(exist_ok=True)
    write_module(WORLD / "level_data.py",
                 "LEGO The Lord of the Rings levels, from LEVELS/AREAS.TXT, EPISODES.TXT and LEGOLOTR.exe.\n\n"
                 "LEVELS: (film and number, English name, area file, area index). The area index numbers the save data's area\n"
                 "records.\n"
                 "TREASURES: (LEVELS index, saved bit, item type, English name): three in each level.\n"
                 "BONUS_LEVEL: (English name, area index).",
                 [("LEVELS", tuple(levels)), ("TREASURES", tuple(treasures)), ("BONUS_LEVEL", bonus_level)], SCRIPT)
    write_module(WORLD / "character_data.py",
                 "LEGO The Lord of the Rings characters, from CHARS/COLLECTION.TXT and the character files.\n\n"
                 "CHARACTERS: the characters that count towards 100%: (id, position in the game's collection table, unique English\n"
                 "name, abilities Frodo, Sam and Arwen lack, price or 0 if the story gives it, LEVELS index of the level that gives\n"
                 "it or puts it on sale). That index is len(LEVELS) for the Bonus Level and -1 for no level.\n"
                 "COLLECTION_SIZE: the entries of COLLECTION.TXT, all of which are in the game's table.",
                 [("CHARACTERS", character_rows), ("ABILITIES", ABILITIES), ("STARTING", STARTING),
                  ("COLLECTION_SIZE", position + 1)], SCRIPT)
    write_module(WORLD / "extra_data.py",
                 "LEGO The Lord of the Rings Extras, from LEGOLOTR.exe and BRICKPICKUPS.BINARY.\n\n"
                 "EXTRAS: (English name, text label, saved bit, price, REGIONS index). Each is a Red Brick sold in Middle-earth.",
                 [("EXTRAS", tuple(extras))], SCRIPT)
    write_module(WORLD / "hub_data.py",
                 "What Middle-earth holds in LEGO The Lord of the Rings, from BRICKPICKUPS.BINARY, LEVELSTXT.PAK and\n"
                 "LEGOLOTR.exe.\n\n"
                 "REGIONS: the names of the Map Stones.\n"
                 "BRICKS: the Mithril Bricks: (number, REGIONS index, only at night).\n"
                 "QUESTS: (number, English name of the item to bring, LEVELS index of the level it is in, REGIONS index).\n"
                 "MITHRIL_ITEMS: what the blacksmith forges: (item type, English name, cost in Mithril Bricks, LEVELS index of its\n"
                 "design's level or -1, number of its design in Middle-earth or -1). Design 11 is the one the blacksmith gives.",
                 [("REGIONS", regions), ("BRICKS", bricks), ("QUESTS", quests), ("MITHRIL_ITEMS", tuple(mithril))], SCRIPT)
    sold = sum(entry[4] > 0 for entry in entries)
    print(f"{len(levels)} levels, {len(character_rows)} characters ({sold} sold), {len(extras)} Extras, {len(bricks)} bricks")


if __name__ == "__main__":
    main()
