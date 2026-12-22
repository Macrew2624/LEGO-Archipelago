from dataclasses import dataclass

from Options import Choice, DefaultOnToggle, PerGameCommonOptions, Range, Toggle


class Goal(Choice):
    """What you must do to complete your goal.

    All Checks: check every location in your game.
    Story Levels: complete Story mode in all 22 levels, Castle of Doom and Hostage Crisis included.
    Percentages: check the share of minikits, True Jedi targets, character purchases and Extras purchases set by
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
    """With the Percentages goal: the share of the 220 minikit checks needed."""
    display_name = "Minikit Percentage"


class TrueJediPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 22 True Jedi checks needed."""
    display_name = "True Jedi Percentage"


class CharactersShopPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 105 character and vehicle purchases needed."""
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


@dataclass
class LegoCloneWarsOptions(PerGameCommonOptions):
    goal: Goal
    minikit_percentage: MinikitPercentage
    true_jedi_percentage: TrueJediPercentage
    characters_shop_percentage: CharactersShopPercentage
    extras_shop_percentage: ExtrasShopPercentage
    open_levels: OpenLevels
    randomize_extras: RandomizeExtras
