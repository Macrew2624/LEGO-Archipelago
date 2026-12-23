"""Archipelago world for LEGO Batman: The Videogame (PC, Steam).

Game data comes from the *_data.py modules, generated from the extracted game files by
tools/extract_batman_data.py. Design agreed with the owner on 2026-12-21:
- Checks: Story completion and True Hero (in Story) of the 30 levels, Free Play collectibles (10 Minikits,
  a Red Brick and a Citizen in Peril per level), Characters shop purchases, Extras purchases, the vanilla unlock
  of each Story character, vehicle and special suit, and optionally the two bonus levels and 40 shop Hints.
- Items: one Level Unlock per level (hero and villain levels in one pool; Hero Chapter 1 is open from the start),
  Free Play Unlocks, every character and vehicle except Batman and Robin, and the eight special suits.
- Goals and options mirror the TCS world.

Logic is conservative, like TCS: without per-collectible ability data, every Free Play location needs every
suit and one character for each ability (and, in a vehicle level, one vehicle for each vehicle ability of
that level's vehicle type). Two more points about the game:
- Villain levels need only their Level Unlock: the owner entered one with no hero chapter complete (2026-12-22),
  despite ENGLISH.TXT text 380 ("Complete a chapter to activate this lever"). Shop purchases still wait for one
  complete hero chapter, because the shop has not been tested.
- The client hides a level's Story completion until its Free Play Unlock arrives (as the TCS client does), so
  anything that reads completion (shop entries) waits for that too.
"""

import math

from BaseClasses import Item, ItemClassification, Location, Region
from worlds.AutoWorld import World

from .character_data import CHARACTERS
from .level_data import BONUS_LEVELS, LEVELS
# Item and location tables live in names.py, which tools/generate_batman_client_data.py also reads.
from .names import *  # noqa: F401,F403
from .options import Goal, LegoBatmanOptions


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
        excluded = set()
        if not self.options.bonus_levels:
            excluded |= BONUS_LOCATION_TABLE.keys()
        if not self.options.hint_purchases:
            excluded |= HINT_LOCATION_TABLE.keys()
        return {name: code for name, code in ALL_LOCATION_TABLE.items() if name not in excluded}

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
        if self.options.randomize_extras:
            item_names += EXTRA_ITEM_TABLE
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
        elif name in EXTRA_ITEM_TABLE:
            classification = ItemClassification.progression if name in MULTIPLIER_ITEMS else \
                ItemClassification.useful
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

    def hero_chapter_complete(self, state) -> bool:
        """True when the game can see every level of one hero chapter as complete."""
        return any(all(self.has_counted_story_completion(state, i) for i in chapter) for chapter in HERO_CHAPTERS)

    def level_open(self, state, index: int) -> bool:
        return state.has(LEVEL_UNLOCK_NAMES[index], self.player)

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
        return state.has_all(required, player) and self.has_all_abilities(state) and self.has_multiplier(state) and all(
            state.has_any(p, player) for providers in VEHICLE_ABILITY_PROVIDERS.values() for p in providers)

    def shop_rule(self, unlock: tuple):
        """Access rule for a shop entry, from its unlock condition (COLLECTION.TXT's for characters). The shop
        conservatively also waits for a complete hero chapter, as the shop has not been tested."""
        kind = unlock[0]
        if kind == "area_complete":
            index = LEVEL_INDEX_BY_FILE[unlock[1]]
            condition = lambda state: self.has_counted_story_completion(state, index)
        elif kind == "any_hero_episode_complete":
            condition = self.hero_chapter_complete
        elif kind == "all_hero_episodes_complete":
            condition = lambda state: all(self.has_counted_story_completion(state, i) for i in HERO_LEVELS)
        elif kind == "supercounter_complete":
            citizens = tuple(index for index, level in enumerate(LEVELS) if level[8])
            condition = lambda state: all(self.can_free_play(state, i) for i in citizens)
        elif kind == "100_percent":
            condition = self.has_everything
        else:
            raise ValueError(f"Unhandled shop unlock {unlock}")
        return lambda state: self.hero_chapter_complete(state) and condition(state)

    def has_multiplier(self, state) -> bool:
        """A stud multiplier that works: a received one, or, if Extras are not items, one that can be bought."""
        if self.options.randomize_extras:
            return state.has_any(MULTIPLIER_ITEMS, self.player)
        return any(self.get_location(name).access_rule(state) for name in MULTIPLIER_LOCATIONS)

    def set_rules(self) -> None:
        for index, label in enumerate(LEVEL_LABELS):
            self.get_location(f"{label} - Story Completion").access_rule = \
                lambda state, i=index: self.level_open(state, i)
            # True Hero's stud target can be reached in Story mode (owner's choice, 2026-12-21), but logic waits for a
            # multiplier (owner's choice, 2026-12-23).
            self.get_location(f"{label} - True Hero").access_rule = \
                lambda state, i=index: self.level_open(state, i) and self.has_multiplier(state)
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

        # The other Extras only cost studs. Like the Characters shop, they wait for a complete hero chapter.
        for name, _id, _table_index, _price in SHOP_EXTRAS:
            self.get_location(f"Purchase {name}").access_rule = self.hero_chapter_complete

        # A Story character or vehicle unlocks when a level it is played in is completed in Story.
        for entry in STORY_UNLOCK_ENTRIES:
            self.get_location(f"Level Completion - Unlock {entry[2]}").access_rule = \
                lambda state, ls=STORY_UNLOCK_LEVELS[entry[0]]: any(self.level_open(state, i) for i in ls)

        # A special suit unlocks when the level that introduces it is completed in Story.
        for name, index in SUIT_UNLOCK_LEVELS.items():
            self.get_location(name).access_rule = lambda state, i=index: self.level_open(state, i)

        # Hints cost only studs, but most are sold only once a certain level is complete.
        if self.options.hint_purchases:
            for slot, _text_id, _price, area in HINTS:
                unlock = ("area_complete", area) if area else ("any_hero_episode_complete",)
                self.get_location(f"Purchase Hint {slot + 1}").access_rule = self.shop_rule(unlock)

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
            # A level's ten Minikits share one rule (Free Play), and True Hero needs the level open and a multiplier.
            if minikits_needed and 10 * sum(self.can_free_play(state, i) for i in levels) < minikits_needed:
                return False
            if true_hero_needed and not (self.has_multiplier(state) and sum(
                    self.level_open(state, i) for i in levels) >= true_hero_needed):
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
            "hint_purchases": bool(self.options.hint_purchases),
            "randomize_extras": bool(self.options.randomize_extras),
            "starting_levels": list(STARTING_LEVEL_INDICES),
            "level_count": len(LEVELS),
            "total_checks": len(self.enabled_location_table()),
        }
