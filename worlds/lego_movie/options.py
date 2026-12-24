from dataclasses import dataclass

from Options import Choice, DefaultOnToggle, PerGameCommonOptions, Range, Toggle


class Goal(Choice):
    """What you must do to complete your goal.

    All Checks: check every location in your game.
    Story Levels: complete Story mode in the 15 levels.
    Percentages: check the share of instruction pages, The Special targets, pants, Red Bricks, character purchases and Extras
    purchases set by the six percentage options. Every location stays in the game; the percentages only set what the goal needs.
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


class InstructionPagePercentage(GoalPercentage):
    """With the Percentages goal: the share of the 75 gold instruction page checks needed."""
    display_name = "Instruction Page Percentage"


class TheSpecialPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 15 The Special checks needed."""
    display_name = "The Special Percentage"


class PantsPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 15 pants checks needed."""
    display_name = "Pants Percentage"


class RedBrickPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 20 Red Brick checks needed."""
    display_name = "Red Brick Percentage"


class CharactersShopPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 71 character purchases needed."""
    display_name = "Characters Shop Percentage"


class ExtrasShopPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 20 Extras purchases needed."""
    display_name = "Extras Shop Percentage"


class OpenLevels(Toggle):
    """Start with every Level Unlock, so no level's checks are held back. Studs fill their places in the pool."""
    display_name = "Open Levels"


class RandomizeExtras(DefaultOnToggle):
    """Shuffle the 20 Extras into the item pool. Buying one is still a check, but the Extra itself only works once its
    item arrives."""
    display_name = "Randomize Extras"


@dataclass
class LegoMovieOptions(PerGameCommonOptions):
    goal: Goal
    instruction_page_percentage: InstructionPagePercentage
    the_special_percentage: TheSpecialPercentage
    pants_percentage: PantsPercentage
    red_brick_percentage: RedBrickPercentage
    characters_shop_percentage: CharactersShopPercentage
    extras_shop_percentage: ExtrasShopPercentage
    open_levels: OpenLevels
    randomize_extras: RandomizeExtras
