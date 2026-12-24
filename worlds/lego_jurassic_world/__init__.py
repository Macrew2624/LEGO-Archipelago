"""Archipelago world for LEGO Jurassic World (PC, Steam).

Game data comes from the *_data.py modules, generated from the extracted game files by
tools/extract_jurassic_data.py.
- Checks: everything the game counts towards 100%, with each collectable once, and buying each Extra. The Bonus Levels option
  can leave out the bonus levels.
- Items: one Level Unlock per story level (the first two are open from the start), every character and vehicle except Alan
  Grant and Ellie Sattler (Montana), one item per dinosaur, and the Extras.

The story leads from one level to the next across the islands, and shutting that path could strand a save. So a Level Unlock
does not lock the level itself: the client holds back what is found in a level until its unlock arrives. Nothing else blocks
the story, which only needs characters the levels provide.

Logic is conservative: the levels list the abilities that their Free Play uses, but not which collectible needs what, so every
collectible needs one character for each ability that the starting pair lacks.
"""

import math

from BaseClasses import Item, ItemClassification, Location, Region
from worlds.AutoWorld import World

from .level_data import LEVELS
from .names import *  # noqa: F401,F403
from .options import Goal, LegoJurassicWorldOptions


class LegoJurassicWorldItem(Item):
    game = GAME_NAME


class LegoJurassicWorldLocation(Location):
    game = GAME_NAME


class LegoJurassicWorldWorld(World):
    """LEGO Jurassic World. Play through all four films, explore Isla Nublar and Isla Sorna, and collect the dinosaurs."""

    game = GAME_NAME
    options_dataclass = LegoJurassicWorldOptions
    options: LegoJurassicWorldOptions
    topology_present = True

    item_name_to_id = ITEM_NAME_TO_ID
    location_name_to_id = ALL_LOCATION_TABLE

    def create_regions(self) -> None:
        menu = Region("Menu", self.player, self.multiworld)
        islands = Region("The Islands", self.player, self.multiworld)
        islands.add_locations({name: code for name, code in ALL_LOCATION_TABLE.items()
                               if self.options.bonus_levels or name not in ALL_BONUS_LOCATION_TABLE}, LegoJurassicWorldLocation)
        menu.connect(islands, "Start the story")
        self.multiworld.regions.extend([menu, islands])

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

    def create_item(self, name: str) -> LegoJurassicWorldItem:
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
        return LegoJurassicWorldItem(name, classification, ITEM_NAME_TO_ID[name], self.player)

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
        """A score multiplier that works: a received one, or, if Extras are not items, one whose Red Brick can be found."""
        if self.options.randomize_extras:
            return state.has_any(MULTIPLIER_ITEMS, self.player)
        return self.has_all_abilities(state)

    def set_rules(self) -> None:
        def set_rule(name, rule):
            self.get_location(name).access_rule = rule

        def level(index: int):
            return lambda state: self.level_open(state, index)

        for index, label in enumerate(LEVEL_LABELS):
            set_rule(f"{label} - Story Completion", level(index))
            set_rule(f"{label} - True Survivor",
                     lambda state, i=index: self.level_open(state, i) and self.has_multiplier(state))
            set_rule(f"{label} - Amber Brick", lambda state, i=index: self.can_free_play(state, i))
            for number in range(MINIKITS):
                set_rule(f"{label} - Minikit {number + 1}", lambda state, i=index: self.can_free_play(state, i))

        for entry in GIVEN_BY_STORY:
            set_rule(f"Level Completion - Unlock {entry[2]}", level(entry[7]))
        for entry in SOLD:
            # What puts it on sale: a level, something in a hub, or completing every film.
            set_rule(f"Purchase {entry[2]}", {"level": level(entry[7]), "hub": self.has_all_abilities,
                                              "films": self.has_everything}[entry[6]])

        # The game's files don't say what each thing on the islands needs. A Red Brick puts its Extra on sale.
        for table in (HUB_LOCATION_TABLE, RED_BRICK_LOCATION_TABLE, EXTRA_LOCATION_TABLE):
            for name in table:
                set_rule(name, self.has_all_abilities)
        # Four bonus levels open after a number of story levels. How the other two open is not known.
        if self.options.bonus_levels:
            for name in ALL_BONUS_LOCATION_TABLE:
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
        for option, table in PERCENTAGE_GROUPS.items():
            locations = [self.get_location(name) for name in table
                         if self.options.bonus_levels or name not in ALL_BONUS_LOCATION_TABLE]
            if count := math.ceil(getattr(self.options, option).value * len(locations) / 100):
                groups.append((locations, count))

        self.multiworld.completion_condition[self.player] = lambda state: all(
            sum(location.can_reach(state) for location in locations) >= count for locations, count in groups)

    def fill_slot_data(self) -> dict:
        return {
            "logic_version": LOGIC_VERSION,
            "goal": self.options.goal.current_key,
            **{option: getattr(self.options, option).value for option in PERCENTAGE_GROUPS},
            "open_levels": bool(self.options.open_levels),
            "bonus_levels": bool(self.options.bonus_levels),
            "randomize_extras": bool(self.options.randomize_extras),
            "starting_levels": list(STARTING_LEVEL_INDICES),
            "level_count": len(LEVELS),
            "total_checks": len(self.get_locations()),
        }
