"""Archipelago world for LEGO Indiana Jones 2: The Adventure Continues (PC, Steam).

Game data comes from the *_data.py modules, generated from the extracted game files by
tools/extract_indy2_data.py.
- Checks: everything the game counts towards 100%.
- Items: one Level Unlock per story level (the first Crystal Skull hub's are open from the start), and every character and
  vehicle that counts, except the ones the hubs start with.

The story opens the levels one after another, and shutting that path could strand a save. So a Level Unlock does not
lock the level itself: the client holds back what is found in a story level, and in the treasure level with the same
number, until its unlock arrives. Nothing else blocks the story, whose levels bring their own characters.

Logic is conservative. The game's files show which abilities each hub's characters have, but not which ones each part of a
hub needs, so everything in a hub outside the story needs all of them.
"""

import math

from BaseClasses import Item, ItemClassification, Location, Region
from worlds.AutoWorld import World

from .level_data import HUBS, LEVELS
from .names import *  # noqa: F401,F403
from .options import Goal, LegoIndianaJones2Options


class LegoIndianaJones2Item(Item):
    game = GAME_NAME


class LegoIndianaJones2Location(Location):
    game = GAME_NAME


class LegoIndianaJones2World(World):
    """LEGO Indiana Jones 2: The Adventure Continues. Play through all four films, from the Lost Ark to the Crystal Skull."""

    game = GAME_NAME
    options_dataclass = LegoIndianaJones2Options
    options: LegoIndianaJones2Options
    topology_present = True

    item_name_to_id = ITEM_NAME_TO_ID
    location_name_to_id = ALL_LOCATION_TABLE

    def active(self, table: dict) -> dict:
        """The part of a location table that the options leave in."""
        return {name: code for name, code in table.items()
                if (self.options.bonus_levels or name not in BONUS_LOCATION_TABLE)
                and (self.options.level_creator or name not in CREATOR_LOCATION_TABLE)}

    def create_regions(self) -> None:
        menu = Region("Menu", self.player, self.multiworld)
        hubs = Region("The Hubs", self.player, self.multiworld)
        hubs.add_locations(self.active(ALL_LOCATION_TABLE), LegoIndianaJones2Location)
        menu.connect(hubs, "Start the adventure")
        self.multiworld.regions.extend([menu, hubs])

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

    def create_item(self, name: str) -> LegoIndianaJones2Item:
        if name in LEVEL_UNLOCK_ITEM_TABLE or name in PROGRESSION_CHARACTERS:
            classification = ItemClassification.progression
        elif name in CHARACTER_ITEM_TABLE:
            # No rule needs it.
            classification = ItemClassification.useful
        elif name in EXTRA_ITEM_TABLE:
            classification = ItemClassification.progression if name in MULTIPLIER_ITEMS else \
                ItemClassification.useful
        elif name in FILLER_ITEMS:
            classification = ItemClassification.filler
        else:
            raise KeyError(f"Unknown {GAME_NAME} item: {name}")
        return LegoIndianaJones2Item(name, classification, ITEM_NAME_TO_ID[name], self.player)

    # Logic helpers.
    def level_open(self, state, index: int) -> bool:
        """index: a story level, or the treasure level 30 later that shares its unlock."""
        return state.has(LEVEL_UNLOCK_NAMES[index % len(STORY_LEVELS)], self.player)

    def has_basics(self, state, hub: int) -> bool:
        """Someone for each ability that the characters on sale from the start in this hub have."""
        return all(state.has_any(providers, self.player) for providers in BASIC_ABILITIES[hub].values())

    def has_hub(self, state, hub: int) -> bool:
        """Everything that anything in this hub can need: each ability, and the vehicles for its races."""
        return (self.has_basics(state, hub) and state.has_all(RACE_VEHICLES[hub], self.player)
                and all(state.has_any(providers, self.player) for providers in LATE_ABILITIES[hub].values()))

    def can_reach_level(self, state, index: int) -> bool:
        hub, kind, _number, _name, _room, _save_index, hints = LEVELS[index]
        if kind == STORY:
            return self.level_open(state, index)
        if kind == TREASURE:
            needs_everything = "vehicle" in hints or any(hint in LATE_ABILITIES[hub] for hint in hints)
            return self.level_open(state, index) and \
                (self.has_hub(state, hub) if needs_everything else self.has_basics(state, hub))
        return self.has_hub(state, hub)

    def has_everything(self, state) -> bool:
        """Every item any rule reads: holding these reaches every location."""
        return (state.has_all(LEVEL_UNLOCK_NAMES, self.player) and self.has_multiplier(state)
                and all(self.has_hub(state, hub) for hub in range(len(HUBS))))

    def has_multiplier(self, state) -> bool:
        """A stud multiplier that works: a received one, or, if Extras are not items, one that can be bought."""
        if self.options.randomize_extras:
            return state.has_any(MULTIPLIER_ITEMS, self.player)
        return any(self.get_location(name).access_rule(state) for name in MULTIPLIER_LOCATIONS)

    def set_rules(self) -> None:
        active = self.active(ALL_LOCATION_TABLE)

        def set_rule(name, rule):
            if name in active:
                self.get_location(name).access_rule = rule

        for index, name in enumerate(COMPLETION_NAMES):
            set_rule(name, lambda state, i=index: self.can_reach_level(state, i))
        for index, name in TRUE_NAMES.items():
            set_rule(name, lambda state, i=index: self.can_reach_level(state, i) and self.has_multiplier(state))

        for purchase in PURCHASES:
            hub, late = purchase[1], purchase[3]
            set_rule(purchase_name(purchase), lambda state, h=hub, rule=self.has_hub if late else self.has_basics:
                     rule(state, h))
        # An Extra is sold once its ten coloured pieces, spread over the hub, are found.
        for extra, name in zip(EXTRAS, EXTRA_LOCATION_TABLE):
            set_rule(name, lambda state, h=extra[4]: self.has_hub(state, h))
        # Objects get expensive: past the first third, logic expects a multiplier.
        for step, name in enumerate(OBJECT_LOCATION_TABLE, 1):
            if step > OBJECT_STEPS // 3:
                set_rule(name, self.has_multiplier)

        self.set_completion_condition()

    def set_completion_condition(self) -> None:
        if self.options.goal.value == Goal.option_percentages:
            self.set_percentage_completion_condition()
        elif self.options.goal.value == Goal.option_story_levels:
            self.multiworld.completion_condition[self.player] = \
                lambda state: state.has_all(LEVEL_UNLOCK_NAMES, self.player)
        else:
            # Checking items avoids hundreds of reachability checks per sweep.
            self.multiworld.completion_condition[self.player] = self.has_everything

    def set_percentage_completion_condition(self) -> None:
        """Each group needs ceil(percentage x size / 100) of its checks; the client must count the same way."""
        groups = []
        for table, percentage in ((COMPLETION_LOCATION_TABLE, self.options.levels_percentage.value),
                                  (TRUE_LOCATION_TABLE, self.options.true_adventurer_percentage.value),
                                  (SHOP_LOCATION_TABLE, self.options.characters_shop_percentage.value),
                                  (EXTRA_LOCATION_TABLE, self.options.extras_shop_percentage.value)):
            table = self.active(table)
            if count := math.ceil(percentage * len(table) / 100):
                groups.append(([self.get_location(name) for name in table], count))

        self.multiworld.completion_condition[self.player] = lambda state: all(
            sum(location.can_reach(state) for location in locations) >= count for locations, count in groups)

    def fill_slot_data(self) -> dict:
        return {
            "logic_version": LOGIC_VERSION,
            "goal": self.options.goal.current_key,
            "levels_percentage": self.options.levels_percentage.value,
            "true_adventurer_percentage": self.options.true_adventurer_percentage.value,
            "characters_shop_percentage": self.options.characters_shop_percentage.value,
            "extras_shop_percentage": self.options.extras_shop_percentage.value,
            "open_levels": bool(self.options.open_levels),
            "randomize_extras": bool(self.options.randomize_extras),
            "bonus_levels": bool(self.options.bonus_levels),
            "level_creator": bool(self.options.level_creator),
            "starting_levels": list(STARTING_LEVEL_INDICES),
            "level_count": len(LEVELS),
            "total_checks": len(self.active(ALL_LOCATION_TABLE)),
        }
