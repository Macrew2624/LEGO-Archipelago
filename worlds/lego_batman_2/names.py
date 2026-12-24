"""Item and location names and ids for the LEGO Batman 2: DC Super Heroes world.

Kept free of Archipelago imports so tools/generate_batman2_client_data.py can read it: the world and the client then
share one source.
"""

from .character_data import ABILITIES, CHARACTERS, COLLECTION_SIZE, STARTING
from .extra_data import EXTRAS
from .hub_data import BRICKS, PERILS
from .level_data import BONUS_LEVEL, LEVELS

GAME_NAME = "LEGO Batman 2: DC Super Heroes"
# Each game has its own block of 100,000; ADDING-A-GAME.md lists them.
BASE_ID = 1_235_767_000
LOGIC_VERSION = 1

LEVEL_LABELS = tuple(f"{label} - {name}" for label, name, *_rest in LEVELS)
# Open from the start, so that a solo seed can fill.
STARTING_LEVEL_INDICES = (0, 1)

MINIKITS = 10

# Items.
FILLER_ITEMS = {"Silver Stud": BASE_ID + 1, "Gold Stud": BASE_ID + 2, "Blue Stud": BASE_ID + 3,
                "Purple Stud": BASE_ID + 4}
LEVEL_UNLOCK_NAMES = tuple(f"Level Unlock: {label}" for label in LEVEL_LABELS)
LEVEL_UNLOCK_ITEM_TABLE = {name: BASE_ID + 100 + index for index, name in enumerate(LEVEL_UNLOCK_NAMES)}

# Every hero of the story except Batman and Robin, whom the client keeps unlocked, and everything that is sold. The item id
# is BASE_ID + 1000 + the position in the game's collection table, as the game only gives out save indices while it starts.
RANDOMIZED = tuple(entry for entry in CHARACTERS if entry[0] not in STARTING)
# The rest are given by the story, whose levels have their own checks; the game doesn't count them towards 100%.
SOLD = tuple(entry for entry in RANDOMIZED if entry[4])
VEHICLE_PLACES = ("car", "boat", "aircraft")


def unlock_item_name(entry: tuple) -> str:
    return f"{'Vehicle' if entry[5] in VEHICLE_PLACES else 'Character'}: {entry[2]}"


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
# The game's own name for True Hero.
SUPER_HERO_LOCATION_TABLE = {f"{label} - Super Hero": BASE_ID + 2_100 + index for index, label in enumerate(LEVEL_LABELS)}
LEVEL_PERIL_LOCATION_TABLE = {f"{label} - Citizen in Peril": BASE_ID + 2_200 + index
                              for index, label in enumerate(LEVEL_LABELS)}
MINIKIT_LOCATION_TABLE = {f"{label} - Minikit {number + 1}": BASE_ID + 3_000 + index * MINIKITS + number
                          for index, label in enumerate(LEVEL_LABELS) for number in range(MINIKITS)}
SHOP_LOCATION_TABLE = {f"Purchase {entry[2]}": BASE_ID + 4_000 + entry[1] for entry in SOLD}
# An Extra is a Red Brick sold in Gotham City: finding it and paying for it are one step.
EXTRA_LOCATION_TABLE = {f"Purchase Extra: {extra[0]}": BASE_ID + 5_000 + extra[2] for extra in EXTRAS}
# The stud multipliers. Logic expects one before Super Hero.
MULTIPLIER_ITEMS = tuple(name for name in EXTRA_ITEM_TABLE if name.startswith("Extra: Studs x"))
MULTIPLIER_LOCATIONS = tuple(name for name in EXTRA_LOCATION_TABLE if name.startswith("Purchase Extra: Studs x"))
assert len(MULTIPLIER_ITEMS) == len(MULTIPLIER_LOCATIONS) == 5


def _hub_bricks() -> dict[str, int]:
    """Each Gold Brick in Gotham City: the races by the game's number, and the rest counted, with what to smash if known."""
    table, count = {}, 0
    for number, source, _x, _z in BRICKS:
        if source.startswith("Race "):
            name = source
        else:
            count += 1
            name = f"Gold Brick {count}" + (f" (Smash {source})" if source else "")
        table[f"Gotham City - {name}"] = BASE_ID + 7_000 + number
    return table


# Both share the game's numbering of what is found in Gotham City.
HUB_BRICK_LOCATION_TABLE = _hub_bricks()
HUB_PERIL_LOCATION_TABLE = {f"Gotham City - Citizen in Peril {index}": BASE_ID + 7_000 + peril[0]
                            for index, peril in enumerate(PERILS, 1)}
PERIL_LOCATION_TABLE = {**LEVEL_PERIL_LOCATION_TABLE, **HUB_PERIL_LOCATION_TABLE}
BONUS_LEVEL_LOCATION_TABLE = {f"Bonus Level - {BONUS_LEVEL[0]} Completion": BASE_ID + 7_300}

LOCATION_TABLES = (STORY_LOCATION_TABLE, SUPER_HERO_LOCATION_TABLE, MINIKIT_LOCATION_TABLE, PERIL_LOCATION_TABLE,
                   HUB_BRICK_LOCATION_TABLE, SHOP_LOCATION_TABLE, EXTRA_LOCATION_TABLE, BONUS_LEVEL_LOCATION_TABLE)
ALL_LOCATION_TABLE = {name: code for table in LOCATION_TABLES for name, code in table.items()}
assert len(set(ALL_LOCATION_TABLE.values())) == len(ALL_LOCATION_TABLE) == sum(map(len, LOCATION_TABLES))
assert len(set(ITEM_NAME_TO_ID.values())) == len(ITEM_NAME_TO_ID)
# Numbers quoted in options.py.
assert tuple(map(len, (MINIKIT_LOCATION_TABLE, SUPER_HERO_LOCATION_TABLE, PERIL_LOCATION_TABLE, HUB_BRICK_LOCATION_TABLE,
                       SHOP_LOCATION_TABLE, EXTRA_LOCATION_TABLE))) == (150, 15, 50, 154, 69, 20)
