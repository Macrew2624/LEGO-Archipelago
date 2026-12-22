"""Generates the LEGO Star Wars III: The Clone Wars world's data modules from the game's extracted files.

Usage: python tools/extract_clone_wars_data.py "<game folder>"

The game folder must hold the extracted .DAT contents (LEVELS/, CHARS/, STUFF/, __PATCH__/) next to
LEGOCloneWars.exe. Writes worlds/lego_clone_wars/level_data.py, character_data.py and extra_data.py.

Sources:
- LEVELS/AREAS.TXT: the levels, their text labels and the character each one's ten minikits put on sale. The game drops
  test areas, and the ones whose folder it does not ship, and numbers the save data's area records after that.
- LEVELS/EPISODES.TXT: the order of the story levels. LEVELS/LEVELS.TXT: the 16 ground assault planets.
- LEVELS/MISSIONS.TXT: the bounty missions. LEVELS/CWUNLOCKSETUP.TXT: the characters each level gives and puts on sale.
- CHARS/CHARS.TXT and COLLECTION.TXT: character save indices, and which characters are sold and for how much.
- CHARS/<dir>/<file>.TXT: each character's text label and ability keywords.
- STUFF/TEXT/TEXT.CSV and __PATCH__/STUFF/TEXT/PATCH.CSV: English names.
- LEGOCloneWars.exe: the Extras table. Its .data section is not encrypted on disk.
"""

import pathlib
import re
import struct
import sys

from extract_batman_data import unique_names, write_module
from extract_hp_data import Exe, read_english, strip, value, values

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORLD = ROOT / "worlds" / "lego_clone_wars"
SCRIPT = "extract_clone_wars_data.py"

STARTING = ("anakin_gen", "obiwan_gen")
EPISODE_NAMES = {"EPISODE_PROLOGUE": "Prologue", "EPISODE_VENTRESS": "Ventress", "EPISODE_DOOKU": "Dooku",
                 "EPISODE_GRIEVOUS": "Grievous", "EPISODE_EPILOGUE": "Epilogue"}
# Abilities that Anakin and Obi-Wan lack, from the character files' keywords. Which puzzle needs which is not in
# readable data, so logic asks for all of them.
ABILITIES = ("grapple", "explosives", "rapid_fire", "clone", "droid", "astromech", "protocol_droid", "bounty_hunter",
             "dark_force", "jetpack", "high_jump", "super_battle_droid", "droideka", "separatist_ship")
KEYWORD_ABILITIES = {"has_whip": "grapple", "rapid_fire": "rapid_fire", "clone": "clone", "droid": "droid",
                     "astromech": "astromech", "protocol": "protocol_droid", "bounty_hunter": "bounty_hunter",
                     "choke": "dark_force", "lightning": "dark_force", "jetpack": "jetpack",
                     "double_jump": "high_jump", "high_jump_double": "high_jump",
                     "superbattledroid": "super_battle_droid", "droideka": "droideka"}
EXPLOSIVES = ("detonator", "popper", "rocketlauncher")

EXTRAS_TABLE, EXTRA_COUNT, EXTRA_SIZE = 0xCE4000, 18, 24  # Virtual address.


class Characters:
    def __init__(self, game: pathlib.Path):
        self.game = game
        self.table = [(value(block, "dir"), value(block, "file"))
                      for block in read_marked(game / "CHARS" / "CHARS.TXT", "char")]
        self.index = {}
        for index, (_directory, file) in enumerate(self.table):
            self.index.setdefault(file.lower(), index)

    def read(self, file: str) -> dict[str, str]:
        """A character file's keywords: later lines override earlier ones and the inherited file."""
        result = {}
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
            elif text.lower() == "off":
                result.pop(key, None)
            else:
                result[key] = text
        return result


def abilities_of(character: dict[str, str], vehicle: bool) -> tuple[str, ...]:
    if vehicle:
        # "baddie" marks the ships that belong to the Separatists' side.
        found = {"separatist_ship"} if {"flying_vehicle", "baddie"} <= character.keys() else set()
    else:
        found = {ability for keyword, ability in KEYWORD_ABILITIES.items() if keyword in character}
        if character.get("default_item", "").split('"')[0].lower() in EXPLOSIVES:
            found.add("explosives")
    return tuple(ability for ability in ABILITIES if ability in found)


def read_marked(path: pathlib.Path, kind: str) -> list[list[str]]:
    """Like read_blocks, but the game ignores the case of the markers, and one area does end with "Area_end"."""
    blocks, block = [], None
    for raw in path.read_text("latin-1").splitlines():
        line = strip(raw)
        if line.lower() == f"{kind}_start":
            block = []
        elif line.lower() == f"{kind}_end":
            if block is not None:
                blocks.append(block)
            block = None
        elif block is not None and line:
            block.append(line)
    return blocks


def read_unlock_setup(path: pathlib.Path) -> dict[str, dict[str, list[str]]]:
    areas, current = {}, None
    for raw in path.read_text("latin-1").splitlines():
        keyword, _, rest = strip(raw).partition(" ")
        if keyword == "AddArea":
            current = areas.setdefault(rest.strip().lower(), {"AddCharacters": [], "UnlockCharacters": []})
        elif current is not None and keyword in current:
            current[keyword] += [name.strip().lower() for name in rest.split(",") if name.strip()]
    return areas


def main() -> None:
    game = pathlib.Path(sys.argv[1])
    english = read_english(game)
    characters = Characters(game)
    exe = Exe(game / "LEGOCloneWars.exe")

    folders = {path.name.lower() for path in (game / "LEVELS").iterdir() if path.is_dir()}
    room_blocks = read_marked(game / "LEVELS" / "LEVELS.TXT", "level")
    test_rooms = {value(lines, "file").lower() for lines in room_blocks if "test_level" in lines}
    areas = [lines for lines in read_marked(game / "LEVELS" / "AREAS.TXT", "area")
             if value(lines, "dir").lower() in folders and "test_area" not in lines
             and not {name.lower() for name in values(lines, "level")} <= test_rooms]
    area_index = {value(lines, "file").lower(): index for index, lines in enumerate(areas)}
    # Matches the running game's area table: the hub, 22 levels, then the ground assaults.
    assert [area_index[name] for name in ("cwhub", "geonosianarena", "grievousintrigue", "groundassaultpvp")] == \
        [0, 1, 22, 23] and len(areas) == 24, area_index

    order = []
    for lines in read_marked(game / "LEVELS" / "EPISODES.TXT", "episode"):
        episode, names = EPISODE_NAMES[value(lines, "text")], [name.lower() for name in values(lines, "area")]
        order += [(f"{episode} {number}" if len(names) > 1 else episode, name) for number, name in enumerate(names, 1)]
    story = {name for _label, name in order}
    order += [("Bonus", name) for name, index in area_index.items() if 1 <= index <= 22 and name not in story]
    levels = []
    for label, name in order:
        lines = areas[area_index[name]]
        text = value(lines, "name_char").upper().removeprefix("NAME_CHAR_")
        assert "true_hero" in lines, name
        (minikit,) = values(lines, "minikit")
        # Some labels only exist under the area's own name.
        levels.append((label, english.get(name.upper()) or english[text], name, area_index[name], minikit.lower()))
    assert len(levels) == 22 and sum(level[0] == "Bonus" for level in levels) == 2, levels
    level_index = {level[2]: index for index, level in enumerate(levels)}

    rooms = [value(lines, "file").lower() for lines in room_blocks]
    first = rooms.index("christophsis")
    planets = tuple(english[name.upper()] for name in rooms[first:first + 16])
    assert planets[-1] == "Malastare", planets

    missions = []
    for line in (game / "LEVELS" / "MISSIONS.TXT").read_text("latin-1").splitlines():
        if match := re.match(r'mission find "(\w+)" in_level "(\w+)".*name_char (\w+)', strip(line), re.I):
            target, room, label = match.groups()
            title = english[label.upper()].split(": ", 1)[1]
            missions.append((title, target.lower(), level_index[room.rsplit("_", 1)[0].lower()]))
    assert len(missions) == 16, missions

    setup = read_unlock_setup(game / "LEVELS" / "CWUNLOCKSETUP.TXT")
    vehicles = {name for area in ("spacevehicles", "assaultvehicles") for name in setup[area]["AddCharacters"]}
    given, sold = {}, {}
    for name, index in level_index.items():
        for char_id in setup[name]["AddCharacters"]:
            given.setdefault(char_id, set()).add(index)
        for char_id in setup[name]["UnlockCharacters"]:
            sold.setdefault(char_id, set()).add(index)
    for index, level in enumerate(levels):
        sold.setdefault(level[4], set()).add(index)

    entries, seen = [], set()
    for line in (game / "CHARS" / "COLLECTION.TXT").read_text("latin-1").splitlines():
        if not (match := re.match(r'\s*collect\s+"([^"]+)"(.*)', strip(line), re.I)):
            continue
        char_id, terms = match.group(1).lower(), match.group(2)
        price = re.search(r"buy_in_shop\s+(\d+)", terms, re.I)
        # no_progress: the preorder character, who counts for nothing.
        if price is None or "no_progress" in terms or char_id in seen:
            continue
        seen.add(char_id)
        character = characters.read(char_id)
        label = (character.get("name_char") or character["name"]).upper()
        entries.append((char_id, characters.index[char_id], english[label],
                        abilities_of(character, char_id in vehicles), int(price.group(1)), char_id in vehicles,
                        tuple(sorted(given.get(char_id, ()))), tuple(sorted(sold.get(char_id, ())))))
    names = unique_names([(entry[0], entry[2]) for entry in entries])
    character_rows = tuple((*entry[:2], names[entry[0]], *entry[3:]) for entry in entries)
    # The game counts 154, as COLLECTION.TXT lists Obi-Wan twice.
    assert len(character_rows) == 153 and set(STARTING) <= seen, len(character_rows)

    extras = []
    for index in range(EXTRA_COUNT):
        record = exe.read(EXTRAS_TABLE + index * EXTRA_SIZE, EXTRA_SIZE)
        pointer, price = struct.unpack_from("<II", record)
        label = exe.string(struct.unpack("<I", exe.read(pointer, 4))[0])
        extras.append((english[label], label, index, price))

    write_module(WORLD / "level_data.py",
                 "LEGO Star Wars III: The Clone Wars levels, from LEVELS/AREAS.TXT, EPISODES.TXT, LEVELS.TXT and MISSIONS.TXT.\n\n"
                 "LEVELS: (episode and number, English name, area file, area index, the character its ten minikits put on sale).\n"
                 "The area index numbers the save data's area records.\n"
                 "PLANETS: in the order of the saved bits of space missions, Republic assaults and Separatist assaults.\n"
                 "MISSIONS: the bounty missions in save order: (target's name, target's id, level index).",
                 [("LEVELS", tuple(levels)), ("PLANETS", planets), ("MISSIONS", tuple(missions))], SCRIPT)
    write_module(WORLD / "character_data.py",
                 "LEGO Star Wars III: The Clone Wars characters, from CHARS/CHARS.TXT, CHARS/COLLECTION.TXT,\n"
                 "LEVELS/CWUNLOCKSETUP.TXT and the character files.\n\n"
                 "CHARACTERS: every character and vehicle that counts towards 100%: (id, save index in CHARS.TXT, unique English\n"
                 "name, abilities Anakin and Obi-Wan lack, shop price, whether it is a vehicle, LEVELS indices of the levels that\n"
                 "give it, LEVELS indices of the levels that put it on sale).",
                 [("CHARACTERS", character_rows), ("ABILITIES", ABILITIES), ("STARTING", STARTING)], SCRIPT)
    write_module(WORLD / "extra_data.py",
                 "LEGO Star Wars III: The Clone Wars Extras, from LEGOCloneWars.exe.\n\n"
                 "EXTRAS: (English name, text label, saved bit, price). Each has a Red Brick in the hub.",
                 [("EXTRAS", tuple(extras))], SCRIPT)
    print(f"{len(levels)} levels, {len(planets)} planets, {len(missions)} missions, {len(character_rows)} characters, "
          f"{len(extras)} Extras")


if __name__ == "__main__":
    main()
