"""Archipelago world for LEGO Marvel's Avengers (PC, Steam).

Game data comes from the *_data.py modules, generated from the extracted game files by
tools/extract_avengers_data.py.
- Checks: everything the game counts towards 100%, and the quests. The DLC levels count for nothing there, so
  their checks are only in seeds that ask for them, and only the DLC goal needs them.
- Items: one Level Unlock per level (the first two are open from the start), every character and vehicle except
  the eight that the first level leaves unlocked, and the Extras.

The story opens the levels one after another, and shutting that path could strand a save. So a Level Unlock does not
lock the level itself: the client holds back what is found in a level until its unlock arrives. Nothing else
blocks the story, which only needs characters the levels provide.

Logic is conservative: the game's files don't say which ability each collectible needs, so every collectible needs
one character for each ability that the eight starting characters lack.
"""

import math

from BaseClasses import Item, ItemClassification, Location, Region
from worlds.AutoWorld import World

from .names import *  # noqa: F401,F403
from .options import Goal, LegoMarvelAvengersOptions


class LegoMarvelAvengersItem(Item):
    game = GAME_NAME


class LegoMarvelAvengersLocation(Location):
    game = GAME_NAME


class LegoMarvelAvengersWorld(World):
    """LEGO Marvel's Avengers. Play through six Marvel films with the Avengers, explore nine hubs and
    collect their allies and enemies."""

    game = GAME_NAME
    options_dataclass = LegoMarvelAvengersOptions
    options: LegoMarvelAvengersOptions
    topology_present = True

    item_name_to_id = ITEM_NAME_TO_ID
    location_name_to_id = ALL_LOCATION_TABLE

    @property
    def dlc_included(self) -> bool:
        return bool(self.options.include_dlc) or self.options.goal.value == Goal.option_dlc

    @property
    def level_unlocks(self) -> tuple[str, ...]:
        return LEVEL_UNLOCK_NAMES + DLC_UNLOCK_NAMES if self.dlc_included else LEVEL_UNLOCK_NAMES

    def create_regions(self) -> None:
        menu = Region("Menu", self.player, self.multiworld)
        hub = Region("The Hubs", self.player, self.multiworld)
        hub.add_locations(ALL_LOCATION_TABLE if self.dlc_included else BASE_LOCATION_TABLE, LegoMarvelAvengersLocation)
        menu.connect(hub, "Start the story")
        self.multiworld.regions.extend([menu, hub])

    def create_items(self) -> None:
        starting = self.level_unlocks if self.options.open_levels else \
            [LEVEL_UNLOCK_NAMES[index] for index in STARTING_LEVEL_INDICES]
        for name in starting:
            self.multiworld.push_precollected(self.create_item(name))
        item_names = [name for name in self.level_unlocks if name not in starting]
        item_names += CHARACTER_ITEM_TABLE
        if self.options.randomize_extras:
            item_names += EXTRA_ITEM_TABLE
        self.multiworld.itempool.extend(self.create_item(name) for name in item_names)
        location_count = len(self.multiworld.get_unfilled_locations(self.player))
        self.multiworld.itempool.extend(
            self.create_item(self.get_filler_item_name()) for _ in range(location_count - len(item_names)))

    def get_filler_item_name(self) -> str:
        return self.random.choice(tuple(FILLER_ITEMS))

    def create_item(self, name: str) -> LegoMarvelAvengersItem:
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
        return LegoMarvelAvengersItem(name, classification, ITEM_NAME_TO_ID[name], self.player)

    # Logic helpers.
    def has_all_abilities(self, state) -> bool:
        return all(state.has_any(providers, self.player) for providers in ABILITY_PROVIDERS.values())

    def has_everything(self, state) -> bool:
        """Every item any rule but the DLC's reads: holding these reaches every location but the DLC's."""
        return state.has_all(LEVEL_UNLOCK_NAMES, self.player) and self.has_all_abilities(state) and self.has_multiplier(state)

    def has_multiplier(self, state) -> bool:
        """A stud multiplier that works: a received one, or, if Extras are not items, one that can be bought."""
        if self.options.randomize_extras:
            return state.has_any(MULTIPLIER_ITEMS, self.player)
        return any(self.get_location(name).access_rule(state) for name in MULTIPLIER_LOCATIONS)

    def set_rules(self) -> None:
        def set_rule(name, rule):
            self.get_location(name).access_rule = rule

        def set_level_rules(label: str, unlock: str) -> None:
            set_rule(f"{label} - Story Completion", lambda state: state.has(unlock, self.player))
            set_rule(f"{label} - True Avenger", lambda state: state.has(unlock, self.player) and self.has_multiplier(state))
            for check in ("Stan Lee in Peril", *(f"Minikit {number + 1}" for number in range(MINIKITS))):
                set_rule(f"{label} - {check}", free_play(unlock))

        def free_play(unlock: str):
            return lambda state: state.has(unlock, self.player) and self.has_all_abilities(state)

        def level(index: int):
            return lambda state: state.has(LEVEL_UNLOCK_NAMES[index], self.player)

        def found_in(index: int):
            """The rule for something found in a level, or in the hubs if the level is -1."""
            return self.has_all_abilities if index < 0 else free_play(LEVEL_UNLOCK_NAMES[index])

        for index, label in enumerate(LEVEL_LABELS):
            set_level_rules(label, LEVEL_UNLOCK_NAMES[index])
            set_rule(f"{label} - Red Brick", found_in(index))
        if self.dlc_included:
            for label, unlock in zip(DLC_LABELS, DLC_UNLOCK_NAMES):
                set_level_rules(label, unlock)

        # A character goes on sale once its token is found, a level is complete, or every Red Brick or Stan Lee is found.
        for entry in SOLD:
            set_rule(f"Purchase {entry[2]}", {"token": found_in(entry[7]), "sold_by_level": level(entry[7])}.get(
                entry[6], self.has_everything))
        for entry in WITH_TOKEN:
            set_rule(token_location_name(entry), found_in(entry[7]))
        for entry in GIVEN_BY_LEVEL:
            set_rule(given_location_name(entry), level(entry[7]))
        # The story gives the others, and nothing blocks the story.
        for table in (QUEST_LOCATION_TABLE, HUB_PERIL_LOCATION_TABLE, GOLD_BRICK_LOCATION_TABLE):
            for name in table:
                set_rule(name, self.has_all_abilities)
        # A Red Brick puts its Extra on sale. Three are on sale from the start.
        for extra in EXTRAS:
            if extra[4] >= 0:
                set_rule(f"Purchase Extra: {extra[0]}", found_in(extra[4]))

        self.set_completion_condition()

    def set_completion_condition(self) -> None:
        if self.options.goal.value == Goal.option_percentages:
            self.set_percentage_completion_condition()
        elif self.options.goal.value == Goal.option_dlc:
            self.multiworld.completion_condition[self.player] = lambda state: \
                state.has_all(DLC_UNLOCK_NAMES, self.player) and self.has_all_abilities(state) and self.has_multiplier(state)
        elif self.options.goal.value == Goal.option_story_levels:
            self.multiworld.completion_condition[self.player] = lambda state: state.has_all(LEVEL_UNLOCK_NAMES, self.player)
        else:
            # Checking items avoids hundreds of reachability checks per sweep.
            self.multiworld.completion_condition[self.player] = self.has_everything

    def set_percentage_completion_condition(self) -> None:
        """Each group needs ceil(percentage x size / 100) of its checks; the client must count the same way."""
        groups = []
        for option, table in PERCENTAGE_GROUPS.items():
            if count := math.ceil(getattr(self.options, option).value * len(table) / 100):
                groups.append(([self.get_location(name) for name in table], count))

        self.multiworld.completion_condition[self.player] = lambda state: all(
            sum(location.can_reach(state) for location in locations) >= count for locations, count in groups)

    def fill_slot_data(self) -> dict:
        return {
            "logic_version": LOGIC_VERSION,
            "goal": self.options.goal.current_key,
            "include_dlc": self.dlc_included,
            **{option: getattr(self.options, option).value for option in PERCENTAGE_GROUPS},
            "open_levels": bool(self.options.open_levels),
            "randomize_extras": bool(self.options.randomize_extras),
            "starting_levels": list(STARTING_LEVEL_INDICES),
            "level_count": len(LEVELS),
            "total_checks": len(ALL_LOCATION_TABLE if self.dlc_included else BASE_LOCATION_TABLE),
        }
