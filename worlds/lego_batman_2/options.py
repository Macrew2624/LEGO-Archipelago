from dataclasses import dataclass

from Options import Choice, DefaultOnToggle, PerGameCommonOptions, Range, Toggle


class Goal(Choice):
    """What you must do to complete your goal.

    All Checks: check every location in your game.
    Story Levels: complete Story mode in the 15 levels.
    Percentages: check the share of each kind of check set by the six percentage options. Every location stays in the game; the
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


class SuperHeroPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 15 Super Hero checks needed."""
    display_name = "Super Hero Percentage"


class CitizenPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 50 Citizen in Peril checks needed, in levels and in Gotham City."""
    display_name = "Citizen in Peril Percentage"


class GoldBrickPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 154 checks for Gold Bricks found in Gotham City needed."""
    display_name = "Gold Brick Percentage"


class CharactersShopPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 69 character and vehicle purchases needed."""
    display_name = "Characters Shop Percentage"


class ExtrasShopPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 20 Extras purchases needed."""
    display_name = "Extras Shop Percentage"


class BonusLevels(DefaultOnToggle):
    """Add a check for completing the bonus level, LEGO Gotham City. It counts towards the game's 100%. Logic expects it only
    once you have every item that opens something, as its door takes 175 Gold Bricks."""
    display_name = "Bonus Levels"


class OpenLevels(Toggle):
    """Start with every Level Unlock, so no level's checks are held back. Studs fill their places in the pool."""
    display_name = "Open Levels"


class RandomizeExtras(DefaultOnToggle):
    """Shuffle the 20 Extras into the item pool. Buying one is still a check, but the Extra itself only works once its
    item arrives."""
    display_name = "Randomize Extras"


@dataclass
class LegoBatman2Options(PerGameCommonOptions):
    goal: Goal
    minikit_percentage: MinikitPercentage
    super_hero_percentage: SuperHeroPercentage
    citizen_percentage: CitizenPercentage
    gold_brick_percentage: GoldBrickPercentage
    characters_shop_percentage: CharactersShopPercentage
    extras_shop_percentage: ExtrasShopPercentage
    open_levels: OpenLevels
    bonus_levels: BonusLevels
    randomize_extras: RandomizeExtras
