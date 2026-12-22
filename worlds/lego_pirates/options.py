from dataclasses import dataclass

from Options import Choice, PerGameCommonOptions, Range, Toggle


class Goal(Choice):
    """What you must do to complete your goal.

    All Checks: check every location in your game.
    Story Levels: complete Story mode in the 20 levels of the four films. The Ride is not needed.
    Percentages: check the share of minikits, True Pirate targets, character purchases and Extras purchases set by
    the four percentage options. Every location stays in the game; the percentages only set what the goal needs.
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


class MinikitPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 200 minikit checks needed."""
    display_name = "Minikit Percentage"


class TruePiratePercentage(GoalPercentage):
    """With the Percentages goal: the share of the 20 True Pirate checks needed."""
    display_name = "True Pirate Percentage"


class CharactersShopPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 43 character purchases needed."""
    display_name = "Characters Shop Percentage"


class ExtrasShopPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 20 Extras purchases needed."""
    display_name = "Extras Shop Percentage"


class OpenLevels(Toggle):
    """Start with every Level Unlock, so no level's checks are held back. Studs fill their places in the pool."""
    display_name = "Open Levels"


@dataclass
class LegoPiratesOptions(PerGameCommonOptions):
    goal: Goal
    minikit_percentage: MinikitPercentage
    true_pirate_percentage: TruePiratePercentage
    characters_shop_percentage: CharactersShopPercentage
    extras_shop_percentage: ExtrasShopPercentage
    open_levels: OpenLevels
