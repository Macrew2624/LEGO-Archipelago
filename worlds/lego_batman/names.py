"""Item and location names and ids for the LEGO Batman world.

Kept free of Archipelago imports so tools/generate_batman_client_data.py can read it to write the
client's id table: the world and the client then share one source.
"""

from .character_data import CHARACTER_ABILITIES, CHARACTERS, VEHICLE_ABILITIES
from .extra_data import RED_BRICK_EXTRAS, SHOP_EXTRAS
from .hint_data import HINTS
from .level_data import BONUS_LEVELS, LEVELS
from .suit_data import SUITS

GAME_NAME = "LEGO Batman: The Videogame"
# Distinct from TCS (1_234_567_000 and up), so both games can share one multiworld.
BASE_ID = 1_234_667_000
LOGIC_VERSION = 6  # 2 added the suit unlock checks, 3 the five shop Extras that need no Red Brick, 4 the Hints, 5 randomized Extras, 6 multipliers before True Hero.


def level_label(index: int) -> str:
    side, chapter, number, name, *_rest = LEVELS[index]
    return f"{side.title()} {chapter}-{number} - {name}"


LEVEL_LABELS = tuple(level_label(index) for index in range(len(LEVELS)))
LEVEL_INDEX_BY_FILE = {level[4]: index for index, level in enumerate(LEVELS)}
HERO_CHAPTERS = tuple(
    tuple(index for index, level in enumerate(LEVELS) if level[0] == "hero" and level[1] == chapter)
    for chapter in (1, 2, 3))
HERO_LEVELS = tuple(index for chapter in HERO_CHAPTERS for index in chapter)
# All of Hero Chapter 1 is open from the start (owner's choice, 2026-12-21): with Hero 1-1 alone, solo seeds
# often failed to fill, as nearly every check needs every suit and ability.
STARTING_LEVEL_INDICES = HERO_CHAPTERS[0]

# Items.
FILLER_ITEMS = {"Silver Stud": BASE_ID + 1, "Gold Stud": BASE_ID + 2, "Blue Stud": BASE_ID + 3,
                "Purple Stud": BASE_ID + 4}
LEVEL_UNLOCK_NAMES = tuple(f"Level Unlock: {label}" for label in LEVEL_LABELS)
FREE_PLAY_UNLOCK_NAMES = tuple(f"Free Play Unlock: {label}" for label in LEVEL_LABELS)
LEVEL_UNLOCK_ITEM_TABLE = {name: BASE_ID + 100 + index for index, name in enumerate(LEVEL_UNLOCK_NAMES)}
FREE_PLAY_UNLOCK_ITEM_TABLE = {name: BASE_ID + 200 + index for index, name in enumerate(FREE_PLAY_UNLOCK_NAMES)}
SUIT_ITEM_TABLE = {f"Suit: {name}": BASE_ID + 300 + index for index, (name, *_rest) in enumerate(SUITS)}
SUIT_NAMES = tuple(SUIT_ITEM_TABLE)

# Characters and vehicles: every collectable one except Batman and Robin, who start unlocked. The item id
# is BASE_ID + 1000 + the save index from CHARS.TXT, which the client uses for the unlock bytes.
RANDOMIZED = tuple(entry for entry in CHARACTERS if entry[5] != ("start",))


def unlock_item_name(entry: tuple) -> str:
    return f"{'Vehicle' if entry[3] else 'Character'}: {entry[2]}"


CHARACTER_ITEM_TABLE = {unlock_item_name(entry): BASE_ID + 1_000 + entry[1] for entry in RANDOMIZED}

# Ability providers: the items that give each ability. Every ability needs at least one provider.
ABILITY_PROVIDERS = {
    ability: tuple(unlock_item_name(e) for e in RANDOMIZED if not e[3] and ability in e[4])
    for ability in CHARACTER_ABILITIES
}
VEHICLE_ABILITY_PROVIDERS = {
    kind: {ability: tuple(unlock_item_name(e) for e in RANDOMIZED if e[3] == kind and ability in e[4])
           for ability in VEHICLE_ABILITIES}
    for kind in ("driving", "floating", "flying")
}
# Only abilities some vehicle of that type has can gate a level of that type.
VEHICLE_ABILITY_PROVIDERS = {kind: tuple(p for p in by_ability.values() if p)
                             for kind, by_ability in VEHICLE_ABILITY_PROVIDERS.items()}
for _ability, _providers in ABILITY_PROVIDERS.items():
    assert _providers, f"No randomized character provides {_ability}"
CHARACTER_ABILITY_PROVIDERS = tuple(ABILITY_PROVIDERS.values())
PROGRESSION_CHARACTERS = frozenset(
    name for providers in (*CHARACTER_ABILITY_PROVIDERS, *(p for ps in VEHICLE_ABILITY_PROVIDERS.values() for p in ps))
    for name in providers)

# The Extras, items unless the Randomize Extras option is off. The item id is BASE_ID + 700 + the number their purchase
# check uses.
EXTRA_ITEM_TABLE = {f"Extra: {extra[0]}": BASE_ID + 700 + extra[2] for extra in (*RED_BRICK_EXTRAS, *SHOP_EXTRAS)}

ITEM_NAME_TO_ID = {**FILLER_ITEMS, **LEVEL_UNLOCK_ITEM_TABLE, **FREE_PLAY_UNLOCK_ITEM_TABLE, **SUIT_ITEM_TABLE,
                   **CHARACTER_ITEM_TABLE, **EXTRA_ITEM_TABLE}

# Locations.
STORY_LOCATION_TABLE = {f"{label} - Story Completion": BASE_ID + 2_000 + index
                        for index, label in enumerate(LEVEL_LABELS)}
COLLECTIBLE_LOCATION_TABLE = {}
for _index, _label in enumerate(LEVEL_LABELS):
    for _minikit in range(1, 11):
        COLLECTIBLE_LOCATION_TABLE[f"{_label} - Minikit {_minikit}"] = BASE_ID + 1_000 + _index * 10 + _minikit - 1
    COLLECTIBLE_LOCATION_TABLE[f"{_label} - True Hero"] = BASE_ID + 1_400 + _index
    COLLECTIBLE_LOCATION_TABLE[f"{_label} - Red Brick"] = BASE_ID + 1_500 + _index
    if LEVELS[_index][8]:
        COLLECTIBLE_LOCATION_TABLE[f"{_label} - Citizen in Peril"] = BASE_ID + 1_600 + _index
# Shop entries keep their COLLECTION.TXT order in the id, so the client can map them back.
SHOP_ENTRIES = tuple(entry for entry in RANDOMIZED if entry[6] is not None)
SHOP_LOCATION_TABLE = {f"Purchase {entry[2]}": BASE_ID + 4_000 + entry[7] for entry in SHOP_ENTRIES}
EXTRA_LOCATION_TABLE = {f"Purchase {name}": BASE_ID + 5_000 + table_index
                        for name, _id, table_index, _rest in (*RED_BRICK_EXTRAS, *SHOP_EXTRAS)}
# The stud multipliers. Logic expects one before any True Hero.
MULTIPLIER_ITEMS = tuple(name for name in EXTRA_ITEM_TABLE if name.startswith("Extra: Score x"))
MULTIPLIER_LOCATIONS = tuple(name for name in EXTRA_LOCATION_TABLE if name.rpartition(" ")[0].endswith("Score")
                             and name.rpartition(" ")[2].startswith("x"))
assert len(MULTIPLIER_ITEMS) == len(MULTIPLIER_LOCATIONS) == 5
STORY_UNLOCK_ENTRIES = tuple(entry for entry in RANDOMIZED if entry[5] == ("story",))
STORY_UNLOCK_LOCATION_TABLE = {f"Level Completion - Unlock {entry[2]}": BASE_ID + 6_000 + entry[7]
                               for entry in STORY_UNLOCK_ENTRIES}
# The levels whose Story completion unlocks each one: those it is played in. Logic and client both use this.
STORY_UNLOCK_LEVELS = {entry[0]: tuple(index for index, level in enumerate(LEVELS) if entry[0] in level[9])
                       for entry in STORY_UNLOCK_ENTRIES}
assert all(STORY_UNLOCK_LEVELS.values()), STORY_UNLOCK_LEVELS
# Completing the level that introduces a special suit unlocks that suit in the unmodified game.
SUIT_UNLOCK_LOCATION_TABLE = {f"Level Completion - Unlock {name}": BASE_ID + 7_000 + index
                              for index, (name, _wearer, _area) in enumerate(SUITS)}
SUIT_UNLOCK_LEVELS = {f"Level Completion - Unlock {name}": LEVEL_INDEX_BY_FILE[area] for name, _wearer, area in SUITS}
BONUS_LOCATION_TABLE = {f"Bonus Level - {name} Completion": BASE_ID + 8_000 + index
                        for index, (name, _file, _area) in enumerate(BONUS_LEVELS)}
# Hints are numbered by shop position; the first three are free, so the numbers start at 4.
HINT_LOCATION_TABLE = {f"Purchase Hint {hint[0] + 1}": BASE_ID + 9_000 + hint[0] for hint in HINTS}
ALL_LOCATION_TABLE = {**STORY_LOCATION_TABLE, **COLLECTIBLE_LOCATION_TABLE, **SHOP_LOCATION_TABLE,
                      **EXTRA_LOCATION_TABLE, **STORY_UNLOCK_LOCATION_TABLE,
                      **SUIT_UNLOCK_LOCATION_TABLE, **BONUS_LOCATION_TABLE, **HINT_LOCATION_TABLE}
assert len(set(ALL_LOCATION_TABLE.values())) == len(ALL_LOCATION_TABLE)
assert len(set(ITEM_NAME_TO_ID.values())) == len(ITEM_NAME_TO_ID)
assert len(SHOP_LOCATION_TABLE) == 53 and len(EXTRA_LOCATION_TABLE) == 35 and len(HINT_LOCATION_TABLE) == 40  # Numbers quoted in options.py.
