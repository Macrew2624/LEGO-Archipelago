"""Item and location names and ids for the LEGO Marvel's Avengers world.

Kept free of Archipelago imports so tools/generate_avengers_client_data.py can read it: the world and the client then
share one source.
"""

from .character_data import ABILITIES, CHARACTERS, COLLECTION_SIZE, LINKED, STARTING
from .extra_data import EXTRAS
from .hub_data import GOLD_BRICKS, HUBS, PERILS, QUESTS
from .level_data import DLC_LEVELS, LEVELS

GAME_NAME = "LEGO Marvel's Avengers"
# Each game has its own block of 100,000; ADDING-A-GAME.md lists them.
BASE_ID = 1_236_067_000
LOGIC_VERSION = 1

LEVEL_LABELS = tuple(f"{label} - {name}" for label, name, *_rest in LEVELS)
# The first two levels are open from the start, so that solo seeds have enough early checks to fill.
STARTING_LEVEL_INDICES = (0, 1)
# The DLC levels come after the others wherever levels are numbered.
DLC_LABELS = tuple(f"DLC Level - {name}" for name, *_rest in DLC_LEVELS)

MINIKITS = 10

# Items.
FILLER_ITEMS = {"Silver Stud": BASE_ID + 1, "Gold Stud": BASE_ID + 2, "Blue Stud": BASE_ID + 3,
                "Purple Stud": BASE_ID + 4}
LEVEL_UNLOCK_NAMES = tuple(f"Level Unlock: {label}" for label in LEVEL_LABELS)
DLC_UNLOCK_NAMES = tuple(f"Level Unlock: {label}" for label in DLC_LABELS)
LEVEL_UNLOCK_ITEM_TABLE = {name: BASE_ID + 100 + index for index, name in enumerate(LEVEL_UNLOCK_NAMES + DLC_UNLOCK_NAMES)}

# Every character and vehicle except those the first level leaves unlocked, whom the client keeps playable. The item id is
# BASE_ID + 1000 + the position in the game's collection table, as the game only gives out character indices while it starts.
RANDOMIZED = tuple(entry for entry in CHARACTERS if entry[0] not in STARTING)
# The ones a player buys, those of them that a token puts on sale, the ones a level gives, and the ones the story gives.
SOLD = tuple(entry for entry in CHARACTERS if entry[5])
WITH_TOKEN = tuple(entry for entry in SOLD if entry[6] == "token")
GIVEN_BY_LEVEL = tuple(entry for entry in CHARACTERS if entry[6] == "level")
GIVEN_BY_STORY = tuple(entry for entry in CHARACTERS if entry[6] == "story")
assert len(SOLD) + len(GIVEN_BY_LEVEL) + len(GIVEN_BY_STORY) == len(CHARACTERS)


def unlock_item_name(entry: tuple) -> str:
    return f"{'Vehicle' if entry[4] else 'Character'}: {entry[2]}"


CHARACTER_ITEM_TABLE = {unlock_item_name(entry): BASE_ID + 1_000 + entry[1] for entry in RANDOMIZED}
ABILITY_PROVIDERS = {ability: tuple(unlock_item_name(entry) for entry in RANDOMIZED if ability in entry[3])
                     for ability in ABILITIES}
assert all(ABILITY_PROVIDERS.values()), ABILITY_PROVIDERS
PROGRESSION_CHARACTERS = frozenset(name for providers in ABILITY_PROVIDERS.values() for name in providers)

# The Extras, items unless the Randomize Extras option is off.
EXTRA_ITEM_TABLE = {f"Extra: {extra[0]}": BASE_ID + 700 + extra[2] for extra in EXTRAS}

ITEM_NAME_TO_ID = {**FILLER_ITEMS, **LEVEL_UNLOCK_ITEM_TABLE, **CHARACTER_ITEM_TABLE, **EXTRA_ITEM_TABLE}


# Locations.
def level_table(labels: tuple[str, ...], check: str, first: int) -> dict[str, int]:
    return {f"{label} - {check}": BASE_ID + first + index for index, label in enumerate(labels)}


def minikit_table(labels: tuple[str, ...], first: int) -> dict[str, int]:
    return {f"{label} - Minikit {number + 1}": BASE_ID + first + index * MINIKITS + number
            for index, label in enumerate(labels) for number in range(MINIKITS)}


STORY_LOCATION_TABLE = level_table(LEVEL_LABELS, "Story Completion", 2_000)
TRUE_AVENGER_LOCATION_TABLE = level_table(LEVEL_LABELS, "True Avenger", 2_100)
RED_BRICK_LOCATION_TABLE = level_table(LEVEL_LABELS, "Red Brick", 2_200)
LEVEL_PERIL_LOCATION_TABLE = level_table(LEVEL_LABELS, "Stan Lee in Peril", 2_300)
MINIKIT_LOCATION_TABLE = minikit_table(LEVEL_LABELS, 3_000)
SHOP_LOCATION_TABLE = {f"Purchase {entry[2]}": BASE_ID + 4_000 + entry[1] for entry in SOLD}
EXTRA_LOCATION_TABLE = {f"Purchase Extra: {extra[0]}": BASE_ID + 5_000 + extra[2] for extra in EXTRAS}
# The stud multipliers. Logic expects one before True Avenger.
MULTIPLIER_ITEMS = tuple(name for name in EXTRA_ITEM_TABLE if name.startswith("Extra: Studs x"))
MULTIPLIER_LOCATIONS = tuple(name for name in EXTRA_LOCATION_TABLE if name.startswith("Purchase Extra: Studs x"))
assert len(MULTIPLIER_ITEMS) == len(MULTIPLIER_LOCATIONS) == 5


def given_location_name(entry: tuple) -> str:
    return f"{'Level Completion - ' if entry[6] == 'level' else ''}Unlock {entry[2]}"


GIVEN_LOCATION_TABLE = {given_location_name(entry): BASE_ID + 6_000 + entry[1] for entry in GIVEN_BY_LEVEL + GIVEN_BY_STORY}


def token_location_name(entry: tuple) -> str:
    place = LEVEL_LABELS[entry[7]] if entry[7] >= 0 else \
        next(name for room, name in HUBS if entry[8].upper().startswith(room + "_"))
    return f"{place} - Character Token: {entry[2]}"


def numbered_hub_table(bricks: tuple, kind: str, first: int) -> dict[str, int]:
    """The game does not name these, so each hub's are numbered, unless it only has one."""
    table, counts = {}, [sum(brick[0] == hub for brick in bricks) for hub in range(len(HUBS))]
    seen = [0] * len(HUBS)
    for index, (hub, _name) in enumerate(bricks):
        seen[hub] += 1
        table[f"{HUBS[hub][1]} - {kind}" + (f" {seen[hub]}" if counts[hub] > 1 else "")] = BASE_ID + first + index
    return table


TOKEN_LOCATION_TABLE = {token_location_name(entry): BASE_ID + 7_000 + entry[1] for entry in WITH_TOKEN}
QUEST_LOCATION_TABLE = {f"Quest - {quest[1]}": BASE_ID + 8_000 + index for index, quest in enumerate(QUESTS)}
HUB_PERIL_LOCATION_TABLE = numbered_hub_table(PERILS, "Stan Lee in Peril", 8_300)
GOLD_BRICK_LOCATION_TABLE = numbered_hub_table(GOLD_BRICKS, "Gold Brick", 8_400)

LOCATION_TABLES = (STORY_LOCATION_TABLE, TRUE_AVENGER_LOCATION_TABLE, RED_BRICK_LOCATION_TABLE, LEVEL_PERIL_LOCATION_TABLE,
                   MINIKIT_LOCATION_TABLE, SHOP_LOCATION_TABLE, EXTRA_LOCATION_TABLE, GIVEN_LOCATION_TABLE,
                   TOKEN_LOCATION_TABLE, QUEST_LOCATION_TABLE, HUB_PERIL_LOCATION_TABLE, GOLD_BRICK_LOCATION_TABLE)
# Everything the game's own 100% counts, and the quests, which only give tokens. No DLC counts.
BASE_LOCATION_TABLE = {name: code for table in LOCATION_TABLES for name, code in table.items()}

# Only in seeds that include the DLC.
DLC_STORY_LOCATION_TABLE = level_table(DLC_LABELS, "Story Completion", 10_000)
DLC_TRUE_AVENGER_LOCATION_TABLE = level_table(DLC_LABELS, "True Avenger", 10_100)
DLC_PERIL_LOCATION_TABLE = level_table(DLC_LABELS, "Stan Lee in Peril", 10_200)
DLC_MINIKIT_LOCATION_TABLE = minikit_table(DLC_LABELS, 10_300)
DLC_LOCATION_TABLE = {**DLC_STORY_LOCATION_TABLE, **DLC_TRUE_AVENGER_LOCATION_TABLE, **DLC_PERIL_LOCATION_TABLE,
                      **DLC_MINIKIT_LOCATION_TABLE}

ALL_LOCATION_TABLE = {**BASE_LOCATION_TABLE, **DLC_LOCATION_TABLE}
assert len(set(ALL_LOCATION_TABLE.values())) == len(ALL_LOCATION_TABLE) == \
    sum(map(len, LOCATION_TABLES)) + len(DLC_LEVELS) * (3 + MINIKITS)
assert len(set(ITEM_NAME_TO_ID.values())) == len(ITEM_NAME_TO_ID)

# The groups of the Percentages goal, by the name of their option. The client counts the same ones.
PERCENTAGE_GROUPS = {
    "minikit_percentage": MINIKIT_LOCATION_TABLE,
    "true_avenger_percentage": TRUE_AVENGER_LOCATION_TABLE,
    "red_brick_percentage": RED_BRICK_LOCATION_TABLE,
    "token_percentage": TOKEN_LOCATION_TABLE,
    "stan_lee_percentage": {**LEVEL_PERIL_LOCATION_TABLE, **HUB_PERIL_LOCATION_TABLE},
    "hub_percentage": {**GOLD_BRICK_LOCATION_TABLE, **QUEST_LOCATION_TABLE},
    "characters_shop_percentage": SHOP_LOCATION_TABLE,
    "extras_shop_percentage": EXTRA_LOCATION_TABLE,
}
# Numbers quoted in options.py.
assert [len(table) for table in PERCENTAGE_GROUPS.values()] == [150, 15, 15, 196, 35, 243, 200, 18]
