"""Generates the LEGO Indiana Jones 2 world's data modules from the game's extracted files.

Usage: python tools/extract_indy2_data.py "<game folder>"

The game folder must hold the extracted .DAT contents (LEVELS/, CHARS/, STUFF/) next to LEGOIndy2.exe. Writes
worlds/lego_indiana_jones_2/level_data.py, character_data.py and extra_data.py.

Sources:
- LEVELS/LEVELS.TXT: every room in save order, its kind (story, treasure, bonus or super bonus) and its name label.
- LEVELS/AREAS.TXT: which hub each room belongs to.
- LEVELS/<hub>/.../<treasure level>.GIZ: the abilities its hints ask for (FREEPLAY_*).
- LEVELS/<hub>/<hub room>/AI/LEVEL.SCP: the characters that only appear after something is done in the hub.
- LEVELS/<hub>/<hub room>/<hub room>.TXT: the hub's races and the vehicles they use.
- CHARS/CHARS.TXT: the characters in save order. CHARS/COLLECTION.TXT: which hub sells each, and for how much.
- CHARS/<dir>/<file>.TXT: each character's name label.
- tools/indy2_abilities.py: each character's abilities, read from the running game.
- STUFF/TEXT/TEXT.CSV: English names.
- LEGOIndy2.exe: the Extras tables. Its .data section is not encrypted on disk.
"""

import csv
import io
import pathlib
import re
import struct
import sys

from extract_batman_data import write_module
from extract_clone_wars_data import read_marked
from extract_hp_data import Exe, strip, value
from indy2_abilities import ABILITY_BITS

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORLD = ROOT / "worlds" / "lego_indiana_jones_2"
SCRIPT = "extract_indy2_data.py"

# (area, short name used in check names, hub room, races: the item vehicles each hub's races use, as character files).
# A race start names placed vehicles; the ones left out (camels, rafts, the seaplane) are never sold, so always free.
HUBS = (
    ("Raiders", "Raiders", "RaidersHub_A", ("jeepGunner", "enemySpdBoat_Green", "enemySpdBoat_Blue", "dc3")),
    ("Temple", "Temple", "TempleHub_A", ("Rickshaw", "tractor", "junkBoat", "laoChePlaneSmall", "stuntPlane")),
    ("Crusade", "Crusade", "CrusadeHub_A",
     ("spdBoatVenice", "enemySpdBoat_Green", "bikeNside", "zepplinIndy2", "BiPlane")),
    ("Skull1", "Skull 1", "USAHub_A", ("hotrod", "Fridge_car", "sabreJet")),
    ("Skull2", "Skull 2", "SouthAmericaHub_A", ("motorbikeEasyRide", "nascars", "nascarsP2", "BiPlane")),
    ("Skull3", "Skull 3", "AkatorHub_A", ("carBoat", "jeepGunner_Green", "UFOrider")),
)
RACES = (4, 4, 4, 3, 4, 4)  # Races found in each hub, checked below so that a changed file is noticed.
# A new game owns these, or the hub starts with them.
STARTING = ("indianajones", "chuck", "indianajones_dj", "willie_singer", "salah_fez", "indianajones_cs", "mac")
# In the collection, but in no hub's list, so the game neither offers nor counts them.
UNUSED_OUTFITS = ("marion_cairo", "marion_nightgown", "marion_eveningdress", "salah_desert")
# Ability names, in the order of the bits the game keeps for each character, and the hint each one has.
ABILITIES = ("whip", "explosives", "female", "book", "dig", "repair", "thuggee", "enemy", "small", "skull", "sleep",
             "perfume", "gun", "sword", "spear", "staff")
HINTS = {"SILVER": "explosives", "SWORD": "sword", "STAFF": "staff", "SPEAR": "spear", "WHIP": "whip", "DIG": "dig",
         "BOOK": "book", "GUN": "gun", "JUMP": "female", "MECH": "repair", "SECURITY": "enemy", "SKULL": "skull",
         "THUGGEE": "thuggee", "SMALL": "small", "PERFUME": "perfume", "BLACK": "sleep"}
CHARACTER_COUNT, ROOM_COUNT = 493, 236

EXTRA_NAMES, HUB_EXTRAS, EXTRAS_LIST, EXTRA_PRICES = 0xDFB180, 0xDFC908, 0xDFCE80, 0xE0CF18  # Virtual addresses.


def read_english(game: pathlib.Path) -> dict[str, str]:
    rows = csv.reader(io.StringIO((game / "STUFF" / "TEXT" / "TEXT.CSV").read_text("utf-8-sig", errors="replace")))
    return {row[0].upper(): row[3].strip() for row in list(rows)[1:] if len(row) > 3 and row[1] in ("All", "PC")}


class Characters:
    def __init__(self, game: pathlib.Path):
        self.game = game
        self.table = [(value(lines, "dir"), value(lines, "file"))
                      for lines in read_marked(game / "CHARS" / "CHARS.TXT", "char")]
        assert len(self.table) == CHARACTER_COUNT, len(self.table)
        self.index = {}
        for index, (_directory, file) in enumerate(self.table):
            self.index.setdefault(file.lower(), index)

    def label(self, file: str) -> str | None:
        """A character's name label: its own, or else that of the file it is based on."""
        result = None
        directory, name = self.table[self.index[file.lower()]]
        path = self.game / "CHARS" / directory.replace("\\", "/") / f"{name}.txt"
        for raw in path.read_text("latin-1").splitlines():
            if not (match := re.match(r"([A-Za-z_]+)\s*(?:=\s*)?(.*)", strip(raw))):
                continue
            key, words = match.group(1).lower(), match.group(2).replace('"', " ").split()
            if key == "txt_file":
                result = self.label(words[0])
            elif key == "name":
                result = words[0].upper()
        return result


def abilities_of(file: str) -> tuple[str, ...]:
    return tuple(ability for bit, ability in enumerate(ABILITIES) if ABILITY_BITS.get(file, 0) >> bit & 1)


def hub_folder(game: pathlib.Path, rooms: list, name: str) -> pathlib.Path:
    room = next(lines for lines in rooms if (value(lines, "file") or "").lower() == name.lower())
    return game / "LEVELS" / value(room, "dir").replace("\\", "/")


def scripted_characters(script: str) -> tuple[set[str], set[str]]:
    """The placed characters that the hub's script brings in, or puts on sale, only once something is done, and those
    that wait for a race when the hub loads."""
    found, after_race = set(), set()
    for name, body in re.findall(r"(?ims)^\s*state\s+\"?(\w+)\"?\s*$(.*?)(?=^\s*state\s|\Z)", script):
        conditions = []
        for line in map(strip, body.splitlines()):
            if re.match(r"if\b", line, re.I) and not re.search(r"\bgoto\b", line, re.I):
                conditions.append(line.lower())
            elif re.match(r"endif\b", line, re.I):
                del conditions[-1:]
            elif match := re.match(r"(?:activate|addpurchase)\s+character=(\w+)", line, re.I):
                if name.lower() != "base" or conditions:
                    found.add(match.group(1).lower())
                if any("race" in condition for condition in conditions):
                    after_race.add(match.group(1).lower())
    return found, after_race


def main() -> None:
    game = pathlib.Path(sys.argv[1])
    english = read_english(game)
    characters = Characters(game)
    exe = Exe(game / "LEGOIndy2.exe")

    # The game leaves its test rooms out of the table that numbers the save data.
    rooms = [lines for lines in read_marked(game / "LEVELS" / "LEVELS.TXT", "level") if "test_level" not in lines]
    assert len(rooms) == ROOM_COUNT, len(rooms)
    room_index = {}
    for index, lines in enumerate(rooms):
        if name := value(lines, "file"):
            room_index.setdefault(name.lower(), index)
    areas = {(value(lines, "file") or "").lower(): lines
             for lines in read_marked(game / "LEVELS" / "AREAS.TXT", "area")}

    hubs, levels = [], []
    for hub, (area, short, _room, _vehicles) in enumerate(HUBS):
        lines = areas[area.lower()]
        hubs.append((short, english[value(lines, "name_char").upper()]))
        counts = {}
        for name in re.findall(r'(?im)^level\s+"(\w+)"', "\n".join(map(strip, lines))):
            if name.lower() not in room_index:
                continue  # A test room.
            room = rooms[room_index[name.lower()]]
            if "counts_to_completion" not in room:
                continue
            kind = next(kind for flag, kind in (("story_level", "Story"), ("freeplay_level", "Treasure"),
                                                ("super_bonus_level", "Super Bonus"), ("bonus_level", "Bonus"))
                        if flag in room)
            counts[kind] = counts.get(kind, 0) + 1
            hints = ()
            if kind == "Treasure":
                folder = game / "LEVELS" / value(room, "dir").replace("\\", "/")
                data = b"".join(path.read_bytes() for path in sorted(folder.glob("*.GIZ")))
                found = {name.decode() for name in re.findall(rb"FREEPLAY_([A-Z]+)", data.upper())}
                # The levels played in vehicles have no hints.
                hints = tuple(sorted(HINTS[hint] for hint in found)) or ("vehicle",)
            levels.append((hub, kind, counts[kind], english[value(room, "name_char").upper()], name,
                           room_index[name.lower()], hints))
        assert counts == {"Story": 5, "Treasure": 5, "Bonus": 5, "Super Bonus": 1}, (area, counts)
    kinds = ("Story", "Treasure", "Bonus", "Super Bonus")
    levels.sort(key=lambda level: (kinds.index(level[1]), level[0], level[2]))
    tutorials = tuple((number, room_index[f"tutorialbuilder{number + 1}"]) for number in range(1, 5))
    assert [room for _number, room in tutorials] == [179, 180, 181, 182], tutorials

    # What each hub sells. A character sold in several hubs is bought in each.
    sold, vehicle = [], False
    area_hub = {area.lower(): index for index, (area, *_rest) in enumerate(HUBS)}
    for line in (game / "CHARS" / "COLLECTION.TXT").read_text("latin-1").splitlines():
        if re.match(r";\s*\w+ (?:vehicles|characters?)\b", line, re.I):
            vehicle = "vehicle" in line.lower()
        if not (match := re.match(r'\s*collect\s+"([^"]+)"(.*)', strip(line), re.I)):
            continue
        price = re.search(r"buy_in_shop\s+(\d+)", match.group(2), re.I)
        area = re.search(r'area_complete\s+"([^"]+)"', match.group(2), re.I)
        if price and area and area.group(1).lower() in area_hub:
            sold.append((match.group(1).lower(), area_hub[area.group(1).lower()], int(price.group(1)), vehicle,
                         "100_percent" not in match.group(2).lower()))

    folders = [hub_folder(game, rooms, room) for _area, _short, room, _vehicles in HUBS]
    scripted = []
    for (area, _short, room, _vehicles), folder, races in zip(HUBS, folders, RACES):
        scripted.append(scripted_characters((folder / "AI" / "LEVEL.SCP").read_text("latin-1")))
        assert len(re.findall(r"(?im)^\s*gaterace_start", (folder / f"{room}.TXT").read_text("latin-1"))) == races, area
    ids = list(dict.fromkeys(entry[0] for entry in sold))
    data, purchases = {}, []
    for file in ids:
        is_vehicle = next(entry[3] for entry in sold if entry[0] == file)
        data[file] = (file, characters.index[file], english[characters.label(file)], abilities_of(file), is_vehicle)
    for file, hub, price, _vehicle, counted in sold:
        if not counted or file in UNUSED_OUTFITS:
            continue
        # Every vehicle for sale waits for a message; only a race, which needs vehicles, makes a difference to logic.
        names_in_script = scripted[hub][1] if data[file][4] else scripted[hub][0]
        purchases.append((file, hub, price, any(re.sub(r"_\d$", "", name) == file for name in names_in_script)))
    also_sold = tuple((file, hub) for file, hub, _price, _vehicle, counted in sold
                      if not counted and file not in UNUSED_OUTFITS)
    rows = tuple(entry for entry in data.values() if entry[0] not in UNUSED_OUTFITS)

    extras = []
    names = {exe.string(struct.unpack("<I", exe.read(struct.unpack("<I", exe.read(EXTRAS_LIST + index * 28, 4))[0], 4))[0]): index
             for index in range(19)}
    for index in range(18):
        where, reference, mask = struct.unpack("<III", exe.read(HUB_EXTRAS + index * 12, 12))
        hub, slot = where & 0xFFFF, where >> 16
        assert mask == 1 << index and index == hub * 3 + slot, index
        label = exe.string(struct.unpack("<I", exe.read(EXTRA_NAMES + (reference & 0xFFFF) * 16, 4))[0])
        price = struct.unpack("<I", exe.read(EXTRA_PRICES + index * 4, 4))[0]
        extras.append((english[label.upper()], label, index, names[label], hub, price))

    # The running game's completion counter: 78 characters and 48 vehicles.
    vehicles = {entry[0] for entry in rows if entry[4]}
    assert sum(entry[0] in vehicles for entry in purchases) == 48 and len(purchases) == 126, \
        (len(purchases), sum(entry[0] in vehicles for entry in purchases))
    assert len({entry[2] for entry in rows}) == len(rows), "shared English names"

    title = "LEGO Indiana Jones 2"
    write_module(WORLD / "level_data.py",
                 f"{title} levels, from LEVELS/AREAS.TXT and LEVELS.TXT.\n\n"
                 "HUBS: (short name, English name, vehicles its races use, as CHARACTERS ids).\n"
                 "LEVELS: (HUBS index, kind, number, English name, room file, room index in the save, abilities its hints\nname, or \"vehicle\").\n"
                 "TUTORIALS: the Level Creator tutorials that count towards 100%: (number, room index).",
                 [("HUBS", tuple((*hub, tuple(name.lower() for name in entry[3])) for hub, entry in zip(hubs, HUBS))),
                  ("LEVELS", tuple(levels)), ("TUTORIALS", tutorials)], SCRIPT)
    write_module(WORLD / "character_data.py",
                 f"{title} characters and vehicles, from CHARS/CHARS.TXT, CHARS/COLLECTION.TXT and the character\nfiles.\n\n"
                 "CHARACTERS: (id, save index, English name, abilities, is a vehicle).\n"
                 "PURCHASES: what counts towards 100%: (id, HUBS index, price, only appears once something is done in the hub).\n"
                 "ALSO_SOLD: what a hub sells without counting it: (id, HUBS index).\n"
                 "STARTING: characters a new game or a hub starts with.",
                 [("CHARACTERS", rows), ("PURCHASES", tuple(purchases)), ("ALSO_SOLD", also_sold),
                  ("ABILITIES", ABILITIES),
                  ("STARTING", STARTING)], SCRIPT)
    write_module(WORLD / "extra_data.py",
                 f"{title} Extras, from LEGOIndy2.exe.\n\n"
                 "EXTRAS: (English name, text label, bit of its purchase, position in the game's Extras list, HUBS index, price).",
                 [("EXTRAS", tuple(extras))], SCRIPT)
    print(f"{len(levels)} levels, {len(rows)} characters and vehicles, {len(purchases)} purchases, {len(extras)} Extras")


if __name__ == "__main__":
    main()
