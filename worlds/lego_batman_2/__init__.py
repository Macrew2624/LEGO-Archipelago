"""Archipelago world for LEGO Batman 2: DC Super Heroes (PC, Steam).

Game data comes from the *_data.py modules, generated from the extracted game files by
tools/extract_batman2_data.py.
- Checks: everything the game counts towards 100%, with each minikit and each Extra once. The Bonus Levels option can leave out
  the bonus level.
- Items: one Level Unlock per story level (the first two are open from the start), the story's heroes except Batman and
  Robin, every character and vehicle that is sold, and the Extras.

The story leads from one level to the next across Gotham City, and shutting that path could strand a save. So a Level
Unlock does not lock the level itself: the client holds back what is found in a level until its unlock arrives. Nothing
else blocks the story, which only needs characters the levels provide.

Logic is conservative: the game's files don't say which ability each collectible needs, so every collectible needs
one character for each ability that Batman and Robin lack in all of their suits.
"""

import math

from BaseClasses import Item, ItemClassification, Location, Region
from worlds.AutoWorld import World

from .level_data import LEVELS
from .names import *  # noqa: F401,F403
from .options import Goal, LegoBatman2Options


class LegoBatman2Item(Item):
    game = GAME_NAME


class LegoBatman2Location(Location):
    game = GAME_NAME


class LegoBatman2World(World):
    """LEGO Batman 2: DC Super Heroes. Stop Lex Luthor and the Joker with the Justice League, and explore Gotham City."""

    game = GAME_NAME
    options_dataclass = LegoBatman2Options
    options: LegoBatman2Options
    topology_present = True

    item_name_to_id = ITEM_NAME_TO_ID
    location_name_to_id = ALL_LOCATION_TABLE

    def create_regions(self) -> None:
        menu = Region("Menu", self.player, self.multiworld)
        gotham = Region("Gotham City", self.player, self.multiworld)
        gotham.add_locations({name: code for name, code in ALL_LOCATION_TABLE.items()
                              if self.options.bonus_levels or name not in BONUS_LEVEL_LOCATION_TABLE}, LegoBatman2Location)
        menu.connect(gotham, "Start the story")
        self.multiworld.regions.extend([menu, gotham])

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

    def create_item(self, name: str) -> LegoBatman2Item:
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
        return LegoBatman2Item(name, classification, ITEM_NAME_TO_ID[name], self.player)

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
            set_rule(f"{label} - Super Hero",
                     lambda state, i=index: self.level_open(state, i) and self.has_multiplier(state))
            set_rule(f"{label} - Citizen in Peril", lambda state, i=index: self.can_free_play(state, i))
            for number in range(MINIKITS):
                set_rule(f"{label} - Minikit {number + 1}", lambda state, i=index: self.can_free_play(state, i))

        for entry in SOLD:
            # A Gold LEGO Door opens at a Gold Brick total, so logic asks for everything. The game's files don't say what
            # it takes to reach a boss or an aircraft. Enemies, cars and boats are on the streets and the water.
            if entry[5] == "door":
                set_rule(f"Purchase {entry[2]}", self.has_everything)
            elif entry[5] in ("boss", "aircraft"):
                set_rule(f"Purchase {entry[2]}", self.has_all_abilities)

        # The game's files don't say which part of Gotham City needs what.
        for table in (EXTRA_LOCATION_TABLE, HUB_BRICK_LOCATION_TABLE, HUB_PERIL_LOCATION_TABLE):
            for name in table:
                set_rule(name, self.has_all_abilities)
        # The Bonus Level is behind a Gold LEGO Door too.
        if self.options.bonus_levels:
            for name in BONUS_LEVEL_LOCATION_TABLE:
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
        for table, percentage in ((MINIKIT_LOCATION_TABLE, self.options.minikit_percentage.value),
                                  (SUPER_HERO_LOCATION_TABLE, self.options.super_hero_percentage.value),
                                  (PERIL_LOCATION_TABLE, self.options.citizen_percentage.value),
                                  (HUB_BRICK_LOCATION_TABLE, self.options.gold_brick_percentage.value),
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
            "minikit_percentage": self.options.minikit_percentage.value,
            "super_hero_percentage": self.options.super_hero_percentage.value,
            "citizen_percentage": self.options.citizen_percentage.value,
            "gold_brick_percentage": self.options.gold_brick_percentage.value,
            "characters_shop_percentage": self.options.characters_shop_percentage.value,
            "extras_shop_percentage": self.options.extras_shop_percentage.value,
            "open_levels": bool(self.options.open_levels),
            "bonus_levels": bool(self.options.bonus_levels),
            "randomize_extras": bool(self.options.randomize_extras),
            "starting_levels": list(STARTING_LEVEL_INDICES),
            "level_count": len(LEVELS),
            "total_checks": len(self.get_locations()),
        }
