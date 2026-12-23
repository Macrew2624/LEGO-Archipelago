"""Item and location names and ids for the LEGO Indiana Jones 2 world.

Kept free of Archipelago imports so tools/generate_indy2_client_data.py can read it: the world and the client then
share one source.
"""

from .character_data import ABILITIES, ALSO_SOLD, CHARACTERS, PURCHASES, STARTING
from .extra_data import EXTRAS
from .level_data import HUBS, LEVELS, TUTORIALS

GAME_NAME = "LEGO Indiana Jones 2: The Adventure Continues"
# Distinct from the other games' blocks, which end with LEGO Harry Potter: Years 5-7 (1_235_167_000 and up).
BASE_ID = 1_235_267_000
LOGIC_VERSION = 1

STORY, TREASURE, BONUS, SUPER_BONUS = "Story", "Treasure", "Bonus", "Super Bonus"


def level_label(level: tuple) -> str:
    hub, kind, number, name = level[:4]
    part = kind if kind == SUPER_BONUS else f"{kind} {number}"
    return f"{HUBS[hub][0]} {part} - {name}"


# LEVELS lists the 30 story levels first, then the 30 treasure, 30 bonus and 6 super bonus levels.
LEVEL_LABELS = tuple(map(level_label, LEVELS))
STORY_LEVELS = tuple(index for index, level in enumerate(LEVELS) if level[1] == STORY)
TREASURE_LEVELS = tuple(index for index, level in enumerate(LEVELS) if level[1] == TREASURE)
BONUS_LEVELS = tuple(index for index, level in enumerate(LEVELS) if level[1] in (BONUS, SUPER_BONUS))
assert STORY_LEVELS == tuple(range(30)) and TREASURE_LEVELS == tuple(range(30, 60))
assert [level[:1] + level[2:3] for level in LEVELS[:30]] == [level[:1] + level[2:3] for level in LEVELS[30:60]]

# A new game starts in the first Crystal Skull hub, so its levels are open from the start.
STARTING_HUB = 3
STARTING_LEVEL_INDICES = tuple(index for index in STORY_LEVELS if LEVELS[index][0] == STARTING_HUB)

# Items.
FILLER_ITEMS = {"Silver Stud": BASE_ID + 1, "Gold Stud": BASE_ID + 2, "Blue Stud": BASE_ID + 3,
                "Purple Stud": BASE_ID + 4}
# One per story level, which also covers the treasure level with the same hub and number.
LEVEL_UNLOCK_NAMES = tuple(f"Level Unlock: {LEVEL_LABELS[index]}" for index in STORY_LEVELS)
LEVEL_UNLOCK_ITEM_TABLE = {name: BASE_ID + 100 + index for index, name in enumerate(LEVEL_UNLOCK_NAMES)}

CHARACTER_BY_ID = {entry[0]: entry for entry in CHARACTERS}
# Everything counted that a hub sells, except the characters the hubs start with. The item id is BASE_ID + 1000 + the save
# index, which numbers the ownership bytes.
RANDOMIZED = tuple(entry for entry in CHARACTERS
                   if entry[0] not in STARTING and any(purchase[0] == entry[0] for purchase in PURCHASES))


def unlock_item_name(entry: tuple) -> str:
    return f"{'Vehicle' if entry[4] else 'Character'}: {entry[2]}"


CHARACTER_ITEM_TABLE = {unlock_item_name(entry): BASE_ID + 1_000 + entry[1] for entry in RANDOMIZED}
RANDOMIZED_IDS = frozenset(entry[0] for entry in RANDOMIZED)

# What each hub needs. A character only helps in the hubs that sell it. BASIC holds, for every ability that someone for
# sale from the start has, the items that give it; LATE is for abilities that only come with characters who appear once
# something is done in the hub. Abilities the hub's own starting characters have are left out.
BASIC_ABILITIES, LATE_ABILITIES, RACE_VEHICLES = [], [], []
for _hub, (_short, _name, _vehicles) in enumerate(HUBS):
    _starting = {ability for name, hub in ALSO_SOLD if hub == _hub and name in STARTING
                 for ability in CHARACTER_BY_ID[name][3]}
    if (_hub, "mac") in ((purchase[1], purchase[0]) for purchase in PURCHASES):
        _starting |= set(CHARACTER_BY_ID["mac"][3])
    _late = {purchase[0] for purchase in PURCHASES if purchase[1] == _hub and purchase[3]}
    _here = [name for name, hub in [purchase[:2] for purchase in PURCHASES] + list(ALSO_SOLD)
             if hub == _hub and name in RANDOMIZED_IDS]
    _basic, _later = {}, {}
    for _ability in ABILITIES:
        _providers = [name for name in _here if _ability in CHARACTER_BY_ID[name][3]]
        if _ability in _starting or not _providers:
            continue
        _early = [name for name in _providers if name not in _late]
        (_basic if _early else _later)[_ability] = tuple(
            unlock_item_name(CHARACTER_BY_ID[name]) for name in _early or _providers)
    BASIC_ABILITIES.append(_basic)
    LATE_ABILITIES.append(_later)
    RACE_VEHICLES.append(tuple(unlock_item_name(CHARACTER_BY_ID[name]) for name in _vehicles))
PROGRESSION_CHARACTERS = frozenset(
    [name for table in BASIC_ABILITIES + LATE_ABILITIES for providers in table.values() for name in providers]
    + [name for vehicles in RACE_VEHICLES for name in vehicles])
assert PROGRESSION_CHARACTERS <= set(CHARACTER_ITEM_TABLE)

# The Extras, items unless the Randomize Extras option is off. The item id is BASE_ID + 700 + the bit of its purchase.
EXTRA_ITEM_TABLE = {f"Extra: {extra[0]}": BASE_ID + 700 + extra[2] for extra in EXTRAS}

ITEM_NAME_TO_ID = {**FILLER_ITEMS, **LEVEL_UNLOCK_ITEM_TABLE, **CHARACTER_ITEM_TABLE, **EXTRA_ITEM_TABLE}

# Locations.
COMPLETION_NAMES = tuple(f"{label} - {'Story ' if LEVELS[index][1] == STORY else ''}Completion"
                         for index, label in enumerate(LEVEL_LABELS))
COMPLETION_LOCATION_TABLE = {name: BASE_ID + 2_000 + index for index, name in enumerate(COMPLETION_NAMES)}
STORY_LOCATION_TABLE = {COMPLETION_NAMES[index]: BASE_ID + 2_000 + index for index in STORY_LEVELS}
# The game counts no True Adventurer in the super bonus levels.
TRUE_LEVELS = tuple(index for index, level in enumerate(LEVELS) if level[1] != SUPER_BONUS)
TRUE_NAMES = {index: f"{LEVEL_LABELS[index]} - True Adventurer" for index in TRUE_LEVELS}
TRUE_LOCATION_TABLE = {name: BASE_ID + 2_100 + index for index, name in TRUE_NAMES.items()}

_sold_in = {}
for _purchase in PURCHASES:
    _sold_in.setdefault(_purchase[0], []).append(_purchase[1])


def purchase_name(purchase: tuple) -> str:
    name = CHARACTER_BY_ID[purchase[0]][2]
    return f"Purchase {name} ({HUBS[purchase[1]][0]})" if len(_sold_in[purchase[0]]) > 1 else f"Purchase {name}"


def purchase_code(purchase: tuple) -> int:
    """BASE_ID + 4000 + the save index; in the second and later hubs that sell it, BASE_ID + 6000 + 500 x hub + index."""
    index = CHARACTER_BY_ID[purchase[0]][1]
    return BASE_ID + (4_000 if _sold_in[purchase[0]][0] == purchase[1] else 6_000 + 500 * purchase[1]) + index


SHOP_LOCATION_TABLE = {purchase_name(purchase): purchase_code(purchase) for purchase in PURCHASES}
EXTRA_LOCATION_TABLE = {f"Purchase Extra: {extra[0]}": BASE_ID + 5_000 + extra[2] for extra in EXTRAS}
# The stud multipliers. Logic expects one before any True Adventurer.
MULTIPLIER_ITEMS = tuple(name for name in EXTRA_ITEM_TABLE if name.startswith("Extra: Score x"))
MULTIPLIER_LOCATIONS = tuple(name for name in EXTRA_LOCATION_TABLE if name.startswith("Purchase Extra: Score x"))
assert len(MULTIPLIER_ITEMS) == len(MULTIPLIER_LOCATIONS) == 6

# The Level Creator's share of the game's 100%: four tutorials, and the objects bought for it. The game gives its full
# share for 252 of the 254 objects, so there is a check for every 21.
TUTORIAL_LOCATION_TABLE = {f"Level Creator - Tutorial {number}": BASE_ID + 5_100 + number
                           for number, _room in TUTORIALS}
OBJECT_STEP, OBJECT_STEPS = 21, 12
OBJECT_LOCATION_TABLE = {f"Level Creator - {OBJECT_STEP * step} Objects": BASE_ID + 5_200 + step
                         for step in range(1, OBJECT_STEPS + 1)}
CREATOR_LOCATION_TABLE = {**TUTORIAL_LOCATION_TABLE, **OBJECT_LOCATION_TABLE}

LOCATION_TABLES = (COMPLETION_LOCATION_TABLE, TRUE_LOCATION_TABLE, SHOP_LOCATION_TABLE, EXTRA_LOCATION_TABLE,
                   CREATOR_LOCATION_TABLE)
ALL_LOCATION_TABLE = {name: code for table in LOCATION_TABLES for name, code in table.items()}
# The checks that the Bonus Levels option removes.
BONUS_LOCATION_TABLE = {name: code for index in BONUS_LEVELS
                        for name, code in ((COMPLETION_NAMES[index], BASE_ID + 2_000 + index),
                                           (TRUE_NAMES.get(index), BASE_ID + 2_100 + index)) if name}
assert len(set(ALL_LOCATION_TABLE.values())) == len(ALL_LOCATION_TABLE) == sum(map(len, LOCATION_TABLES)) == 346
assert len(set(ITEM_NAME_TO_ID.values())) == len(ITEM_NAME_TO_ID)
# Numbers quoted in options.py.
assert (len(COMPLETION_LOCATION_TABLE), len(TRUE_LOCATION_TABLE), len(SHOP_LOCATION_TABLE), len(EXTRA_LOCATION_TABLE),
        len(BONUS_LOCATION_TABLE), len(CREATOR_LOCATION_TABLE)) == (96, 90, 126, 18, 66, 16)
