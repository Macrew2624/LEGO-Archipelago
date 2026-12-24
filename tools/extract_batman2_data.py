"""Generates the LEGO Batman 2: DC Super Heroes world's data modules from the game's extracted files.

Usage: python tools/extract_batman2_data.py "<game folder>"

The game folder must hold the extracted .DAT contents (LEVELS/, CHARS/, STUFF/). Writes worlds/lego_batman_2/level_data.py,
character_data.py, extra_data.py and hub_data.py.

Sources:
- LEVELS/AREAS.TXT: the levels and their text labels, in the order that numbers the save data's area records.
- LEVELS/EPISODES.TXT: the order of the story levels.
- LEVELS/GOTHAMCITY/BRICKPICKUPS.BINARY: the Gold Bricks, Red Bricks and Citizens in Peril in Gotham City.
- LEVELS/GOTHAMCITY/**/*.SF: which Gold Bricks are won in a race or by smashing a set of objects.
- LEVELS/GOTHAMCITY/AREAS/HUBGOLDDOOR*: the characters behind the Gold LEGO Doors and the Gold Bricks each door takes.
- CHARS/COLLECTION.TXT: the characters and vehicles, which ones are sold and for how much. The game numbers its collection
  table in this file's order. It gives out the characters' save indices while it starts, so the client reads those from that table.
- CHARS/<dir>/<file>.TXT: each character's text label and abilities.
- STUFF/TEXT/TEXT.CSV: English names.
- EXTRAS below: the Extras list, read from the running game, as LEGOBatman2.exe is encrypted on disk.
"""

import pathlib
import re
import sys

from extract_batman_data import unique_names, write_module
from extract_clone_wars_data import read_marked
from extract_hp_data import strip, value, values
from extract_pirates_data import read_english

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORLD = ROOT / "worlds" / "lego_batman_2"
SCRIPT = "extract_batman2_data.py"

# What Batman and Robin cannot do in any of their suits, by the character files' keywords. The game's own hints
# (HINT_* in TEXT.CSV) name who can do each. The levels don't say which collectible needs what.
ABILITIES = ("flight", "heat_vision", "green_lego", "deconstruct", "reconstruct", "underwater_strength", "flower_beds",
             "riddler_boxes", "joker_crates")
KEYWORD_ABILITIES = {"addon flyinghandleraddon": "flight", "ability laservision": "heat_vision", "ability greenlantern": "green_lego",
                     "ability deconstructor": "deconstruct", "ability constructor": "reconstruct",
                     "full_underwater_movement": "underwater_strength", "ability canuseslurpteleports": "flower_beds"}
# BUILDER_RIDDLERBOX.GIZ and BUILDER_JOKERCRATE.GIZ name the character that opens them.
OWN_ABILITIES = {"riddler": "riddler_boxes", "joker": "joker_crates"}

STARTING = ("batman", "robin")

# The Extras' text labels, in the order of their saved bits. The first, Friend Grab, is hidden and counts for nothing.
EXTRAS = ("FRIENDGRAB", "DISGUISES", "VINEGRAPPLES", "EXTRATOGGLE", "BEEPBEEP", "CHARACTER_STUDS", "STUD_MAGNET", "SCOREX2",
          "SCOREX4", "SCOREX6", "SCOREX8", "SCOREX10", "FASTBUILD", "DOOMEDRECOVERY", "MINIKIT_DETECTOR", "PERIL_DETECTOR",
          "POWERBRICK_DETECTOR", "GOLDBRICK_DETECTOR", "REGENERATE_HEARTS", "EXTRAHEARTS", "INVINCIBILITY")


class Characters:
    def __init__(self, game: pathlib.Path):
        # Characters refer to each other by file name, with or without a folder.
        self.paths = {}
        for path in sorted((game / "CHARS").rglob("*")):
            if path.suffix.lower() == ".txt":
                self.paths.setdefault(path.stem.lower(), path)

    def read(self, file: str) -> tuple[str | None, set[str]]:
        """A character file's text label and its keywords, with those of the file it inherits from."""
        name, keywords = None, set()
        path = self.paths[file.replace("\\", "/").rpartition("/")[2].lower().removesuffix(".txt")]
        for raw in path.read_text("latin-1").splitlines():
            words = re.sub(r'["=]', " ", strip(raw)).lower().split()
            if not words:
                continue
            if words[0] == "txt_file":
                inherited, more = self.read(words[1])
                name, keywords = inherited or name, keywords | more
            elif words[0] == "name" and len(words) > 1:
                name = words[1].upper()
            elif words[-1] in ("off", "suppress"):
                keywords.discard(" ".join(words[:-1]))
            else:
                keywords.add(" ".join(words))
        return name, keywords


def read_pickups(game: pathlib.Path) -> dict[str, list[tuple[int, int, int, int, int]]]:
    """Gotham City's pickups by kind: (number, x, z, price in Studs, Extra)."""
    text = (game / "LEVELS" / "GOTHAMCITY" / "BRICKPICKUPS.BINARY").read_bytes().decode("latin-1")
    pickups = {"GB": [], "RB": [], "PB": []}
    for match in re.finditer(r"(GB|RB|PB)=(\d+),P=<([-\d.]+),[-\d.]+,([-\d.]+)>,C=(\d+)(?:,I=(\d+))?", text):
        kind, number, x, z, price, extra = match.groups()
        pickups[kind].append((int(number), round(float(x)), round(float(z)), int(price) * 1000, int(extra or 0)))
    return {kind: sorted(rows) for kind, rows in pickups.items()}


def read_brick_sources(game: pathlib.Path) -> dict[int, str]:
    """How some Gold Bricks are won: "Race 1", or the objects to smash, such as "Cherry Trees"."""
    sources = {}
    for path in sorted((game / "LEVELS" / "GOTHAMCITY").rglob("*")):
        if path.suffix.lower() != ".sf":
            continue
        for number, kind, name in re.findall(r'SetGoldBrick="(\d+)(Race|Mult)(\w*)"', path.read_text("latin-1")):
            source = f"Race {path.parts[-3].upper().removeprefix('RACE')}" if kind == "Race" else \
                re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name)
            assert sources.setdefault(int(number), source) == source, (path, source)
    return sources


def main() -> None:
    game = pathlib.Path(sys.argv[1])
    english = read_english(game)
    characters = Characters(game)
    pickups = read_pickups(game)

    # The game gives no area record to the blocks that lack an "area_start", which read_marked skips.
    areas = [(value(lines, "name"), value(lines, "file"), lines) for lines in read_marked(game / "LEVELS" / "AREAS.TXT", "area")]
    area_index = {file.lower(): index for index, (_name, file, _lines) in enumerate(areas)}
    [episode] = read_marked(game / "LEVELS" / "EPISODES.TXT", "episode")
    levels = []
    for number, file in enumerate(values(episode, "area"), 1):
        name, _file, lines = areas[area_index[file.lower()]]
        assert {"true_hero", "has_peril"} < set(lines) and "no_completion_points" not in lines, file
        levels.append((f"Level {number}", english[name.upper()], file.lower(), area_index[file.lower()]))
    assert [level[3] for level in levels] == list(range(2, 17)), levels
    bonus_level = (english["BONUSGOTHAM"], area_index["bonusgotham"])
    assert bonus_level[1] == 17 and "no_completion_points" not in areas[17][2]

    doors = {}
    for folder in sorted((game / "LEVELS" / "GOTHAMCITY" / "AREAS").glob("HUBGOLDDOOR[0-9]*")):
        char_id = re.search(r'Checkpoint="(\w+)"', (folder / "AI" / "LEVEL.SF").read_text("latin-1"))[1].lower()
        doors[char_id] = int(re.search(r"GoldBricksRequired (\d+)", (folder / "SPELLITCONTROLLERS.TXT").read_text("latin-1"))[1])
    assert len(doors) == 16
    bonus_bricks = int(re.search(r"GoldBricksRequired (\d+)", (game / "LEVELS" / "GOTHAMCITY" / "AREAS" / "HUBGOLDDOORBONUS" /
                                                              "SPELLITCONTROLLERS.TXT").read_text("latin-1"))[1])

    entries, position = [], -1
    for line in (game / "CHARS" / "COLLECTION.TXT").read_text("latin-1").splitlines():
        if not (match := re.match(r'\s*collect\s+"([^"]+)"(.*)', strip(line), re.I)):
            continue
        position += 1  # In the game's own table.
        char_id, terms = match.group(1).lower(), match.group(2)
        price = re.search(r"buy_in_shop\s+(\d+)", terms, re.I)
        # The rest count for nothing: custom characters, minikit vehicles, a cheat code's and those everyone has.
        if not price and "story" not in terms.split():
            continue
        name, keywords = characters.read(char_id)
        if char_id in doors:
            place = "door"
        elif not price:
            place = "story"
        elif "hub_boss" in keywords:
            place = "boss"
        elif "flying_vehicle" in keywords:
            place = "aircraft"
        elif "floating_vehicle" in keywords:
            place = "boat"
        else:
            place = "car" if "vehicle" in keywords else "enemy"
        found = {ability for keyword, ability in KEYWORD_ABILITIES.items() if keyword in keywords} | {OWN_ABILITIES.get(char_id)}
        if place in ("car", "boat", "aircraft"):
            found = set()  # An aircraft flies too, but only in Gotham City.
        entries.append((char_id, position, english[name], tuple(ability for ability in ABILITIES if ability in found),
                        int(price.group(1)) if price else 0, place, doors.get(char_id, 0)))
    names = unique_names([(entry[0], entry[2]) for entry in entries])
    character_rows = tuple((*entry[:2], names[entry[0]], *entry[3:]) for entry in entries)
    places = [entry[5] for entry in entries]
    counts = {place: places.count(place) for place in dict.fromkeys(places)}
    assert (counts["story"], counts["door"], counts["boss"], counts["enemy"]) == (7, 16, 22, 5), counts
    assert len(entries) - counts["story"] == 69, counts
    assert not any(entry[3] for entry in entries if entry[0] in STARTING)

    extras = tuple((english[f"CHEAT_{EXTRAS[extra]}"], f"CHEAT_{EXTRAS[extra]}", extra, price, number)
                   for number, _x, _z, price, extra in sorted(pickups["RB"], key=lambda row: row[4]))
    assert [extra[2] for extra in extras] == list(range(1, 21))

    sources = read_brick_sources(game)
    bricks = tuple((number, sources.get(number, ""), x, z) for number, x, z, _price, _extra in pickups["GB"])
    perils = tuple((number, x, z) for number, x, z, _price, _extra in pickups["PB"])
    assert [brick[0] for brick in bricks] == [*range(137), *range(172, 189)] and [peril[0] for peril in perils] == list(range(137, 172))
    assert sorted(int(brick[1][5:]) for brick in bricks if brick[1].startswith("Race ")) == list(range(1, 17))
    # Each level gives one for the story, Super Hero, all minikits and its citizen; the bonus level gives one.
    assert 4 * len(levels) + 1 + len(bricks) + len(perils) == 250

    WORLD.mkdir(exist_ok=True)
    write_module(WORLD / "level_data.py",
                 "LEGO Batman 2: DC Super Heroes levels, from LEVELS/AREAS.TXT and EPISODES.TXT.\n\n"
                 "LEVELS: (number, English name, area file, area index). The area index numbers the save data's area records.\n"
                 "BONUS_LEVEL: (English name, area index, Gold Bricks its door takes).",
                 [("LEVELS", tuple(levels)), ("BONUS_LEVEL", (*bonus_level, bonus_bricks))], SCRIPT)
    write_module(WORLD / "character_data.py",
                 "LEGO Batman 2: DC Super Heroes characters and vehicles, from CHARS/COLLECTION.TXT and the character files.\n\n"
                 "CHARACTERS: the story's seven heroes and everything that is sold: (id, position in the game's collection table, unique\n"
                 "English name, abilities Batman and Robin lack in every suit, price or 0 if the story gives it, where it is sold, Gold\n"
                 'Bricks needed). It is sold behind a Gold LEGO Door ("door"), after beating it ("boss", "enemy") or where it is parked\n'
                 '("car", "boat", "aircraft"). Only those that are sold count towards 100%.\n'
                 "COLLECTION_SIZE: the entries of COLLECTION.TXT, all of which are in the game's table.",
                 [("CHARACTERS", character_rows), ("ABILITIES", ABILITIES), ("STARTING", STARTING),
                  ("COLLECTION_SIZE", position + 1)], SCRIPT)
    write_module(WORLD / "extra_data.py",
                 "LEGO Batman 2: DC Super Heroes Extras, from the running game and BRICKPICKUPS.BINARY.\n\n"
                 "EXTRAS: (English name, text label, saved bit, price, Red Brick number). Each is a Red Brick sold in Gotham City.",
                 [("EXTRAS", extras)], SCRIPT)
    write_module(WORLD / "hub_data.py",
                 "What Gotham City holds in LEGO Batman 2: DC Super Heroes, from BRICKPICKUPS.BINARY and the level scripts.\n\n"
                 'BRICKS: the Gold Bricks: (number, "Race <n>", the objects to smash, or "" if the scripts don\'t say, x, z).\n'
                 "PERILS: the Citizens in Peril: (number, x, z). Both kinds share one numbering.",
                 [("BRICKS", bricks), ("PERILS", perils)], SCRIPT)
    print(f"{len(levels)} levels, {counts}, {len(extras)} Extras, {len(bricks)} Gold Bricks, {len(perils)} citizens in Gotham City")


if __name__ == "__main__":
    main()
