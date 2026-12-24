"""Generates the LEGO City Undercover world's data modules from the game's extracted files.

Usage: python tools/extract_undercover_data.py "<game folder>"

The game folder must hold the extracted .DAT contents (LEVELS/, CHARS/, STUFF/, JOBS/) next to LEGOLCUR_DX11.exe. Writes
worlds/lego_city_undercover/level_data.py, character_data.py, extra_data.py and city_data.py.

Sources:
- LEVELS/AREAS.TXT: the story levels in the order that numbers the save data's area records, and each level's Red Brick.
- LEVELS/EPISODES.TXT: the order of the story levels.
- CHARS/COLLECTION.TXT: the characters and vehicles, their prices, and the level or district that holds each token. The game
  numbers its collection table in this file's order. It gives out the characters' save indices while it starts, so the client
  reads those from that table.
- CHARS/<dir>/<file>.TXT: each character's text label.
- STUFF/SCANNER/SCANNER_OBJECTIVES.TXT: the city's objectives. Their order numbers the saved bits, and those with a
  district are the ones the game counts as Gold Bricks.
- JOBS/LCU.JOBDATAMAP: the steps of the story, which count towards 100%.
- STUFF/TEXT/TEXT.CSV: English names.
- LEGOLCUR_DX11.exe (build 1825300): the Extras and district tables.
"""

import pathlib
import re
import struct
import sys

from extract_batman_data import unique_names, write_module
from extract_clone_wars_data import read_marked
from extract_hp_data import Exe, strip, value, values
from extract_pirates_data import read_english

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORLD = ROOT / "worlds" / "lego_city_undercover"
SCRIPT = "extract_undercover_data.py"

IMAGE_BASE = 0x140000000
EXTRAS_TABLE, EXTRA_COUNT, EXTRA_SIZE = IMAGE_BASE + 0xFEFA70, 40, 32
DISTRICT_TABLE, DISTRICT_COUNT, DISTRICT_SIZE = IMAGE_BASE + 0xC409E0, 23, 64
LEVEL_COUNT = 15
# A new game has these three ringtones from the start.
STARTING_EXTRAS = ("CHEAT_RINGTONE_HONK", "CHEAT_RINGTONE_DONKEY", "CHEAT_RINGTONE_BURP")
# The game unlocks these when a new game starts: Chase, his plain-clothes stand-ins for a second player, and two vehicles.
STARTING = ("civilian_chasemccain", "civilian_chasemccain_alt", "cop_female_p2_casual", "police_squaddie",
            "hospital_swooper")
FIRST_VEHICLE_CATEGORY = 12
# The outfits the story gives share a few names, so these say which is which. The second player has one of each.
OUTFITS = {
    "cop": "Police", "robber": "Robber", "miner": "Miner", "astronaut": "Astronaut", "farmer": "Farmer",
    "fireman": "Fireman", "construction_legocityconstructionworker": "Construction Worker",
    "civilian_chasemccain": "Plain Clothes", "cop_classic": "Police, Player 2", "chase_p2_robber": "Robber, Player 2",
    "buddy_miner": "Miner, Player 2", "buddy_astronaut": "Astronaut, Player 2", "buddy_farmer": "Farmer, Player 2",
    "chase_p2_fireman": "Fireman, Player 2", "buddy_construction": "Construction Worker, Player 2",
    "civilian_chasemccain_alt": "Plain Clothes, Player 2", "cop_female_p2": "Police", "cop_female_p2_casual": "Plain Clothes",
    "class_policeundercover": "", "buddy_policeundercover": "Player 2", "cop_female_p2_undercover": "Undercover",
}
# Sold characters that share a name with another.
VARIANTS = {"astronaut_henrikkowalski": "Astronaut", "astronaut_rexfury": "Astronaut", "robber_rexfuryshirt": "Shirt",
            "npc_henrikkowalski": "", "npc_chasehbear": "", "chase_p2_suit": "Player 2"}
# Story steps as the files spell them, and as they should read.
SPELLING = {"Icecream": "Ice Cream", "Firestation": "Fire Station", "Down Town": "Downtown", "Chans": "Chan's",
            "Forest Blackwell": "Forrest Blackwell", "MOV": "M.O.V.", "Escape Blackwells": "Escape Blackwell's", "Fly To Blackwells": "Fly To Blackwell's"}

# The scanner's name for each kind of city objective, in the words of the game's own texts (SC_*_DESC).
OBJECTIVES = {
    "COP_CriminalScan": "Vehicle Robber", "COP_AudioScan": "Gang", "ROBBER_ATMSmash": "ATM",
    "ROBBER_CarTheft": "Vehicle Theft", "MINER_StatueSmash": "Silver Statue", "MINER_BoulderSmash": "Precious Boulder",
    "ASTRO_Conquer": "District Conquered", "ASTRO_CatchAliens": "Alien", "FARMER_Pigs": "Pig",
    "FARMER_Flowers": "Flower Box", "FIREMAN_Cats": "Cat", "FIREMAN_BBQ": "BBQ Fire", "CONSTRUCT_Brew": "Coffee Break",
    "CONSTRUCT_Drill": "Drill Thrill", "SuperBuild": "Super Build", "ParkourChallenge": "Free Run", "Race": "Time Trial",
    "DisguiseBooth": "Disguise Booth", "TicketMachine": "Ticket Machine",
}
# Chase's disguises beyond the police uniform, by the scanner's class name.
DISGUISES = {"robber": "Robber", "miner": "Miner", "astronaut": "Astronaut", "farmer": "Farmer", "fireman": "Fireman",
             "construction": "Construction Worker"}


class Exe64(Exe):
    """A 64-bit program, whose image base is stored elsewhere than in the 32-bit ones."""

    def __init__(self, path: pathlib.Path):
        super().__init__(path)
        pe = struct.unpack_from("<I", self.data, 0x3C)[0]
        wrong, right = struct.unpack_from("<I", self.data, pe + 52)[0], struct.unpack_from("<Q", self.data, pe + 48)[0]
        assert right == IMAGE_BASE
        self.sections = [(start - wrong + right, raw, size) for start, raw, size in self.sections]


class Characters:
    def __init__(self, game: pathlib.Path):
        self.paths = {}
        for path in sorted((game / "CHARS").rglob("*")):
            if path.suffix.lower() == ".txt":
                self.paths.setdefault(path.stem.lower(), path)

    def label(self, file: str) -> str | None:
        """The text label in a character's or vehicle's file: a later line overrides an earlier one and the inherited file.
        A vehicle's label is its name_char; its name_id is an old number."""
        path = self.paths[file.replace("\\", "/").rpartition("/")[2].lower().removesuffix(".txt")]
        label = None
        for raw in path.read_text("latin-1").splitlines():
            if match := re.match(r'(txt_file|name_char|name)(?:\s*=\s*|\s+)"?([^"\s]+)"?', strip(raw), re.I):
                label = match.group(2).upper() if match.group(1).lower() != "txt_file" else self.label(match.group(2)) or label
        return label


def title(text: str) -> str:
    """The texts mix capitals; names in capitals are written like the rest."""
    return re.sub(r"[A-Za-z]+('[A-Za-z]+)?", lambda word: word[0].capitalize(), text) if text.isupper() else text


def story_steps(game: pathlib.Path) -> list[tuple[str, str]]:
    data = (game / "JOBS" / "LCU.JOBDATAMAP").read_bytes()
    name = b"\x01Flow_Setup.Flow_Completed\x00"
    start = data.index(name) + len(name)
    count = struct.unpack_from("<H", data, start)[0]
    steps, position = [], start + 2
    for _ in range(count):
        end = data.index(b"\0", position)
        variable = data[position:end].decode("ascii")
        assert data[end + 1:end + 6] == b"Bool\0", variable
        # The type is followed by a flag of two bytes.
        position = end + 8
        act, rest = re.fullmatch(r"Act_(\d)_(.+)", variable).groups()
        words = re.sub(r"(?<=[a-z])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])(?<!-)|_", " ", rest)
        words = " ".join(words.split())
        for spelling, wanted in SPELLING.items():
            words = words.replace(spelling, wanted)
        steps.append((variable, f"Act {act} - {words}"))
    assert len({step[1] for step in steps}) == count
    return steps


def main() -> None:
    game = pathlib.Path(sys.argv[1])
    english = read_english(game)
    characters = Characters(game)
    exe = Exe64(game / "LEGOLCUR_DX11.exe")

    areas = [(value(lines, "name"), value(lines, "file"), lines)
             for lines in read_marked(game / "LEVELS" / "AREAS.TXT", "area")]
    area_index = {file.lower(): index for index, (_name, file, _lines) in reversed(list(enumerate(areas)))}
    [episode] = read_marked(game / "LEVELS" / "EPISODES.TXT", "episode")
    intro, *story = values(episode, "area")
    intro_area = area_index[intro.lower()]
    assert "no_completion_points" in areas[intro_area][2]
    levels = []
    for number, file in enumerate(story, 1):
        name, _file, lines = areas[area_index[file.lower()]]
        assert "true_hero" in lines and "has_happytoken" in lines and "no_completion_points" not in lines, file
        levels.append((f"Level {number}", english[name.upper()], file.lower(), area_index[file.lower()],
                       value(lines, "redbrick_extra").upper()))
    assert len(levels) == LEVEL_COUNT
    # COLLECTION.TXT numbers the levels in the order of AREAS.TXT, which is not quite the order of the story.
    by_area = sorted(range(LEVEL_COUNT), key=lambda index: levels[index][3])

    districts = []
    for index in range(DISTRICT_COUNT - 1):  # The last one means no district.
        file = exe.string(DISTRICT_TABLE + index * DISTRICT_SIZE)
        districts.append((english[f"DISTRICT_{file.upper()}"], file))
    district_index = {file.lower(): index for index, (_name, file) in enumerate(districts)}

    entries, position = [], -1
    for line in (game / "CHARS" / "COLLECTION.TXT").read_text("latin-1").splitlines():
        if not (match := re.match(r'\s*collect\s+"?([^"\s]+)"?(.*)', strip(line), re.I)):
            continue
        position += 1  # In the game's own table.
        char_id, terms = match.group(1).lower(), match.group(2).lower()

        def number(key: str, missing: int = -1) -> int:
            found = re.search(rf"\b{key}\s+(\d+)", terms)
            return int(found.group(1)) if found else missing

        # The rest are for cheat codes, custom ones, or second entries of characters listed before.
        if "token" not in terms.split() or "no_progress" in terms.split():
            continue
        area = number("level")
        name = title(english[characters.label(char_id)])
        if variant := OUTFITS.get(char_id) or VARIANTS.get(char_id):
            name += f" ({variant})"
        entries.append((char_id, position, name, number("cat") >= FIRST_VEHICLE_CATEGORY,
                        number("buy_in_shop", 0), by_area[area] if area >= 0 else -1, number("district")))
    names = unique_names([(entry[0], entry[2]) for entry in entries])
    character_rows = tuple((*entry[:2], names[entry[0]], *entry[3:]) for entry in entries)
    ids = [entry[0] for entry in entries]
    assert len(set(ids)) == len(ids) and set(STARTING) < set(ids)
    assert all(entry[4] or entry[5] == entry[6] == -1 for entry in entries)
    assert {entry[0] for entry in entries if not entry[4]} == {*OUTFITS, "police_squaddie"}

    level_of = {level[4]: index for index, level in enumerate(levels)}
    extras = []
    for index in range(EXTRA_COUNT):
        pointer, price = struct.unpack("<QI", exe.read(EXTRAS_TABLE + index * EXTRA_SIZE, 12))
        label = exe.string(struct.unpack("<Q", exe.read(pointer, 8))[0])
        if label not in STARTING_EXTRAS and label != "CHEAT_GAME_COMPLETE":  # The game's own 100% count leaves that one out.
            extras.append((title(english[label]), label, index, price, level_of.pop(label, -1)))
    assert not level_of and len({extra[0] for extra in extras}) == len(extras) == EXTRA_COUNT - 4

    objectives, counts = [], {}
    listed = read_marked(game / "STUFF" / "SCANNER" / "SCANNER_OBJECTIVES.TXT", "info")
    for bit, lines in enumerate(listed):
        if not (district := value(lines, "cityDistrict")):
            continue
        place, kind = district_index[district.lower()], OBJECTIVES[value(lines, "objectiveTypeId")]
        counts[place, kind] = counts.get((place, kind), 0) + 1
        disguise = DISGUISES.get((value(lines, "lockName") or "").lower(), "") if value(lines, "lockType") == "Class" else ""
        objectives.append((bit, place, kind, counts[place, kind], disguise))
    # A number only where a district has more than one of its kind.
    rows = tuple((bit, f"{districts[place][0]} - {kind}" + (f" {number}" if counts[place, kind] > 1 else ""), kind, disguise)
                 for bit, place, kind, number, disguise in objectives)
    assert len({row[1] for row in rows}) == len(rows)
    steps = story_steps(game)

    WORLD.mkdir(exist_ok=True)
    write_module(WORLD / "level_data.py",
                 "LEGO City Undercover levels, from LEVELS/AREAS.TXT and EPISODES.TXT.\n\n"
                 "LEVELS: (number, English name, area file, area index, the Extra its Red Brick unlocks). The area index numbers\n"
                 "the save data's area records. The introduction in the Police Station comes first in the story and counts for\n"
                 "nothing.",
                 [("LEVELS", tuple(levels))], SCRIPT)
    write_module(WORLD / "character_data.py",
                 "LEGO City Undercover characters and vehicles, from CHARS/COLLECTION.TXT and the character files.\n\n"
                 "CHARACTERS: those that count towards 100%: (id, position in the game's collection table, unique English name,\n"
                 "whether it is a vehicle, shop price or 0 if the story gives it, LEVELS index of the level with its token or -1,\n"
                 "DISTRICTS index of the district with its token or -1).\n"
                 "STARTING: the ones a new game has.\n"
                 "COLLECTION_SIZE: the entries of COLLECTION.TXT, all of which are in the game's table.",
                 [("CHARACTERS", character_rows), ("STARTING", STARTING), ("COLLECTION_SIZE", position + 1)], SCRIPT)
    write_module(WORLD / "extra_data.py",
                 "LEGO City Undercover Extras, from LEGOLCUR_DX11.exe and LEVELS/AREAS.TXT.\n\n"
                 "EXTRAS: (English name, text label, saved bit, price, LEVELS index of the level with its Red Brick, or -1 if it is\n"
                 "in the city). Without the three ringtones a new game has.",
                 [("EXTRAS", tuple(extras))], SCRIPT)
    write_module(WORLD / "city_data.py",
                 "LEGO City Undercover's city, from STUFF/SCANNER/SCANNER_OBJECTIVES.TXT, JOBS/LCU.JOBDATAMAP and\n"
                 "LEGOLCUR_DX11.exe.\n\n"
                 "DISTRICTS: (English name, name in the files), in the order the game numbers them.\n"
                 "DISGUISES: the disguises Chase gets during the story, after the police uniform.\n"
                 "OBJECTIVE_COUNT: the entries of SCANNER_OBJECTIVES.TXT, all of which have a saved bit.\n"
                 "CITY_BRICKS: the objectives that give a Gold Brick: (saved bit, unique name, kind, disguise it needs or \"\").\n"
                 "STORY_STEPS: (variable in the script data, name).",
                 [("DISTRICTS", tuple(districts)), ("DISGUISES", tuple(DISGUISES.values())), ("OBJECTIVE_COUNT", len(listed)),
                  ("CITY_BRICKS", rows), ("STORY_STEPS", tuple(steps))], SCRIPT)
    sold = sum(entry[4] > 0 for entry in entries)
    print(f"{len(levels)} levels, {len(entries)} characters and vehicles ({sold} sold), {len(extras)} Extras, "
          f"{len(rows)} city Gold Bricks, {len(steps)} story steps")


if __name__ == "__main__":
    main()
