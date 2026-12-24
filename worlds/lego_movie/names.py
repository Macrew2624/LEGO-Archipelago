"""Item and location names and ids for The LEGO Movie Videogame world.

Kept free of Archipelago imports so tools/generate_movie_client_data.py can read it: the world and the client then
share one source.
"""

from .character_data import ABILITIES, CHARACTERS, COLLECTION_SIZE, STARTING
from .extra_data import EXTRAS
from .level_data import BONUS_ROOM, LEVELS

GAME_NAME = "The LEGO Movie Videogame"
# Each game has its own block of 100,000; ADDING-A-GAME.md lists them.
BASE_ID = 1_235_367_000
LOGIC_VERSION = 1

LEVEL_LABELS = tuple(f"{label} - {name}" for label, name, *_rest in LEVELS)
# The two levels before the story leaves Bricksburg are open from the start, so that solo seeds have enough early checks
# to fill.
STARTING_LEVEL_INDICES = (0, 1)

PAGES = 5  # Gold instruction pages in a level, this game's minikits.
BONUS_BRICKS = 10

# Items.
FILLER_ITEMS = {"Silver Stud": BASE_ID + 1, "Gold Stud": BASE_ID + 2, "Blue Stud": BASE_ID + 3,
                "Purple Stud": BASE_ID + 4}
LEVEL_UNLOCK_NAMES = tuple(f"Level Unlock: {label}" for label in LEVEL_LABELS)
LEVEL_UNLOCK_ITEM_TABLE = {name: BASE_ID + 100 + index for index, name in enumerate(LEVEL_UNLOCK_NAMES)}

# Every character except Emmet and Wyldstyle, whom the client keeps unlocked. The item id is BASE_ID + 1000 + the
# position in the game's collection table, as the game only gives out save indices while it starts.
STARTING_CHARACTERS = tuple(entry for entry in CHARACTERS if entry[0] in STARTING)
RANDOMIZED = tuple(entry for entry in CHARACTERS if entry[0] not in STARTING)
# The ones a player buys, and the ones a level gives.
SOLD = tuple(entry for entry in CHARACTERS if entry[4])
GIVEN = tuple(entry for entry in CHARACTERS if not entry[4])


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
# The game calls its stud target The Special.
THE_SPECIAL_LOCATION_TABLE = {f"{label} - The Special": BASE_ID + 2_100 + index
                              for index, label in enumerate(LEVEL_LABELS)}
PANTS_LOCATION_TABLE = {f"{label} - {level[4]}": BASE_ID + 2_200 + index
                        for index, (label, level) in enumerate(zip(LEVEL_LABELS, LEVELS))}
PAGE_LOCATION_TABLE = {f"{label} - Instruction Page {number + 1}": BASE_ID + 3_000 + index * PAGES + number
                       for index, label in enumerate(LEVEL_LABELS) for number in range(PAGES)}
SHOP_LOCATION_TABLE = {f"Purchase {entry[2]}": BASE_ID + 4_000 + entry[1] for entry in SOLD}
EXTRA_LOCATION_TABLE = {f"Purchase Extra: {extra[0]}": BASE_ID + 5_000 + extra[2] for extra in EXTRAS}
# Finding an Extra's Red Brick counts on its own, although buying it in the hub does both.
RED_BRICK_LOCATION_TABLE = {f"Red Brick - {extra[0]}": BASE_ID + 5_100 + extra[2] for extra in EXTRAS}
# The stud multipliers. Logic expects one before The Special.
MULTIPLIER_ITEMS = tuple(name for name in EXTRA_ITEM_TABLE if name.startswith("Extra: Studs x"))
MULTIPLIER_LOCATIONS = tuple(name for name in EXTRA_LOCATION_TABLE if name.startswith("Purchase Extra: Studs x"))
assert len(MULTIPLIER_ITEMS) == len(MULTIPLIER_LOCATIONS) == 5
STORY_UNLOCK_LOCATION_TABLE = {f"Level Completion - Unlock {entry[2]}": BASE_ID + 6_000 + entry[1] for entry in GIVEN}
# In the order they are found: which one is which does not matter.
BONUS_BRICK_LOCATION_TABLE = {f"{BONUS_ROOM[0]} - Gold Brick {number + 1}": BASE_ID + 7_000 + number
                              for number in range(BONUS_BRICKS)}

LOCATION_TABLES = (STORY_LOCATION_TABLE, THE_SPECIAL_LOCATION_TABLE, PANTS_LOCATION_TABLE, PAGE_LOCATION_TABLE,
                   SHOP_LOCATION_TABLE, EXTRA_LOCATION_TABLE, RED_BRICK_LOCATION_TABLE, STORY_UNLOCK_LOCATION_TABLE,
                   BONUS_BRICK_LOCATION_TABLE)
ALL_LOCATION_TABLE = {name: code for table in LOCATION_TABLES for name, code in table.items()}
assert len(set(ALL_LOCATION_TABLE.values())) == len(ALL_LOCATION_TABLE) == sum(map(len, LOCATION_TABLES))
assert len(set(ITEM_NAME_TO_ID.values())) == len(ITEM_NAME_TO_ID)
# Numbers quoted in options.py.
assert (len(PAGE_LOCATION_TABLE), len(THE_SPECIAL_LOCATION_TABLE), len(PANTS_LOCATION_TABLE), len(SHOP_LOCATION_TABLE),
        len(EXTRA_LOCATION_TABLE), len(RED_BRICK_LOCATION_TABLE)) == (75, 15, 15, 71, 20, 20)
