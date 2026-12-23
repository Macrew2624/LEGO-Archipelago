from dataclasses import dataclass

from Options import Choice, DefaultOnToggle, PerGameCommonOptions, Range, Toggle


class Goal(Choice):
    """What you must do to complete your goal.

    All Checks: check every location in your game.
    Story Levels: complete Story mode in all 24 levels.
    Percentages: check the share of House Crest pieces, True Wizard targets, character purchases and Extras
    purchases set by the four percentage options. Every location stays in the game; the percentages only set
    what the goal needs.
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


class CrestPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 96 House Crest piece checks needed."""
    display_name = "House Crest Percentage"


class TrueWizardPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 24 True Wizard checks needed."""
    display_name = "True Wizard Percentage"


class CharactersShopPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 200 character purchases needed."""
    display_name = "Characters Shop Percentage"


class ExtrasShopPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 24 Extras purchases needed."""
    display_name = "Extras Shop Percentage"


class OpenLevels(Toggle):
    """Start with every Level Unlock, so no level's checks are held back. Studs fill their places in the pool."""
    display_name = "Open Levels"


class BonusLevels(DefaultOnToggle):
    """Add a check for the bonus level, collecting 1,000,000 Studs. It counts towards the game's 100%. Logic
    expects it only once you have every item that opens something."""
    display_name = "Bonus Levels"


class CharacterTokens(DefaultOnToggle):
    """Add a check for finding each character's token. Without it, you still need the token to buy the character, which
    is a check of its own. Tokens don't count towards the game's 100%."""
    display_name = "Character Tokens"


class RandomizeExtras(DefaultOnToggle):
    """Shuffle the 24 Extras into the item pool. Buying one is still a check, but the Extra itself only works once its
    item arrives."""
    display_name = "Randomize Extras"


@dataclass
class LegoHarryPotter2Options(PerGameCommonOptions):
    goal: Goal
    crest_percentage: CrestPercentage
    true_wizard_percentage: TrueWizardPercentage
    characters_shop_percentage: CharactersShopPercentage
    extras_shop_percentage: ExtrasShopPercentage
    open_levels: OpenLevels
    bonus_levels: BonusLevels
    character_tokens: CharacterTokens
    randomize_extras: RandomizeExtras
