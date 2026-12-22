from dataclasses import dataclass

from Options import Choice, DefaultOnToggle, PerGameCommonOptions, Range, Toggle


class Goal(Choice):
    """What you must do to complete your goal.

    All Checks: check every location in your game.
    Story Levels: complete Story mode in all 30 hero and villain levels.
    Percentages: check the share of Minikits, True Hero targets, Characters shop purchases and Extras
    purchases set by the four percentage options. Every location stays in the game; the percentages only
    set what the goal needs.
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
    """With the Percentages goal: the share of the 300 Minikit checks needed."""
    display_name = "Minikit Percentage"


class TrueHeroPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 30 True Hero checks needed."""
    display_name = "True Hero Percentage"


class CharactersShopPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 53 character and vehicle purchases needed."""
    display_name = "Characters Shop Percentage"


class ExtrasShopPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 35 Extras purchases needed."""
    display_name = "Extras Shop Percentage"


class BundleModeUnlocks(Toggle):
    """A Level Unlock also opens that level's Free Play, instead of Free Play being its own item. Removes
    30 items from the pool; their places are filled with Studs."""
    display_name = "Bundle Mode Unlocks"


class OpenLevels(Toggle):
    """Start with every level unlocked in Story and Free Play. The unlock items become starting items, and
    Studs fill their places in the pool."""
    display_name = "Open Levels"


class BonusLevels(DefaultOnToggle):
    """Add a check for completing each of the two bonus levels, Wayne Manor and Arkham Asylum. Logic
    expects every Story level complete and every suit and ability first."""
    display_name = "Bonus Levels"


class HintPurchases(DefaultOnToggle):
    """Add a check for buying each of the 40 shop Hints that count towards 100%. They cost 1,000 to 40,000
    studs each, 820,000 in total. Thirty of them are only sold once a certain Hero Chapter 3 level is
    complete."""
    display_name = "Hint Purchases"


class RandomizeExtras(DefaultOnToggle):
    """Shuffle the 35 Extras into the item pool. Buying one is still a check, but the Extra itself only works once its
    item arrives."""
    display_name = "Randomize Extras"


@dataclass
class LegoBatmanOptions(PerGameCommonOptions):
    goal: Goal
    minikit_percentage: MinikitPercentage
    true_hero_percentage: TrueHeroPercentage
    characters_shop_percentage: CharactersShopPercentage
    extras_shop_percentage: ExtrasShopPercentage
    bundle_mode_unlocks: BundleModeUnlocks
    open_levels: OpenLevels
    bonus_levels: BonusLevels
    hint_purchases: HintPurchases
    randomize_extras: RandomizeExtras
