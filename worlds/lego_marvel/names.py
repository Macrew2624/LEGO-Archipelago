"""Item and location names and ids for the LEGO Marvel Super Heroes world.

Kept free of Archipelago imports so tools/generate_marvel_client_data.py can read it: the world and the client then share
one source.
"""

from .character_data import ABILITIES, CHARACTERS, COLLECTION_SIZE, STARTING
from .extra_data import EXTRAS
from .hub_data import BRICKS, PERILS, PHOTOS, QUESTS, RACES
from .level_data import BONUS_LEVEL, LEVELS, MISSIONS

GAME_NAME = "LEGO Marvel Super Heroes"
# Each game has its own block of 100,000; ADDING-A-GAME.md lists them.
BASE_ID = 1_235_867_000
LOGIC_VERSION = 1

LEVEL_LABELS = tuple(f"{label} - {name}" for label, name, *_rest in LEVELS)
MISSION_LABELS = tuple(f"Mission - {name}" for name, *_rest in MISSIONS)
# Open from the start, so that a solo seed can fill.
STARTING_LEVEL_INDICES = (0, 1)

MINIKITS = 10

# Items.
FILLER_ITEMS = {"Silver Stud": BASE_ID + 1, "Gold Stud": BASE_ID + 2, "Blue Stud": BASE_ID + 3,
                "Purple Stud": BASE_ID + 4}
LEVEL_UNLOCK_NAMES = tuple(f"Level Unlock: {label}" for label in LEVEL_LABELS)
LEVEL_UNLOCK_ITEM_TABLE = {name: BASE_ID + 100 + index for index, name in enumerate(LEVEL_UNLOCK_NAMES)}

# Everyone except Iron Man (Mark 6), Hulk and Spider-Man, whom the client keeps unlocked. The item id is BASE_ID + 1000 + the
# position in the game's collection table, as the game only gives out save indices while it starts.
RANDOMIZED = tuple(entry for entry in CHARACTERS if entry[0] not in STARTING)
SOLD = tuple(entry for entry in CHARACTERS if entry[4])
# The game counts whoever a level gives when its story is completed. It doesn't count the others that are not sold.
GIVEN_BY_STORY = tuple(entry for entry in CHARACTERS if entry[6] == "story")


def unlock_item_name(entry: tuple) -> str:
    return f"{'Vehicle' if entry[5] else 'Character'}: {entry[2]}"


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
def _table(labels: tuple[str, ...], check: str, first: int) -> dict[str, int]:
    return {f"{label} - {check}": BASE_ID + first + index for index, label in enumerate(labels)}


STORY_LOCATION_TABLE = _table(LEVEL_LABELS, "Story Completion", 2_000)
# The game's own name for True Hero.
LEVEL_TRUE_BELIEVER_LOCATION_TABLE = _table(LEVEL_LABELS, "True Believer", 2_100)
LEVEL_PERIL_LOCATION_TABLE = _table(LEVEL_LABELS, "Stan Lee in Peril", 2_200)
MISSION_LOCATION_TABLE = _table(MISSION_LABELS, "Completion", 2_300)
MISSION_TRUE_BELIEVER_LOCATION_TABLE = _table(MISSION_LABELS, "True Believer", 2_400)
MISSION_PERIL_LOCATION_TABLE = _table(MISSION_LABELS, "Stan Lee in Peril", 2_500)
# Finding a Red Brick counts on its own. It puts the Extra on sale.
RED_BRICK_LOCATION_TABLE = _table(MISSION_LABELS, "Red Brick", 2_600)
MINIKIT_LOCATION_TABLE = {f"{label} - Minikit {number + 1}": BASE_ID + 3_000 + index * MINIKITS + number
                          for index, label in enumerate(LEVEL_LABELS) for number in range(MINIKITS)}
SHOP_LOCATION_TABLE = {f"Purchase {entry[2]}": BASE_ID + 4_000 + entry[1] for entry in SOLD}
EXTRA_LOCATION_TABLE = {f"Purchase Extra: {extra[0]}": BASE_ID + 5_000 + extra[2] for extra in EXTRAS}
STORY_UNLOCK_LOCATION_TABLE = {f"Level Completion - Unlock {entry[2]}": BASE_ID + 6_000 + entry[1] for entry in GIVEN_BY_STORY}
# The stud multipliers. Logic expects one before True Believer.
MULTIPLIER_ITEMS = tuple(name for name in EXTRA_ITEM_TABLE if name.startswith("Extra: Studs x"))
assert len(MULTIPLIER_ITEMS) == 5
# Studs x2 is on sale from the start, so there is always one to buy.
assert EXTRAS[0][0] == "Studs x2" and EXTRAS[0][4] < 0


def _hub_table(name: str, pickups: tuple, first: int) -> dict[str, int]:
    """Numbered from 1 in the game's order, with the quests on the Helicarrier marked as such."""
    return {f"Manhattan - {name} {pickup[0] + 1}{' (Helicarrier)' if pickup[1].startswith('HeliQuest') else ''}":
            BASE_ID + first + pickup[0] for pickup in pickups}


HUB_BRICK_LOCATION_TABLE = _hub_table("Gold Brick", BRICKS, 7_000)
QUEST_LOCATION_TABLE = _hub_table("Quest", QUESTS, 7_100)
PHOTO_LOCATION_TABLE = _hub_table("Photo Quest", PHOTOS, 7_200)
RACE_LOCATION_TABLE = _hub_table("Race", RACES, 7_300)
HUB_PERIL_LOCATION_TABLE = _hub_table("Stan Lee in Peril", PERILS, 7_400)
BONUS_LEVEL_LOCATION_TABLE = {f"Bonus Level - {BONUS_LEVEL[0]} Completion": BASE_ID + 7_500}

# Groups the goal counts.
TRUE_BELIEVER_LOCATION_TABLE = {**LEVEL_TRUE_BELIEVER_LOCATION_TABLE, **MISSION_TRUE_BELIEVER_LOCATION_TABLE}
PERIL_LOCATION_TABLE = {**LEVEL_PERIL_LOCATION_TABLE, **MISSION_PERIL_LOCATION_TABLE, **HUB_PERIL_LOCATION_TABLE}
ALL_QUEST_LOCATION_TABLE = {**QUEST_LOCATION_TABLE, **PHOTO_LOCATION_TABLE}

LOCATION_TABLES = (STORY_LOCATION_TABLE, TRUE_BELIEVER_LOCATION_TABLE, MINIKIT_LOCATION_TABLE, PERIL_LOCATION_TABLE,
                   STORY_UNLOCK_LOCATION_TABLE, MISSION_LOCATION_TABLE, RED_BRICK_LOCATION_TABLE, HUB_BRICK_LOCATION_TABLE,
                   ALL_QUEST_LOCATION_TABLE, RACE_LOCATION_TABLE, SHOP_LOCATION_TABLE, EXTRA_LOCATION_TABLE,
                   BONUS_LEVEL_LOCATION_TABLE)
ALL_LOCATION_TABLE = {name: code for table in LOCATION_TABLES for name, code in table.items()}
assert len(set(ALL_LOCATION_TABLE.values())) == len(ALL_LOCATION_TABLE) == sum(map(len, LOCATION_TABLES))
assert len(set(ITEM_NAME_TO_ID.values())) == len(ITEM_NAME_TO_ID)
# Numbers quoted in options.py.
assert tuple(map(len, (MINIKIT_LOCATION_TABLE, TRUE_BELIEVER_LOCATION_TABLE, PERIL_LOCATION_TABLE, RED_BRICK_LOCATION_TABLE,
                       HUB_BRICK_LOCATION_TABLE, ALL_QUEST_LOCATION_TABLE, RACE_LOCATION_TABLE, SHOP_LOCATION_TABLE,
                       EXTRA_LOCATION_TABLE))) == (150, 26, 50, 11, 54, 58, 21, 163, 15)
