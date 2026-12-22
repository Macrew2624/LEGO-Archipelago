"""Generates the LEGO Indiana Jones: The Original Adventures world's data modules from the game's extracted files.

Usage: python tools/extract_indy_data.py "<game folder>"

The game folder must hold the extracted .DAT contents (LEVELS/, CHARS/, STUFF/) next to LEGOIndy.exe.
Writes worlds/lego_indiana_jones/level_data.py, character_data.py and extra_data.py.

Sources (the formats match LEGO Batman's, so the readers come from extract_batman_data.py):
- LEVELS/EPISODES.TXT: the three films and their six levels each.
- LEVELS/AREAS.TXT: every area in save order, with its English name (name_id), the Extra its Parcel unlocks
  (redbrick_extra) and, for bonus levels, how many artefacts must be built (minikits_required).
- LEVELS/<dir>/<file>.TXT: the characters each level gives the player in Story ("character ... player").
- STUFF/GAME.TXT: supercounter 0 lists the five hidden Star Wars characters and their levels.
- CHARS/CHARS.TXT: character save indices (positions of the active char_start entries).
- CHARS/COLLECTION.TXT: which characters are collectable, and how each one unlocks.
- CHARS/<dir>/<file>.TXT: name_id, ability keywords and the items a character carries.
- STUFF/TEXT/ENGLISH.TXT: English names by text id.
- LEGOIndy.exe: the Extras table and the Extras shop's rows. Its .data section is not encrypted on disk.
"""

import pathlib
import re
import struct
import sys

from extract_batman_data import (find_char_file, number, quoted, read_blocks, read_char_table, read_collection,
                                 read_story_players, read_text, strip_comment, unique_names, unlock_rule, write_module)

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORLD = ROOT / "worlds" / "lego_indiana_jones"
SCRIPT = "extract_indy_data.py"

# The abilities the game's own help texts (ENGLISH.TXT 900-945) say a puzzle can need. Monkeys' bananas, keys,
# torches and animals are found in the levels, so they are left out. Hats that fool guards can be found too, but
# only from some enemies, so enemy_access and thuggee_access stay in.
ABILITIES = ("whip", "dig", "mechanic", "academic", "high_jump", "scream", "small", "explosives",
             "enemy_access", "thuggee_access")
KEYWORD_ABILITIES = {"has_whip": "whip", "is_a_girl": "high_jump", "can_scream": "scream", "teleport": "small"}
ITEM_ABILITIES = {"spade": "dig", "spanner": "mechanic", "book": "academic", "bazooka": "explosives",
                  "grenade": "explosives", "dynamite": "explosives"}

# Extra ids (AREAS.TXT redbrick_extra and the exe's table) to ENGLISH.TXT text ids. The ids are not in the text
# file, so the pairs are matched by meaning; poo, poomoney, sonardisable and superslap are the least obvious.
EXTRA_TEXT_IDS = {
    "extratoggle": 665, "poo": 666, "disguises": 667, "silhouettes": 668, "beepbeep": 669, "poomoney": 670,
    "powerbrickdetector": 671, "superslap": 672, "coinmagnet": 673, "disarmtroopers": 674, "characterstuds": 675,
    "invincibility": 676, "scorex2": 677, "fastbuild": 678, "scorex4": 679, "regenerate": 680,
    "minikitdetector": 681, "scorex6": 682, "scorex8": 683, "scorex10": 684, "fastdig": 685, "fastmechanic": 686,
    "sonardisable": 687, "icerink": 688,
}


def read_character(game: pathlib.Path, directory: str, name: str) -> dict:
    """Reads a character file in order, as later lines override earlier ones and an inherited file."""
    result = {"name_id": None, "keywords": set(), "access": None, "items": []}
    for raw in find_char_file(game, directory, name).read_text(encoding="latin-1").splitlines():
        line = strip_comment(raw).lower()
        if line.startswith("anim_start"):
            break
        match = re.match(r'([a-z_]+)\s*(?:=\s*)?(.*)', line)
        if not match:
            continue
        key, value = match.group(1), match.group(2).strip()
        text = value.strip('"')
        if key == "txt_file":
            result = read_character(game, directory, text)
        elif key == "name_id":
            result["name_id"] = int(value)
        elif key == "security_access":
            result["access"] = None if value == "off" else text
        elif key == "clear_default_items":
            result["items"] = []
        elif key == "default_item":
            if text not in result["items"]:
                result["items"].append(text)
        elif key in KEYWORD_ABILITIES:
            (result["keywords"].discard if value == "off" else result["keywords"].add)(key)
    return result


def abilities_of(character: dict) -> tuple[str, ...]:
    found = {KEYWORD_ABILITIES[key] for key in character["keywords"]}
    # Every special character lists at most two items. The plain enemy soldier lists a pistol, a rifle and then a
    # bazooka, which only the Bazooka Troopers are known to use, so logic trusts just the first two.
    found |= {ITEM_ABILITIES[item] for item in character["items"][:2] if item in ITEM_ABILITIES}
    if character["access"]:
        found.add(f"{character['access']}_access")
    assert found <= set(ABILITIES), found
    return tuple(ability for ability in ABILITIES if ability in found)


def read_exe_extras(exe: pathlib.Path) -> tuple[list[str], list[tuple[str, int]]]:
    """Returns the Extras table's ids, in table order, and the shop's (id, price) rows, in shop order."""
    data = exe.read_bytes()
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    section_count, optional_size = struct.unpack_from("<H", data, pe + 6)[0], struct.unpack_from("<H", data, pe + 20)[0]
    image_base = struct.unpack_from("<I", data, pe + 52)[0]
    sections = []
    for i in range(section_count):
        address, raw_size, raw_offset = struct.unpack_from("<3I", data, pe + 24 + optional_size + i * 40 + 12)
        sections.append((image_base + address, raw_offset, raw_size))

    def to_offset(va):
        return next((va - sva + ro for sva, ro, rs in sections if sva <= va < sva + rs), None)

    def references(text):
        """File offsets of the pointers to a string that occurs once."""
        needle = b"\0" + text.encode() + b"\0"
        at = data.find(needle) + 1
        assert at > 0 and data.find(needle, at) == -1, text
        va = next(sva + at - ro for sva, ro, rs in sections if ro <= at < ro + rs)
        return [m.start() for m in re.finditer(re.escape(struct.pack("<I", va)), data)]

    def string_at(va):
        offset = to_offset(va)
        raw = data[offset:data.find(b"\0", offset)] if offset is not None else b""
        return raw.decode() if raw.isalnum() and raw.islower() else None

    # Extras table: 12-byte records (name pointer, state pointer, flags).
    (first,) = references("fastmechanic")
    while string_at(struct.unpack_from("<I", data, first - 12)[0]):
        first -= 12
    table = []
    while (name := string_at(struct.unpack_from("<I", data, first + 12 * len(table))[0])):
        table.append(name)

    # Shop: 24-byte rows (Extras record pointer, price, cheat code (7), 0xFF, row name pointer, 0). The rows named
    # extras_1 to extras_24 are this game's; the next list, shopextra01 on, is left over from another LEGO game.
    shop = []
    for row_number in range(1, 25):
        (name_pointer,) = references(f"extras_{row_number}")
        record, price = struct.unpack_from("<II", data, name_pointer - 16)
        index, remainder = divmod(to_offset(record) - first, 12)
        assert remainder == 0 and 0 <= index < len(table) and data[name_pointer - 1] == 0xFF
        shop.append((table[index], price))
    return table, shop


def main() -> None:
    game = pathlib.Path(sys.argv[1])
    text = read_text(game)
    areas = {}
    for index, lines in enumerate(read_blocks(game / "LEVELS" / "AREAS.TXT", "area_start", "area_end")):
        name_id = number(lines, "name_id")
        file = quoted(lines, "file")[0]
        areas[file.lower()] = {
            "index": index, "dir": quoted(lines, "dir")[0], "file": file, "name": text[name_id] if name_id else None,
            "extra": (quoted(lines, "redbrick_extra") or [None])[0],
            "artefacts": number(lines, "minikits_required"),
            "sublevels": [level.lower() for level in quoted(lines, "level")],
        }

    # Hidden Star Wars characters, in supercounter order.
    counter = read_blocks(game / "STUFF" / "GAME.TXT", "supercounter_start", "supercounter_end")[0]
    hidden = {}
    for line in counter:
        if match := re.search(r'in_level\s+"([^"]+)"\s+character\s+"([^"]+)"', line, re.I):
            sublevel, character = match.group(1).lower(), match.group(2).lower()
            file = next(file for file, area in areas.items() if sublevel in area["sublevels"])
            hidden[file] = (len(hidden), character)
    assert len(hidden) == 5

    char_table = read_char_table(game)
    save_index = {}
    for index, (_dir, file) in enumerate(char_table):
        save_index.setdefault(file.lower(), index)

    def character_name(char_id):
        return text.get(read_character(game, *char_table[save_index[char_id]])["name_id"]) or char_id

    levels = []
    for film, lines in enumerate(read_blocks(game / "LEVELS" / "EPISODES.TXT", "episode_start", "episode_end"), 1):
        playable = [file.lower() for file in quoted(lines, "area") if not file.lower().endswith("_end")]
        assert len(playable) == 6, playable
        for chapter, file in enumerate(playable, 1):
            area = areas[file]
            assert area["name"] and area["extra"], area
            bit, character = hidden.get(file, (None, None))
            levels.append((film, chapter, area["name"], file, area["index"], area["extra"], bit,
                           character and {"lukeskywalker_hoth": "Luke Skywalker", "princessleia": "Princess Leia",
                                          "chewbacca": "Chewbacca"}.get(character, character_name(character)),
                           tuple(dict.fromkeys(read_story_players(game, area)))))
    assert len(levels) == 18
    bonus = tuple((area["name"], file, area["index"], area["artefacts"],
                   tuple(dict.fromkeys(read_story_players(game, area))))
                  for file, area in areas.items() if area["artefacts"])
    assert len(bonus) == 3

    entries = []
    for order, (char_id, terms) in enumerate(read_collection(game)):
        if char_id.startswith("weirdo"):  # The two custom characters.
            continue
        index = save_index[char_id]
        character = read_character(game, *char_table[index])
        price = re.search(r'buy_in_shop\s+(\d+)', terms)
        entries.append((char_id, index, text[character["name_id"]], abilities_of(character), unlock_rule(terms),
                        int(price.group(1)) if price else None, order))
    names = unique_names([(entry[0], entry[2]) for entry in entries])
    characters = tuple((*entry[:2], names[entry[0]], *entry[3:]) for entry in entries)
    players = {player for level in levels for player in level[8]} | {player for b in bonus for player in b[4]}
    for entry in characters:
        assert entry[4] != ("story",) or entry[0] in players, entry

    table, shop = read_exe_extras(game / "LEGOIndy.exe")
    parcel_level = {level[5]: level[3] for level in levels}
    extras = tuple((text[EXTRA_TEXT_IDS[extra]], extra, table.index(extra), price, parcel_level.get(extra))
                   for extra, price in shop)
    # Six Extras need no Parcel; the rest are sold in level order.
    assert [extra[4] for extra in extras] == [None] * 6 + [level[3] for level in levels]

    write_module(WORLD / "level_data.py",
                 "LEGO Indiana Jones story levels and bonus levels, from LEVELS/EPISODES.TXT and LEVELS/AREAS.TXT.\n\n"
                 "LEVELS: (film, chapter, English name, area file, area index, Extra id of its Parcel, bit of its hidden\n"
                 "Star Wars character or None, that character's name or None, Story player character ids). The area index is\n"
                 "the position in AREAS.TXT, which numbers the save file's level records.\n"
                 "BONUS_LEVELS: (English name, area file, area index, artefacts that must be built, player character ids).",
                 [("LEVELS", tuple(levels)), ("BONUS_LEVELS", bonus)], SCRIPT)
    write_module(WORLD / "character_data.py",
                 "LEGO Indiana Jones characters, from CHARS/CHARS.TXT, CHARS/COLLECTION.TXT and the character files.\n\n"
                 "CHARACTERS: (id, save index in CHARS.TXT, unique English name, abilities, unlock rule from COLLECTION.TXT,\n"
                 "shop price or None, COLLECTION.TXT order). The two custom characters are left out.",
                 [("CHARACTERS", characters), ("ABILITIES", ABILITIES)], SCRIPT)
    write_module(WORLD / "extra_data.py",
                 "LEGO Indiana Jones Extras, from the tables in LEGOIndy.exe and LEVELS/AREAS.TXT.\n\n"
                 "EXTRAS: in shop order: (English name, extra id, index in the exe's Extras table, price, area file of the\n"
                 "level whose Parcel unlocks it, or None for the six that need no Parcel).",
                 [("EXTRAS", extras)], SCRIPT)
    print(f"{len(levels)} levels, {len(bonus)} bonus levels, {len(characters)} characters, {len(extras)} Extras")


if __name__ == "__main__":
    main()
