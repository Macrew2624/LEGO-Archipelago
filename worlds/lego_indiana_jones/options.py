from dataclasses import dataclass

from Options import Choice, DefaultOnToggle, PerGameCommonOptions, Range, Toggle


class Goal(Choice):
    """What you must do to complete your goal.

    All Checks: check every location in your game.
    Story Levels: complete Story mode in all 18 levels.
    Percentages: check the share of Artefact Pieces, True Adventurer targets, Characters shop purchases and
    Extras purchases set by the four percentage options. Every location stays in the game; the percentages
    only set what the goal needs.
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


class ArtefactPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 180 Artefact Piece checks needed."""
    display_name = "Artefact Percentage"


class TrueAdventurerPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 18 True Adventurer checks needed."""
    display_name = "True Adventurer Percentage"


class CharactersShopPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 60 character purchases needed (59 without Bonus Levels)."""
    display_name = "Characters Shop Percentage"


class ExtrasShopPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 24 Extras purchases needed."""
    display_name = "Extras Shop Percentage"


class BundleModeUnlocks(Toggle):
    """A Level Unlock also opens that level's Free Play, instead of Free Play being its own item. Removes
    18 items from the pool; their places are filled with Studs."""
    display_name = "Bundle Mode Unlocks"


class OpenLevels(Toggle):
    """Start with every level unlocked in Story and Free Play. The unlock items become starting items, and
    Studs fill their places in the pool."""
    display_name = "Open Levels"


class BonusLevels(DefaultOnToggle):
    """Add checks for the three bonus levels, which open once enough artefacts are built: Ancient City (3),
    Young Indy (9) and Warehouse (18). This also covers the checks that need Young Indy finished: unlocking
    Young Indy and Boy Scout, and buying Fedora."""
    display_name = "Bonus Levels"


class RandomizeExtras(DefaultOnToggle):
    """Shuffle the 24 Extras into the item pool. Buying one is still a check, but the Extra itself only works once its
    item arrives."""
    display_name = "Randomize Extras"


@dataclass
class LegoIndianaJonesOptions(PerGameCommonOptions):
    goal: Goal
    artefact_percentage: ArtefactPercentage
    true_adventurer_percentage: TrueAdventurerPercentage
    characters_shop_percentage: CharactersShopPercentage
    extras_shop_percentage: ExtrasShopPercentage
    bundle_mode_unlocks: BundleModeUnlocks
    open_levels: OpenLevels
    bonus_levels: BonusLevels
    randomize_extras: RandomizeExtras
