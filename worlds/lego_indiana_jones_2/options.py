from dataclasses import dataclass

from Options import Choice, DefaultOnToggle, PerGameCommonOptions, Range, Toggle


class Goal(Choice):
    """What you must do to complete your goal.

    All Checks: check every location in your game.
    Story Levels: complete the 30 story levels of the six hubs.
    Percentages: check the share of level completions, True Adventurer targets, character and vehicle purchases and
    Extras purchases set by the four percentage options. Every location stays in the game; the percentages only set what
    the goal needs.
    """
    display_name = "Goal"
    option_all_checks = 0
    option_story_levels = 1
    option_percentages = 2
    default = 0


class GoalPercentage(Range):
    range_start = 0
    range_end = 100
    default = 100


class LevelsPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 96 level completions needed (60 without Bonus Levels)."""
    display_name = "Levels Percentage"


class TrueAdventurerPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 90 True Adventurer checks needed (60 without Bonus Levels)."""
    display_name = "True Adventurer Percentage"


class CharactersShopPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 126 character and vehicle purchases needed."""
    display_name = "Characters Shop Percentage"


class ExtrasShopPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 18 Extras purchases needed."""
    display_name = "Extras Shop Percentage"


class OpenLevels(Toggle):
    """Start with every Level Unlock, so no level's checks are held back. Studs fill their places in the pool."""
    display_name = "Open Levels"


class RandomizeExtras(DefaultOnToggle):
    """Shuffle the 18 Extras into the item pool. Buying one is still a check, but the Extra itself only works once its
    item arrives."""
    display_name = "Randomize Extras"


class BonusLevels(DefaultOnToggle):
    """Include the 30 bonus and 6 super bonus levels, which hold 66 checks. The game counts them towards 100%."""
    display_name = "Bonus Levels"


class LevelCreator(DefaultOnToggle):
    """Include the Level Creator's part of the game's 100%, which holds 16 checks: its four tutorials, and one for every
    21 objects bought for it, up to 252."""
    display_name = "Level Creator"


@dataclass
class LegoIndianaJones2Options(PerGameCommonOptions):
    goal: Goal
    levels_percentage: LevelsPercentage
    true_adventurer_percentage: TrueAdventurerPercentage
    characters_shop_percentage: CharactersShopPercentage
    extras_shop_percentage: ExtrasShopPercentage
    open_levels: OpenLevels
    randomize_extras: RandomizeExtras
    bonus_levels: BonusLevels
    level_creator: LevelCreator
