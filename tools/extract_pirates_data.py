"""Generates the LEGO Pirates of the Caribbean world's data modules from the game's extracted files.

Usage: python tools/extract_pirates_data.py "<game folder>"

The game folder must hold the extracted .DAT contents (LEVELS/, CHARS/, STUFF/) next to LEGOPirates.exe. Writes
worlds/lego_pirates/level_data.py, character_data.py and extra_data.py.

Sources:
- LEVELS/AREAS.TXT: the levels and their text labels. The game keeps the hub, the 20 story levels and The Ride, and
  numbers the save data's area records after that.
- LEVELS/EPISODES.TXT: the order of the story levels. LEVELS/LEVELS.TXT: the hub rooms with a Gold Brick (has_goldbrick).
- <level>/COMPASS.TXT: the items found with Jack's compass, eight in each story level.
- CHARS/PIRATES_*.APJ: this game has no CHARS.TXT. The character lists in these files, one after another, give the save
  indices.
- CHARS/COLLECTION.TXT: the characters that belong to the story, and the ones that are sold and for how much.
- CHARS/<dir>/<file>.TXT: each character's text label, items and ability keywords.
- STUFF/TEXT/TEXT.CSV: English names.
- LEGOPirates.exe: the Extras table. Its .data section is not encrypted on disk.
"""

import csv
import io
import pathlib
import re
import struct
import sys

from extract_batman_data import unique_names, write_module
from extract_clone_wars_data import read_marked
from extract_hp_data import Exe, strip, value, values

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORLD = ROOT / "worlds" / "lego_pirates"
SCRIPT = "extract_pirates_data.py"

STARTING = ("jacksparrow_captain", "willturner")  # A new save has these two.
# In save order. The numbers are the save index of the first character in each list, checked against the running game.
CHARACTER_LISTS = (("VEHICLES", 0, "ROWINGBOAT"), ("CREATURES", 70, "LEGO_Dog"), ("FACES", 106, "FACE_WILLTURNER"),
                   ("MISC", 172, "PirateMap"), ("SMALL", 188, "CabinBoy"), ("MINIFIG", 202, "WillTurner"))
CHARACTER_COUNT = 391
# Abilities that Jack and Will lack, from the character files' keywords and items. Which puzzle needs which is not in
# readable data, so logic asks for all of them.
ABILITIES = ("strength", "high_jump", "dig", "small_access", "repair", "gun", "explosives", "whip", "scream",
             "underwater", "cursed", "dutchman_access", "parrot", "eyeball", "triton_sword")
KEYWORD_ABILITIES = {"super_strength": "strength", "high_jump_double": "high_jump", "can_always_dig": "dig",
                     "teleport": "small_access", "has_whip": "whip", "can_scream": "scream",
                     "full_underwater_movement": "underwater", "ability iscursed": "cursed",
                     "ability canuseslurpteleports": "dutchman_access"}
ITEM_ABILITIES = {"spade": "dig", "hammerdefault": "repair", "pistolbrown": "gun", "pistolbig_marty": "gun",
                  "redcoat_rifle": "gun", "jack_bomb": "explosives", "jacobybomb": "explosives",
                  "cottonsparrot": "parrot", "lego_parrot": "parrot", "eyeball": "eyeball",
                  "tritonsword": "triton_sword"}

EXTRAS_TABLE, EXTRA_COUNT, EXTRA_SIZE = 0xC8E948, 20, 24  # Virtual address.


def read_english(game: pathlib.Path) -> dict[str, str]:
    rows = csv.reader(io.StringIO((game / "STUFF" / "TEXT" / "TEXT.CSV").read_text("utf-8-sig", errors="replace")))
    return {row[0].upper(): row[3].strip() for row in list(rows)[1:] if len(row) > 3 and row[1] in ("All", "PC")}


def read_character_list(path: pathlib.Path) -> list[tuple[str, str]]:
    """The (folder, file) of every character in an .APJ file: its last list, after the shared animations."""
    data = path.read_bytes()
    start = data.rindex(b"OLST")
    entries = [(match.group(1).decode(), match.group(2).decode()) for match in
               re.finditer(rb"MOBJ\0{6}.{4}([^\0]+\\)\0.{4}([^\0]+)\0", data[start:], re.S)]
    assert data[start + 5] == 4 and struct.unpack_from("<H", data, start + 7)[0] == len(entries), path
    return entries


class Characters:
    def __init__(self, game: pathlib.Path):
        self.game = game
        self.table = []
        for name, first, first_file in CHARACTER_LISTS:
            assert len(self.table) == first, (name, len(self.table))
            self.table += read_character_list(game / "CHARS" / f"PIRATES_{name}.APJ")
            assert self.table[first][1] == first_file, self.table[first]
        assert len(self.table) == CHARACTER_COUNT, len(self.table)
        self.index = {}
        for index, (_directory, file) in enumerate(self.table):
            self.index.setdefault(file.lower(), index)

    def read(self, file: str) -> dict:
        """A character file's label, keywords and items: later lines override earlier ones and the inherited file."""
        result = {"name": None, "keywords": set(), "items": set()}
        directory, name = self.table[self.index[file]]
        path = self.game / "CHARS" / directory.replace("\\", "/") / f"{name}.txt"
        for raw in path.read_text("latin-1").splitlines():
            line = strip(raw)
            if line.lower().startswith("anim_start"):
                break
            if not (match := re.match(r"([A-Za-z_]+)\s*(?:=\s*)?(.*)", line)):
                continue
            key, words = match.group(1).lower(), match.group(2).replace('"', " ").lower().split()
            if key == "txt_file":
                result = self.read(words[0])
            elif key == "name":
                result["name"] = words[0].upper()
            elif key == "clear_default_items":
                result["items"].clear()
            elif key == "default_item":
                result["items"].add(words[0])
            else:
                keyword = f"ability {words[0]}" if key == "ability" else key
                (result["keywords"].discard if words[-1:] == ["off"] else result["keywords"].add)(keyword)
        return result


def abilities_of(character: dict) -> tuple[str, ...]:
    found = {ability for keyword, ability in KEYWORD_ABILITIES.items() if keyword in character["keywords"]}
    found |= {ability for item, ability in ITEM_ABILITIES.items() if item in character["items"]}
    return tuple(ability for ability in ABILITIES if ability in found)


def main() -> None:
    game = pathlib.Path(sys.argv[1])
    english = read_english(game)
    characters = Characters(game)
    exe = Exe(game / "LEGOPirates.exe")

    # The game's area table: the hub, the 20 story levels in this file's order, then The Ride. The rest are leftovers.
    blocks = read_marked(game / "LEVELS" / "AREAS.TXT", "area")
    ride = next(index for index, lines in enumerate(blocks) if value(lines, "file") == "TheRide")
    areas = blocks[:ride + 1]
    assert len(areas) == 22 and value(areas[0], "file") == "Hub", len(areas)
    area_index = {value(lines, "file").lower(): index for index, lines in enumerate(areas)}

    levels, episodes = [], []
    for number, lines in enumerate(read_marked(game / "LEVELS" / "EPISODES.TXT", "episode"), 1):
        episodes.append(english[f"EPISODE{number}"])
        assert value(lines, "name").upper() == f"EPISODE{number}"
        for part, name in enumerate(values(lines, "area"), 1):
            area = areas[area_index[name.lower()]]
            compass = game / "LEVELS" / value(area, "dir").replace("\\", "/") / "COMPASS.TXT"
            assert "true_hero" in area and values(area, "minikit"), name
            assert len(read_marked(compass, "trail")) == 8, name
            levels.append((f"Film {number}-{part}", english[value(area, "name").upper()], name.lower(),
                           area_index[name.lower()]))
    assert [level[3] for level in levels] == list(range(1, 21)), levels
    ride_level = (english[value(areas[21], "name").upper()], "theride", 21)
    level_index = {level[2]: index for index, level in enumerate(levels)}

    gold_bricks = []
    for room, lines in enumerate(read_marked(game / "LEVELS" / "LEVELS.TXT", "level")):
        if "has_goldbrick" in lines:
            gold_bricks.append((value(lines, "file"), room))
    # Matches the running game's room table.
    assert gold_bricks == [("Hub_A", 2), ("Hub_B", 4), ("Hub_C", 6), ("Hub_D", 8)], gold_bricks

    entries = []
    for line in (game / "CHARS" / "COLLECTION.TXT").read_text("latin-1").splitlines():
        if not (match := re.match(r'\s*collect\s+"([^"]+)"(.*)', strip(line), re.I)):
            continue
        char_id, terms = match.group(1).lower(), match.group(2)
        price = re.search(r"buy_in_shop\s+(\d+)", terms, re.I)
        # The rest are the custom characters, a cheat code character and a minikit, which count for nothing.
        if price is None and not re.search(r"\bstory\b", terms, re.I):
            continue
        area = re.search(r'area_complete\s+"([^"]+)"', terms, re.I)
        character = characters.read(char_id)
        entries.append((char_id, characters.index[char_id], english[character["name"]], abilities_of(character),
                        int(price.group(1)) if price else 0, level_index[area.group(1).lower()] if area else -1))
    names = unique_names([(entry[0], entry[2]) for entry in entries])
    character_rows = tuple((*entry[:2], names[entry[0]], *entry[3:]) for entry in entries)
    ids = {entry[0]: entry[1] for entry in entries}
    # The running game's counter: 43 sold characters.
    assert len(character_rows) == len(ids) == 79 and sum(entry[4] > 0 for entry in entries) == 43, len(character_rows)
    assert all((entry[4] > 0) == (entry[5] >= 0) for entry in entries)
    assert [ids[name] for name in STARTING] == [208, 202], ids

    extras = []
    for index in range(EXTRA_COUNT):
        pointer, price = struct.unpack_from("<II", exe.read(EXTRAS_TABLE + index * EXTRA_SIZE, EXTRA_SIZE))
        label = exe.string(struct.unpack("<I", exe.read(pointer, 4))[0])
        extras.append((english[label.upper()], label, index, price))

    write_module(WORLD / "level_data.py",
                 "LEGO Pirates of the Caribbean levels, from LEVELS/AREAS.TXT, EPISODES.TXT and LEVELS.TXT.\n\n"
                 "EPISODES: the films' names.\n"
                 "LEVELS: (film and number, English name, area file, area index). The area index numbers the save data's area\n"
                 "records.\n"
                 "RIDE: the bonus level: (English name, area file, area index).\n"
                 "HUB_GOLD_BRICKS: the hub rooms with a Gold Brick: (room file, room index in LEVELS.TXT).",
                 [("EPISODES", tuple(episodes)), ("LEVELS", tuple(levels)), ("RIDE", ride_level),
                  ("HUB_GOLD_BRICKS", tuple(gold_bricks))], SCRIPT)
    write_module(WORLD / "character_data.py",
                 "LEGO Pirates of the Caribbean characters, from CHARS/PIRATES_*.APJ, CHARS/COLLECTION.TXT and the character\n"
                 "files.\n\n"
                 "CHARACTERS: the story's characters and the ones that are sold: (id, save index, unique English name,\n"
                 "abilities Jack and Will lack, shop price or 0, LEVELS index of the level that puts it on sale or -1).",
                 [("CHARACTERS", character_rows), ("ABILITIES", ABILITIES), ("STARTING", STARTING)], SCRIPT)
    write_module(WORLD / "extra_data.py",
                 "LEGO Pirates of the Caribbean Extras, from LEGOPirates.exe.\n\n"
                 "EXTRAS: (English name, text label, saved bit, price). Each is a Red Hat in the hub.",
                 [("EXTRAS", tuple(extras))], SCRIPT)
    print(f"{len(levels)} levels, {len(gold_bricks)} hub Gold Bricks, {len(character_rows)} characters, "
          f"{len(extras)} Extras")


if __name__ == "__main__":
    main()
