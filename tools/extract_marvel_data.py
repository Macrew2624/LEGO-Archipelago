"""Generates the LEGO Marvel Super Heroes world's data modules from the game's extracted files.

Usage: python tools/extract_marvel_data.py "<game folder>"

The game folder must hold the extracted .DAT contents (LEVELS/, CHARS/, STUFF/). Writes worlds/lego_marvel/level_data.py,
character_data.py, extra_data.py and hub_data.py.

Sources:
- LEVELS/AREAS.TXT: the levels and Deadpool's bonus missions, in the order that numbers the save data's area records, and the
  Extra whose Red Brick each mission holds.
- LEVELS/LEVELS.TXT: which rooms exist.
- LEVELS/EPISODES.TXT: the order of the story levels.
- LEVELS/MANHATTAN/BRICKPICKUPS.BINARY: what is found in Manhattan.
- LEVELS/MANHATTAN/GOLDBRICKDOORS: the Gold Bricks each mission's door takes.
- CHARS/COLLECTION.TXT: the characters and vehicles, how each is unlocked and its price. The game numbers its collection table in
  this file's order. It gives out the characters' save indices while it starts, so the client reads those from that table.
- CHARS/<dir>/<file>.TXT and CHARS/ABILITIES: each character's text label and abilities.
- STUFF/TEXT/TEXT.CSV: English names.
- EXTRAS below: the Extras list at 0x1377148 in LEGOMARVEL.exe.
"""

import pathlib
import re
import sys

from extract_batman2_data import Characters
from extract_batman_data import unique_names, write_module
from extract_clone_wars_data import read_marked
from extract_hp_data import strip, value, values
from extract_pirates_data import read_english

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORLD = ROOT / "worlds" / "lego_marvel"
SCRIPT = "extract_marvel_data.py"

# What Iron Man, Hulk and Spider-Man cannot do, by the ability files' keywords: every other ability that a level lists under
# freeplayonly_abilities or that one of the game's hints (HINT_* in TEXT.CSV) asks for. The levels don't say which collectible needs what.
ABILITIES = {"destroygoldlego": "destroy_gold", "fireicebeam": "freeze", "flameon": "fire", "can_charge_up": "electricity",
             "magnetism": "magnetism", "telekinesys": "telekinesis", "magic": "magic", "mindcontrol": "mind_control",
             "cosmicspell": "power_cosmic", "swordswitch": "claw_switches", "dig": "digging", "smash_floor": "floor_smashing",
             "invisibility": "invisibility", "minifigscalecharacter": "shrinking", "ventslurp": "vents", "sandslurp": "sand",
             "symbioteslurp": "symbiote", "shield": "shield"}
# Captain America's shield is an item, not an ability.
SHIELD_ITEM = "default_item captainamericashield always_got"

# Whom the first level is played with and leaves unlocked.
STARTING = ("ironmanm6", "hulk", "spiderman")

# The Extras' text labels and prices, in the order of their saved bits.
EXTRAS = (("SCOREX2", 1_000_000), ("SCOREX4", 2_000_000), ("SCOREX6", 3_000_000), ("SCOREX8", 4_000_000),
          ("SCOREX10", 5_000_000), ("DISGUISES", 300_000), ("GOLDBRICK_DETECTOR", 200_000), ("MINIKIT_DETECTOR", 200_000),
          ("MINIMIZE_CHARACTERS", 100_000), ("COLLECTGHOSTSTUDS", 100_000), ("FASTBUILD", 100_000), ("STUD_MAGNET", 600_000),
          ("CHARTOKEN_DETECTOR", 800_000), ("CHRISTMAS", 100_000), ("EXTRAHEARTS", 100_000))

# Manhattan's pickups, by the letters in BRICKPICKUPS.BINARY, and how many there are.
PICKUPS = {"GB": 54, "QB": 48, "PB": 24, "PH": 10, "RC": 21}


class Abilities:
    """Which abilities include which others."""

    def __init__(self, game: pathlib.Path):
        self.parts = {}
        for path in sorted((game / "CHARS" / "ABILITIES").glob("*.TXT")):
            parts = set()
            for raw in path.read_text("latin-1").splitlines():
                words = re.sub(r'["=]', " ", strip(raw)).lower().split()
                if len(words) > 1 and words[0] == "ability_start":
                    parts = self.parts.setdefault(words[1], set())
                elif len(words) > 1 and words[0] in ("subability", "subability_start"):
                    parts.add(words[1])

    def of(self, keywords: set[str]) -> set[str]:
        found, waiting = set(), [keyword.split()[1] for keyword in keywords if keyword.startswith("ability ")]
        while waiting:
            if (ability := waiting.pop()) not in found:
                found.add(ability)
                waiting.extend(self.parts.get(ability, ()))
        return found | ({"shield"} if SHIELD_ITEM in keywords else set())


def read_pickups(game: pathlib.Path) -> dict[str, tuple[tuple[int, str, int, int], ...]]:
    """Manhattan's pickups by kind: (number, the developers' name, x, z)."""
    text = (game / "LEVELS" / "MANHATTAN" / "BRICKPICKUPS.BINARY").read_bytes().decode("latin-1")
    pickups = {kind: [] for kind in PICKUPS}
    for kind, number, x, z, name in re.findall(r"(\w\w)=(\d+),P=<([-\d.]+),[-\d.]+,([-\d.]+)>[^']*'(\w*)'", text):
        if kind in pickups:
            pickups[kind].append((int(number), name[5:].strip("_"), round(float(x)), round(float(z))))
    for kind, count in PICKUPS.items():
        assert [row[0] for row in pickups[kind]] == list(range(count)), kind
    return {kind: tuple(rows) for kind, rows in pickups.items()}


def main() -> None:
    game = pathlib.Path(sys.argv[1])
    english = {label.upper(): name.replace("[[", "").replace("]]", "") for label, name in read_english(game).items()}
    characters, abilities = Characters(game), Abilities(game)
    pickups = read_pickups(game)

    # The game drops the areas without any room that exists. A real save confirms that they get no area record.
    rooms = {file.lower() for lines in read_marked(game / "LEVELS" / "LEVELS.TXT", "level") if (file := value(lines, "file"))}
    areas = [(value(lines, "name"), value(lines, "file"), lines) for lines in read_marked(game / "LEVELS" / "AREAS.TXT", "area")
             if any(room.lower() in rooms for room in values(lines, "level"))]
    area_index = {file.lower(): index for index, (_name, file, _lines) in enumerate(areas)}
    [episode] = read_marked(game / "LEVELS" / "EPISODES.TXT", "episode")
    levels = []
    for number, file in enumerate(values(episode, "area"), 1):
        name, _file, lines = areas[area_index[file.lower()]]
        assert {"true_hero", "has_peril"} < set(lines) and "no_completion_points" not in lines, file
        levels.append((f"Level {number}", english[name.upper()], file.lower(), area_index[file.lower()]))
    # A real save has level 1 in area 16.
    assert [level[3] for level in levels] == list(range(16, 31)), levels

    doors = {}
    for folder in sorted((game / "LEVELS" / "MANHATTAN" / "GOLDBRICKDOORS").iterdir()):
        if (path := folder / "SPELLITCONTROLLERS.TXT").exists():
            doors[folder.name.lower().removeprefix("gbd")] = int(re.search(r"GoldBricksRequired (\d+)", path.read_text("latin-1"))[1])
    missions, mission_bricks = [], {}
    for index, (name, file, lines) in enumerate(areas):
        if extra := value(lines, "redbrick_extra"):
            assert {"true_hero", "has_peril"} < set(lines) and "no_completion_points" not in lines, file
            [bricks] = [count for door, count in doors.items() if door[:5] in file.lower()] or [0]  # Sanctum, Sanctorum.
            mission_bricks[extra.strip('"').upper().removeprefix("CHEAT_")] = len(missions)
            missions.append((english[name.upper()], file.lower(), index, bricks))
    assert [mission[2] for mission in missions] == list(range(5, 16)), missions
    assert sorted(mission[3] for mission in missions) == [0, *sorted(doors.values())], (missions, doors)
    bonus = area_index["bonus_marvel"]
    assert bonus == 31 and "no_gold_brick" in areas[bonus][2] and "no_completion_points" not in areas[bonus][2]

    level_of = {file: ("level", index) for index, (_label, _name, file, _area) in enumerate(levels)} | \
        {file: ("mission", index) for index, (_name, file, _area, _door) in enumerate(missions)} | {"bonus_marvel": ("bonus", 0)}
    entries, position = [], -1
    for line in (game / "CHARS" / "COLLECTION.TXT").read_text("latin-1").splitlines():
        if not (match := re.match(r'\s*collect\s+"([^"]+)"(.*)', strip(line), re.I)):
            continue
        position += 1  # In the game's own table.
        char_id, terms = match.group(1).lower(), match.group(2)
        words = terms.lower().split()
        price = re.search(r"buy_in_shop\s+(\d+)", terms, re.I)
        after = re.search(r'(after_story_area|area_complete)\s+"([^"]+)"', terms, re.I)
        # Second forms of another entry, which count for nothing and which the character grid does not show.
        if "do_not_show" in words:
            continue
        if after:
            source, place = level_of[after[2].lower()]
            if after[1].lower() == "after_story_area":
                assert source == "level" and not price
                source = "story"
        elif price:
            source, place = "default" if "unlockedbydefault" in words else "token", 0
            assert source == "default" or "token" in words, char_id
        elif "cheat_code_only" in words:
            source, place = "script", 0
        else:
            continue  # Traffic and custom characters, which everyone has.
        name, keywords = characters.read(char_id)
        vehicle = "vehicle" in keywords or "can_take_over" in keywords
        has = set() if vehicle else abilities.of(keywords)
        entries.append((char_id, position, english[name], tuple(ability for keyword, ability in ABILITIES.items() if keyword in has),
                        int(price.group(1)) if price else 0, vehicle, source, place))
    names = unique_names([(entry[0], entry[2]) for entry in entries])
    character_rows = tuple((*entry[:2], names[entry[0]], *entry[3:]) for entry in entries)
    assert not any(entry[3] for entry in entries if entry[0] in STARTING)
    sources = [entry[6] for entry in entries]
    counts = {source: sources.count(source) for source in dict.fromkeys(sources)}

    extras = tuple((english[f"CHEAT_{label}"], f"CHEAT_{label}", bit, price, mission_bricks.pop(label, -1))
                   for bit, (label, price) in enumerate(EXTRAS))
    assert not mission_bricks, mission_bricks

    # Each level gives one for the story, True Believer, all minikits and Stan Lee; each mission one for all of these but the
    # minikits. That and Manhattan's make the game's 250.
    assert 4 * len(levels) + 3 * len(missions) + sum(PICKUPS.values()) == 250

    write_module(WORLD / "level_data.py",
                 "LEGO Marvel Super Heroes levels, from LEVELS/AREAS.TXT and EPISODES.TXT.\n\n"
                 "LEVELS: (number, English name, area file, area index). The area index numbers the save data's area records.\n"
                 "MISSIONS: Deadpool's bonus missions: (English name, area file, area index, Gold Bricks its door takes, or 0 if the game's\n"
                 "files don't say).\n"
                 "BONUS_LEVEL: (English name, area index).",
                 [("LEVELS", tuple(levels)), ("MISSIONS", tuple(missions)),
                  ("BONUS_LEVEL", (english["LEVEL_BONUSA"], bonus))], SCRIPT)
    write_module(WORLD / "character_data.py",
                 "LEGO Marvel Super Heroes characters and vehicles, from CHARS/COLLECTION.TXT and the character files.\n\n"
                 "CHARACTERS: everyone who is not there from the start: (id, position in the game's collection table, unique English name,\n"
                 "abilities Iron Man, Hulk and Spider-Man lack, price or 0 if not sold, whether it is a vehicle, source, place). The source\n"
                 'is "story" if completing a level in Story mode gives it, "level", "mission" or "bonus" if completing that does (or puts it on\n'
                 'sale, if it has a price), "token" if its token does, "default" if it is on sale from the start, and "script" if the collection file\n'
                 "only knows its cheat code, which leaves it to the game's scripts. The place is the number of the level or mission.\n"
                 "COLLECTION_SIZE: the entries of COLLECTION.TXT, all of which are in the game's table.",
                 [("CHARACTERS", character_rows), ("ABILITIES", tuple(ABILITIES.values())), ("STARTING", STARTING),
                  ("COLLECTION_SIZE", position + 1)], SCRIPT)
    write_module(WORLD / "extra_data.py",
                 "LEGO Marvel Super Heroes Extras, from LEGOMARVEL.exe and LEVELS/AREAS.TXT.\n\n"
                 "EXTRAS: (English name, text label, saved bit, price, the mission that holds its Red Brick). -1 means it is on sale from\n"
                 "the start.",
                 [("EXTRAS", extras)], SCRIPT)
    write_module(WORLD / "hub_data.py",
                 "What Manhattan holds in LEGO Marvel Super Heroes, from BRICKPICKUPS.BINARY.\n\n"
                 "Each is (number, the developers' name, x, z): BRICKS the Gold Bricks, QUESTS, PERILS the Stan Lees in Peril, PHOTOS the\n"
                 "photo quests, and RACES.",
                 [(name, pickups[kind]) for name, kind in (("BRICKS", "GB"), ("QUESTS", "QB"), ("PERILS", "PB"), ("PHOTOS", "PH"),
                                                           ("RACES", "RC"))], SCRIPT)
    print(f"{len(levels)} levels, {len(missions)} missions, {counts}, {len(extras)} Extras")


if __name__ == "__main__":
    main()
