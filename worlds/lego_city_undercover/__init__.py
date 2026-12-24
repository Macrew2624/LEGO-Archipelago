"""Archipelago world for LEGO City Undercover (PC, Steam).

Game data comes from the *_data.py modules, generated from the extracted game files by
tools/extract_undercover_data.py.
- Checks: everything the game counts towards 100%, plus the Red Bricks and the character and vehicle tokens.
- Items: one Level Unlock per story level (the first two are open from the start), one Disguise Unlock for each disguise
  Chase gets during the story, every character and vehicle that is sold, and the Extras.

The story leads from level to level and gives Chase his disguises, and shutting that path could strand a save. So neither
kind of unlock locks anything in the game: the client holds back what is found in a level, or what the city gives for a
disguise's own challenges, until the unlock arrives. The characters are other looks for the same disguises, so no rule
needs one.
"""

import math

from BaseClasses import Item, ItemClassification, Location, Region
from worlds.AutoWorld import World

from .level_data import LEVELS
from .names import *  # noqa: F401,F403
from .options import Goal, LegoCityUndercoverOptions


class LegoCityUndercoverItem(Item):
    game = GAME_NAME


class LegoCityUndercoverLocation(Location):
    game = GAME_NAME


class LegoCityUndercoverWorld(World):
    """LEGO City Undercover. Go undercover as Chase McCain to put Rex Fury back behind bars."""

    game = GAME_NAME
    options_dataclass = LegoCityUndercoverOptions
    options: LegoCityUndercoverOptions
    topology_present = True

    item_name_to_id = ITEM_NAME_TO_ID
    location_name_to_id = ALL_LOCATION_TABLE

    def location_table(self) -> dict:
        """The locations in this seed."""
        if self.options.character_tokens:
            return ALL_LOCATION_TABLE
        return {name: code for name, code in ALL_LOCATION_TABLE.items() if name not in TOKEN_LOCATION_TABLE}

    def create_regions(self) -> None:
        menu = Region("Menu", self.player, self.multiworld)
        city = Region("LEGO City", self.player, self.multiworld)
        city.add_locations(self.location_table(), LegoCityUndercoverLocation)
        menu.connect(city, "Start the story")
        self.multiworld.regions.extend([menu, city])

    def create_items(self) -> None:
        starting = list(LEVEL_UNLOCK_NAMES) if self.options.open_levels else \
            [LEVEL_UNLOCK_NAMES[index] for index in STARTING_LEVEL_INDICES]
        if self.options.open_disguises:
            starting += DISGUISE_UNLOCK_NAMES
        for name in starting:
            self.multiworld.push_precollected(self.create_item(name))
        item_names = [name for name in (*LEVEL_UNLOCK_NAMES, *DISGUISE_UNLOCK_NAMES) if name not in starting]
        item_names += CHARACTER_ITEM_TABLE
        if self.options.randomize_extras:
            item_names += EXTRA_ITEM_TABLE
        self.multiworld.itempool.extend(self.create_item(name) for name in item_names)
        location_count = len(self.multiworld.get_unfilled_locations(self.player))
        self.multiworld.itempool.extend(
            self.create_item(self.get_filler_item_name()) for _ in range(location_count - len(item_names)))

    def get_filler_item_name(self) -> str:
        return self.random.choice(tuple(FILLER_ITEMS))

    def create_item(self, name: str) -> LegoCityUndercoverItem:
        if name in LEVEL_UNLOCK_ITEM_TABLE or name in DISGUISE_UNLOCK_ITEM_TABLE or name in MULTIPLIER_ITEMS:
            classification = ItemClassification.progression
        elif name in CHARACTER_ITEM_TABLE or name in EXTRA_ITEM_TABLE:
            classification = ItemClassification.useful
        elif name in FILLER_ITEMS:
            classification = ItemClassification.filler
        else:
            raise KeyError(f"Unknown {GAME_NAME} item: {name}")
        return LegoCityUndercoverItem(name, classification, ITEM_NAME_TO_ID[name], self.player)

    # Logic helpers.
    def level_open(self, state, index: int) -> bool:
        return state.has(LEVEL_UNLOCK_NAMES[index], self.player)

    def has_every_level(self, state) -> bool:
        return state.has_all(LEVEL_UNLOCK_NAMES, self.player)

    def has_everything(self, state) -> bool:
        """Every item any rule reads: holding these reaches every location."""
        return self.has_every_level(state) and state.has_all(DISGUISE_UNLOCK_NAMES, self.player) and \
            self.has_multiplier(state)

    def has_multiplier(self, state) -> bool:
        """A stud multiplier that works: a received one, or, if Extras are not items, one that can be bought."""
        if self.options.randomize_extras:
            return state.has_any(MULTIPLIER_ITEMS, self.player)
        return any(self.get_location(name).access_rule(state) for name in MULTIPLIER_LOCATIONS)

    def set_rules(self) -> None:
        def set_rule(name, rule):
            self.get_location(name).access_rule = rule

        for index, label in enumerate(LEVEL_LABELS):
            set_rule(f"{label} - LEGO City Hero",
                     lambda state, i=index: self.level_open(state, i) and self.has_multiplier(state))
            for name in ("Story Completion", *(f"Police Shield Piece {number + 1}" for number in range(SHIELD_PIECES))):
                set_rule(f"{label} - {name}", lambda state, i=index: self.level_open(state, i))

        # The shop only sells what was found, so a purchase needs what its token or Red Brick needs. What is found in the
        # city, and what the story gives, needs nothing.
        for entry in SOLD:
            if entry[5] >= 0:
                set_rule(f"Purchase {entry[2]}", lambda state, i=entry[5]: self.level_open(state, i))
                if self.options.character_tokens:
                    set_rule(token_location_name(entry), lambda state, i=entry[5]: self.level_open(state, i))
        for extra in EXTRAS:
            if extra[4] >= 0:
                for name in (f"Purchase Extra: {extra[0]}", red_brick_location_name(extra)):
                    set_rule(name, lambda state, i=extra[4]: self.level_open(state, i))
        # They cost 13,600,000 Studs together.
        for name in SHOP_BRICK_LOCATION_TABLE:
            set_rule(name, self.has_multiplier)
        for _bit, name, _kind, disguise in CITY_BRICKS:
            if disguise:
                set_rule(name, lambda state, item=f"Disguise Unlock: {disguise}": state.has(item, self.player))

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
        for table, percentage in ((SHIELD_LOCATION_TABLE, self.options.shield_piece_percentage.value),
                                  (CITY_HERO_LOCATION_TABLE, self.options.city_hero_percentage.value),
                                  (RED_BRICK_LOCATION_TABLE, self.options.red_brick_percentage.value),
                                  (CITY_LOCATION_TABLE, self.options.city_percentage.value),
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
            "shield_piece_percentage": self.options.shield_piece_percentage.value,
            "city_hero_percentage": self.options.city_hero_percentage.value,
            "red_brick_percentage": self.options.red_brick_percentage.value,
            "city_percentage": self.options.city_percentage.value,
            "characters_shop_percentage": self.options.characters_shop_percentage.value,
            "extras_shop_percentage": self.options.extras_shop_percentage.value,
            "character_tokens": bool(self.options.character_tokens),
            "open_levels": bool(self.options.open_levels),
            "open_disguises": bool(self.options.open_disguises),
            "randomize_extras": bool(self.options.randomize_extras),
            "starting_levels": list(STARTING_LEVEL_INDICES),
            "level_count": len(LEVELS),
            "total_checks": len(self.location_table()),
        }
