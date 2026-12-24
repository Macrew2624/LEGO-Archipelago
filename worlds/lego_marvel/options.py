from dataclasses import dataclass

from Options import Choice, DefaultOnToggle, PerGameCommonOptions, Range, Toggle


class Goal(Choice):
    """What you must do to complete your goal.

    All Checks: check every location in your game.
    Story Levels: complete Story mode in the 15 levels.
    Percentages: check the share of each kind of check set by the nine percentage options. Every location stays in the game; the
    percentages only set what the goal needs.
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
    """With the Percentages goal: the share of the 150 Minikit checks needed."""
    display_name = "Minikit Percentage"


class TrueBelieverPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 26 True Believer checks, in levels and missions needed."""
    display_name = "True Believer Percentage"


class StanLeePercentage(GoalPercentage):
    """With the Percentages goal: the share of the 50 Stan Lee in Peril checks, in levels, in missions and in Manhattan
    needed."""
    display_name = "Stan Lee Percentage"


class RedBrickPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 11 Red Brick checks needed."""
    display_name = "Red Brick Percentage"


class GoldBrickPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 54 checks for Gold Bricks found in Manhattan needed."""
    display_name = "Gold Brick Percentage"


class QuestPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 58 quests and photo quests in Manhattan needed."""
    display_name = "Quest Percentage"


class RacePercentage(GoalPercentage):
    """With the Percentages goal: the share of the 21 races in Manhattan needed."""
    display_name = "Race Percentage"


class CharactersShopPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 163 character and vehicle purchases needed."""
    display_name = "Characters Shop Percentage"


class ExtrasShopPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 15 Extras purchases needed."""
    display_name = "Extras Shop Percentage"


class BonusLevels(DefaultOnToggle):
    """Add a check for completing the bonus level, The Brick Apple?. It counts towards the game's 100%. Logic expects it only
    once you have every item that opens something, as the game's files don't say how it opens."""
    display_name = "Bonus Levels"


class OpenLevels(Toggle):
    """Start with every Level Unlock, so no level's checks are held back. Studs fill their places in the pool."""
    display_name = "Open Levels"


class RandomizeExtras(DefaultOnToggle):
    """Shuffle the 15 Extras into the item pool. Buying one is still a check, but the Extra itself only works once its
    item arrives."""
    display_name = "Randomize Extras"


@dataclass
class LegoMarvelOptions(PerGameCommonOptions):
    goal: Goal
    minikit_percentage: MinikitPercentage
    true_believer_percentage: TrueBelieverPercentage
    stan_lee_percentage: StanLeePercentage
    red_brick_percentage: RedBrickPercentage
    gold_brick_percentage: GoldBrickPercentage
    quest_percentage: QuestPercentage
    race_percentage: RacePercentage
    characters_shop_percentage: CharactersShopPercentage
    extras_shop_percentage: ExtrasShopPercentage
    open_levels: OpenLevels
    bonus_levels: BonusLevels
    randomize_extras: RandomizeExtras
