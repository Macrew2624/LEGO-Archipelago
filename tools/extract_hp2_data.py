"""Generates the LEGO Harry Potter: Years 5-7 world's data modules from the game's extracted files.

Usage: python tools/extract_hp2_data.py "<game folder>"

The game folder must hold the extracted .DAT contents (LEVELS/, CHARS/, STUFF/) next to harry2.exe. Writes
worlds/lego_harry_potter_2/level_data.py, character_data.py and extra_data.py.

Sources, where they differ from Years 1-4 (see extract_hp_data.py):
- LEVELS/AREAS.TXT: a story level is an area with three character tokens (char_token).
- LEVELS/LEVELS.TXT: the game numbers its rooms in another order than this file (see room_index).
- hp2_character_ids.py: character save indices, read from the running game, as no file has them.
- harry2.exe: the Extras and spell tables. A byte in the spell table marks the lessons that count towards 100%.
"""

import csv
import io
import pathlib
import re
import struct
import sys

from extract_batman_data import read_blocks, unique_names, write_module
from extract_hp_data import Exe, strip, value, values
from hp2_character_ids import CHARACTER_IDS

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORLD = ROOT / "worlds" / "lego_harry_potter_2"
SCRIPT = "extract_hp2_data.py"

STARTING = ("harry", "hermione", "ron")
# Abilities that Harry, Hermione and Ron lack, from the character files' keywords. Which puzzle needs which is not
# in readable data, so logic asks for all of them. "key" is the "techno" keyword (Griphook, Bogrod, Filch), and
# "neville" is the access only Neville has.
ABILITIES = ("dark_magic", "strength", "dig", "key", "teacher", "muggle", "slytherin", "hufflepuff", "ravenclaw",
             "neville")
FLAG_ABILITIES = {"darkmagic": "dark_magic", "super_strength": "strength", "can_always_dig": "dig", "techno": "key",
                  "teacher": "teacher"}
ACCESS_ABILITIES = {"muggle": "muggle", "slytherin": "slytherin", "hufflepuff": "hufflepuff",
                    "ravenclaw": "ravenclaw", "nevillesecuritydoor": "neville"}

# Tables in the executable (virtual addresses).
EXTRAS_TABLE, EXTRA_COUNT, EXTRA_SIZE = 0xD4CEE0, 24, 24
SPELL_TABLE, SPELL_COUNT, SPELL_SIZE = 0xD4E4E0, 52, 0x2C
SPELL_COUNTED, SPELL_LABEL = 4, 0x14

# Rooms whose file name does not read well. The rest are named after the file: 5GreatHall -> Year 5 Great Hall.
ROOM_NAMES = {
    "HubDiagon": "Diagon Alley", "HubJokeshop": "Joke Shop", "HubLeakyCauldron": "Leaky Cauldron",
    "HubRobeshop": "Robe Shop", "Knockturn": "Knockturn Alley", "AguaCharms": "Aguamenti Charms",
    "RORCorridor": "Room of Requirement Corridor", "HogsApproach": "Hogsmeade Approach",
    "HogsStation": "Hogsmeade Station", "KingsCross": "King's Cross", "RavenClawTower": "Ravenclaw Tower",
    "ForestHub": "Forest", "TentHub": "Tent", "TrialQuidditch": "Quidditch Trial",
}


def read_english(game: pathlib.Path) -> dict[str, str]:
    rows = csv.reader(io.StringIO((game / "STUFF/TEXT/TEXT.CSV").read_text("utf-8-sig", errors="replace")))
    return {row[0].upper(): row[3].strip() for row in list(rows)[1:] if len(row) > 3 and row[1] in ("All", "PC")}


def room_index(position: int) -> int:
    """The game's room index for a position in LEVELS.TXT. Compared with the running game's room table: it is filled
    backwards, and the test level at position 14 is left out."""
    assert position < 14 or 14 < position < 402, position
    return 403 - position if position > 14 else 402 - position


def year_name(year: int) -> str:
    """The files number the second part of Year 7 as 8."""
    return "Year 7 Part 2" if year == 8 else f"Year {year}"


def room_name(lines: list[str]) -> str:
    year, rest = re.fullmatch(r"(\d)(.+)", value(lines, "file")).groups()
    return f"{year_name(int(year))} {ROOM_NAMES.get(rest) or re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', rest)}"


def read_character(game: pathlib.Path, file: str, directory: str = "") -> dict:
    """Reads a character file in order: later lines override earlier ones and the inherited file, which can be a
    character that is never collectable, next to the one that names it."""
    result = {"label": None, "flags": set(), "access": set()}
    directory = CHARACTER_IDS[file][1] if file in CHARACTER_IDS else directory
    path = game / "CHARS" / directory / f"{file}.txt"
    for raw in path.read_text("latin-1").splitlines():
        line = strip(raw)
        if line.lower().startswith("anim_start"):
            break
        if not (match := re.match(r"([A-Za-z_]+)\s*(?:=\s*)?(.*)", line)):
            continue
        key, text = match.group(1).lower(), match.group(2).strip().strip('"')
        if key == "txt_file":
            result = read_character(game, text.lower(), directory)
        elif key in ("name", "name_char"):
            result["label"] = text.upper()
        elif key == "security_access":
            result["access"].add(text.lower())
        elif key in FLAG_ABILITIES:
            (result["flags"].discard if text.lower() == "off" else result["flags"].add)(key)
    return result


def abilities_of(character: dict) -> tuple[str, ...]:
    found = {FLAG_ABILITIES[flag] for flag in character["flags"]}
    found |= {ACCESS_ABILITIES[access] for access in character["access"] if access in ACCESS_ABILITIES}
    return tuple(ability for ability in ABILITIES if ability in found)


def main() -> None:
    game = pathlib.Path(sys.argv[1])
    english = read_english(game)
    exe = Exe(game / "harry2.exe")

    levels, bonus, chapters = [], [], {}
    for index, lines in enumerate(read_blocks(game / "LEVELS" / "AREAS.TXT", "area_start", "area_end")):
        file = value(lines, "file")
        tokens = tuple(token.lower() for token in values(lines, "char_token"))
        if tokens:
            assert len(tokens) == 3 and {"has_peril", "has_happytoken", "true_hero"} <= set(map(strip, lines)), file
            year = int(file[0])
            chapters[year] = chapters.get(year, 0) + 1
            levels.append((year, chapters[year], english[value(lines, "name").upper()], file.lower(), index, tokens))
        elif file.lower() == "bonus1":
            # It has no name in the game's text. It is complete once coin_total Studs are collected.
            bonus.append((f"{int(value(lines, 'coin_total')):,} Studs", file.lower(), index))
    assert chapters == {5: 6, 6: 6, 7: 6, 8: 6} and len(bonus) == 1, (chapters, bonus)

    room_blocks = [[strip(line) for line in block]
                   for block in read_blocks(game / "LEVELS" / "LEVELS.TXT", "level_start", "level_end")]
    positions = [value(lines, "file").lower() for lines in room_blocks]
    gold_bricks, students = (
        tuple((room_name(lines), room_index(position)) for position, lines in enumerate(room_blocks) if keyword in lines)
        for keyword in ("has_goldbrick", "has_peril"))
    assert (len(gold_bricks), len(students)) == (37, 36)  # What the completion counter adds up to.

    entries = []
    for order, line in enumerate(line for line in (game / "CHARS" / "COLLECTION.TXT").read_text("latin-1").splitlines()
                                 if re.match(r'\s*collect\s+"', line, re.I)):
        char_id, terms = re.match(r'\s*collect\s+"([^"]+)"(.*)', strip(line), re.I).groups()
        char_id = char_id.lower()
        if char_id.startswith("custom"):  # The player's own characters.
            continue
        prices = re.findall(r"buy_in_shop\s+(\d+)", terms, re.I)
        assert (not prices) == (char_id in STARTING), line
        character = read_character(game, char_id)
        entries.append((char_id, CHARACTER_IDS[char_id][0], english[character["label"]], abilities_of(character),
                        int(prices[-1]) if prices else None, order))
    assert {entry[0] for entry in entries} == set(CHARACTER_IDS) and len(entries) == 203
    names = unique_names([(entry[0], entry[2]) for entry in entries])
    character_rows = tuple((*entry[:2], names[entry[0]], *entry[3:]) for entry in entries)
    tokens = [token for level in levels for token in level[5]]
    assert len(set(tokens)) == len(tokens) and set(tokens) <= {entry[0] for entry in entries if entry[4]}, tokens

    brick_rooms = {cheat: position for position, lines in enumerate(room_blocks)
                   for cheat in values(lines, "redbrick_cheat")}
    extras = []
    for index in range(EXTRA_COUNT):
        pointer, price = struct.unpack("<II", exe.read(EXTRAS_TABLE + index * EXTRA_SIZE, 8))
        label = exe.string(struct.unpack("<I", exe.read(pointer, 4))[0])
        position = brick_rooms.pop(label, None)
        extras.append((english[label], label, index, price, None if position is None else room_index(position),
                       None if position is None else room_name(room_blocks[position])))
    assert not brick_rooms and sum(extra[4] is not None for extra in extras) == 20, brick_rooms

    bits, lessons = {}, []
    for bit in range(SPELL_COUNT):
        record = exe.read(SPELL_TABLE + bit * SPELL_SIZE, SPELL_SIZE)
        assert record[0] == bit, (bit, record)
        label = record[SPELL_LABEL:].split(b"\0")[0].decode("ascii")
        bits[label] = bit
        if record[SPELL_COUNTED]:
            name = english[label]
            lessons.append((name.capitalize() if name.isalpha() and name.isupper() else name, label, bit))
    assert len(lessons) == 14, lessons
    (sold,) = read_blocks(game / "STUFF" / "SPELLSHOP.TXT", "spellshop_start", "spellshop_end")
    spells = []
    for line in sold:
        if match := re.fullmatch(r"(\w+)\s+(\d+)", strip(line)):
            label = match.group(1)
            spells.append((english[label], label, bits[label], int(match.group(2))))
    assert len(spells) == 19, spells

    write_module(WORLD / "level_data.py",
                 "LEGO Harry Potter: Years 5-7 levels, from LEVELS/AREAS.TXT and LEVELS/LEVELS.TXT.\n\n"
                 "LEVELS: (year, chapter, English name, area file, area index, ids of the three characters whose tokens are\n"
                 "in it). The area index is the position in AREAS.TXT, which numbers the save data's area records. The game\n"
                 "numbers the second part of Year 7 as 8.\n"
                 "BONUS_LEVELS: (name, area file, area index).\n"
                 "GOLD_BRICK_ROOMS, STUDENT_ROOMS: (name, room index) of each hub room with a Gold Brick or Student in Peril.\n"
                 "The room index is the game's own, which is not the position in LEVELS.TXT.\n"
                 "TITLE_ROOM: the title screen's room index.",
                 [("LEVELS", tuple(levels)), ("BONUS_LEVELS", tuple(bonus)), ("GOLD_BRICK_ROOMS", gold_bricks),
                  ("STUDENT_ROOMS", students), ("TITLE_ROOM", room_index(positions.index("titles")))], SCRIPT)
    write_module(WORLD / "character_data.py",
                 "LEGO Harry Potter: Years 5-7 characters, from CHARS/COLLECTION.TXT, the character files and\n"
                 "tools/hp2_character_ids.py.\n\nCHARACTERS: (id, save index, unique English name, abilities the starting trio\n"
                 "lacks, shop price or None, COLLECTION.TXT order). The player's custom characters are left out.",
                 [("CHARACTERS", character_rows), ("ABILITIES", ABILITIES)], SCRIPT)
    write_module(WORLD / "extra_data.py",
                 "LEGO Harry Potter: Years 5-7 Extras, spells and lessons, from harry2.exe, LEVELS/LEVELS.TXT and\n"
                 "STUFF/SPELLSHOP.TXT.\n\n"
                 "EXTRAS: in shop order: (English name, text label, index in the exe's table, price, room index and room name\n"
                 "of its Red Brick, or None for the four that need no Red Brick).\n"
                 "SPELLS: the spells sold: (English name, text label, saved bit, price).\n"
                 "LESSONS: the lessons the completion counter counts: (English name, text label, saved bit).",
                 [("EXTRAS", tuple(extras)), ("SPELLS", tuple(spells)), ("LESSONS", tuple(lessons))], SCRIPT)
    print(f"{len(levels)} levels, {len(positions)} rooms, {len(character_rows)} characters, {len(extras)} Extras, "
          f"{len(spells)} spells, {len(lessons)} lessons")


if __name__ == "__main__":
    main()
