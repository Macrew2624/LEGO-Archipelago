"""Generates the LEGO Harry Potter: Years 1-4 world's data modules from the game's extracted files.

Usage: python tools/extract_hp_data.py "<game folder>"

The game folder must hold the extracted .DAT contents (LEVELS/, CHARS/, STUFF/, __PATCH__/) next to
LEGOHarryPotter.exe. Writes worlds/lego_harry_potter/level_data.py, character_data.py and extra_data.py.

Sources:
- LEVELS/AREAS.TXT: every area in save order, with its text label and its three character tokens (char_token).
  A story level is an area named Y<year>...Prologue or Y<year>...Story that has tokens.
- LEVELS/LEVELS.TXT: every room in save order, which ones hold a Gold Brick (has_goldbrick) or a Student in Peril
  (has_peril), and the Extra each Red Brick is for (redbrick_cheat). All of these are saved per room.
- CHARS/CHARS.TXT and COLLECTION.TXT: character save indices, and which characters are sold and for how much.
- CHARS/<dir>/<file>.TXT: each character's text label and ability keywords.
- STUFF/TEXT/TEXT.CSV and __PATCH__/STUFF/TEXT/PATCH.CSV: English names. (ENGLISH.TXT is left over from LEGO Batman.)
- STUFF/SPELLSHOP.TXT: the spells sold and their prices.
- LEGOHarryPotter.exe: the Extras and spell tables. Its .data section is not encrypted on disk.
"""

import csv
import io
import pathlib
import re
import struct
import sys

from extract_batman_data import read_blocks, unique_names, write_module

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORLD = ROOT / "worlds" / "lego_harry_potter"
SCRIPT = "extract_hp_data.py"

STARTING = ("harry", "hermione", "ron")
# Abilities that Harry, Hermione and Ron lack, from the character files' keywords. Which puzzle needs which is not
# in readable data, so logic asks for all of them. "key" is Griphook's and Dobby's "techno" keyword.
ABILITIES = ("dark_magic", "strength", "dig", "key", "teacher", "muggle", "slytherin", "hufflepuff", "ravenclaw",
             "snake")
FLAG_ABILITIES = {"darkmagic": "dark_magic", "super_strength": "strength", "can_always_dig": "dig", "techno": "key",
                  "teacher": "teacher"}
ACCESS_ABILITIES = {"muggle", "slytherin", "hufflepuff", "ravenclaw", "snake"}

# Tables in the executable (virtual addresses), and what the completion counter at 0x430800 counts as a lesson.
EXTRAS_TABLE, EXTRA_COUNT, EXTRA_SIZE = 0xE061B0, 24, 20
SPELL_TABLE, SPELL_COUNT, SPELL_SIZE = 0xE0F8D8, 41, 0x28
LESSON_BITS = (14, 18, 23, 26, 27, 28, 29, 30, 31, 32, 33, 34, 37, 38, 39)
# The four big builds, in the order of their saved bits (one per year).
SUPER_BUILD_LABELS = ("SUPERKIT1", "SUPERKIT2", "SUPERKIT3", "SUPERKIT4")


def strip(line: str) -> str:
    return re.split(r"//|;", line)[0].strip()


def read_english(game: pathlib.Path) -> dict[str, str]:
    result = {}
    for file in ("STUFF/TEXT/TEXT.CSV", "__PATCH__/STUFF/TEXT/PATCH.CSV"):
        rows = csv.reader(io.StringIO((game / file).read_text("utf-8-sig", errors="replace")))
        for row in list(rows)[1:]:
            if len(row) > 3 and row[1] in ("All", "PC"):
                result[row[0].upper()] = row[3].strip()
    return result


def value(lines: list[str], key: str) -> str | None:
    for line in lines:
        if match := re.match(rf'{key}\s+"?([^"]+?)"?\s*$', strip(line), re.I):
            return match.group(1)
    return None


def values(lines: list[str], key: str) -> list[str]:
    return [match.group(1) for line in lines if (match := re.match(rf'{key}\s+"([^"]+)"', strip(line), re.I))]


def room_name(lines: list[str], english: dict[str, str]) -> str:
    """The room's English name, or for Hogwarts rooms, which have none, one made from the file name:
    Y3QuidditchTT -> Year 3 Quidditch (Past), as the TT rooms are Time-Turner visits."""
    if label := value(lines, "name"):
        return english[label.upper()]
    year, rest = re.fullmatch(r"Y(\d)(.+)", value(lines, "file")).groups()
    past = rest.endswith("TT")
    words = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", rest.removesuffix("TT"))
    return f"Year {year} {words}{' (Past)' if past else ''}"


class Characters:
    def __init__(self, game: pathlib.Path):
        self.game = game
        self.table = [(value(block, "dir"), value(block, "file"))
                      for block in read_blocks(game / "CHARS" / "CHARS.TXT", "char_start", "char_end")]
        self.index = {}
        for index, (_directory, file) in enumerate(self.table):
            self.index.setdefault(file.lower(), index)

    def read(self, file: str) -> dict:
        """Reads a character file in order: later lines override earlier ones and the inherited file."""
        result = {"label": None, "flags": set(), "access": set()}
        directory, name = self.table[self.index[file]]
        path = self.game / "CHARS" / directory.replace("\\", "/") / f"{name}.txt"
        for raw in path.read_text("latin-1").splitlines():
            line = strip(raw)
            if line.lower().startswith("anim_start"):
                break
            if not (match := re.match(r"([A-Za-z_]+)\s*(?:=\s*)?(.*)", line)):
                continue
            key, text = match.group(1).lower(), match.group(2).strip().strip('"')
            if key == "txt_file":
                result = self.read(text.lower())
            elif key in ("name", "name_char"):
                result["label"] = text.upper()
            elif key == "security_access":
                result["access"].add(text.lower())
            elif key in FLAG_ABILITIES:
                (result["flags"].discard if text.lower() == "off" else result["flags"].add)(key)
        return result


def abilities_of(character: dict) -> tuple[str, ...]:
    found = {FLAG_ABILITIES[flag] for flag in character["flags"]} | (character["access"] & ACCESS_ABILITIES)
    return tuple(ability for ability in ABILITIES if ability in found)


class Exe:
    def __init__(self, path: pathlib.Path):
        self.data = path.read_bytes()
        pe = struct.unpack_from("<I", self.data, 0x3C)[0]
        count, optional = struct.unpack_from("<H", self.data, pe + 6)[0], struct.unpack_from("<H", self.data, pe + 20)[0]
        base = struct.unpack_from("<I", self.data, pe + 52)[0]
        self.sections = []
        for i in range(count):
            address, raw_size, raw_offset = struct.unpack_from("<3I", self.data, pe + 24 + optional + i * 40 + 12)
            self.sections.append((base + address, raw_offset, raw_size))

    def offset(self, address: int) -> int:
        return next(address - start + raw for start, raw, size in self.sections if start <= address < start + size)

    def read(self, address: int, size: int) -> bytes:
        return self.data[self.offset(address):][:size]

    def string(self, address: int) -> str:
        return self.read(address, 64).split(b"\0")[0].decode("ascii")


def main() -> None:
    game = pathlib.Path(sys.argv[1])
    english = read_english(game)
    characters = Characters(game)
    exe = Exe(game / "LEGOHarryPotter.exe")

    areas = read_blocks(game / "LEVELS" / "AREAS.TXT", "area_start", "area_end")
    levels, bonus = [], []
    chapters = {}
    for index, lines in enumerate(areas):
        file = value(lines, "file")
        label = (value(lines, "name_char") or value(lines, "name") or file).upper()
        tokens = tuple(token.lower() for token in values(lines, "char_token"))
        if match := re.fullmatch(r"Y(\d)\w*(Prologue|Story)", file, re.I):
            if not tokens:
                continue  # A cutscene or lesson area.
            assert len(tokens) == 3, file
            year = int(match.group(1))
            chapters[year] = chapters.get(year, 0) + 1
            levels.append((year, chapters[year], english[label], file.lower(), index, tokens))
        elif file.lower() == "bonus":
            bonus.append((english[label], file.lower(), index))
    assert chapters == {1: 6, 2: 6, 3: 6, 4: 6} and len(bonus) == 1, (chapters, bonus)

    room_blocks = read_blocks(game / "LEVELS" / "LEVELS.TXT", "level_start", "level_end")
    rooms = [value(lines, "file") for lines in room_blocks]
    builder = tuple((f"Builder Level {number}", rooms.index(f"BuilderMagic{number:02}")) for number in range(1, 11))
    gold_bricks, students = (
        tuple((room_name(lines, english), index) for index, lines in enumerate(room_blocks) if keyword in lines)
        for keyword in ("has_goldbrick", "has_peril"))
    assert (len(gold_bricks), len(students)) == (37, 26)  # What the completion counter adds up to.

    entries = []
    for order, line in enumerate(line for line in (game / "CHARS" / "COLLECTION.TXT").read_text("latin-1").splitlines()
                                 if re.match(r'\s*collect\s+"', line, re.I)):
        char_id, terms = re.match(r'\s*collect\s+"([^"]+)"(.*)', strip(line), re.I).groups()
        char_id = char_id.lower()
        if char_id.startswith("custom"):  # The player's own characters.
            continue
        price = re.search(r"buy_in_shop\s+(\d+)", terms, re.I)
        assert (price is None) == (char_id in STARTING), line
        character = characters.read(char_id)
        entries.append((char_id, characters.index[char_id], english[character["label"]], abilities_of(character),
                        int(price.group(1)) if price else None, order))
    names = unique_names([(entry[0], entry[2]) for entry in entries])
    character_rows = tuple((*entry[:2], names[entry[0]], *entry[3:]) for entry in entries)
    tokens = [token for level in levels for token in level[5]]
    assert len(set(tokens)) == len(tokens) and set(tokens) <= {entry[0] for entry in entries if entry[4]}, tokens

    brick_rooms = {cheat: index for index, lines in enumerate(room_blocks)
                   for cheat in values(lines, "redbrick_cheat")}
    extras = []
    for index in range(EXTRA_COUNT):
        pointer, price = struct.unpack("<II", exe.read(EXTRAS_TABLE + index * EXTRA_SIZE, 8))
        label = exe.string(struct.unpack("<I", exe.read(pointer, 4))[0])
        room = brick_rooms.pop(label, None)
        extras.append((english[label], label, index, price, room,
                       None if room is None else room_name(room_blocks[room], english)))
    assert not brick_rooms and sum(extra[4] is not None for extra in extras) == 20, brick_rooms

    bits = {}
    for bit in range(SPELL_COUNT):
        record = exe.read(SPELL_TABLE + bit * SPELL_SIZE, SPELL_SIZE)
        assert record[3] in (bit, 0xFF) or bit == 0, (bit, record)
        bits[record[0x14:].split(b"\0")[0].decode("ascii")] = bit
    lessons = tuple((english[label], label, bit) for label, bit in bits.items() if bit in LESSON_BITS)
    assert len(lessons) == len(LESSON_BITS), bits
    (sold,) = read_blocks(game / "STUFF" / "SPELLSHOP.TXT", "spellshop_start", "spellshop_end")
    spells = []
    for line in sold:
        if match := re.fullmatch(r"(\w+)\s+(\d+)", strip(line)):
            label = match.group(1)
            spells.append((english.get(label, label.title()), label, bits[label], int(match.group(2))))
    assert len(spells) == 18, spells

    write_module(WORLD / "level_data.py",
                 "LEGO Harry Potter: Years 1-4 levels, from LEVELS/AREAS.TXT and LEVELS/LEVELS.TXT.\n\n"
                 "LEVELS: (year, chapter, English name, area file, area index, ids of the three characters whose tokens are\n"
                 "in it). The area index is the position in AREAS.TXT, which numbers the save data's area records.\n"
                 "BONUS_LEVELS: (English name, area file, area index).\n"
                 "BUILDER_LEVELS: (name, room index). The room index is the position in LEVELS.TXT.\n"
                 "GOLD_BRICK_ROOMS, STUDENT_ROOMS: (name, room index) of each hub room with a Gold Brick or Student in Peril.\n"
                 "TITLE_ROOM: the title screen's room index.\n"
                 "SUPER_BUILDS: the big build of each year, in the order of the saved bits.",
                 [("LEVELS", tuple(levels)), ("BONUS_LEVELS", tuple(bonus)), ("BUILDER_LEVELS", builder),
                  ("GOLD_BRICK_ROOMS", gold_bricks), ("STUDENT_ROOMS", students),
                  ("TITLE_ROOM", rooms.index("titles")),
                  ("SUPER_BUILDS", tuple(english[label] for label in SUPER_BUILD_LABELS))], SCRIPT)
    write_module(WORLD / "character_data.py",
                 "LEGO Harry Potter: Years 1-4 characters, from CHARS/CHARS.TXT, CHARS/COLLECTION.TXT and the character\n"
                 "files.\n\nCHARACTERS: (id, save index in CHARS.TXT, unique English name, abilities the starting trio lacks,\n"
                 "shop price or None, COLLECTION.TXT order). The player's custom characters are left out.",
                 [("CHARACTERS", character_rows), ("ABILITIES", ABILITIES)], SCRIPT)
    write_module(WORLD / "extra_data.py",
                 "LEGO Harry Potter: Years 1-4 Extras, spells and lessons, from LEGOHarryPotter.exe, LEVELS/LEVELS.TXT and\n"
                 "STUFF/SPELLSHOP.TXT.\n\n"
                 "EXTRAS: in shop order: (English name, text label, index in the exe's table, price, room index and room name\n"
                 "of its Red Brick, or None for the four that need no Red Brick).\n"
                 "SPELLS: the spells sold: (English name, text label, saved bit, price).\n"
                 "LESSONS: the lessons the completion counter counts: (English name, text label, saved bit).",
                 [("EXTRAS", tuple(extras)), ("SPELLS", tuple(spells)), ("LESSONS", lessons)], SCRIPT)
    print(f"{len(levels)} levels, {len(rooms)} rooms, {len(character_rows)} characters, {len(extras)} Extras, "
          f"{len(spells)} spells, {len(lessons)} lessons")


if __name__ == "__main__":
    main()
