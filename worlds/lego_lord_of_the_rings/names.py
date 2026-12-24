"""Item and location names and ids for the LEGO The Lord of the Rings world.

Kept free of Archipelago imports so tools/generate_lotr_client_data.py can read it: the world and the client then
share one source.
"""

from .character_data import ABILITIES, CHARACTERS, COLLECTION_SIZE, STARTING
from .extra_data import EXTRAS
from .hub_data import BRICKS, MITHRIL_ITEMS, QUESTS, REGIONS
from .level_data import BONUS_LEVEL, LEVELS, TREASURES

GAME_NAME = "LEGO The Lord of the Rings"
# Each game has its own block of 100,000; ADDING-A-GAME.md lists them.
BASE_ID = 1_235_667_000
LOGIC_VERSION = 1

LEVEL_LABELS = tuple(f"{label} - {name}" for label, name, *_rest in LEVELS)
# The first film is open from the start, so that solo seeds have enough early checks to fill.
STARTING_LEVEL_INDICES = (0, 1, 2, 3, 4, 5)

MINIKITS = 10

# Items.
FILLER_ITEMS = {"Silver Stud": BASE_ID + 1, "Gold Stud": BASE_ID + 2, "Blue Stud": BASE_ID + 3,
                "Purple Stud": BASE_ID + 4}
LEVEL_UNLOCK_NAMES = tuple(f"Level Unlock: {label}" for label in LEVEL_LABELS)
LEVEL_UNLOCK_ITEM_TABLE = {name: BASE_ID + 100 + index for index, name in enumerate(LEVEL_UNLOCK_NAMES)}

# Every character except Frodo, Sam and Arwen (Ranger), whom the client keeps unlocked. The item id is BASE_ID + 1000 +
# the position in the game's collection table, as the game only gives out save indices while it starts.
STARTING_CHARACTERS = tuple(entry for entry in CHARACTERS if entry[0] in STARTING)
RANDOMIZED = tuple(entry for entry in CHARACTERS if entry[0] not in STARTING)
# The ones a player buys, and the ones a level gives. No check comes from the starting ones.
SOLD = tuple(entry for entry in RANDOMIZED if entry[4])
GIVEN = tuple(entry for entry in RANDOMIZED if not entry[4])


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
TRUE_ADVENTURER_LOCATION_TABLE = {f"{label} - True Adventurer": BASE_ID + 2_100 + index
                                  for index, label in enumerate(LEVEL_LABELS)}
MINIKIT_LOCATION_TABLE = {f"{label} - Minikit {number + 1}": BASE_ID + 3_000 + index * MINIKITS + number
                          for index, label in enumerate(LEVEL_LABELS) for number in range(MINIKITS)}
TREASURE_LOCATION_TABLE = {f"{LEVEL_LABELS[level]} - {name}": BASE_ID + 3_300 + level * 3 + bit
                           for level, bit, _item, name in TREASURES}
# What the blacksmith can forge, by its number in MITHRIL_ITEMS. The first 18 designs are in the levels.
DESIGN_LOCATION_TABLE = {
    f"{LEVEL_LABELS[item[3]]} - Design: {item[1]}" if item[3] >= 0 else f"Middle-earth - Design: {item[1]}":
    BASE_ID + 3_400 + index for index, item in enumerate(MITHRIL_ITEMS)}
FORGE_LOCATION_TABLE = {f"Forge {item[1]}": BASE_ID + 3_500 + index for index, item in enumerate(MITHRIL_ITEMS)}
SHOP_LOCATION_TABLE = {f"Purchase {entry[2]}": BASE_ID + 4_000 + entry[1] for entry in SOLD}
# An Extra is a Red Brick sold in Middle-earth: finding it and paying for it are one step.
EXTRA_LOCATION_TABLE = {f"Purchase Extra: {extra[0]}": BASE_ID + 5_000 + extra[2] for extra in EXTRAS}
# The stud multipliers. Logic expects one before True Adventurer.
MULTIPLIER_ITEMS = tuple(name for name in EXTRA_ITEM_TABLE if name.startswith("Extra: Studs x"))
MULTIPLIER_LOCATIONS = tuple(name for name in EXTRA_LOCATION_TABLE if name.startswith("Purchase Extra: Studs x"))
assert len(MULTIPLIER_ITEMS) == len(MULTIPLIER_LOCATIONS) == 5
STORY_UNLOCK_LOCATION_TABLE = {f"Level Completion - Unlock {entry[2]}": BASE_ID + 6_000 + entry[1] for entry in GIVEN}


def _hub_bricks() -> dict[str, int]:
    """Each Mithril Brick in Middle-earth, numbered per Map Stone that lists it."""
    table, counts = {}, [0] * len(REGIONS)
    for number, region, _night in BRICKS:
        counts[region] += 1
        table[f"{REGIONS[region]} - Mithril Brick {counts[region]}"] = BASE_ID + 7_000 + number
    return table


HUB_BRICK_LOCATION_TABLE = _hub_bricks()
QUEST_LOCATION_TABLE = {f"Quest - {quest[1]}": BASE_ID + 7_200 + quest[0] for quest in QUESTS}
BONUS_LEVEL_LOCATION_TABLE = {f"{BONUS_LEVEL[0]} - Completion": BASE_ID + 7_300}

LOCATION_TABLES = (STORY_LOCATION_TABLE, TRUE_ADVENTURER_LOCATION_TABLE, MINIKIT_LOCATION_TABLE, TREASURE_LOCATION_TABLE,
                   DESIGN_LOCATION_TABLE, FORGE_LOCATION_TABLE, SHOP_LOCATION_TABLE, EXTRA_LOCATION_TABLE,
                   STORY_UNLOCK_LOCATION_TABLE, HUB_BRICK_LOCATION_TABLE, QUEST_LOCATION_TABLE,
                   BONUS_LEVEL_LOCATION_TABLE)
ALL_LOCATION_TABLE = {name: code for table in LOCATION_TABLES for name, code in table.items()}
assert len(set(ALL_LOCATION_TABLE.values())) == len(ALL_LOCATION_TABLE) == sum(map(len, LOCATION_TABLES))
assert len(set(ITEM_NAME_TO_ID.values())) == len(ITEM_NAME_TO_ID)
# Numbers quoted in options.py.
assert tuple(map(len, (MINIKIT_LOCATION_TABLE, TRUE_ADVENTURER_LOCATION_TABLE, TREASURE_LOCATION_TABLE,
                       DESIGN_LOCATION_TABLE, FORGE_LOCATION_TABLE, HUB_BRICK_LOCATION_TABLE, QUEST_LOCATION_TABLE,
                       SHOP_LOCATION_TABLE, EXTRA_LOCATION_TABLE))) == (180, 18, 54, 30, 30, 130, 30, 42, 20)
