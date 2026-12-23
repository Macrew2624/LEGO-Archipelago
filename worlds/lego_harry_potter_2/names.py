"""Item and location names and ids for the LEGO Harry Potter: Years 5-7 world.

Kept free of Archipelago imports so tools/generate_hp2_client_data.py can read it: the world and the client then
share one source.
"""

from .character_data import ABILITIES, CHARACTERS
from .extra_data import EXTRAS, LESSONS, SPELLS
from .level_data import BONUS_LEVELS, GOLD_BRICK_ROOMS, LEVELS, STUDENT_ROOMS, TITLE_ROOM

GAME_NAME = "LEGO Harry Potter: Years 5-7"
# The other games' blocks are listed in ADDING-A-GAME.md.
BASE_ID = 1_235_167_000
LOGIC_VERSION = 2

# The files number the second part of Year 7 as 8.
LEVEL_LABELS = tuple(f"{'Year 7 Part 2' if year == 8 else f'Year {year}'}-{chapter} - {name}"
                     for year, chapter, name, *_rest in LEVELS)
# All of Year 5, the first, is open from the start, so that solo seeds have enough early checks to fill.
STARTING_LEVEL_INDICES = tuple(index for index, level in enumerate(LEVELS) if level[0] == 5)

SHOP_GOLD_BRICKS = 16
CREST_PIECES = 4

# Items.
FILLER_ITEMS = {"Silver Stud": BASE_ID + 1, "Gold Stud": BASE_ID + 2, "Blue Stud": BASE_ID + 3,
                "Purple Stud": BASE_ID + 4}
LEVEL_UNLOCK_NAMES = tuple(f"Level Unlock: {label}" for label in LEVEL_LABELS)
LEVEL_UNLOCK_ITEM_TABLE = {name: BASE_ID + 100 + index for index, name in enumerate(LEVEL_UNLOCK_NAMES)}

# Characters: every collectable one except Harry, Hermione and Ron, who start unlocked. The item id is
# BASE_ID + 1000 + the save index, which numbers the unlock bytes.
STARTING_CHARACTERS = tuple(entry for entry in CHARACTERS if entry[4] is None)
RANDOMIZED = tuple(entry for entry in CHARACTERS if entry[4] is not None)


def unlock_item_name(entry: tuple) -> str:
    return f"Character: {entry[2]}"


CHARACTER_ITEM_TABLE = {unlock_item_name(entry): BASE_ID + 1_000 + entry[1] for entry in RANDOMIZED}
ABILITY_PROVIDERS = {ability: tuple(unlock_item_name(entry) for entry in RANDOMIZED if ability in entry[3])
                     for ability in ABILITIES}
assert all(ABILITY_PROVIDERS.values()), ABILITY_PROVIDERS
PROGRESSION_CHARACTERS = frozenset(name for providers in ABILITY_PROVIDERS.values() for name in providers)

# The Extras, items unless the Randomize Extras option is off. The item id is BASE_ID + 700 + the number their purchase
# check uses.
EXTRA_ITEM_TABLE = {f"Extra: {extra[0]}": BASE_ID + 700 + extra[2] for extra in EXTRAS}

ITEM_NAME_TO_ID = {**FILLER_ITEMS, **LEVEL_UNLOCK_ITEM_TABLE, **CHARACTER_ITEM_TABLE, **EXTRA_ITEM_TABLE}

# Locations.
STORY_LOCATION_TABLE = {f"{label} - Story Completion": BASE_ID + 2_000 + index
                        for index, label in enumerate(LEVEL_LABELS)}
CREST_LOCATION_TABLE = {f"{label} - House Crest Piece {piece + 1}": BASE_ID + 1_000 + index * CREST_PIECES + piece
                        for index, label in enumerate(LEVEL_LABELS) for piece in range(CREST_PIECES)}
TRUE_WIZARD_LOCATION_TABLE = {f"{label} - True Wizard": BASE_ID + 1_400 + index
                              for index, label in enumerate(LEVEL_LABELS)}
STUDENT_LOCATION_TABLE = {f"{label} - Student in Peril": BASE_ID + 1_500 + index
                          for index, label in enumerate(LEVEL_LABELS)}
# Character tokens: three are in each story level, the rest somewhere in Hogwarts or London ("Hub").
TOKEN_LEVELS = {char_id: index for index, level in enumerate(LEVELS) for char_id in level[5]}
TOKEN_LOCATION_NAMES = {
    entry[0]: f"{LEVEL_LABELS[TOKEN_LEVELS[entry[0]]] if entry[0] in TOKEN_LEVELS else 'Hub'} - {entry[2]} Token"
    for entry in RANDOMIZED}
TOKEN_LOCATION_TABLE = {TOKEN_LOCATION_NAMES[entry[0]]: BASE_ID + 3_000 + entry[1] for entry in RANDOMIZED}
SHOP_LOCATION_TABLE = {f"Purchase {entry[2]}": BASE_ID + 4_000 + entry[1] for entry in RANDOMIZED}
EXTRA_LOCATION_TABLE = {f"Purchase Extra: {extra[0]}": BASE_ID + 5_000 + extra[2] for extra in EXTRAS}
# The stud multipliers. Logic expects one before any True Wizard.
MULTIPLIER_ITEMS = tuple(name for name in EXTRA_ITEM_TABLE if name.startswith("Extra: Score x"))
MULTIPLIER_LOCATIONS = tuple(name for name in EXTRA_LOCATION_TABLE if name.rpartition(" ")[0].endswith("Score")
                             and name.rpartition(" ")[2].startswith("x"))
assert len(MULTIPLIER_ITEMS) == len(MULTIPLIER_LOCATIONS) == 5
RED_BRICK_LOCATION_TABLE = {f"{extra[5]} - Red Brick ({extra[0]})": BASE_ID + 5_100 + extra[2]
                            for extra in EXTRAS if extra[4] is not None}
LESSON_LOCATION_TABLE = {f"Lesson - {name}": BASE_ID + 5_200 + bit for name, _label, bit in LESSONS}
SPELL_LOCATION_TABLE = {f"Purchase Spell: {name}": BASE_ID + 5_300 + bit for name, _label, bit, _price in SPELLS}
SHOP_GOLD_BRICK_LOCATION_TABLE = {f"Purchase Gold Brick {number + 1}": BASE_ID + 5_400 + number
                                  for number in range(SHOP_GOLD_BRICKS)}
HUB_GOLD_BRICK_LOCATION_TABLE = {f"{name} - Gold Brick": BASE_ID + 6_000 + room
                                 for name, room in GOLD_BRICK_ROOMS}
HUB_STUDENT_LOCATION_TABLE = {f"{name} - Student in Peril": BASE_ID + 6_500 + room for name, room in STUDENT_ROOMS}
BONUS_LOCATION_TABLE = {f"Bonus Level - {name} Completion": BASE_ID + 8_000 + index
                        for index, (name, *_rest) in enumerate(BONUS_LEVELS)}

LOCATION_TABLES = (STORY_LOCATION_TABLE, CREST_LOCATION_TABLE, TRUE_WIZARD_LOCATION_TABLE, STUDENT_LOCATION_TABLE,
                   TOKEN_LOCATION_TABLE, SHOP_LOCATION_TABLE, EXTRA_LOCATION_TABLE, RED_BRICK_LOCATION_TABLE,
                   LESSON_LOCATION_TABLE, SPELL_LOCATION_TABLE, SHOP_GOLD_BRICK_LOCATION_TABLE,
                   HUB_GOLD_BRICK_LOCATION_TABLE, HUB_STUDENT_LOCATION_TABLE, BONUS_LOCATION_TABLE)
ALL_LOCATION_TABLE = {name: code for table in LOCATION_TABLES for name, code in table.items()}
assert len(set(ALL_LOCATION_TABLE.values())) == len(ALL_LOCATION_TABLE) == sum(map(len, LOCATION_TABLES))
assert len(set(ITEM_NAME_TO_ID.values())) == len(ITEM_NAME_TO_ID)
# Numbers quoted in options.py.
assert len(CREST_LOCATION_TABLE) == 96 and len(SHOP_LOCATION_TABLE) == 200 and len(EXTRA_LOCATION_TABLE) == 24

# What the completion counter (0x732060) adds up to, with the game's weights: 699 points and 200 Gold Bricks.
assert (6 + 2 + CREST_PIECES + 1) * len(LEVELS) + 6 * len(BONUS_LEVELS) + len(RANDOMIZED) + len(EXTRAS) \
    + 2 * len(RED_BRICK_LOCATION_TABLE) + 2 * len(LESSONS) + SHOP_GOLD_BRICKS + len(GOLD_BRICK_ROOMS) \
    + len(STUDENT_ROOMS) == 699
assert 4 * len(LEVELS) + len(BONUS_LEVELS) + len(LESSONS) + SHOP_GOLD_BRICKS + len(GOLD_BRICK_ROOMS) \
    + len(STUDENT_ROOMS) == 200
