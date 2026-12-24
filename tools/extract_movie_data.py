"""Generates The LEGO Movie Videogame world's data modules from the game's extracted files.

Usage: python tools/extract_movie_data.py "<game folder>"

The game folder must hold the extracted .DAT contents (LEVELS/, CHARS/, STUFF/) next to LEGOEMMET.exe. Writes
worlds/lego_movie/level_data.py, character_data.py and extra_data.py.

Sources:
- LEVELS/AREAS.TXT: the hubs and levels in the order that numbers the save data's area records, their text labels, and
  the abilities each level lists as only needed in Free Play.
- LEVELS/EPISODES.TXT: the order of the story levels.
- CHARS/COLLECTION.TXT: the characters, which ones are sold and for how much. The game numbers its collection table in this
  file's order. It gives out the characters' save indices while it starts, so the client reads those from that table.
- CHARS/<dir>/<file>.TXT: each character's text label, items and ability keywords.
- STUFF/TEXT/TEXT.CSV: English names.
- LEGOEMMET.exe: the Extras table.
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
WORLD = ROOT / "worlds" / "lego_movie"
SCRIPT = "extract_movie_data.py"

# A new save has nobody unlocked. The first level gives these two and is played as them.
STARTING = ("emmet_construction", "lucy")
# Abilities that Emmet and Wyldstyle lack, from the character files' keywords and items. The levels only list which
# abilities they need as a whole, not which collectible needs which, so logic asks for all of them.
ABILITIES = ("hacking", "secret_knock", "blind_courage", "grapple", "grapple_ascend", "boomerang", "rainbow_build",
             "green_build", "laser", "fire", "fire_extinguisher", "flying", "explosives", "gun", "business_legs",
             "superman")
KEYWORD_ABILITIES = {"hacking": "hacking", "secretknock": "secret_knock", "blindcourage": "blind_courage",
                     "grapples": "grapple", "dummygrappleascend": "grapple_ascend",
                     "vitruviusstaffboomerang": "boomerang", "rainbowbuild": "rainbow_build",
                     "greenbuild": "green_build", "laserwallcutting": "laser", "badcoplaservision": "laser",
                     "supermanlaservision": "laser", "canmakefire": "fire", "flying": "flying",
                     "supermanflying": "flying", "greenlanternflying": "flying",
                     "acquirebusinesslegs": "business_legs", "dummysuperman": "superman"}
ITEM_ABILITIES = {"batarang": "boomerang", "fireextinguisher": "fire_extinguisher",
                  "dynamiteright_human": "explosives", "dynamiteright_target": "explosives",
                  "rocketlauncher": "explosives", "pistol": "gun", "pistol_pirate": "gun", "pistol_robodeputy": "gun",
                  "raygun": "gun", "sheriff_minigun": "gun", "lasergun": "gun", "badcopgun": "gun"}

EXTRAS_TABLE, EXTRA_COUNT, EXTRA_SIZE = 0x13E9F20, 20, 24  # Virtual address.


class Characters:
    def __init__(self, game: pathlib.Path):
        # CHARS/<dir>/.../<file>.TXT. Characters refer to each other by file name, with or without a folder.
        self.paths = {}
        for path in sorted((game / "CHARS").rglob("*")):
            if path.suffix.lower() == ".txt":
                self.paths.setdefault(path.stem.lower(), path)

    def read(self, file: str) -> dict:
        """A character file's label, abilities and items: later lines override earlier ones and the inherited file."""
        result = {"name": None, "abilities": set(), "items": set()}
        path = self.paths[file.replace("\\", "/").rpartition("/")[2].lower().removesuffix(".txt")]
        for raw in path.read_text("latin-1").splitlines():
            if not (match := re.match(r"([A-Za-z_]+)\s*(?:=\s*)?(.*)", strip(raw))):
                continue
            key, words = match.group(1).lower(), match.group(2).replace('"', " ").lower().split()
            if key == "txt_file":
                inherited = self.read(words[0])
                result["name"] = inherited["name"] or result["name"]
                result["abilities"] |= inherited["abilities"]
                result["items"] |= inherited["items"]
            elif key == "name" and words:
                result["name"] = words[0].upper()
            elif key == "clear_default_items":
                result["items"].clear()
            elif key == "default_item":
                result["items"].add(words[0])
            elif key == "ability":
                keep = words[-1] not in ("off", "suppress")
                (result["abilities"].add if keep else result["abilities"].discard)(words[0])
        return result


def abilities_of(character: dict) -> tuple[str, ...]:
    found = {ability for keyword, ability in KEYWORD_ABILITIES.items() if keyword in character["abilities"]}
    found |= {ability for item, ability in ITEM_ABILITIES.items() if item in character["items"]}
    return tuple(ability for ability in ABILITIES if ability in found)


def main() -> None:
    game = pathlib.Path(sys.argv[1])
    english = read_english(game)
    characters = Characters(game)
    exe = Exe(game / "LEGOEMMET.exe")

    areas = [(value(lines, "name"), value(lines, "file"), lines)
             for lines in read_marked(game / "LEVELS" / "AREAS.TXT", "area")]
    area_index = {}
    for index, (_name, file, _lines) in enumerate(areas):
        area_index.setdefault(file.lower(), index)
    hubs = tuple((english[areas[index][0].upper()], index) for index in range(4))
    assert [index for index, area in enumerate(areas) if "hub_area" in area[2]][:4] == [0, 1, 2, 3]

    [episode] = read_marked(game / "LEVELS" / "EPISODES.TXT", "episode")
    prophecy, *story = values(episode, "area")
    assert "no_completion_points" in areas[area_index[prophecy.lower()]][2]
    levels, free_play_abilities = [], []
    for number, file in enumerate(story, 1):
        name, _file, lines = areas[area_index[file.lower()]]
        assert "minikit" in lines and "true_hero" in lines and "no_completion_points" not in lines, file
        pants = value(lines, "pants_ability")
        levels.append((f"Level {number}", english[name.upper()], file.lower(), area_index[file.lower()],
                       english[pants.upper()]))
        listed = next(line for line in lines if line.lower().startswith("freeplayonly_abilities"))
        free_play_abilities.append((levels[-1][1], tuple(listed.replace('"', " ").split()[1:])))
    assert len(levels) == 15 and [level[3] for level in levels] == list(range(5, 20)), levels
    level_index = {level[2]: index for index, level in enumerate(levels)}
    bonus_room = (english["BEDROOM"], area_index["bedroom"])
    assert "no_completion_points" in areas[bonus_room[1]][2]

    entries, position = [], -1
    for line in (game / "CHARS" / "COLLECTION.TXT").read_text("latin-1").splitlines():
        if not (match := re.match(r'\s*collect\s+"([^"]+)"(.*)', strip(line), re.I)):
            continue
        position += 1  # In the game's own table.
        char_id, terms = match.group(1).lower(), match.group(2)
        # The rest are characters for cheat codes, ones that can't be picked and custom ones, which count for nothing.
        if not (area := re.search(r'after_story_area\s+"([^"]+)"', terms, re.I)):
            continue
        price = re.search(r"buy_in_shop\s+(\d+)", terms, re.I)
        character = characters.read(char_id)
        entries.append((char_id, position, english[character["name"]], abilities_of(character),
                        int(price.group(1)) if price else 0, level_index[area.group(1).lower()]))
    names = unique_names([(entry[0], entry[2]) for entry in entries])
    character_rows = tuple((*entry[:2], names[entry[0]], *entry[3:]) for entry in entries)
    ids = [entry[0] for entry in entries]
    assert len(set(ids)) == len(ids) and set(STARTING) < set(ids)
    assert all(not entry[3] and not entry[4] and entry[5] == 0 for entry in entries if entry[0] in STARTING)

    # Which hub sells which Extra.
    hub_of = {label.upper(): hub for hub, index in hubs for label in values(areas[index][2], "redbrick_extra")}
    extras = []
    for index in range(EXTRA_COUNT):
        pointer, price = struct.unpack_from("<II", exe.read(EXTRAS_TABLE + index * EXTRA_SIZE, EXTRA_SIZE))
        label = exe.string(struct.unpack("<I", exe.read(pointer, 4))[0])
        extras.append((english[label.upper()], label, index, price, hub_of[label.upper()]))
    assert len(hub_of) == EXTRA_COUNT

    WORLD.mkdir(exist_ok=True)
    write_module(WORLD / "level_data.py",
                 "The LEGO Movie Videogame levels, from LEVELS/AREAS.TXT and EPISODES.TXT.\n\n"
                 "LEVELS: (number, English name, area file, area index, the pants found in it). The area index numbers the save\n"
                 "data's area records. The Prophecy, area 4, comes first in the story and counts for nothing.\n"
                 "HUBS: (English name, area index).\n"
                 "BONUS_ROOM: (English name, area index).\n"
                 "FREE_PLAY_ABILITIES: (level, the abilities the game lists as only needed in its Free Play). Not used by the logic.",
                 [("LEVELS", tuple(levels)), ("HUBS", hubs), ("BONUS_ROOM", bonus_room),
                  ("FREE_PLAY_ABILITIES", tuple(free_play_abilities))], SCRIPT)
    write_module(WORLD / "character_data.py",
                 "The LEGO Movie Videogame characters, from CHARS/COLLECTION.TXT and the character files.\n\n"
                 "CHARACTERS: the characters that count towards 100%: (id, position in the game's collection table, unique English\n"
                 "name, abilities Emmet and Wyldstyle lack, shop price or 0 if a level gives it, LEVELS index of the level that gives\n"
                 "it or puts it on sale).\n"
                 "COLLECTION_SIZE: the entries of COLLECTION.TXT, all of which are in the game's table.",
                 [("CHARACTERS", character_rows), ("ABILITIES", ABILITIES), ("STARTING", STARTING),
                  ("COLLECTION_SIZE", position + 1)], SCRIPT)
    write_module(WORLD / "extra_data.py",
                 "The LEGO Movie Videogame Extras, from LEGOEMMET.exe and LEVELS/AREAS.TXT.\n\n"
                 "EXTRAS: (English name, text label, saved bit, price, hub). Each is a Red Brick in that hub.",
                 [("EXTRAS", tuple(extras))], SCRIPT)
    sold = sum(entry[4] > 0 for entry in entries)
    print(f"{len(levels)} levels, {len(character_rows)} characters ({sold} sold), {len(extras)} Extras")


if __name__ == "__main__":
    main()
