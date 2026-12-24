"""Item and location names and ids for the LEGO Jurassic World world.

Kept free of Archipelago imports so tools/generate_jurassic_client_data.py can read it: the world and the client then share
one source.
"""

from .character_data import ABILITIES, CHARACTERS, COLLECTION_SIZE, DINOSAURS, STARTING
from .extra_data import EXTRAS
from .hub_data import BRAWLS, GOLD_BRICKS, HUBS, PERILS, PHOTOS, QUESTS, RACES, SICK_DINOSAURS
from .level_data import BONUS_LEVELS, LEVELS

GAME_NAME = "LEGO Jurassic World"
# Each game has its own block of 100,000; ADDING-A-GAME.md lists them.
BASE_ID = 1_235_967_000
LOGIC_VERSION = 1

LEVEL_LABELS = tuple(f"{label} - {name}" for label, name, _file in LEVELS)
BONUS_LABELS = tuple(f"Bonus Level - {name}" for name, _file in BONUS_LEVELS)
# Open from the start, so that a solo seed can fill.
STARTING_LEVEL_INDICES = (0, 1)

MINIKITS = 10

# Items.
FILLER_ITEMS = {"Silver Stud": BASE_ID + 1, "Gold Stud": BASE_ID + 2, "Blue Stud": BASE_ID + 3,
                "Purple Stud": BASE_ID + 4}
LEVEL_UNLOCK_NAMES = tuple(f"Level Unlock: {label}" for label in LEVEL_LABELS)
LEVEL_UNLOCK_ITEM_TABLE = {name: BASE_ID + 100 + index for index, name in enumerate(LEVEL_UNLOCK_NAMES)}

# Everyone except Alan Grant and Ellie Sattler as they are in Montana, whom the client keeps unlocked. The item id is
# BASE_ID + 1000 + the position in the game's collection table, as the game only gives out save indices while it starts.
RANDOMIZED = tuple(entry for entry in CHARACTERS if entry[0] not in STARTING)
SOLD = tuple(entry for entry in CHARACTERS if entry[5])
# The game counts whoever a level gives when its story is completed.
GIVEN_BY_STORY = tuple(entry for entry in CHARACTERS if entry[6] == "story")
assert len(SOLD) + len(GIVEN_BY_STORY) == len(CHARACTERS)


def unlock_item_name(entry: tuple) -> str:
    return f"{'Vehicle' if entry[4] else 'Character'}: {entry[2]}"


# A dinosaur is one item with all its forms, as an Amber Brick is in the game.
def dinosaur_item_name(dinosaur: tuple) -> str:
    return f"Dinosaur: {dinosaur[2]}"


DINOSAUR_ITEM_TABLE = {dinosaur_item_name(dinosaur): BASE_ID + 1_000 + dinosaur[1] for dinosaur in DINOSAURS}
CHARACTER_ITEM_TABLE = {**{unlock_item_name(entry): BASE_ID + 1_000 + entry[1] for entry in RANDOMIZED}, **DINOSAUR_ITEM_TABLE}
ABILITY_PROVIDERS = {ability: (*(unlock_item_name(entry) for entry in RANDOMIZED if ability in entry[3]),
                               *(dinosaur_item_name(dinosaur) for dinosaur in DINOSAURS if ability in dinosaur[3]))
                     for ability in ABILITIES}
assert all(ABILITY_PROVIDERS.values()), ABILITY_PROVIDERS
PROGRESSION_CHARACTERS = frozenset(name for providers in ABILITY_PROVIDERS.values() for name in providers)

# The Extras, items unless the Randomize Extras option is off.
EXTRA_ITEM_TABLE = {f"Extra: {extra[0]}": BASE_ID + 700 + extra[2] for extra in EXTRAS}

ITEM_NAME_TO_ID = {**FILLER_ITEMS, **LEVEL_UNLOCK_ITEM_TABLE, **CHARACTER_ITEM_TABLE, **EXTRA_ITEM_TABLE}


# Locations.
def _table(labels: tuple[str, ...], check: str, first: int) -> dict[str, int]:
    return {f"{label} - {check}": BASE_ID + first + index for index, label in enumerate(labels)}


STORY_LOCATION_TABLE = _table(LEVEL_LABELS, "Story Completion", 2_000)
# The game's own name for True Hero.
LEVEL_TRUE_SURVIVOR_LOCATION_TABLE = _table(LEVEL_LABELS, "True Survivor", 2_100)
AMBER_BRICK_LOCATION_TABLE = _table(LEVEL_LABELS, "Amber Brick", 2_200)
BONUS_LOCATION_TABLE = _table(BONUS_LABELS, "Completion", 2_300)
BONUS_TRUE_SURVIVOR_LOCATION_TABLE = _table(BONUS_LABELS, "True Survivor", 2_400)
MINIKIT_LOCATION_TABLE = {f"{label} - Minikit {number + 1}": BASE_ID + 3_000 + index * MINIKITS + number
                          for index, label in enumerate(LEVEL_LABELS) for number in range(MINIKITS)}
SHOP_LOCATION_TABLE = {f"Purchase {entry[2]}": BASE_ID + 4_000 + entry[1] for entry in SOLD}
EXTRA_LOCATION_TABLE = {f"Purchase Extra: {extra[0]}": BASE_ID + 5_000 + extra[2] for extra in EXTRAS}
STORY_UNLOCK_LOCATION_TABLE = {f"Level Completion - Unlock {entry[2]}": BASE_ID + 6_000 + entry[1] for entry in GIVEN_BY_STORY}
# The score multipliers. Logic expects one before True Survivor.
MULTIPLIER_ITEMS = tuple(name for name in EXTRA_ITEM_TABLE if name.startswith("Extra: Score x"))
assert len(MULTIPLIER_ITEMS) == 5
# Finding a Red Brick counts on its own. It puts the Extra on sale.
RED_BRICK_LOCATION_TABLE = {f"{HUBS[extra[4]]} - Red Brick: {extra[0]}": BASE_ID + 7_000 + extra[2] for extra in EXTRAS}


def _hub_table(name: str, bricks: tuple, first: int) -> dict[str, int]:
    """By the game's own numbers, which some kinds share between the hubs."""
    return {f"{HUBS[hub]} - {name} {number}": BASE_ID + first + index for index, (hub, number, _brick) in enumerate(bricks)}


PERIL_LOCATION_TABLE = _hub_table("Worker in Peril", PERILS, 7_100)
RACE_LOCATION_TABLE = _hub_table("Race", RACES, 7_200)
PHOTO_LOCATION_TABLE = _hub_table("Photograph", PHOTOS, 7_300)
SICK_DINOSAUR_LOCATION_TABLE = _hub_table("Sick Dinosaur", SICK_DINOSAURS, 7_400)
BRAWL_LOCATION_TABLE = _hub_table("Brawl", BRAWLS, 7_500)
QUEST_LOCATION_TABLE = _hub_table("Quest", QUESTS, 7_600)
GOLD_BRICK_LOCATION_TABLE = _hub_table("Gold Brick", GOLD_BRICKS, 7_700)
# Everything above that gives a Gold Brick in a hub, in the order of HUB_BRICKS.
HUB_LOCATION_TABLE = {**PERIL_LOCATION_TABLE, **RACE_LOCATION_TABLE, **PHOTO_LOCATION_TABLE, **SICK_DINOSAUR_LOCATION_TABLE,
                      **BRAWL_LOCATION_TABLE, **QUEST_LOCATION_TABLE, **GOLD_BRICK_LOCATION_TABLE}
HUB_BRICKS = PERILS + RACES + PHOTOS + SICK_DINOSAURS + BRAWLS + QUESTS + GOLD_BRICKS

TRUE_SURVIVOR_LOCATION_TABLE = {**LEVEL_TRUE_SURVIVOR_LOCATION_TABLE, **BONUS_TRUE_SURVIVOR_LOCATION_TABLE}
ALL_BONUS_LOCATION_TABLE = {**BONUS_LOCATION_TABLE, **BONUS_TRUE_SURVIVOR_LOCATION_TABLE}

LOCATION_TABLES = (STORY_LOCATION_TABLE, TRUE_SURVIVOR_LOCATION_TABLE, MINIKIT_LOCATION_TABLE, AMBER_BRICK_LOCATION_TABLE,
                   STORY_UNLOCK_LOCATION_TABLE, BONUS_LOCATION_TABLE, RED_BRICK_LOCATION_TABLE, HUB_LOCATION_TABLE,
                   SHOP_LOCATION_TABLE, EXTRA_LOCATION_TABLE)
ALL_LOCATION_TABLE = {name: code for table in LOCATION_TABLES for name, code in table.items()}
assert len(set(ALL_LOCATION_TABLE.values())) == len(ALL_LOCATION_TABLE) == sum(map(len, LOCATION_TABLES)) == 672
assert len(set(ITEM_NAME_TO_ID.values())) == len(ITEM_NAME_TO_ID)

# The groups of the Percentages goal, by the name of their option. The client counts the same ones.
PERCENTAGE_GROUPS = {
    "minikit_percentage": MINIKIT_LOCATION_TABLE,
    "true_survivor_percentage": TRUE_SURVIVOR_LOCATION_TABLE,
    "amber_brick_percentage": AMBER_BRICK_LOCATION_TABLE,
    "red_brick_percentage": RED_BRICK_LOCATION_TABLE,
    "gold_brick_percentage": HUB_LOCATION_TABLE,
    "characters_shop_percentage": SHOP_LOCATION_TABLE,
    "extras_shop_percentage": EXTRA_LOCATION_TABLE,
}
# Numbers quoted in options.py.
assert tuple(map(len, PERCENTAGE_GROUPS.values())) == (200, 26, 20, 20, 203, 105, 20)
