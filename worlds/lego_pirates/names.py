"""Item and location names and ids for the LEGO Pirates of the Caribbean world.

Kept free of Archipelago imports so tools/generate_pirates_client_data.py can read it: the world and the client then
share one source.
"""

from .character_data import ABILITIES, CHARACTERS, STARTING
from .extra_data import EXTRAS
from .level_data import HUB_GOLD_BRICKS, LEVELS, RIDE

GAME_NAME = "LEGO Pirates of the Caribbean: The Video Game"
# Distinct from TCS (1_234_567_000 and up), LEGO Batman (1_234_667_000), LEGO Indiana Jones (1_234_767_000),
# LEGO Harry Potter (1_234_867_000) and LEGO Star Wars III (1_234_967_000).
BASE_ID = 1_235_067_000
LOGIC_VERSION = 4

LEVEL_LABELS = tuple(f"{label} - {name}" for label, name, *_rest in LEVELS)
# The first film is open from the start, so that solo seeds have enough early checks to fill.
STARTING_LEVEL_INDICES = tuple(index for index, level in enumerate(LEVELS) if level[0].startswith("Film 1-"))

MINIKITS = 10
COMPASS_ITEMS = 8

# Items.
FILLER_ITEMS = {"Silver Stud": BASE_ID + 1, "Gold Stud": BASE_ID + 2, "Blue Stud": BASE_ID + 3,
                "Purple Stud": BASE_ID + 4}
LEVEL_UNLOCK_NAMES = tuple(f"Level Unlock: {label}" for label in LEVEL_LABELS)
LEVEL_UNLOCK_ITEM_TABLE = {name: BASE_ID + 100 + index for index, name in enumerate(LEVEL_UNLOCK_NAMES)}

# Every character except Captain Jack Sparrow and Will Turner, whom the client keeps unlocked. The item id is
# BASE_ID + 1000 + the save index, which numbers the unlock bytes.
STARTING_CHARACTERS = tuple(entry for entry in CHARACTERS if entry[0] in STARTING)
RANDOMIZED = tuple(entry for entry in CHARACTERS if entry[0] not in STARTING)
# The ones a player buys. The rest are given by the story, whose levels have their own checks.
SOLD = tuple(entry for entry in RANDOMIZED if entry[4])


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
RIDE_LOCATION = f"{RIDE[0]} - Completion"
RIDE_LOCATION_TABLE = {RIDE_LOCATION: BASE_ID + 2_000 + len(LEVELS)}
TRUE_PIRATE_LOCATION_TABLE = {f"{label} - True Pirate": BASE_ID + 2_100 + index
                              for index, label in enumerate(LEVEL_LABELS)}
MINIKIT_LOCATION_TABLE = {f"{label} - Minikit {number + 1}": BASE_ID + 3_000 + index * MINIKITS + number
                          for index, label in enumerate(LEVEL_LABELS) for number in range(MINIKITS)}
SHOP_LOCATION_TABLE = {f"Purchase {entry[2]}": BASE_ID + 4_000 + entry[1] for entry in SOLD}
EXTRA_LOCATION_TABLE = {f"Purchase Extra: {extra[0]}": BASE_ID + 5_000 + extra[2] for extra in EXTRAS}
# The stud multipliers. Logic expects one before any True Pirate.
MULTIPLIER_ITEMS = tuple(name for name in EXTRA_ITEM_TABLE if name.startswith("Extra: Treasure x"))
MULTIPLIER_LOCATIONS = tuple(name for name in EXTRA_LOCATION_TABLE if name.rpartition(" ")[0].endswith("Treasure")
                             and name.rpartition(" ")[2].startswith("x"))
assert len(MULTIPLIER_ITEMS) == len(MULTIPLIER_LOCATIONS) == 5
GOLD_BRICK_LOCATION_TABLE = {f"Port - Gold Brick {index + 1}": BASE_ID + 5_100 + index
                             for index in range(len(HUB_GOLD_BRICKS))}
COMPASS_LOCATION_TABLE = {f"{label} - Compass Item {number + 1}": BASE_ID + 6_000 + index * COMPASS_ITEMS + number
                          for index, label in enumerate(LEVEL_LABELS) for number in range(COMPASS_ITEMS)}

LOCATION_TABLES = (STORY_LOCATION_TABLE, RIDE_LOCATION_TABLE, TRUE_PIRATE_LOCATION_TABLE, MINIKIT_LOCATION_TABLE,
                   SHOP_LOCATION_TABLE, EXTRA_LOCATION_TABLE, GOLD_BRICK_LOCATION_TABLE, COMPASS_LOCATION_TABLE)
ALL_LOCATION_TABLE = {name: code for table in LOCATION_TABLES for name, code in table.items()}
assert len(set(ALL_LOCATION_TABLE.values())) == len(ALL_LOCATION_TABLE) == sum(map(len, LOCATION_TABLES))
assert len(set(ITEM_NAME_TO_ID.values())) == len(ITEM_NAME_TO_ID)
# Numbers quoted in options.py.
assert (len(MINIKIT_LOCATION_TABLE), len(TRUE_PIRATE_LOCATION_TABLE), len(SHOP_LOCATION_TABLE),
        len(EXTRA_LOCATION_TABLE), len(COMPASS_LOCATION_TABLE)) == (200, 20, 43, 20, 160)
