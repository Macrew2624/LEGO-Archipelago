"""Item and location names and ids for the LEGO Indiana Jones world.

Kept free of Archipelago imports so a client data generator can read it, as LEGO Batman's does: the world and
the client then share one source.
"""

from .character_data import ABILITIES, CHARACTERS
from .extra_data import EXTRAS
from .level_data import BONUS_LEVELS, LEVELS

GAME_NAME = "LEGO Indiana Jones: The Original Adventures"
# Distinct from TCS (1_234_567_000 and up) and LEGO Batman (1_234_667_000 and up).
BASE_ID = 1_234_767_000
LOGIC_VERSION = 3

FILMS = {1: "Raiders", 2: "Temple", 3: "Crusade"}
LEVEL_LABELS = tuple(f"{FILMS[film]} {chapter} - {name}" for film, chapter, name, *_rest in LEVELS)
LEVEL_INDEX_BY_FILE = {level[3]: index for index, level in enumerate(LEVELS)}
# All of Raiders is open from the start, like Hero Chapter 1 in LEGO Batman, so that solo seeds have enough
# early checks to fill.
STARTING_LEVEL_INDICES = tuple(index for index, level in enumerate(LEVELS) if level[0] == 1)

# Items.
FILLER_ITEMS = {"Silver Stud": BASE_ID + 1, "Gold Stud": BASE_ID + 2, "Blue Stud": BASE_ID + 3,
                "Purple Stud": BASE_ID + 4}
LEVEL_UNLOCK_NAMES = tuple(f"Level Unlock: {label}" for label in LEVEL_LABELS)
FREE_PLAY_UNLOCK_NAMES = tuple(f"Free Play Unlock: {label}" for label in LEVEL_LABELS)
LEVEL_UNLOCK_ITEM_TABLE = {name: BASE_ID + 100 + index for index, name in enumerate(LEVEL_UNLOCK_NAMES)}
FREE_PLAY_UNLOCK_ITEM_TABLE = {name: BASE_ID + 200 + index for index, name in enumerate(FREE_PLAY_UNLOCK_NAMES)}

# Characters: every collectable one except Indiana Jones and Satipo, who start unlocked. The item id is
# BASE_ID + 1000 + the save index from CHARS.TXT, which numbers the unlock bytes.
RANDOMIZED = tuple(entry for entry in CHARACTERS if entry[4] != ("start",))


def unlock_item_name(entry: tuple) -> str:
    return f"Character: {entry[2]}"


CHARACTER_ITEM_TABLE = {unlock_item_name(entry): BASE_ID + 1_000 + entry[1] for entry in RANDOMIZED}

# The items that give each ability the two starting characters lack.
STARTING_ABILITIES = frozenset(ability for entry in CHARACTERS if entry[4] == ("start",) for ability in entry[3])
ABILITY_PROVIDERS = {ability: tuple(unlock_item_name(entry) for entry in RANDOMIZED if ability in entry[3])
                     for ability in ABILITIES if ability not in STARTING_ABILITIES}
assert all(ABILITY_PROVIDERS.values()), ABILITY_PROVIDERS
PROGRESSION_CHARACTERS = frozenset(name for providers in ABILITY_PROVIDERS.values() for name in providers)

# The Extras, items unless the Randomize Extras option is off. The item id is BASE_ID + 700 + the number their purchase
# check uses.
EXTRA_ITEM_TABLE = {f"Extra: {extra[0]}": BASE_ID + 700 + extra[2] for extra in EXTRAS}

ITEM_NAME_TO_ID = {**FILLER_ITEMS, **LEVEL_UNLOCK_ITEM_TABLE, **FREE_PLAY_UNLOCK_ITEM_TABLE, **CHARACTER_ITEM_TABLE,
                   **EXTRA_ITEM_TABLE}

# Locations.
STORY_LOCATION_TABLE = {f"{label} - Story Completion": BASE_ID + 2_000 + index
                        for index, label in enumerate(LEVEL_LABELS)}
COLLECTIBLE_LOCATION_TABLE = {}
STAR_WARS_LOCATIONS = {}  # Location name to level index.
for _index, _label in enumerate(LEVEL_LABELS):
    for _piece in range(1, 11):
        COLLECTIBLE_LOCATION_TABLE[f"{_label} - Artefact Piece {_piece}"] = BASE_ID + 1_000 + _index * 10 + _piece - 1
    COLLECTIBLE_LOCATION_TABLE[f"{_label} - True Adventurer"] = BASE_ID + 1_400 + _index
    COLLECTIBLE_LOCATION_TABLE[f"{_label} - Parcel"] = BASE_ID + 1_500 + _index
    if LEVELS[_index][6] is not None:
        _name = f"{_label} - Find {LEVELS[_index][7]}"
        STAR_WARS_LOCATIONS[_name] = _index
        COLLECTIBLE_LOCATION_TABLE[_name] = BASE_ID + 1_600 + LEVELS[_index][6]
# Shop entries keep their COLLECTION.TXT order in the id, so the client can map them back.
SHOP_ENTRIES = tuple(entry for entry in RANDOMIZED if entry[5] is not None)
SHOP_LOCATION_TABLE = {f"Purchase {entry[2]}": BASE_ID + 4_000 + entry[6] for entry in SHOP_ENTRIES}
EXTRA_LOCATION_TABLE = {f"Purchase {name}": BASE_ID + 5_000 + table_index
                        for name, _id, table_index, _price, _area in EXTRAS}
# The stud multipliers. Logic expects one before any True Adventurer.
MULTIPLIER_ITEMS = tuple(name for name in EXTRA_ITEM_TABLE if name.startswith("Extra: Treasure x"))
MULTIPLIER_LOCATIONS = tuple(name for name in EXTRA_LOCATION_TABLE if name.rpartition(" ")[0].endswith("Treasure")
                             and name.rpartition(" ")[2].startswith("x"))
assert len(MULTIPLIER_ITEMS) == len(MULTIPLIER_LOCATIONS) == 5
STORY_UNLOCK_ENTRIES = tuple(entry for entry in RANDOMIZED if entry[4] == ("story",))
STORY_UNLOCK_LOCATION_TABLE = {f"Level Completion - Unlock {entry[2]}": BASE_ID + 6_000 + entry[6]
                               for entry in STORY_UNLOCK_ENTRIES}
# The levels whose Story completion unlocks each one: those it is played in. Young Indy and Boy Scout have none,
# as they are only played in the Young Indy bonus level.
STORY_UNLOCK_LEVELS = {entry[0]: tuple(index for index, level in enumerate(LEVELS) if entry[0] in level[8])
                       for entry in STORY_UNLOCK_ENTRIES}
BONUS_LOCATION_TABLE = {f"Bonus Level - {name} Completion": BASE_ID + 8_000 + index
                        for index, (name, *_rest) in enumerate(BONUS_LEVELS)}
BONUS_INDEX_BY_FILE = {level[1]: index for index, level in enumerate(BONUS_LEVELS)}
# Every check that needs a bonus level finished, by the bonus level's index. The Bonus Levels option adds or
# removes all of them.
BONUS_DEPENDENT_LOCATIONS = {name: index for index, name in enumerate(BONUS_LOCATION_TABLE)}
for _entry in STORY_UNLOCK_ENTRIES:
    if not STORY_UNLOCK_LEVELS[_entry[0]]:
        (_bonus,) = (index for index, level in enumerate(BONUS_LEVELS) if _entry[0] in level[4])
        BONUS_DEPENDENT_LOCATIONS[f"Level Completion - Unlock {_entry[2]}"] = _bonus
for _entry in SHOP_ENTRIES:
    if _entry[4][0] == "area_complete" and _entry[4][1] in BONUS_INDEX_BY_FILE:
        BONUS_DEPENDENT_LOCATIONS[f"Purchase {_entry[2]}"] = BONUS_INDEX_BY_FILE[_entry[4][1]]

ALL_LOCATION_TABLE = {**STORY_LOCATION_TABLE, **COLLECTIBLE_LOCATION_TABLE, **SHOP_LOCATION_TABLE,
                      **EXTRA_LOCATION_TABLE, **STORY_UNLOCK_LOCATION_TABLE, **BONUS_LOCATION_TABLE}
assert len(set(ALL_LOCATION_TABLE.values())) == len(ALL_LOCATION_TABLE)
assert len(set(ITEM_NAME_TO_ID.values())) == len(ITEM_NAME_TO_ID)
assert len(SHOP_LOCATION_TABLE) == 60 and len(EXTRA_LOCATION_TABLE) == 24  # Numbers quoted in options.py.
