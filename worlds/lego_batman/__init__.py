"""Archipelago world for LEGO Batman: The Videogame (PC, Steam).

Game data comes from the *_data.py modules, generated from the extracted game files by
tools/extract_batman_data.py. Design agreed with the owner on 2026-12-21:
- Checks: Story completion and True Hero (in Story) of the 30 levels, Free Play collectibles (10 Minikits,
  a Red Brick and a Citizen in Peril per level), Characters shop purchases, Red Brick Extras purchases, the vanilla unlock
  of each Story character and vehicle, and optionally the two bonus levels.
- Items: one Level Unlock per level (hero and villain levels in one pool; Hero Chapter 1 is open from the start),
  Free Play Unlocks, every character and vehicle except Batman and Robin, and the eight special suits.
- Goals and options mirror the TCS world.

Logic is conservative, like TCS: without per-collectible ability data, every Free Play location needs every
suit and one character for each ability (and, in a vehicle level, one vehicle for each vehicle ability of
that level's vehicle type). Two in-game behaviours are unverified and assumed in the safe direction:
- Arkham Asylum, the villain hub, opens once a chapter is complete (ENGLISH.TXT text 380: "Complete a
  chapter to activate this lever"). Villain levels and all shop purchases wait for one complete hero chapter.
- The client may hide a level's Story completion until its Free Play Unlock arrives (as the TCS client
  does), so anything that reads completion (shop entries, the Arkham lever) waits for that too.
"""

import math

from BaseClasses import Item, ItemClassification, Location, Region
from worlds.AutoWorld import World

from .character_data import CHARACTER_ABILITIES, CHARACTERS, VEHICLE_ABILITIES
from .extra_data import RED_BRICK_EXTRAS
from .level_data import BONUS_LEVELS, LEVELS
from .options import Goal, LegoBatmanOptions
from .suit_data import SUITS

GAME_NAME = "LEGO Batman: The Videogame"
# Distinct from TCS (1_234_567_000 and up), so both games can share one multiworld.
BASE_ID = 1_234_667_000
LOGIC_VERSION = 1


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
SUIT_ITEM_TABLE = {f"Suit: {name}": BASE_ID + 300 + index for index, (name, _wearer) in enumerate(SUITS)}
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

ITEM_NAME_TO_ID = {**FILLER_ITEMS, **LEVEL_UNLOCK_ITEM_TABLE, **FREE_PLAY_UNLOCK_ITEM_TABLE, **SUIT_ITEM_TABLE,
                   **CHARACTER_ITEM_TABLE}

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
                        for name, _id, table_index, _area in RED_BRICK_EXTRAS}
STORY_UNLOCK_ENTRIES = tuple(entry for entry in RANDOMIZED if entry[5] == ("story",))
STORY_UNLOCK_LOCATION_TABLE = {f"Level Completion - Unlock {entry[2]}": BASE_ID + 6_000 + entry[7]
                               for entry in STORY_UNLOCK_ENTRIES}
BONUS_LOCATION_TABLE = {f"Bonus Level - {name} Completion": BASE_ID + 8_000 + index
                        for index, (name, _file, _area) in enumerate(BONUS_LEVELS)}
ALL_LOCATION_TABLE = {**STORY_LOCATION_TABLE, **COLLECTIBLE_LOCATION_TABLE, **SHOP_LOCATION_TABLE,
                      **EXTRA_LOCATION_TABLE, **STORY_UNLOCK_LOCATION_TABLE, **BONUS_LOCATION_TABLE}
assert len(set(ALL_LOCATION_TABLE.values())) == len(ALL_LOCATION_TABLE)
assert len(set(ITEM_NAME_TO_ID.values())) == len(ITEM_NAME_TO_ID)
assert len(SHOP_LOCATION_TABLE) == 53 and len(EXTRA_LOCATION_TABLE) == 30  # Numbers quoted in options.py.


class LegoBatmanItem(Item):
    game = GAME_NAME


class LegoBatmanLocation(Location):
    game = GAME_NAME


class LegoBatmanWorld(World):
    """LEGO Batman: The Videogame. Play through Gotham as the Dark Knight and as his rogues."""

    game = GAME_NAME
    options_dataclass = LegoBatmanOptions
    options: LegoBatmanOptions
    topology_present = True

    item_name_to_id = ITEM_NAME_TO_ID
    location_name_to_id = ALL_LOCATION_TABLE

    def enabled_location_table(self) -> dict[str, int]:
        if self.options.bonus_levels:
            return ALL_LOCATION_TABLE
        return {name: code for name, code in ALL_LOCATION_TABLE.items() if name not in BONUS_LOCATION_TABLE}

    def create_regions(self) -> None:
        menu = Region("Menu", self.player, self.multiworld)
        gotham = Region("Gotham", self.player, self.multiworld)
        gotham.add_locations(self.enabled_location_table(), LegoBatmanLocation)
        menu.connect(gotham, "Enter Gotham")
        self.multiworld.regions.extend([menu, gotham])

    def create_items(self) -> None:
        level_unlocks = [*LEVEL_UNLOCK_NAMES] if self.options.bundle_mode_unlocks else \
            [*LEVEL_UNLOCK_NAMES, *FREE_PLAY_UNLOCK_NAMES]
        starting = level_unlocks if self.options.open_levels else \
            [LEVEL_UNLOCK_NAMES[index] for index in STARTING_LEVEL_INDICES]
        for name in starting:
            self.multiworld.push_precollected(self.create_item(name))
        item_names = [name for name in level_unlocks if name not in starting]
        item_names += [*SUIT_NAMES, *CHARACTER_ITEM_TABLE]
        self.multiworld.itempool.extend(self.create_item(name) for name in item_names)
        location_count = len(self.multiworld.get_unfilled_locations(self.player))
        self.multiworld.itempool.extend(
            self.create_item(self.get_filler_item_name()) for _ in range(location_count - len(item_names)))

    def get_filler_item_name(self) -> str:
        return self.random.choice(tuple(FILLER_ITEMS))

    def create_item(self, name: str) -> LegoBatmanItem:
        if name in LEVEL_UNLOCK_ITEM_TABLE or name in FREE_PLAY_UNLOCK_ITEM_TABLE or name in SUIT_ITEM_TABLE \
                or name in PROGRESSION_CHARACTERS:
            classification = ItemClassification.progression
        elif name in CHARACTER_ITEM_TABLE:
            # No rule needs a character or vehicle without a gating ability.
            classification = ItemClassification.useful
        elif name in FILLER_ITEMS:
            classification = ItemClassification.filler
        else:
            raise KeyError(f"Unknown {GAME_NAME} item: {name}")
        return LegoBatmanItem(name, classification, ITEM_NAME_TO_ID[name], self.player)

    # Logic helpers.
    def has_counted_story_completion(self, state, index: int) -> bool:
        """True when a level's Story completion is visible to the game outside the level (see module notes)."""
        return self.level_open(state, index) and (
            self.options.bundle_mode_unlocks or state.has(FREE_PLAY_UNLOCK_NAMES[index], self.player))

    def arkham_open(self, state) -> bool:
        """The Arkham Asylum lever needs a complete chapter; only hero chapters are reachable without it."""
        # Hero levels never need Arkham, so this does not recurse.
        return any(all(self.has_counted_story_completion(state, i) for i in chapter) for chapter in HERO_CHAPTERS)

    def level_open(self, state, index: int) -> bool:
        if not state.has(LEVEL_UNLOCK_NAMES[index], self.player):
            return False
        return LEVELS[index][0] == "hero" or self.arkham_open(state)

    def has_all_abilities(self, state) -> bool:
        player = self.player
        return state.has_all(SUIT_NAMES, player) and all(
            state.has_any(providers, player) for providers in CHARACTER_ABILITY_PROVIDERS)

    def can_free_play(self, state, index: int) -> bool:
        player = self.player
        vehicle = LEVELS[index][6]
        return (self.level_open(state, index)
                and (self.options.bundle_mode_unlocks or state.has(FREE_PLAY_UNLOCK_NAMES[index], player))
                and self.has_all_abilities(state)
                and (not vehicle or all(state.has_any(p, player) for p in VEHICLE_ABILITY_PROVIDERS[vehicle])))

    def has_everything(self, state) -> bool:
        """Every item any rule reads: holding these reaches every location."""
        player = self.player
        required = LEVEL_UNLOCK_NAMES if self.options.bundle_mode_unlocks else (*LEVEL_UNLOCK_NAMES,
                                                                                *FREE_PLAY_UNLOCK_NAMES)
        return state.has_all(required, player) and self.has_all_abilities(state) and all(
            state.has_any(p, player) for providers in VEHICLE_ABILITY_PROVIDERS.values() for p in providers)

    def shop_rule(self, unlock: tuple):
        """Access rule for a Characters shop entry, from its COLLECTION.TXT unlock condition. The shop
        conservatively also waits for Arkham Asylum, in case villain entries are only sold there."""
        kind = unlock[0]
        if kind == "area_complete":
            index = LEVEL_INDEX_BY_FILE[unlock[1]]
            condition = lambda state: self.has_counted_story_completion(state, index)
        elif kind == "any_hero_episode_complete":
            condition = self.arkham_open  # The same condition: every level of one hero chapter.
        elif kind == "all_hero_episodes_complete":
            condition = lambda state: all(self.has_counted_story_completion(state, i) for i in HERO_LEVELS)
        elif kind == "supercounter_complete":
            citizens = tuple(index for index, level in enumerate(LEVELS) if level[8])
            condition = lambda state: all(self.can_free_play(state, i) for i in citizens)
        elif kind == "100_percent":
            condition = self.has_everything
        else:
            raise ValueError(f"Unhandled shop unlock {unlock}")
        return lambda state: self.arkham_open(state) and condition(state)

    def set_rules(self) -> None:
        for index, label in enumerate(LEVEL_LABELS):
            # True Hero's stud target can be reached in Story mode (owner's choice, 2026-12-21), which also
            # gives solo seeds more early checks.
            for suffix in ("Story Completion", "True Hero"):
                self.get_location(f"{label} - {suffix}").access_rule = \
                    lambda state, i=index: self.level_open(state, i)
            suffixes = [f"Minikit {n}" for n in range(1, 11)] + ["Red Brick"]
            if LEVELS[index][8]:
                suffixes.append("Citizen in Peril")
            for suffix in suffixes:
                self.get_location(f"{label} - {suffix}").access_rule = \
                    lambda state, i=index: self.can_free_play(state, i)

        for entry in SHOP_ENTRIES:
            self.get_location(f"Purchase {entry[2]}").access_rule = self.shop_rule(entry[5])

        # A Red Brick's Extra can be bought once its Red Brick is found in Free Play.
        for name, _id, _table_index, area in RED_BRICK_EXTRAS:
            self.get_location(f"Purchase {name}").access_rule = \
                lambda state, i=LEVEL_INDEX_BY_FILE[area]: self.can_free_play(state, i)

        # A Story character or vehicle unlocks when a level it is played in is completed in Story.
        for entry in STORY_UNLOCK_ENTRIES:
            levels = tuple(index for index, level in enumerate(LEVELS) if entry[0] in level[9])
            assert levels, entry
            self.get_location(f"Level Completion - Unlock {entry[2]}").access_rule = \
                lambda state, ls=levels: any(self.level_open(state, i) for i in ls)

        if self.options.bonus_levels:
            for name, _file, _area in BONUS_LEVELS:
                self.get_location(f"Bonus Level - {name} Completion").access_rule = lambda state: all(
                    self.has_counted_story_completion(state, i) for i in range(len(LEVELS))
                ) and self.has_all_abilities(state)

        self.set_completion_condition()

    def set_completion_condition(self) -> None:
        player = self.player
        goal = self.options.goal.value
        if goal == Goal.option_story_levels:
            self.multiworld.completion_condition[player] = lambda state: all(
                self.level_open(state, i) for i in range(len(LEVELS)))
        elif goal == Goal.option_percentages:
            self.set_percentage_completion_condition()
        else:
            # Every rule reads only level, Free Play and suit unlocks and ability providers, so holding all of
            # them reaches every location; checking items avoids hundreds of reachability checks per sweep.
            self.multiworld.completion_condition[player] = self.has_everything

    def set_percentage_completion_condition(self) -> None:
        """Each group needs ceil(percentage x size / 100) of its checks; the client must count the same way."""
        def needed(percentage: int, size: int) -> int:
            return math.ceil(percentage * size / 100)

        levels = range(len(LEVELS))
        minikits_needed = needed(self.options.minikit_percentage.value, 10 * len(LEVELS))
        true_hero_needed = needed(self.options.true_hero_percentage.value, len(LEVELS))
        shop_groups = [
            ([self.get_location(name) for name in table], needed(percentage, len(table)))
            for table, percentage in (
                (SHOP_LOCATION_TABLE, self.options.characters_shop_percentage.value),
                (EXTRA_LOCATION_TABLE, self.options.extras_shop_percentage.value))
            if needed(percentage, len(table)) > 0
        ]

        def goal_reached(state) -> bool:
            # A level's ten Minikits share one rule (Free Play), as do Story and True Hero (the level open).
            if minikits_needed and 10 * sum(self.can_free_play(state, i) for i in levels) < minikits_needed:
                return False
            if true_hero_needed and sum(self.level_open(state, i) for i in levels) < true_hero_needed:
                return False
            return all(sum(location.can_reach(state) for location in locations) >= count
                       for locations, count in shop_groups)

        self.multiworld.completion_condition[self.player] = goal_reached

    def fill_slot_data(self) -> dict:
        return {
            "logic_version": LOGIC_VERSION,
            "goal": self.options.goal.current_key,
            "minikit_percentage": self.options.minikit_percentage.value,
            "true_hero_percentage": self.options.true_hero_percentage.value,
            "characters_shop_percentage": self.options.characters_shop_percentage.value,
            "extras_shop_percentage": self.options.extras_shop_percentage.value,
            "bundle_mode_unlocks": bool(self.options.bundle_mode_unlocks),
            "open_levels": bool(self.options.open_levels),
            "bonus_levels": bool(self.options.bonus_levels),
            "starting_levels": list(STARTING_LEVEL_INDICES),
            "level_count": len(LEVELS),
            "total_checks": len(self.enabled_location_table()),
        }
