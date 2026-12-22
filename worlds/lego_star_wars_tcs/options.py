from dataclasses import dataclass

from Options import Choice, DefaultOnToggle, PerGameCommonOptions, Range, Toggle


class Goal(Choice):
    """What you must do to complete your goal.

    All Checks: check every location in your game.
    Story Chapters: complete Story mode in all 36 chapters.
    Percentages: check the share of Minikits, Challenge completions, Characters shop purchases and
    Extras shop purchases set by the four percentage options. Every location stays in the game; the
    percentages only set what the goal needs.
    """
    display_name = "Goal"
    option_all_checks = 0
    option_story_chapters = 1
    option_percentages = 2
    default = 0


class GoalPercentage(Range):
    range_start = 0
    range_end = 100
    default = 100


class MinikitPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 360 Minikit checks needed."""
    display_name = "Minikit Percentage"


class ChallengePercentage(GoalPercentage):
    """With the Percentages goal: the share of the 36 Challenge Completion checks needed."""
    display_name = "Challenge Percentage"


class CharactersShopPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 89 Characters shop purchases needed."""
    display_name = "Characters Shop Percentage"


class ExtrasShopPercentage(GoalPercentage):
    """With the Percentages goal: the share of the 44 Extras shop purchases needed."""
    display_name = "Extras Shop Percentage"


class BundleModeUnlocks(Toggle):
    """A Chapter Unlock also opens that chapter's Free Play and Challenge modes, instead of each mode
    being its own item. Removes 72 items from the pool; their places are filled with Studs."""
    display_name = "Bundle Mode Unlocks"


class OpenLevels(Toggle):
    """Start with every chapter unlocked in Story, Free Play and Challenge. The unlock items become
    starting items, and Studs fill their places in the pool."""
    display_name = "Open Levels"


class BonusLevels(DefaultOnToggle):
    """Add a check for completing each Gold Brick bonus level in the Cantina's bonus room: Pod Race
    (Original), Gunship Cavalry (Original), A New Hope, New Town and LEGO City. Their doors keep their
    vanilla Gold Brick requirements. Anakin's Flight already has a check."""
    display_name = "Bonus Levels"


class EpisodeBonuses(DefaultOnToggle):
    """Add a check for completing each episode's Character Bonus and Minikit Bonus in time (12 checks).
    Both open once all six of the episode's chapters are complete in Story. The Character Bonus needs a
    character for every ability; the Minikit Bonus needs one of the episode's Minikit vehicles built."""
    display_name = "Episode Bonuses"


class HintPurchases(DefaultOnToggle):
    """Add a check for buying each of the 9 Hints the Cantina shop sells (Hints 6 to 14; the first five are
    free from the start)."""
    display_name = "Hint Purchases"


class SuperStories(DefaultOnToggle):
    """Add a check for completing each episode's Super Story (6 checks). Logic expects all six of the
    episode's chapters with Free Play and Challenge unlocked, plus a character for every ability."""
    display_name = "Super Stories"


class BountyMissions(DefaultOnToggle):
    """Add a check for each of the 20 Bounty Hunter missions. The mission room opens once you have received
    all six bounty hunters: Boba Fett, Greedo, IG-88, 4-LOM, Bossk and Dengar."""
    display_name = "Bounty Hunter Missions"


class GoldBrickPurchases(DefaultOnToggle):
    """Add a check for buying each of the 14 Gold Bricks in the Cantina shop. They cost 10,000 to 75,000
    studs each, 595,000 in total."""
    display_name = "Gold Brick Purchases"


class RandomizeExtras(DefaultOnToggle):
    """Shuffle the 44 Extras (Score multipliers, Super Gonk, Stud Magnet...) into the item pool. Buying
    one in the Extras shop is still a check, but the Extra itself only works once its item arrives."""
    display_name = "Randomize Extras"


@dataclass
class TCSOptions(PerGameCommonOptions):
    goal: Goal
    minikit_percentage: MinikitPercentage
    challenge_percentage: ChallengePercentage
    characters_shop_percentage: CharactersShopPercentage
    extras_shop_percentage: ExtrasShopPercentage
    bundle_mode_unlocks: BundleModeUnlocks
    open_levels: OpenLevels
    bonus_levels: BonusLevels
    episode_bonuses: EpisodeBonuses
    randomize_extras: RandomizeExtras
    hint_purchases: HintPurchases
    super_stories: SuperStories
    bounty_missions: BountyMissions
    gold_brick_purchases: GoldBrickPurchases
