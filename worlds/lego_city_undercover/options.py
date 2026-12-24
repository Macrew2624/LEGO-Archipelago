from dataclasses import dataclass

from Options import Choice, DefaultOnToggle, PerGameCommonOptions, Range, Toggle


class Goal(Choice):
    """What you must do to complete your goal.

    All Checks: check every location in your game.
    Story Levels: complete the 15 story levels.
    Percentages: check the share of police shield pieces, LEGO City Hero, Red Bricks, city Gold Bricks, character and vehicle
    purchases and Extras purchases set by the six percentage options. Every location stays in the game; the percentages only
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


class ShieldPiecePercentage(GoalPercentage):
    """With the Percentages goal: the share of the 60 police shield piece checks needed."""
    display_name = "Shield Piece Percentage"


class CityHeroPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 15 LEGO City Hero checks needed."""
    display_name = "City Hero Percentage"


class RedBrickPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 36 Red Brick checks needed."""
    display_name = "Red Brick Percentage"


class CityPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 379 Gold Bricks around the city needed."""
    display_name = "City Percentage"


class CharactersShopPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 402 character and vehicle purchases needed."""
    display_name = "Characters Shop Percentage"


class ExtrasShopPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 36 Extras purchases needed."""
    display_name = "Extras Shop Percentage"


class CharacterTokens(DefaultOnToggle):
    """Add a check for finding each of the 402 character and vehicle tokens. Without it, you still need the token to buy the
    character or vehicle, which is a check of its own. Tokens don't count towards the game's 100%."""
    display_name = "Character Tokens"


class OpenLevels(Toggle):
    """Start with every Level Unlock, so no level's checks are held back. Studs fill their places in the pool."""
    display_name = "Open Levels"


class OpenDisguises(Toggle):
    """Start with every Disguise Unlock, so none of the city's checks are held back. Studs fill their places in the pool."""
    display_name = "Open Disguises"


class RandomizeExtras(DefaultOnToggle):
    """Shuffle the 36 Extras into the item pool. Buying one is still a check, but the Extra itself only works once its
    item arrives."""
    display_name = "Randomize Extras"


@dataclass
class LegoCityUndercoverOptions(PerGameCommonOptions):
    goal: Goal
    shield_piece_percentage: ShieldPiecePercentage
    city_hero_percentage: CityHeroPercentage
    red_brick_percentage: RedBrickPercentage
    city_percentage: CityPercentage
    characters_shop_percentage: CharactersShopPercentage
    extras_shop_percentage: ExtrasShopPercentage
    character_tokens: CharacterTokens
    open_levels: OpenLevels
    open_disguises: OpenDisguises
    randomize_extras: RandomizeExtras
