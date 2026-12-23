"""Item and location names and ids for the LEGO Star Wars III: The Clone Wars world.

Kept free of Archipelago imports so tools/generate_clone_wars_client_data.py can read it: the world and the client then
share one source.
"""

from .character_data import ABILITIES, CHARACTERS, STARTING
from .extra_data import EXTRAS
from .level_data import LEVELS, MISSIONS, PLANETS

GAME_NAME = "LEGO Star Wars III: The Clone Wars"
# Distinct from TCS (1_234_567_000 and up), LEGO Batman (1_234_667_000), LEGO Indiana Jones (1_234_767_000) and
# LEGO Harry Potter (1_234_867_000).
BASE_ID = 1_234_967_000
LOGIC_VERSION = 4

LEVEL_LABELS = tuple(f"{label} - {name}" for label, name, *_rest in LEVELS)
# The Prologue and Ventress' story are open from the start, so that solo seeds have enough early checks to fill.
STARTING_LEVEL_INDICES = tuple(index for index, level in enumerate(LEVELS)
                               if level[0].split()[0] in ("Prologue", "Ventress"))
BONUS_LEVEL_INDICES = tuple(index for index, level in enumerate(LEVELS) if level[0] == "Bonus")

MINIKITS = 10

# Items.
FILLER_ITEMS = {"Silver Stud": BASE_ID + 1, "Gold Stud": BASE_ID + 2, "Blue Stud": BASE_ID + 3,
                "Purple Stud": BASE_ID + 4}
LEVEL_UNLOCK_NAMES = tuple(f"Level Unlock: {label}" for label in LEVEL_LABELS)
LEVEL_UNLOCK_ITEM_TABLE = {name: BASE_ID + 100 + index for index, name in enumerate(LEVEL_UNLOCK_NAMES)}

# Characters and vehicles: all that count towards 100% except Anakin and Obi-Wan, whom the client keeps unlocked. The item id is
# BASE_ID + 1000 + the save index from CHARS.TXT, which numbers the unlock bytes.
STARTING_CHARACTERS = tuple(entry for entry in CHARACTERS if entry[0] in STARTING)
RANDOMIZED = tuple(entry for entry in CHARACTERS if entry[0] not in STARTING)
# The ones a player buys. The rest are given by completing a level. Cad Bane and Count Dooku are on sale long before the
# bonus level that gives them, so they count as bought.
SOLD = tuple(entry for entry in RANDOMIZED if entry[7] or not entry[6])
STORY_UNLOCK_ENTRIES = tuple(entry for entry in RANDOMIZED if entry not in SOLD)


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
STORY_LOCATION_TABLE = {f"{label} - Story Completion": BASE_ID + 2_000 + index
                        for index, label in enumerate(LEVEL_LABELS)}
TRUE_JEDI_LOCATION_TABLE = {f"{label} - True Jedi": BASE_ID + 2_100 + index
                            for index, label in enumerate(LEVEL_LABELS)}
MINIKIT_LOCATION_TABLE = {f"{label} - Minikit {number + 1}": BASE_ID + 3_000 + index * MINIKITS + number
                          for index, label in enumerate(LEVEL_LABELS) for number in range(MINIKITS)}
SHOP_LOCATION_TABLE = {f"Purchase {entry[2]}": BASE_ID + 4_000 + entry[1] for entry in SOLD}
# Sent when any level that gives the character (entry[6]) is complete. Logic and client both use this.
STORY_UNLOCK_LOCATION_TABLE = {f"Level Completion - Unlock {entry[2]}": BASE_ID + 8_000 + entry[1]
                               for entry in STORY_UNLOCK_ENTRIES}
EXTRA_LOCATION_TABLE = {f"Purchase Extra: {extra[0]}": BASE_ID + 5_000 + extra[2] for extra in EXTRAS}
# The stud multipliers. Logic expects one before any True Jedi.
MULTIPLIER_ITEMS = tuple(name for name in EXTRA_ITEM_TABLE if name.startswith("Extra: Score x"))
MULTIPLIER_LOCATIONS = tuple(name for name in EXTRA_LOCATION_TABLE if name.rpartition(" ")[0].endswith("Score")
                             and name.rpartition(" ")[2].startswith("x"))
assert len(MULTIPLIER_ITEMS) == len(MULTIPLIER_LOCATIONS) == 5
RED_BRICK_LOCATION_TABLE = {f"Hub - Red Brick ({extra[0]})": BASE_ID + 5_100 + extra[2] for extra in EXTRAS}
SPACE_MISSION_LOCATION_TABLE = {f"{planet} - Space Mission": BASE_ID + 6_000 + index
                                for index, planet in enumerate(PLANETS)}
REPUBLIC_ASSAULT_LOCATION_TABLE = {f"{planet} - Republic Assault": BASE_ID + 6_100 + index
                                   for index, planet in enumerate(PLANETS)}
SEPARATIST_ASSAULT_LOCATION_TABLE = {f"{planet} - Separatist Assault": BASE_ID + 6_200 + index
                                     for index, planet in enumerate(PLANETS)}
MISSION_LOCATION_TABLE = {f"Bounty Hunter Mission {index + 1} - {target}": BASE_ID + 7_000 + index
                          for index, (target, *_rest) in enumerate(MISSIONS)}

LOCATION_TABLES = (STORY_LOCATION_TABLE, TRUE_JEDI_LOCATION_TABLE, MINIKIT_LOCATION_TABLE, SHOP_LOCATION_TABLE,
                   EXTRA_LOCATION_TABLE, RED_BRICK_LOCATION_TABLE, SPACE_MISSION_LOCATION_TABLE,
                   REPUBLIC_ASSAULT_LOCATION_TABLE, SEPARATIST_ASSAULT_LOCATION_TABLE, MISSION_LOCATION_TABLE,
                   STORY_UNLOCK_LOCATION_TABLE)
ALL_LOCATION_TABLE = {name: code for table in LOCATION_TABLES for name, code in table.items()}
assert len(set(ALL_LOCATION_TABLE.values())) == len(ALL_LOCATION_TABLE) == sum(map(len, LOCATION_TABLES))
assert len(set(ITEM_NAME_TO_ID.values())) == len(ITEM_NAME_TO_ID)
# Numbers quoted in options.py.
assert (len(MINIKIT_LOCATION_TABLE), len(SHOP_LOCATION_TABLE), len(EXTRA_LOCATION_TABLE)) == (220, 105, 18), \
    len(SHOP_LOCATION_TABLE)
