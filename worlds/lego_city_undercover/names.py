"""Item and location names and ids for the LEGO City Undercover world.

Kept free of Archipelago imports so tools/generate_undercover_client_data.py can read it: the world and the client then
share one source.
"""

from .character_data import CHARACTERS, COLLECTION_SIZE, STARTING
from .city_data import CITY_BRICKS, DISGUISES, DISTRICTS, OBJECTIVE_COUNT, STORY_STEPS
from .extra_data import EXTRAS
from .level_data import LEVELS

GAME_NAME = "LEGO City Undercover"
# Each game has its own block of 100,000; ADDING-A-GAME.md lists them.
BASE_ID = 1_235_567_000
LOGIC_VERSION = 1

LEVEL_LABELS = tuple(f"{label} - {name}" for label, name, *_rest in LEVELS)
# The Rooftops and the prison, the first two of the story.
STARTING_LEVEL_INDICES = (0, 1)

SHIELD_PIECES = 4  # In a level, this game's minikits.
STATION_BRICKS = 10  # Gold Bricks lying in the Police Station.
SHOP_BRICKS = 16  # Gold Bricks sold in the Police Station: 100,000 Studs for the first, 200,000 for the second and so on.

# Items.
FILLER_ITEMS = {"Silver Stud": BASE_ID + 1, "Gold Stud": BASE_ID + 2, "Blue Stud": BASE_ID + 3,
                "Purple Stud": BASE_ID + 4}
LEVEL_UNLOCK_NAMES = tuple(f"Level Unlock: {label}" for label in LEVEL_LABELS)
LEVEL_UNLOCK_ITEM_TABLE = {name: BASE_ID + 100 + index for index, name in enumerate(LEVEL_UNLOCK_NAMES)}
DISGUISE_UNLOCK_NAMES = tuple(f"Disguise Unlock: {name}" for name in DISGUISES)
DISGUISE_UNLOCK_ITEM_TABLE = {name: BASE_ID + 300 + index for index, name in enumerate(DISGUISE_UNLOCK_NAMES)}

# The ones a player buys, which are the items, and the ones the story gives, which are not. A new game already has the
# starting ones, so those are not checks either.
SOLD = tuple(entry for entry in CHARACTERS if entry[4] and entry[0] not in STARTING)
GIVEN = tuple(entry for entry in CHARACTERS if not entry[4] and entry[0] not in STARTING)


def unlock_item_name(entry: tuple) -> str:
    return f"{'Vehicle' if entry[3] else 'Character'}: {entry[2]}"


def token_location_name(entry: tuple) -> str:
    kind = "Vehicle" if entry[3] else "Character"
    place = LEVEL_LABELS[entry[5]] if entry[5] >= 0 else DISTRICTS[entry[6]][0] if entry[6] >= 0 else "LEGO City"
    return f"{place} - {kind} Token: {entry[2]}"


# The item id is BASE_ID + 1000 + the position in the game's collection table, as the game only gives out save indices
# while it starts.
CHARACTER_ITEM_TABLE = {unlock_item_name(entry): BASE_ID + 1_000 + entry[1] for entry in SOLD}

# The Extras, items unless the Randomize Extras option is off. The item id is BASE_ID + 700 + the number their purchase
# check uses.
EXTRA_ITEM_TABLE = {f"Extra: {extra[0]}": BASE_ID + 700 + extra[2] for extra in EXTRAS}

ITEM_NAME_TO_ID = {**FILLER_ITEMS, **LEVEL_UNLOCK_ITEM_TABLE, **DISGUISE_UNLOCK_ITEM_TABLE, **CHARACTER_ITEM_TABLE,
                   **EXTRA_ITEM_TABLE}

# Locations.
STORY_LOCATION_TABLE = {f"{label} - Story Completion": BASE_ID + 2_000 + index
                        for index, label in enumerate(LEVEL_LABELS)}
# The game's stud target.
CITY_HERO_LOCATION_TABLE = {f"{label} - LEGO City Hero": BASE_ID + 2_100 + index
                            for index, label in enumerate(LEVEL_LABELS)}
SHIELD_LOCATION_TABLE = {f"{label} - Police Shield Piece {number + 1}": BASE_ID + 3_000 + index * SHIELD_PIECES + number
                         for index, label in enumerate(LEVEL_LABELS) for number in range(SHIELD_PIECES)}
SHOP_LOCATION_TABLE = {f"Purchase {entry[2]}": BASE_ID + 4_000 + entry[1] for entry in SOLD}
EXTRA_LOCATION_TABLE = {f"Purchase Extra: {extra[0]}": BASE_ID + 5_000 + extra[2] for extra in EXTRAS}


def red_brick_location_name(extra: tuple) -> str:
    return f"{LEVEL_LABELS[extra[4]] if extra[4] >= 0 else 'LEGO City'} - Red Brick: {extra[0]}"


# Finding an Extra's Red Brick counts on its own. It puts the Extra on sale.
RED_BRICK_LOCATION_TABLE = {red_brick_location_name(extra): BASE_ID + 5_100 + extra[2] for extra in EXTRAS}
# The stud multipliers. Logic expects one before LEGO City Hero.
MULTIPLIER_ITEMS = tuple(name for name in EXTRA_ITEM_TABLE if name.startswith("Extra: Studs x"))
MULTIPLIER_LOCATIONS = tuple(name for name in EXTRA_LOCATION_TABLE if name.startswith("Purchase Extra: Studs x"))
assert len(MULTIPLIER_ITEMS) == len(MULTIPLIER_LOCATIONS) == 5
STORY_UNLOCK_LOCATION_TABLE = {f"Story - Unlock {entry[2]}": BASE_ID + 6_000 + entry[1] for entry in GIVEN}
# In the order of the bits the save keeps for them.
STATION_BRICK_LOCATION_TABLE = {f"Police Station - Gold Brick {number + 1}": BASE_ID + 7_000 + number
                                for number in range(STATION_BRICKS)}
# In the order of the shop, which is the order of their prices.
SHOP_BRICK_LOCATION_TABLE = {f"Purchase Gold Brick {number + 1}": BASE_ID + 7_100 + number
                             for number in range(SHOP_BRICKS)}
STORY_STEP_LOCATION_TABLE = {f"Story - {name}": BASE_ID + 8_000 + index
                             for index, (_variable, name) in enumerate(STORY_STEPS)}
TOKEN_LOCATION_TABLE = {token_location_name(entry): BASE_ID + 9_000 + entry[1] for entry in SOLD}
CITY_LOCATION_TABLE = {name: BASE_ID + 10_000 + bit for bit, name, _kind, _disguise in CITY_BRICKS}

LOCATION_TABLES = (STORY_LOCATION_TABLE, CITY_HERO_LOCATION_TABLE, SHIELD_LOCATION_TABLE, SHOP_LOCATION_TABLE,
                   EXTRA_LOCATION_TABLE, RED_BRICK_LOCATION_TABLE, STORY_UNLOCK_LOCATION_TABLE,
                   STATION_BRICK_LOCATION_TABLE, SHOP_BRICK_LOCATION_TABLE, STORY_STEP_LOCATION_TABLE,
                   TOKEN_LOCATION_TABLE, CITY_LOCATION_TABLE)
ALL_LOCATION_TABLE = {name: code for table in LOCATION_TABLES for name, code in table.items()}
assert len(set(ALL_LOCATION_TABLE.values())) == len(ALL_LOCATION_TABLE) == sum(map(len, LOCATION_TABLES))
assert len(set(ITEM_NAME_TO_ID.values())) == len(ITEM_NAME_TO_ID)
# The game's own total of 450 Gold Bricks: three for each level, and the rest.
assert 3 * len(LEVELS) + len(CITY_BRICKS) + STATION_BRICKS + SHOP_BRICKS == 450
# Numbers quoted in options.py.
assert (len(SHIELD_LOCATION_TABLE), len(CITY_HERO_LOCATION_TABLE), len(RED_BRICK_LOCATION_TABLE), len(CITY_LOCATION_TABLE),
        len(TOKEN_LOCATION_TABLE), len(SHOP_LOCATION_TABLE), len(EXTRA_LOCATION_TABLE)) == (60, 15, 36, 379, 402, 402, 36)
