"""Archipelago world for The LEGO Movie Videogame (PC, Steam).

Game data comes from the *_data.py modules, generated from the extracted game files by
tools/extract_movie_data.py.
- Checks: everything the game counts towards 100%, with each instruction page as its own check.
- Items: one Level Unlock per story level (the first two are open from the start), every character except Emmet and
  Wyldstyle, and the Extras.

The story opens the levels one after another, and shutting that path could strand a save. So a Level Unlock does not
lock the level itself: the client holds back what is found in a level until its unlock arrives. Nothing else
blocks the story, which only needs characters the levels provide.

Logic is conservative: the game's files don't say which ability each collectible needs, so every collectible needs
one character for each ability that Emmet and Wyldstyle lack.
"""

import math

from BaseClasses import Item, ItemClassification, Location, Region
from worlds.AutoWorld import World

from .character_data import CHARACTERS
from .level_data import LEVELS
from .names import *  # noqa: F401,F403
from .options import Goal, LegoMovieOptions


class LegoMovieItem(Item):
    game = GAME_NAME


class LegoMovieLocation(Location):
    game = GAME_NAME


class LegoMovieWorld(World):
    """The LEGO Movie Videogame. Help Emmet, an ordinary construction worker, stop Lord Business."""

    game = GAME_NAME
    options_dataclass = LegoMovieOptions
    options: LegoMovieOptions
    topology_present = True

    item_name_to_id = ITEM_NAME_TO_ID
    location_name_to_id = ALL_LOCATION_TABLE

    def create_regions(self) -> None:
        menu = Region("Menu", self.player, self.multiworld)
        hub = Region("The Hubs", self.player, self.multiworld)
        hub.add_locations(ALL_LOCATION_TABLE, LegoMovieLocation)
        menu.connect(hub, "Start the story")
        self.multiworld.regions.extend([menu, hub])

    def create_items(self) -> None:
        starting = LEVEL_UNLOCK_NAMES if self.options.open_levels else \
            [LEVEL_UNLOCK_NAMES[index] for index in STARTING_LEVEL_INDICES]
        for name in starting:
            self.multiworld.push_precollected(self.create_item(name))
        item_names = [name for name in LEVEL_UNLOCK_NAMES if name not in starting]
        item_names += CHARACTER_ITEM_TABLE
        if self.options.randomize_extras:
            item_names += EXTRA_ITEM_TABLE
        self.multiworld.itempool.extend(self.create_item(name) for name in item_names)
        location_count = len(self.multiworld.get_unfilled_locations(self.player))
        self.multiworld.itempool.extend(
            self.create_item(self.get_filler_item_name()) for _ in range(location_count - len(item_names)))

    def get_filler_item_name(self) -> str:
        return self.random.choice(tuple(FILLER_ITEMS))

    def create_item(self, name: str) -> LegoMovieItem:
        if name in LEVEL_UNLOCK_ITEM_TABLE or name in PROGRESSION_CHARACTERS:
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
        return LegoMovieItem(name, classification, ITEM_NAME_TO_ID[name], self.player)

    # Logic helpers.
    def level_open(self, state, index: int) -> bool:
        return state.has(LEVEL_UNLOCK_NAMES[index], self.player)

    def has_all_abilities(self, state) -> bool:
        return all(state.has_any(providers, self.player) for providers in ABILITY_PROVIDERS.values())

    def can_free_play(self, state, index: int) -> bool:
        return self.level_open(state, index) and self.has_all_abilities(state)

    def has_every_level(self, state) -> bool:
        return state.has_all(LEVEL_UNLOCK_NAMES, self.player)

    def has_everything(self, state) -> bool:
        """Every item any rule reads: holding these reaches every location."""
        return self.has_every_level(state) and self.has_all_abilities(state) and self.has_multiplier(state)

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
            set_rule(f"{label} - The Special", lambda state, i=index: self.level_open(state, i) and self.has_multiplier(state))
            for name in (LEVELS[index][4], *(f"Instruction Page {number + 1}" for number in range(PAGES))):
                set_rule(f"{label} - {name}", lambda state, i=index: self.can_free_play(state, i))

        # Completing the level gives these or puts them on sale.
        for entry in CHARACTERS:
            name = f"Purchase {entry[2]}" if entry[4] else f"Level Completion - Unlock {entry[2]}"
            set_rule(name, lambda state, i=entry[5]: self.level_open(state, i))

        # The Red Bricks are spread over the four hubs.
        for table in (EXTRA_LOCATION_TABLE, RED_BRICK_LOCATION_TABLE):
            for name in table:
                set_rule(name, self.has_all_abilities)
        # The Bonus Room opens after the credits. One of its Gold Bricks takes 1,000,000 Studs.
        for name in BONUS_BRICK_LOCATION_TABLE:
            set_rule(name, self.has_everything)

        self.set_completion_condition()

    def set_completion_condition(self) -> None:
        if self.options.goal.value == Goal.option_percentages:
            self.set_percentage_completion_condition()
        elif self.options.goal.value == Goal.option_story_levels:
            self.multiworld.completion_condition[self.player] = self.has_every_level
        else:
            # Checking items avoids hundreds of reachability checks per sweep.
            self.multiworld.completion_condition[self.player] = self.has_everything

    def set_percentage_completion_condition(self) -> None:
        """Each group needs ceil(percentage x size / 100) of its checks; the client must count the same way."""
        groups = []
        for table, percentage in ((PAGE_LOCATION_TABLE, self.options.instruction_page_percentage.value),
                                  (THE_SPECIAL_LOCATION_TABLE, self.options.the_special_percentage.value),
                                  (PANTS_LOCATION_TABLE, self.options.pants_percentage.value),
                                  (RED_BRICK_LOCATION_TABLE, self.options.red_brick_percentage.value),
                                  (SHOP_LOCATION_TABLE, self.options.characters_shop_percentage.value),
                                  (EXTRA_LOCATION_TABLE, self.options.extras_shop_percentage.value)):
            if count := math.ceil(percentage * len(table) / 100):
                groups.append(([self.get_location(name) for name in table], count))

        self.multiworld.completion_condition[self.player] = lambda state: all(
            sum(location.can_reach(state) for location in locations) >= count for locations, count in groups)

    def fill_slot_data(self) -> dict:
        return {
            "logic_version": LOGIC_VERSION,
            "goal": self.options.goal.current_key,
            "instruction_page_percentage": self.options.instruction_page_percentage.value,
            "the_special_percentage": self.options.the_special_percentage.value,
            "pants_percentage": self.options.pants_percentage.value,
            "red_brick_percentage": self.options.red_brick_percentage.value,
            "characters_shop_percentage": self.options.characters_shop_percentage.value,
            "extras_shop_percentage": self.options.extras_shop_percentage.value,
            "open_levels": bool(self.options.open_levels),
            "randomize_extras": bool(self.options.randomize_extras),
            "starting_levels": list(STARTING_LEVEL_INDICES),
            "level_count": len(LEVELS),
            "total_checks": len(ALL_LOCATION_TABLE),
        }
