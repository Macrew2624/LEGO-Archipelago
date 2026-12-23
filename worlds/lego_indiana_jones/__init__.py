"""Archipelago world for LEGO Indiana Jones: The Original Adventures (PC, Steam).

Game data comes from the *_data.py modules, generated from the extracted game files by
tools/extract_indy_data.py. The design follows the LEGO Batman world:
- Checks: Story completion and True Adventurer of the 18 levels, Free Play collectibles (10 Artefact Pieces and
  a Parcel per level, five hidden Star Wars characters), character and Extras purchases, the vanilla unlock of
  each Story character, and optionally the three bonus levels.
- Items: one Level Unlock per level (all of Raiders is open from the start), Free Play Unlocks, and every
  character except Indiana Jones and Satipo.

Logic is conservative: without per-collectible ability data, every Free Play location needs one character for
each ability. As in the other two worlds, the client may hide a level's Story completion until its Free Play
Unlock arrives, so anything that reads completion (shop entries) waits for that too.
"""

import math

from BaseClasses import Item, ItemClassification, Location, Region
from worlds.AutoWorld import World

from .extra_data import EXTRAS
from .level_data import BONUS_LEVELS, LEVELS
from .names import *  # noqa: F401,F403
from .options import Goal, LegoIndianaJonesOptions


class LegoIndianaJonesItem(Item):
    game = GAME_NAME


class LegoIndianaJonesLocation(Location):
    game = GAME_NAME


class LegoIndianaJonesWorld(World):
    """LEGO Indiana Jones: The Original Adventures. Whip, dig and smash through the first three films."""

    game = GAME_NAME
    options_dataclass = LegoIndianaJonesOptions
    options: LegoIndianaJonesOptions
    topology_present = True

    item_name_to_id = ITEM_NAME_TO_ID
    location_name_to_id = ALL_LOCATION_TABLE

    def enabled_location_table(self) -> dict[str, int]:
        if self.options.bonus_levels:
            return dict(ALL_LOCATION_TABLE)
        return {name: code for name, code in ALL_LOCATION_TABLE.items() if name not in BONUS_DEPENDENT_LOCATIONS}

    def create_regions(self) -> None:
        menu = Region("Menu", self.player, self.multiworld)
        college = Region("Barnett College", self.player, self.multiworld)
        college.add_locations(self.enabled_location_table(), LegoIndianaJonesLocation)
        menu.connect(college, "Enter Barnett College")
        self.multiworld.regions.extend([menu, college])

    def create_items(self) -> None:
        level_unlocks = [*LEVEL_UNLOCK_NAMES] if self.options.bundle_mode_unlocks else \
            [*LEVEL_UNLOCK_NAMES, *FREE_PLAY_UNLOCK_NAMES]
        starting = level_unlocks if self.options.open_levels else \
            [LEVEL_UNLOCK_NAMES[index] for index in STARTING_LEVEL_INDICES]
        for name in starting:
            self.multiworld.push_precollected(self.create_item(name))
        item_names = [name for name in level_unlocks if name not in starting]
        item_names += CHARACTER_ITEM_TABLE
        if self.options.randomize_extras:
            item_names += EXTRA_ITEM_TABLE
        self.multiworld.itempool.extend(self.create_item(name) for name in item_names)
        location_count = len(self.multiworld.get_unfilled_locations(self.player))
        self.multiworld.itempool.extend(
            self.create_item(self.get_filler_item_name()) for _ in range(location_count - len(item_names)))

    def get_filler_item_name(self) -> str:
        return self.random.choice(tuple(FILLER_ITEMS))

    def create_item(self, name: str) -> LegoIndianaJonesItem:
        if name in LEVEL_UNLOCK_ITEM_TABLE or name in FREE_PLAY_UNLOCK_ITEM_TABLE or name in PROGRESSION_CHARACTERS:
            classification = ItemClassification.progression
        elif name in CHARACTER_ITEM_TABLE:
            # No rule needs a character without a gating ability.
            classification = ItemClassification.useful
        elif name in EXTRA_ITEM_TABLE:
            classification = ItemClassification.progression if name in MULTIPLIER_ITEMS else \
                ItemClassification.useful
        elif name in FILLER_ITEMS:
            classification = ItemClassification.filler
        else:
            raise KeyError(f"Unknown {GAME_NAME} item: {name}")
        return LegoIndianaJonesItem(name, classification, ITEM_NAME_TO_ID[name], self.player)

    # Logic helpers.
    def level_open(self, state, index: int) -> bool:
        return state.has(LEVEL_UNLOCK_NAMES[index], self.player)

    def free_play_open(self, state, index: int) -> bool:
        """Both modes are open. Also what the game needs to see the level's Story completion (see module notes)."""
        return self.level_open(state, index) and (
            bool(self.options.bundle_mode_unlocks) or state.has(FREE_PLAY_UNLOCK_NAMES[index], self.player))

    def has_all_abilities(self, state) -> bool:
        return all(state.has_any(providers, self.player) for providers in ABILITY_PROVIDERS.values())

    def can_free_play(self, state, index: int) -> bool:
        return self.free_play_open(state, index) and self.has_all_abilities(state)

    def can_finish_bonus_level(self, state, bonus: int) -> bool:
        """A bonus level opens once enough levels have all ten Artefact Pieces."""
        needed = BONUS_LEVELS[bonus][3]
        return self.has_all_abilities(state) and sum(
            self.free_play_open(state, index) for index in range(len(LEVELS))) >= needed

    def has_everything(self, state) -> bool:
        """Every item any rule reads: holding these reaches every location."""
        return all(self.can_free_play(state, index) for index in range(len(LEVELS))) and self.has_multiplier(state)

    def has_multiplier(self, state) -> bool:
        """A stud multiplier that works: a received one, or, if Extras are not items, one that can be bought."""
        if self.options.randomize_extras:
            return state.has_any(MULTIPLIER_ITEMS, self.player)
        return any(self.get_location(name).access_rule(state) for name in MULTIPLIER_LOCATIONS)

    def set_rules(self) -> None:
        def set_rule(name, rule):
            self.get_location(name).access_rule = rule

        for index, label in enumerate(LEVEL_LABELS):
            set_rule(f"{label} - Story Completion", lambda state, i=index: self.level_open(state, i))
            # True Adventurer has its own, lower Story target in the level files, so Story can reach it.
            set_rule(f"{label} - True Adventurer",
                     lambda state, i=index: self.level_open(state, i) and self.has_multiplier(state))
            for suffix in (*(f"Artefact Piece {n}" for n in range(1, 11)), "Parcel"):
                set_rule(f"{label} - {suffix}", lambda state, i=index: self.can_free_play(state, i))
        for name, index in STAR_WARS_LOCATIONS.items():
            set_rule(name, lambda state, i=index: self.can_free_play(state, i))

        for entry in SHOP_ENTRIES:
            name, (kind, target) = f"Purchase {entry[2]}", entry[4]
            if name in BONUS_DEPENDENT_LOCATIONS:
                continue
            if kind == "area_complete":
                set_rule(name, lambda state, i=LEVEL_INDEX_BY_FILE[target]: self.free_play_open(state, i))
            elif kind == "supercounter_complete":  # Han Solo, once all five Star Wars characters are found.
                set_rule(name, lambda state: all(self.can_free_play(state, i) for i in STAR_WARS_LOCATIONS.values()))
            else:
                raise ValueError(f"Unhandled shop unlock {entry[4]}")

        # An Extra with a Parcel can be bought once the Parcel is posted. The other six only cost studs.
        for name, _id, _table_index, _price, area in EXTRAS:
            if area:
                set_rule(f"Purchase {name}", lambda state, i=LEVEL_INDEX_BY_FILE[area]: self.can_free_play(state, i))

        # A Story character unlocks when a level it is played in is completed in Story.
        for entry in STORY_UNLOCK_ENTRIES:
            if STORY_UNLOCK_LEVELS[entry[0]]:
                set_rule(f"Level Completion - Unlock {entry[2]}",
                         lambda state, ls=STORY_UNLOCK_LEVELS[entry[0]]: any(self.level_open(state, i) for i in ls))

        if self.options.bonus_levels:
            for name, bonus in BONUS_DEPENDENT_LOCATIONS.items():
                set_rule(name, lambda state, b=bonus: self.can_finish_bonus_level(state, b))

        self.set_completion_condition()

    def set_completion_condition(self) -> None:
        player = self.player
        goal = self.options.goal.value
        if goal == Goal.option_story_levels:
            self.multiworld.completion_condition[player] = lambda state: state.has_all(LEVEL_UNLOCK_NAMES, player)
        elif goal == Goal.option_percentages:
            self.set_percentage_completion_condition()
        else:
            # Checking items avoids hundreds of reachability checks per sweep.
            self.multiworld.completion_condition[player] = self.has_everything

    def set_percentage_completion_condition(self) -> None:
        """Each group needs ceil(percentage x size / 100) of its checks; the client must count the same way."""
        def needed(percentage: int, size: int) -> int:
            return math.ceil(percentage * size / 100)

        levels = range(len(LEVELS))
        enabled = self.enabled_location_table()
        artefacts_needed = needed(self.options.artefact_percentage.value, 10 * len(LEVELS))
        adventurer_needed = needed(self.options.true_adventurer_percentage.value, len(LEVELS))
        shop_groups = []
        for table, percentage in ((SHOP_LOCATION_TABLE, self.options.characters_shop_percentage.value),
                                  (EXTRA_LOCATION_TABLE, self.options.extras_shop_percentage.value)):
            locations = [self.get_location(name) for name in table if name in enabled]
            if count := needed(percentage, len(locations)):
                shop_groups.append((locations, count))

        def goal_reached(state) -> bool:
            # A level's ten Artefact Pieces share one rule. True Adventurer needs the level open and a multiplier.
            if artefacts_needed and 10 * sum(self.can_free_play(state, i) for i in levels) < artefacts_needed:
                return False
            if adventurer_needed and not (self.has_multiplier(state) and sum(
                    self.level_open(state, i) for i in levels) >= adventurer_needed):
                return False
            return all(sum(location.can_reach(state) for location in locations) >= count
                       for locations, count in shop_groups)

        self.multiworld.completion_condition[self.player] = goal_reached

    def fill_slot_data(self) -> dict:
        return {
            "logic_version": LOGIC_VERSION,
            "goal": self.options.goal.current_key,
            "artefact_percentage": self.options.artefact_percentage.value,
            "true_adventurer_percentage": self.options.true_adventurer_percentage.value,
            "characters_shop_percentage": self.options.characters_shop_percentage.value,
            "extras_shop_percentage": self.options.extras_shop_percentage.value,
            "bundle_mode_unlocks": bool(self.options.bundle_mode_unlocks),
            "open_levels": bool(self.options.open_levels),
            "bonus_levels": bool(self.options.bonus_levels),
            "randomize_extras": bool(self.options.randomize_extras),
            "starting_levels": list(STARTING_LEVEL_INDICES),
            "level_count": len(LEVELS),
            "total_checks": len(self.enabled_location_table()),
        }
