from dataclasses import dataclass

from Options import Choice, DefaultOnToggle, PerGameCommonOptions, Range, Toggle


class Goal(Choice):
    """What you must do to complete your goal.

    All Checks: check every location of the game itself, which is everything its 100% counts. DLC checks are never needed.
    Story Levels: complete Story mode in the 15 levels.
    Percentages: check the share of each kind of check set by the eight percentage options. Every location stays in the game;
    the percentages only set what the goal needs.
    DLC: check everything in the six DLC levels. You need all six level packs: Agents of S.H.I.E.L.D.,
    Ant-Man, Black Panther, Captain Marvel, Doctor Strange and Masters of Evil.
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
    """With the Percentages goal: the share of the 150 Minikit checks needed."""
    display_name = "Minikit Percentage"


class TrueAvengerPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 15 True Avenger checks needed."""
    display_name = "True Avenger Percentage"


class RedBrickPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 15 Red Brick checks needed."""
    display_name = "Red Brick Percentage"


class TokenPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 196 character tokens needed."""
    display_name = "Token Percentage"


class StanLeePercentage(GoalPercentage):
    """With the Percentages goal: the share of the 35 Stan Lee in Peril checks needed."""
    display_name = "Stan Lee Percentage"


class HubPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 243 Gold Bricks and quests in the hubs needed. Quests make up 73 of them."""
    display_name = "Hub Percentage"


class CharactersShopPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 200 character and vehicle purchases needed."""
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
class LegoMarvelAvengersOptions(PerGameCommonOptions):
    goal: Goal
    include_dlc: IncludeDLC
    minikit_percentage: MinikitPercentage
    true_avenger_percentage: TrueAvengerPercentage
    red_brick_percentage: RedBrickPercentage
    token_percentage: TokenPercentage
    stan_lee_percentage: StanLeePercentage
    hub_percentage: HubPercentage
    characters_shop_percentage: CharactersShopPercentage
    extras_shop_percentage: ExtrasShopPercentage
    open_levels: OpenLevels
    randomize_extras: RandomizeExtras
