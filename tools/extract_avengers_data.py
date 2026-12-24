"""Generates the LEGO Marvel's Avengers world's data modules from the game's extracted files.

Usage: python tools/extract_avengers_data.py "<game folder>"

The game folder must hold the extracted .DAT contents (LEVELS/, CHARS/, COLLECTABLES/, STUFF/, ADDITIONALCONTENT/) next to
LEGOMARVELAvengers.exe. Writes worlds/lego_marvel_avengers/level_data.py, character_data.py, extra_data.py and hub_data.py.

Sources:
- LEVELS/AREAS.TXT: the levels. ADDITIONALCONTENT/<pack>/LEVELS/AREAS.TXT: the DLC levels.
- LEVELS/STORY, LEVELS/HUB and the DLC packs' LEVELS/LEVELPACK, every .TXC: what can be collected in each room, by type and
  name. The game's own list, left over from its tools.
- CHARS/COLLECTION.TXT: the characters, which ones are sold and for how much, and what gives them. The game numbers its
  collection table in this file's order.
- CHARS/<dir>/<file>.TXT, CHARS/ITEMS_TXT/ and ABILITIES/: each character's abilities.
- COLLECTABLES/CHEATS.TXT and LEGOMARVELAvengers.exe: the Extras, and the game's number for each.
- COLLECTABLES/RULES*.TXT: what puts something in a hub. Only used to check the hubs' lists.
- STUFF/TEXT/TEXT.CSV: English names.

The game finds a collectable by a hash of "<room, or area for what is in no room>_<name>".
"""

import collections
import pathlib
import re
import sys

from extract_batman3_data import clean, name_hash
from extract_batman_data import unique_names, write_module
from extract_clone_wars_data import read_marked
from extract_hp_data import strip, value
from extract_jurassic_data import Characters, read_cheat_numbers
from extract_pirates_data import read_english

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORLD = ROOT / "worlds" / "lego_marvel_avengers"
SCRIPT = "extract_avengers_data.py"

LEVEL_COUNT, MINIKITS = 15, 10
CHEAT_TABLE = 0x1D01828
DLC_PACKS = ("LP_AGENTSOFSHIELD", "LP_ANTMAN", "LP_BLACKPANTHER", "LP_CAPTAINMARVEL", "LP_DRSTRANGE", "LP_MASTERSOFEVIL")

# The first level is played with these and leaves them unlocked.
STARTING = ("blackwidow_aou", "brucebanneraou", "captainamerica_aou", "hawkeye_aou", "hulk_aou", "ironmanmark43",
            "thor_aou", "tonystarkaou")

# Abilities that the starting characters lack, by the game's own keywords. The files don't say which collectible needs which.
ABILITIES = {
    "telekinesis": "telekinesis", "ultronlegoblack": "black_lego", "ventslurp": "vents", "dirtslurp": "dirt_piles",
    "canusespeedboost": "super_speed", "mindcontrol": "mind_control", "shieldaccesshydra": "hydra_access",
    "super_strength": "super_strength", "dig": "dig", "impliedinteractwithicereform": "ice",
}

# Characters that are neither sold nor given by a level, and the LEVELS index of the level that needs them: the story has given
# them once that level is complete.
FROM_STORY = {"nickfury": 1, "mariahill": 1, "agentphilcoulson": 1, "tonystark": 2, "pepperpotts": 2, "steverogersgym": 3,
              "steverogerscivilian": 3, "doctorlist": 10, "baronvonstrucker": 10}
# Sold once every Red Brick, or every Stan Lee in Peril, is found.
FROM_ALL = {"thecollector": "red_bricks", "stanlee": "perils"}
# The two whose name in the list of texts is not their own.
LABELS = {"icecreamtruck_small": "ICECREAMTRUCK", "hub_sub_ultron_ship": "SUB_ULTRON_SHIP"}

# The rooms of the hubs, in the order the lists below use, and the label of each one's English name.
PLACES = {"CITY": "MANHATTAN", "HELIINTERIOR": "HELIINTERIOR", "HUBASGARD": "HUB_ASGARD", "HUBBARTONFARM": "HUB_BARTONFARM",
          "HUBMALIBU": "HUB_MALIBU", "HUBSHIELDBASE": "HUB_SHIELDBASE", "HUBSOKOVIA": "HUB_SOKOVIA",
          "HUBSOUTHAFRICA": "HUB_SOUTHAFRICA", "HUBWASHINGTON": "HUB_WASHINGTON"}

TYPES = {"story": 0x60AD7021, "true_hero": 0x1BBDBDF5, "minikit": 0x331B6C77, "red_brick": 0xCA088DCC,
         "gold_brick": 0x646F2CD1, "character_token": 0x2520AF40, "peril": 0x0ABBE129, "quest": 0x2DC598C5,
         "character": 0x774D4F35, "extra": 0xEF3A5C65}

# Where the .TXC files are: next to an area's rooms, in a room's TECH folder, and in a hub's EVENTS folders. Searching every
# folder takes many minutes on a hard disk.
COLLECTABLE_FILES = ("*/*.TXC", "*/*/TECH/*.TXC", "*/EVENTS/*/*.TXC", "*/*/EVENTS/*/*.TXC")

# A collectable of a .TXC file: its type, the room's name or that of the area, its own name, and what kind of it it is.
Collectable = collections.namedtuple("Collectable", "type room name kind")


def read_collectables(folder: pathlib.Path, areas: tuple[str, ...]) -> list[Collectable]:
    """Everything the .TXC files of a folder list. What is in no room belongs to the area that the file is named after."""
    by_file = {area.upper(): area for area in areas}
    found = []
    for path in sorted({path for pattern in COLLECTABLE_FILES for path in folder.glob(pattern)}):
        for kind, body in re.findall(r"CollectableStart\s+(\w+)(.*?)CollectableEnd", path.read_text("latin-1"), re.S):
            fields = dict(re.findall(r"^\s*(\w+)[ \t]+(.*?)\s*$", body, re.M))
            room = fields["Level"]
            found.append(Collectable(kind, by_file[path.stem.upper()] if room == "None" else room, fields["InstanceName"],
                                     fields["TypeName"]))
    return found


def full_name(item: Collectable) -> str:
    return f"{item.room}_{item.name}"


def number_of(name: str) -> tuple[int, str]:
    """Sorts the game's names by the number in them."""
    digits = re.findall(r"\d+", name)
    return int(digits[-1]) if digits else 0, name.upper()


def main() -> None:
    game = pathlib.Path(sys.argv[1])
    english = {label: clean(text) for label, text in read_english(game).items()}
    characters = Characters(game, ABILITIES)

    def read_areas(folder: pathlib.Path) -> list[tuple[str, str]]:
        """The levels: the areas with a True Hero target."""
        return [(english[value(lines, "name").split()[0].strip('"').upper()], value(lines, "file"))
                for lines in read_marked(folder / "LEVELS" / "AREAS.TXT", "area")
                if "true_hero" in [line.strip().lower() for line in lines]]

    areas = read_areas(game)
    assert len(areas) == LEVEL_COUNT and all(re.match(rf"{index}\D", file) for index, (_name, file) in enumerate(areas, 1)), areas
    files = tuple(file for _name, file in areas)
    dlc_areas = []
    for pack in DLC_PACKS:
        [area] = read_areas(game / "ADDITIONALCONTENT" / pack)
        dlc_areas.append(area)

    def level_of(room: str) -> int:
        """The level a room belongs to, or -1 for the hubs. "1" is also how "10" starts, but the rest of the name differs. The
        longest one counts, as one level's name starts with another's."""
        matches = [index for index, file in enumerate(files) if room.upper().startswith(file.upper())]
        return max(matches, key=lambda index: len(files[index]), default=-1)

    story = read_collectables(game / "LEVELS" / "STORY", files)
    hubs = read_collectables(game / "LEVELS" / "HUB", ())
    dlc = [item for pack in DLC_PACKS for item in read_collectables(
        game / "ADDITIONALCONTENT" / pack / "LEVELS" / "LEVELPACK", tuple(file for _name, file in dlc_areas))]

    def one_per_level(kind: str, found: list[Collectable], own_files: tuple[str, ...]) -> tuple[str, ...]:
        names = {}
        for item in found:
            if item.type == kind:
                file = next(file for file in sorted(own_files, key=len, reverse=True) if item.room.upper().startswith(file.upper()))
                assert file not in names, (kind, file)
                names[file] = full_name(item)
        return tuple(names[file] for file in own_files)

    dlc_files = tuple(file for _name, file in dlc_areas)
    for kind, name in (("StoryComplete", "StoryComplete"), ("TrueHero", "TrueHero")):
        for found, own in ((story, files), (dlc, dlc_files)):
            assert one_per_level(kind, found, own) == tuple(f"{file}_{name}" for file in own)
    red_bricks = one_per_level("RedBricks", story, files)
    perils, dlc_perils = one_per_level("Peril", story, files), one_per_level("Peril", dlc, dlc_files)
    minikits = collections.Counter(level_of(item.room) for item in story if item.type == "Minikits")
    assert minikits == {index: MINIKITS for index in range(LEVEL_COUNT)}, minikits
    assert sum(item.type == "Minikits" for item in dlc) == MINIKITS * len(DLC_PACKS)
    levels = tuple((f"Level {index}", name, file, red_brick, peril)
                   for index, ((name, file), red_brick, peril) in enumerate(zip(areas, red_bricks, perils), 1))
    dlc_levels = tuple((name, file, peril) for (name, file), peril in zip(dlc_areas, dlc_perils))

    # Each character's token: "<character>Token".
    tokens = {item.name[:-len("Token")].lower(): item for item in (*story, *hubs) if item.type == "CharacterTokens"}
    assert all(item.name.endswith("Token") for item in tokens.values())
    level_index = {file.lower(): index for index, file in enumerate(files)}
    entries, linked, order, position, vehicles = [], [], {}, -1, False
    for raw in (game / "CHARS" / "COLLECTION.TXT").read_text("latin-1").splitlines():
        if not (match := re.match(r'\s*collect\s+"([^"]+)"(.*)', strip(raw), re.I)):
            continue
        position += 1  # In the game's own table.
        char_id, terms = match.group(1).lower(), match.group(2)
        order[char_id] = position
        vehicles = vehicles or char_id == "ambulance"  # The first vehicle.
        if link := re.search(r'LinkedToChar\s+"([^"]+)"', terms, re.I):
            linked.append((char_id, position, link.group(1).lower()))
        if re.search(r"Do_Not_Show|no_progress", terms, re.I) or char_id.startswith("custom_"):
            continue  # Other forms, the bodies that levels need, and the player's own characters.
        price = re.search(r"buy_in_shop\s+(\d+)", terms, re.I)
        area = re.search(r'(collect|unlock)_after_story_area\s+"([^"]+)"', terms, re.I)
        if not price and not area and char_id not in FROM_STORY:
            assert not re.search(r"\b(locked|token)\b", terms, re.I), (char_id, terms)
            continue  # The game has these from the start.
        assert not area or (area.group(1).lower() == "collect") == (price is None), (char_id, terms)
        room, level = "", -1
        if area:
            source, level = "sold_by_level" if price else "level", level_index[area.group(2).lower()]
        elif not price:
            source, level = "story", FROM_STORY[char_id]
        elif char_id in FROM_ALL:
            source = FROM_ALL[char_id]
        else:
            assert re.search(r"\btoken\b", terms, re.I), (char_id, terms)
            token = tokens.pop(char_id)
            source, room, level = "token", full_name(token), level_of(token.room)
        entries.append((char_id, position, english[LABELS.get(char_id, char_id.upper())], characters.abilities_of(char_id),
                        vehicles, int(price.group(1)) if price else 0, source, level, room))
    assert not tokens, tokens
    names = unique_names([(entry[0], entry[2]) for entry in entries])
    character_rows = tuple((*entry[:2], names[entry[0]], *entry[3:]) for entry in entries)
    owned = {entry[0] for entry in entries}
    assert set(STARTING) < owned and set(FROM_STORY) < owned and set(FROM_ALL) < owned
    assert not any(characters.abilities_of(char_id) for char_id in STARTING)
    linked_rows = tuple((char_id, index, order[target]) for char_id, index, target in linked
                        if target in owned and target not in STARTING and char_id not in owned)

    numbers, extras = read_cheat_numbers((game / "LEGOMARVELAvengers.exe").read_bytes(), CHEAT_TABLE), []
    for raw in (game / "COLLECTABLES" / "CHEATS.TXT").read_text("latin-1").splitlines():
        if match := re.match(r'\s*Cheat\s+"([^"]+)"\s+Cost\s+(\d+)(.*)', strip(raw), re.I):
            brick = re.search(r'UnlockOnRedBrick\s+"([^"]+)"', match.group(3), re.I)
            level = -1 if brick is None else next(
                index for index, name in enumerate(red_bricks) if name.upper().endswith("_" + brick.group(1).upper()))
            index, flags = numbers[match.group(1).upper()]
            extras.append((english[match.group(1).upper()], match.group(1), len(extras), int(match.group(2)), level, index, flags))
    assert len(extras) == 18 and sorted(extra[4] for extra in extras) == [-1] * 3 + list(range(LEVEL_COUNT)), extras

    rooms = list(PLACES)

    def in_hubs(kind: str, wanted: str = "") -> tuple[tuple[int, str], ...]:
        """What the hubs have of a type: (PLACES index, name), each once, in the order of the game's numbers."""
        found = {full_name(item).upper(): item for item in hubs if item.type == kind and wanted in ("", item.kind)}
        return tuple((rooms.index(item.room.upper()), full_name(item))
                     for item in sorted(found.values(), key=lambda item: (rooms.index(item.room.upper()), number_of(item.name))))

    gold_bricks, hub_perils = in_hubs("GoldBricks", "GoldBrick"), in_hubs("Peril")
    quests = []
    for place, name in in_hubs("Quest"):
        # The city's quests are also given on the helicarrier.
        label = "CITY" if rooms[place] in ("CITY", "HELIINTERIOR") else rooms[place].removeprefix("HUB")
        quests.append((place, english[f"{label}_QUEST{number_of(name)[0]:02}"], name))
    assert len({quest[1] for quest in quests}) == len(quests) == 73, len(quests)
    # The game's own total. Each level has four: for its story, its Minikits, True Avenger and Stan Lee.
    assert len(gold_bricks) + len(hub_perils) + 4 * LEVEL_COUNT == 250, (len(gold_bricks), len(hub_perils))
    rules = {name.upper() for path in (game / "COLLECTABLES").glob("RULES*.TXT")
             for kind, name in re.findall(r"\b(GoldBricks|Peril|CharacterTokens)\.([\w-]+)", path.read_text("latin-1"))}
    missing = [name for _place, name in (*gold_bricks, *hub_perils) if name.upper() not in rules]
    assert not missing, missing

    everything = [full_name(item) for item in (*story, *hubs, *dlc)]
    assert len({name_hash(name) for name in everything}) == len({name.upper() for name in everything})

    WORLD.mkdir(exist_ok=True)
    write_module(WORLD / "level_data.py",
                 "LEGO Marvel's Avengers levels, from LEVELS/AREAS.TXT, the DLC packs' own and the .TXC files.\n\n"
                 "LEVELS: (number, English name, area file, name of its Red Brick, name of its Stan Lee in Peril).\n"
                 "DLC_LEVELS: (English name, area file, name of its Stan Lee in Peril).",
                 [("LEVELS", levels), ("DLC_LEVELS", dlc_levels)], SCRIPT)
    write_module(WORLD / "character_data.py",
                 "LEGO Marvel's Avengers characters and vehicles, from CHARS/COLLECTION.TXT and the character files.\n\n"
                 "CHARACTERS: (id, position in the game's collection table, unique English name, abilities the starting characters\n"
                 "lack, whether it is a vehicle, shop price or 0, where it comes from, LEVELS index or -1, name of its token). It\n"
                 "comes from a \"token\", which puts it on sale, a \"level\", the \"story\" (then the level is the first that needs\n"
                 "it), or it goes on sale after a level (\"sold_by_level\"), all \"red_bricks\" or all \"perils\".\n"
                 "LINKED: other forms that come with a character: (id, position, position of that character).\n"
                 "COLLECTION_SIZE: the entries of COLLECTION.TXT, all of which are in the game's table.",
                 [("CHARACTERS", character_rows), ("LINKED", linked_rows), ("ABILITIES", tuple(ABILITIES.values())),
                  ("STARTING", STARTING), ("COLLECTION_SIZE", position + 1)], SCRIPT)
    write_module(WORLD / "extra_data.py",
                 "LEGO Marvel's Avengers Extras, from COLLECTABLES/CHEATS.TXT and the executable.\n\n"
                 "EXTRAS: (English name, name, number, price, LEVELS index of its Red Brick, or -1 if it is on sale from the start,\n"
                 "its place in the executable's list of cheats, the flags it sets while it is on).",
                 [("EXTRAS", tuple(extras))], SCRIPT)
    write_module(WORLD / "hub_data.py",
                 "What LEGO Marvel's Avengers' hubs hold, from the .TXC files.\n\n"
                 "HUBS: (room, English name).\n"
                 "GOLD_BRICKS, PERILS: (HUBS index, name). In the order of the game's numbers.\n"
                 "QUESTS: (HUBS index, English name, name).",
                 [("HUBS", tuple((room, english[label]) for room, label in PLACES.items())), ("GOLD_BRICKS", gold_bricks),
                  ("PERILS", hub_perils), ("QUESTS", tuple(quests))], SCRIPT)
    sold = sum(entry[5] > 0 for entry in entries)
    print(f"{len(levels)} levels, {len(dlc_levels)} DLC levels, {len(entries)} characters ({sold} sold), {len(linked_rows)} linked "
          f"forms, {len(extras)} Extras, {len(gold_bricks)} Gold Bricks, {len(hub_perils)} perils and {len(quests)} quests in hubs")


if __name__ == "__main__":
    main()
