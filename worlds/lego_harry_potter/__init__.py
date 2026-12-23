"""Archipelago world for LEGO Harry Potter: Years 1-4 (PC, Steam).

Game data comes from the *_data.py modules, generated from the extracted game files by tools/extract_hp_data.py.
- Checks: everything the game counts towards 100%, plus the character tokens, the spells sold and, optionally,
  the bonus level.
- Items: one Level Unlock per level (all of Year 1 is open from the start) and every character except Harry,
  Hermione and Ron.

The game leads the player from level to level through Hogwarts, and shutting that path could strand a save. So a
Level Unlock does not lock the level itself: the client holds back what is found in a level until its unlock
arrives. Nothing else blocks the story, which only needs characters the levels provide.

Logic is conservative: the game's files don't say which ability each collectible needs, so every collectible needs
one character for each ability that Harry, Hermione and Ron lack.
"""

import math

from BaseClasses import Item, ItemClassification, Location, Region
from worlds.AutoWorld import World

from .extra_data import EXTRAS
from .level_data import LEVELS
from .names import *  # noqa: F401,F403
from .options import Goal, LegoHarryPotterOptions


class LegoHarryPotterItem(Item):
    game = GAME_NAME


class LegoHarryPotterLocation(Location):
    game = GAME_NAME


class LegoHarryPotterWorld(World):
    """LEGO Harry Potter: Years 1-4. Learn spells, brew potions and explore Hogwarts through the first four books."""

    game = GAME_NAME
    options_dataclass = LegoHarryPotterOptions
    options: LegoHarryPotterOptions
    topology_present = True

    item_name_to_id = ITEM_NAME_TO_ID
    location_name_to_id = ALL_LOCATION_TABLE

    def enabled_location_table(self) -> dict[str, int]:
        excluded = {}
        if not self.options.bonus_levels:
            excluded |= BONUS_LOCATION_TABLE
        if not self.options.character_tokens:
            excluded |= TOKEN_LOCATION_TABLE
        return {name: code for name, code in ALL_LOCATION_TABLE.items() if name not in excluded}

    def create_regions(self) -> None:
        menu = Region("Menu", self.player, self.multiworld)
        hogwarts = Region("Hogwarts", self.player, self.multiworld)
        hogwarts.add_locations(self.enabled_location_table(), LegoHarryPotterLocation)
        menu.connect(hogwarts, "Enter Hogwarts")
        self.multiworld.regions.extend([menu, hogwarts])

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

    def create_item(self, name: str) -> LegoHarryPotterItem:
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
        return LegoHarryPotterItem(name, classification, ITEM_NAME_TO_ID[name], self.player)

    # Logic helpers.
    def level_open(self, state, index: int) -> bool:
        return state.has(LEVEL_UNLOCK_NAMES[index], self.player)

    def has_all_abilities(self, state) -> bool:
        return all(state.has_any(providers, self.player) for providers in ABILITY_PROVIDERS.values())

    def can_free_play(self, state, index: int) -> bool:
        return self.level_open(state, index) and self.has_all_abilities(state)

    def has_everything(self, state) -> bool:
        """Every item any rule reads: holding these reaches every location."""
        return state.has_all(LEVEL_UNLOCK_NAMES, self.player) and self.has_all_abilities(state) \
            and self.has_multiplier(state)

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
            set_rule(f"{label} - True Wizard", lambda state, i=index: self.level_open(state, i) and self.has_multiplier(state))
            for suffix in (*(f"House Crest Piece {n + 1}" for n in range(CREST_PIECES)), "Student in Peril"):
                set_rule(f"{label} - {suffix}", lambda state, i=index: self.can_free_play(state, i))

        # The shop only sells a character whose token was found, so a purchase needs what its token needs.
        for entry in RANDOMIZED:
            names = [f"Purchase {entry[2]}"]
            if self.options.character_tokens:
                names.append(TOKEN_LOCATION_NAMES[entry[0]])
            for name in names:
                if entry[0] in TOKEN_LEVELS:
                    set_rule(name, lambda state, i=TOKEN_LEVELS[entry[0]]: self.can_free_play(state, i))
                else:
                    set_rule(name, self.has_all_abilities)

        # An Extra with a Red Brick can be bought once the brick is found. The other four only cost studs.
        for extra in EXTRAS:
            if extra[4] is not None:
                set_rule(f"Purchase Extra: {extra[0]}", self.has_all_abilities)
        for table in (RED_BRICK_LOCATION_TABLE, HUB_GOLD_BRICK_LOCATION_TABLE, HUB_STUDENT_LOCATION_TABLE,
                      BUILDER_LOCATION_TABLE, SUPER_BUILD_LOCATION_TABLE):
            for name in table:
                set_rule(name, self.has_all_abilities)
        # Lessons are part of the story, and spells and shop Gold Bricks only cost studs: no rule.

        if self.options.bonus_levels:
            for name in BONUS_LOCATION_TABLE:
                set_rule(name, self.has_everything)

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
        groups = []
        for table, percentage in ((CREST_LOCATION_TABLE, self.options.crest_percentage.value),
                                  (TRUE_WIZARD_LOCATION_TABLE, self.options.true_wizard_percentage.value),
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
            "crest_percentage": self.options.crest_percentage.value,
            "true_wizard_percentage": self.options.true_wizard_percentage.value,
            "characters_shop_percentage": self.options.characters_shop_percentage.value,
            "extras_shop_percentage": self.options.extras_shop_percentage.value,
            "open_levels": bool(self.options.open_levels),
            "bonus_levels": bool(self.options.bonus_levels),
            "character_tokens": bool(self.options.character_tokens),
            "randomize_extras": bool(self.options.randomize_extras),
            "starting_levels": list(STARTING_LEVEL_INDICES),
            "level_count": len(LEVELS),
            "total_checks": len(self.enabled_location_table()),
        }
