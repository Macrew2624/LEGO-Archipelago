from dataclasses import dataclass

from Options import Choice, DefaultOnToggle, PerGameCommonOptions, Range, Toggle


class Goal(Choice):
    """What you must do to complete your goal.

    All Checks: check every location of the game itself, which is everything its 100% counts. DLC checks are never needed.
    Story Levels: complete Story mode in the 15 levels and the bonus level.
    Percentages: check the share of each kind of check set by the eight percentage options. Every location stays in the game;
    the percentages only set what the goal needs.
    DLC: check everything in the six DLC levels. You need all six packs with a level: Man of Steel, Batman 75th Anniversary,
    Dark Knight, Arrow, The Squad and Bizarro.
    """
    display_name = "Goal"
    option_all_checks = 0
    option_story_levels = 1
    option_percentages = 2
    option_dlc = 3
    default = 0


class IncludeDLC(Toggle):
    """Add the checks and Level Unlocks of the six DLC levels to a seed with another goal. That goal still never needs them, but
    other players' items can be there, so only turn this on if you have all six packs. The DLC goal always adds them."""
    display_name = "Include DLC"


class GoalPercentage(Range):
    range_start = 0
    range_end = 100
    default = 100


class MinikitPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 160 Minikit checks needed."""
    display_name = "Minikit Percentage"


class TrueHeroPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 16 True Hero checks needed."""
    display_name = "True Hero Percentage"


class RedBrickPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 16 Red Brick checks needed."""
    display_name = "Red Brick Percentage"


class TokenPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 163 character and suit tokens needed."""
    display_name = "Token Percentage"


class AdamWestPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 30 Adam West in Peril checks needed."""
    display_name = "Adam West Percentage"


class HubPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 160 quests, Gold Brick puzzles, races and VR Missions needed."""
    display_name = "Hub Percentage"


class CharactersShopPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 147 character and vehicle purchases needed."""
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
class LegoBatman3Options(PerGameCommonOptions):
    goal: Goal
    include_dlc: IncludeDLC
    minikit_percentage: MinikitPercentage
    true_hero_percentage: TrueHeroPercentage
    red_brick_percentage: RedBrickPercentage
    token_percentage: TokenPercentage
    adam_west_percentage: AdamWestPercentage
    hub_percentage: HubPercentage
    characters_shop_percentage: CharactersShopPercentage
    extras_shop_percentage: ExtrasShopPercentage
    open_levels: OpenLevels
    randomize_extras: RandomizeExtras
