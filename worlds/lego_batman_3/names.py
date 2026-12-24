"""Item and location names and ids for the LEGO Batman 3: Beyond Gotham world.

Kept free of Archipelago imports so tools/generate_batman3_client_data.py can read it: the world and the client then
share one source.
"""

from .character_data import ABILITIES, CHARACTERS, COLLECTION_SIZE, LINKED, STARTING, SUITS, TOKEN_PLACES
from .extra_data import EXTRAS
from .hub_data import PERILS, PUZZLES, QUESTS, RACES, VR_ROOMS
from .level_data import DLC_LEVELS, LEVELS, RED_BRICKS

GAME_NAME = "LEGO Batman 3: Beyond Gotham"
# Each game has its own block of 100,000; ADDING-A-GAME.md lists them.
BASE_ID = 1_235_467_000
LOGIC_VERSION = 1

LEVEL_LABELS = tuple(f"{label} - {name}" for label, name, *_rest in LEVELS)
BONUS_LEVEL = len(LEVELS) - 1
# The first two levels are open from the start, so that solo seeds have enough early checks to fill.
STARTING_LEVEL_INDICES = (0, 1)
# The DLC levels come after the others wherever levels are numbered.
DLC_LABELS = tuple(f"DLC Level - {name}" for name, _file in DLC_LEVELS)

MINIKITS = 10

# Items.
FILLER_ITEMS = {"Silver Stud": BASE_ID + 1, "Gold Stud": BASE_ID + 2, "Blue Stud": BASE_ID + 3,
                "Purple Stud": BASE_ID + 4}
LEVEL_UNLOCK_NAMES = tuple(f"Level Unlock: {label}" for label in LEVEL_LABELS)
DLC_UNLOCK_NAMES = tuple(f"Level Unlock: {label}" for label in DLC_LABELS)
LEVEL_UNLOCK_ITEM_TABLE = {name: BASE_ID + 100 + index for index, name in enumerate(LEVEL_UNLOCK_NAMES + DLC_UNLOCK_NAMES)}

# Every character and vehicle except Batman and Robin, whom the client keeps unlocked. The item id is BASE_ID + 1000 + the
# position in the game's collection table, as the game only gives out character indices while it starts.
RANDOMIZED = tuple(entry for entry in CHARACTERS if entry[0] not in STARTING)
# The ones a player buys, the ones a level gives, and the ones the hubs give.
SOLD = tuple(entry for entry in CHARACTERS if entry[6] == "token")
GIVEN_BY_LEVEL = tuple(entry for entry in CHARACTERS if entry[6] == "level")
GIVEN_BY_HUB = tuple(entry for entry in CHARACTERS if entry[6] in ("story", "perils", "quests"))
assert len(SOLD) + len(GIVEN_BY_LEVEL) + len(GIVEN_BY_HUB) == len(CHARACTERS)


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
TRUE_HERO_LOCATION_TABLE = level_table(LEVEL_LABELS, "True Hero", 2_100)
RED_BRICK_LOCATION_TABLE = level_table(LEVEL_LABELS, "Red Brick", 2_200)
LEVEL_PERIL_LOCATION_TABLE = level_table(LEVEL_LABELS, "Adam West in Peril", 2_300)
MINIKIT_LOCATION_TABLE = minikit_table(LEVEL_LABELS, 3_000)
SHOP_LOCATION_TABLE = {f"Purchase {entry[2]}": BASE_ID + 4_000 + entry[1] for entry in SOLD}
EXTRA_LOCATION_TABLE = {f"Purchase Extra: {extra[0]}": BASE_ID + 5_000 + extra[2] for extra in EXTRAS}
# The stud multipliers. Logic expects one before True Hero.
MULTIPLIER_ITEMS = tuple(name for name in EXTRA_ITEM_TABLE if name.startswith("Extra: Studs x"))
MULTIPLIER_LOCATIONS = tuple(name for name in EXTRA_LOCATION_TABLE if name.startswith("Purchase Extra: Studs x"))
assert len(MULTIPLIER_ITEMS) == len(MULTIPLIER_LOCATIONS) == 5


def given_location_name(entry: tuple) -> str:
    return f"{'Level Completion - ' if entry[6] == 'level' else ''}Unlock {entry[2]}"


GIVEN_LOCATION_TABLE = {given_location_name(entry): BASE_ID + 6_000 + entry[1] for entry in GIVEN_BY_LEVEL + GIVEN_BY_HUB}


def token_location_name(entry: tuple) -> str:
    if entry[8] >= 0:
        place = f"VR Mission - {VR_ROOMS[entry[8]][0]}"
    elif entry[7] >= 0:
        place = LEVEL_LABELS[entry[7]]
    else:
        place = dict(TOKEN_PLACES)[entry[9].partition("_")[0]]
    return f"{place} - Character Token: {entry[2]}"


def suit_location_name(suit: tuple) -> str:
    return f"{LEVEL_LABELS[suit[1]] if suit[1] >= 0 else dict(TOKEN_PLACES)['HUB']} - Suit Token: {suit[0]}"


CHARACTER_TOKEN_LOCATION_TABLE = {token_location_name(entry): BASE_ID + 7_000 + entry[1] for entry in SOLD}
SUIT_TOKEN_LOCATION_TABLE = {suit_location_name(suit): BASE_ID + 7_500 + index for index, suit in enumerate(SUITS)}
QUEST_LOCATION_TABLE = {f"Quest - {name}": BASE_ID + 8_000 + index for index, (name, _brick) in enumerate(QUESTS)}
PUZZLE_LOCATION_TABLE = {name: BASE_ID + 8_100 + index for index, (name, _brick) in enumerate(PUZZLES)}
RACE_LOCATION_TABLE = {name: BASE_ID + 8_200 + index for index, (name, _brick) in enumerate(RACES)}
HUB_PERIL_LOCATION_TABLE = {name: BASE_ID + 8_300 + index for index, (name, _brick) in enumerate(PERILS)}
VR_LOCATION_TABLE = {f"VR Mission - {room[0]}": BASE_ID + 8_400 + index for index, room in enumerate(VR_ROOMS)}

LOCATION_TABLES = (STORY_LOCATION_TABLE, TRUE_HERO_LOCATION_TABLE, RED_BRICK_LOCATION_TABLE, LEVEL_PERIL_LOCATION_TABLE,
                   MINIKIT_LOCATION_TABLE, SHOP_LOCATION_TABLE, EXTRA_LOCATION_TABLE, GIVEN_LOCATION_TABLE,
                   CHARACTER_TOKEN_LOCATION_TABLE, SUIT_TOKEN_LOCATION_TABLE, QUEST_LOCATION_TABLE, PUZZLE_LOCATION_TABLE,
                   RACE_LOCATION_TABLE, HUB_PERIL_LOCATION_TABLE, VR_LOCATION_TABLE)
# Everything the game's own 100% counts. No DLC does.
BASE_LOCATION_TABLE = {name: code for table in LOCATION_TABLES for name, code in table.items()}

# Only in seeds that include the DLC.
DLC_STORY_LOCATION_TABLE = level_table(DLC_LABELS, "Story Completion", 10_000)
DLC_TRUE_HERO_LOCATION_TABLE = level_table(DLC_LABELS, "True Hero", 10_100)
DLC_PERIL_LOCATION_TABLE = level_table(DLC_LABELS, "Adam West in Peril", 10_200)
DLC_MINIKIT_LOCATION_TABLE = minikit_table(DLC_LABELS, 10_300)
DLC_LOCATION_TABLE = {**DLC_STORY_LOCATION_TABLE, **DLC_TRUE_HERO_LOCATION_TABLE, **DLC_PERIL_LOCATION_TABLE,
                      **DLC_MINIKIT_LOCATION_TABLE}

ALL_LOCATION_TABLE = {**BASE_LOCATION_TABLE, **DLC_LOCATION_TABLE}
assert len(set(ALL_LOCATION_TABLE.values())) == len(ALL_LOCATION_TABLE) == \
    sum(map(len, LOCATION_TABLES)) + len(DLC_LEVELS) * (3 + MINIKITS)
assert len(set(ITEM_NAME_TO_ID.values())) == len(ITEM_NAME_TO_ID)

# The groups of the Percentages goal, by the name of their option. The client counts the same ones.
PERCENTAGE_GROUPS = {
    "minikit_percentage": MINIKIT_LOCATION_TABLE,
    "true_hero_percentage": TRUE_HERO_LOCATION_TABLE,
    "red_brick_percentage": RED_BRICK_LOCATION_TABLE,
    "token_percentage": {**CHARACTER_TOKEN_LOCATION_TABLE, **SUIT_TOKEN_LOCATION_TABLE},
    "adam_west_percentage": {**LEVEL_PERIL_LOCATION_TABLE, **HUB_PERIL_LOCATION_TABLE},
    "hub_percentage": {**QUEST_LOCATION_TABLE, **PUZZLE_LOCATION_TABLE, **RACE_LOCATION_TABLE, **VR_LOCATION_TABLE},
    "characters_shop_percentage": SHOP_LOCATION_TABLE,
    "extras_shop_percentage": EXTRA_LOCATION_TABLE,
}
# Numbers quoted in options.py.
assert [len(table) for table in PERCENTAGE_GROUPS.values()] == [160, 16, 16, 163, 30, 160, 147, 20]
