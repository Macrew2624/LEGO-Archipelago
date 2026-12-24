from dataclasses import dataclass

from Options import Choice, DefaultOnToggle, PerGameCommonOptions, Range, Toggle


class Goal(Choice):
    """What you must do to complete your goal.

    All Checks: check every location in your game.
    Story Levels: complete Story mode in the 18 levels.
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
    """With the Percentages goal: the share of the 180 Minikit checks needed."""
    display_name = "Minikit Percentage"


class TrueAdventurerPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 18 True Adventurer checks needed."""
    display_name = "True Adventurer Percentage"


class TreasurePercentage(GoalPercentage):
    """With the Percentages goal: the share of the 54 treasure checks needed."""
    display_name = "Treasure Percentage"


class DesignPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 30 design checks needed."""
    display_name = "Design Percentage"


class MithrilItemPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 30 checks for forging a Mithril item needed."""
    display_name = "Mithril Item Percentage"


class MithrilBrickPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 130 checks for Mithril Bricks found in Middle-earth needed."""
    display_name = "Mithril Brick Percentage"


class QuestPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 30 quest checks needed."""
    display_name = "Quest Percentage"


class CharactersShopPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 42 character purchases needed."""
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
class LegoLotrOptions(PerGameCommonOptions):
    goal: Goal
    minikit_percentage: MinikitPercentage
    true_adventurer_percentage: TrueAdventurerPercentage
    treasure_percentage: TreasurePercentage
    design_percentage: DesignPercentage
    mithril_item_percentage: MithrilItemPercentage
    mithril_brick_percentage: MithrilBrickPercentage
    quest_percentage: QuestPercentage
    characters_shop_percentage: CharactersShopPercentage
    extras_shop_percentage: ExtrasShopPercentage
    open_levels: OpenLevels
    randomize_extras: RandomizeExtras
