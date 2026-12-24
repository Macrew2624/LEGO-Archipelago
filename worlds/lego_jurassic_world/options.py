from dataclasses import dataclass

from Options import Choice, DefaultOnToggle, PerGameCommonOptions, Range, Toggle


class Goal(Choice):
    """What you must do to complete your goal.

    All Checks: check every location in your game.
    Story Levels: complete Story mode in the 20 levels.
    Percentages: check the share of each kind of check set by the seven percentage options. Every location stays in the game;
    the percentages only set what the goal needs.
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
    """With the Percentages goal: the share of the 200 Minikit checks needed."""
    display_name = "Minikit Percentage"


class TrueSurvivorPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 26 True Survivor checks needed. 6 of them are only there with
    Bonus Levels."""
    display_name = "True Survivor Percentage"


class AmberBrickPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 20 Amber Brick checks needed."""
    display_name = "Amber Brick Percentage"


class RedBrickPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 20 Red Brick checks needed."""
    display_name = "Red Brick Percentage"


class GoldBrickPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 203 checks for Gold Bricks on the islands needed, including those for
    races, photographs, workers in peril, sick dinosaurs, brawls and quests."""
    display_name = "Gold Brick Percentage"


class CharactersShopPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 105 character and vehicle purchases needed."""
    display_name = "Characters Shop Percentage"


class ExtrasShopPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 20 Extras purchases needed."""
    display_name = "Extras Shop Percentage"


class BonusLevels(DefaultOnToggle):
    """Add checks for the 6 bonus levels: completing each, and True Survivor in each. They count towards the game's 100%. Logic
    expects them only once you have every item that opens something."""
    display_name = "Bonus Levels"


class OpenLevels(Toggle):
    """Start with every Level Unlock, so no level's checks are held back. Studs fill their places in the pool."""
    display_name = "Open Levels"


class RandomizeExtras(DefaultOnToggle):
    """Shuffle the 20 Extras into the item pool. Buying one is still a check, but the Extra itself only works once its
    item arrives."""
    display_name = "Randomize Extras"


@dataclass
class LegoJurassicWorldOptions(PerGameCommonOptions):
    goal: Goal
    minikit_percentage: MinikitPercentage
    true_survivor_percentage: TrueSurvivorPercentage
    amber_brick_percentage: AmberBrickPercentage
    red_brick_percentage: RedBrickPercentage
    gold_brick_percentage: GoldBrickPercentage
    characters_shop_percentage: CharactersShopPercentage
    extras_shop_percentage: ExtrasShopPercentage
    open_levels: OpenLevels
    bonus_levels: BonusLevels
    randomize_extras: RandomizeExtras
