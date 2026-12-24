"""Writes docs/CHECKS.md and docs/checks/<game>.md: every check in every game, and which settings change it.

Usage: python tools/generate_check_lists.py

The worlds themselves are loaded, with stand-ins for the parts of Archipelago they import. Each option is then switched to see
which checks it adds or removes, so the lists cannot differ from what a seed gets. Rerun this after any change to a
world's checks or options.
"""

import importlib
import pathlib
import re
import sys
import types

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"

# (kind of check, the world's table with an optional "/pattern" for its names, option of the Percentages goal).
GAMES = {
    "lego_star_wars_tcs": (
        ("Story Completion", "STORY_LOCATION_TABLE", None),
        ("Minikits", r"LOCATION_TABLE/ - Minikit \d+$", "minikit_percentage"),
        ("True Jedi", r"LOCATION_TABLE/ - True Jedi$", None),
        ("Power Bricks", r"LOCATION_TABLE/ - Power Brick$", None),
        ("Challenge Completion", "CHALLENGE_LOCATION_TABLE", "challenge_percentage"),
        ("Character and vehicle purchases", "SHOP_PURCHASE_LOCATION_TABLE", "characters_shop_percentage"),
        ("Extra purchases", "EXTRA_SHOP_PURCHASE_LOCATION_TABLE", "extras_shop_percentage"),
        ("Characters and vehicles given by levels", "LEVEL_COMPLETION_UNLOCK_LOCATION_TABLE", None),
        ("Slave I and the Indiana Jones Trailer", "SPECIAL_UNLOCK_LOCATION_TABLE", None),
        ("Bonus levels", "BONUS_LEVEL_LOCATION_TABLE", None),
        ("Episode bonuses", "EPISODE_BONUS_LOCATION_TABLE", None),
        ("Super Stories", "SUPER_STORY_LOCATION_TABLE", None),
        ("Bounty Hunter missions", "BOUNTY_MISSION_LOCATION_TABLE", None),
        ("Hint purchases", "HINT_LOCATION_TABLE", None),
        ("Gold Brick purchases", "GOLD_BRICK_PURCHASE_LOCATION_TABLE", None)),
    "lego_batman": (
        ("Story Completion", "STORY_LOCATION_TABLE", None),
        ("Minikits", r"COLLECTIBLE_LOCATION_TABLE/ - Minikit \d+$", "minikit_percentage"),
        ("True Hero", r"COLLECTIBLE_LOCATION_TABLE/ - True Hero$", "true_hero_percentage"),
        ("Red Bricks", r"COLLECTIBLE_LOCATION_TABLE/ - Red Brick$", None),
        ("Citizens in Peril", r"COLLECTIBLE_LOCATION_TABLE/ - Citizen in Peril$", None),
        ("Character and vehicle purchases", "SHOP_LOCATION_TABLE", "characters_shop_percentage"),
        ("Extra purchases", "EXTRA_LOCATION_TABLE", "extras_shop_percentage"),
        ("Characters and vehicles given by levels", "STORY_UNLOCK_LOCATION_TABLE", None),
        ("Suits given by levels", "SUIT_UNLOCK_LOCATION_TABLE", None),
        ("Bonus levels", "BONUS_LOCATION_TABLE", None),
        ("Hint purchases", "HINT_LOCATION_TABLE", None)),
    "lego_indiana_jones": (
        ("Story Completion", "STORY_LOCATION_TABLE", None),
        ("Artefact Pieces", r"COLLECTIBLE_LOCATION_TABLE/ - Artefact Piece \d+$", "artefact_percentage"),
        ("True Adventurer", r"COLLECTIBLE_LOCATION_TABLE/ - True Adventurer$", "true_adventurer_percentage"),
        ("Parcels", r"COLLECTIBLE_LOCATION_TABLE/ - Parcel$", None),
        ("Star Wars characters", "STAR_WARS_LOCATIONS", None),
        ("Character purchases", "SHOP_LOCATION_TABLE", "characters_shop_percentage"),
        ("Extra purchases", "EXTRA_LOCATION_TABLE", "extras_shop_percentage"),
        ("Characters given by levels", "STORY_UNLOCK_LOCATION_TABLE", None),
        ("Bonus levels", "BONUS_LOCATION_TABLE", None)),
    "lego_harry_potter": (
        ("Story Completion", "STORY_LOCATION_TABLE", None),
        ("House Crest Pieces", "CREST_LOCATION_TABLE", "crest_percentage"),
        ("True Wizard", "TRUE_WIZARD_LOCATION_TABLE", "true_wizard_percentage"),
        ("Students in Peril in levels", "STUDENT_LOCATION_TABLE", None),
        ("Students in Peril in the hubs", "HUB_STUDENT_LOCATION_TABLE", None),
        ("Character tokens", "TOKEN_LOCATION_TABLE", None),
        ("Character purchases", "SHOP_LOCATION_TABLE", "characters_shop_percentage"),
        ("Extra purchases", "EXTRA_LOCATION_TABLE", "extras_shop_percentage"),
        ("Red Bricks", "RED_BRICK_LOCATION_TABLE", None),
        ("Lessons", "LESSON_LOCATION_TABLE", None),
        ("Spell purchases", "SPELL_LOCATION_TABLE", None),
        ("Gold Brick purchases", "SHOP_GOLD_BRICK_LOCATION_TABLE", None),
        ("Gold Bricks in the hubs", "HUB_GOLD_BRICK_LOCATION_TABLE", None),
        ("Builder levels", "BUILDER_LOCATION_TABLE", None),
        ("Super Builds", "SUPER_BUILD_LOCATION_TABLE", None),
        ("Bonus level", "BONUS_LOCATION_TABLE", None)),
    "lego_clone_wars": (
        ("Story Completion", "STORY_LOCATION_TABLE", None),
        ("Minikits", "MINIKIT_LOCATION_TABLE", "minikit_percentage"),
        ("True Jedi", "TRUE_JEDI_LOCATION_TABLE", "true_jedi_percentage"),
        ("Character and vehicle purchases", "SHOP_LOCATION_TABLE", "characters_shop_percentage"),
        ("Extra purchases", "EXTRA_LOCATION_TABLE", "extras_shop_percentage"),
        ("Red Bricks", "RED_BRICK_LOCATION_TABLE", None),
        ("Characters and vehicles given by levels", "STORY_UNLOCK_LOCATION_TABLE", None),
        ("Space Missions", "SPACE_MISSION_LOCATION_TABLE", None),
        ("Republic Assaults", "REPUBLIC_ASSAULT_LOCATION_TABLE", None),
        ("Separatist Assaults", "SEPARATIST_ASSAULT_LOCATION_TABLE", None),
        ("Bounty Hunter missions", "MISSION_LOCATION_TABLE", None)),
    "lego_pirates": (
        ("Story Completion", "STORY_LOCATION_TABLE", None),
        ("Minikits", "MINIKIT_LOCATION_TABLE", "minikit_percentage"),
        ("Compass items", "COMPASS_LOCATION_TABLE", "compass_percentage"),
        ("True Pirate", "TRUE_PIRATE_LOCATION_TABLE", "true_pirate_percentage"),
        ("Character purchases", "SHOP_LOCATION_TABLE", "characters_shop_percentage"),
        ("Extra purchases", "EXTRA_LOCATION_TABLE", "extras_shop_percentage"),
        ("Gold Bricks in the Port", "GOLD_BRICK_LOCATION_TABLE", None),
        ("The Ride", "RIDE_LOCATION_TABLE", None)),
    "lego_harry_potter_2": (
        ("Story Completion", "STORY_LOCATION_TABLE", None),
        ("House Crest Pieces", "CREST_LOCATION_TABLE", "crest_percentage"),
        ("True Wizard", "TRUE_WIZARD_LOCATION_TABLE", "true_wizard_percentage"),
        ("Students in Peril in levels", "STUDENT_LOCATION_TABLE", None),
        ("Students in Peril in the hubs", "HUB_STUDENT_LOCATION_TABLE", None),
        ("Character tokens", "TOKEN_LOCATION_TABLE", None),
        ("Character purchases", "SHOP_LOCATION_TABLE", "characters_shop_percentage"),
        ("Extra purchases", "EXTRA_LOCATION_TABLE", "extras_shop_percentage"),
        ("Red Bricks", "RED_BRICK_LOCATION_TABLE", None),
        ("Lessons", "LESSON_LOCATION_TABLE", None),
        ("Spell purchases", "SPELL_LOCATION_TABLE", None),
        ("Gold Brick purchases", "SHOP_GOLD_BRICK_LOCATION_TABLE", None),
        ("Gold Bricks in the hubs", "HUB_GOLD_BRICK_LOCATION_TABLE", None),
        ("Bonus level", "BONUS_LOCATION_TABLE", None)),
    "lego_indiana_jones_2": (
        ("Story levels", "STORY_LOCATION_TABLE", "levels_percentage"),
        ("Treasure, bonus and super bonus levels", r"COMPLETION_LOCATION_TABLE/ - Completion$", "levels_percentage"),
        ("True Adventurer", "TRUE_LOCATION_TABLE", "true_adventurer_percentage"),
        ("Character and vehicle purchases", "SHOP_LOCATION_TABLE", "characters_shop_percentage"),
        ("Extra purchases", "EXTRA_LOCATION_TABLE", "extras_shop_percentage"),
        ("Level Creator tutorials", "TUTORIAL_LOCATION_TABLE", None),
        ("Level Creator objects", "OBJECT_LOCATION_TABLE", None)),
    "lego_movie": (
        ("Story Completion", "STORY_LOCATION_TABLE", None),
        ("The Special", "THE_SPECIAL_LOCATION_TABLE", "the_special_percentage"),
        ("Pants", "PANTS_LOCATION_TABLE", "pants_percentage"),
        ("Instruction Pages", "PAGE_LOCATION_TABLE", "instruction_page_percentage"),
        ("Character purchases", "SHOP_LOCATION_TABLE", "characters_shop_percentage"),
        ("Extra purchases", "EXTRA_LOCATION_TABLE", "extras_shop_percentage"),
        ("Red Bricks", "RED_BRICK_LOCATION_TABLE", "red_brick_percentage"),
        ("Characters given by levels", "STORY_UNLOCK_LOCATION_TABLE", None),
        ("Gold Bricks in the Bonus Room", "BONUS_BRICK_LOCATION_TABLE", None)),
    "lego_batman_3": (
        ("Story Completion", "STORY_LOCATION_TABLE", None),
        ("Minikits", "MINIKIT_LOCATION_TABLE", "minikit_percentage"),
        ("True Hero", "TRUE_HERO_LOCATION_TABLE", "true_hero_percentage"),
        ("Red Bricks", "RED_BRICK_LOCATION_TABLE", "red_brick_percentage"),
        ("Adam West in Peril in levels", "LEVEL_PERIL_LOCATION_TABLE", "adam_west_percentage"),
        ("Adam West in Peril in the hubs", "HUB_PERIL_LOCATION_TABLE", "adam_west_percentage"),
        ("Character tokens", "CHARACTER_TOKEN_LOCATION_TABLE", "token_percentage"),
        ("Suit tokens", "SUIT_TOKEN_LOCATION_TABLE", "token_percentage"),
        ("Character and vehicle purchases", "SHOP_LOCATION_TABLE", "characters_shop_percentage"),
        ("Extra purchases", "EXTRA_LOCATION_TABLE", "extras_shop_percentage"),
        ("Characters given by the game", "GIVEN_LOCATION_TABLE", None),
        ("Quests", "QUEST_LOCATION_TABLE", "hub_percentage"),
        ("Gold Bricks in the hubs", "PUZZLE_LOCATION_TABLE", "hub_percentage"),
        ("Races", "RACE_LOCATION_TABLE", "hub_percentage"),
        ("VR Missions", "VR_LOCATION_TABLE", "hub_percentage"),
        ("DLC levels", "DLC_LOCATION_TABLE", None)),
    "lego_city_undercover": (
        ("Story Completion", "STORY_LOCATION_TABLE", None),
        ("LEGO City Hero", "CITY_HERO_LOCATION_TABLE", "city_hero_percentage"),
        ("Police Shield Pieces", "SHIELD_LOCATION_TABLE", "shield_piece_percentage"),
        ("Red Bricks", "RED_BRICK_LOCATION_TABLE", "red_brick_percentage"),
        ("Gold Bricks in the city", "CITY_LOCATION_TABLE", "city_percentage"),
        ("Gold Bricks in the Police Station", "STATION_BRICK_LOCATION_TABLE", None),
        ("Gold Brick purchases", "SHOP_BRICK_LOCATION_TABLE", None),
        ("Story steps", "STORY_STEP_LOCATION_TABLE", None),
        ("Outfits given by the story", "STORY_UNLOCK_LOCATION_TABLE", None),
        ("Character and vehicle tokens", "TOKEN_LOCATION_TABLE", None),
        ("Character and vehicle purchases", "SHOP_LOCATION_TABLE", "characters_shop_percentage"),
        ("Extra purchases", "EXTRA_LOCATION_TABLE", "extras_shop_percentage")),
    "lego_lord_of_the_rings": (
        ("Story Completion", "STORY_LOCATION_TABLE", None),
        ("Minikits", "MINIKIT_LOCATION_TABLE", "minikit_percentage"),
        ("True Adventurer", "TRUE_ADVENTURER_LOCATION_TABLE", "true_adventurer_percentage"),
        ("Treasures", "TREASURE_LOCATION_TABLE", "treasure_percentage"),
        ("Designs", "DESIGN_LOCATION_TABLE", "design_percentage"),
        ("Forged Mithril items", "FORGE_LOCATION_TABLE", "mithril_item_percentage"),
        ("Mithril Bricks in Middle-earth", "HUB_BRICK_LOCATION_TABLE", "mithril_brick_percentage"),
        ("Quests", "QUEST_LOCATION_TABLE", "quest_percentage"),
        ("Character purchases", "SHOP_LOCATION_TABLE", "characters_shop_percentage"),
        ("Extra purchases", "EXTRA_LOCATION_TABLE", "extras_shop_percentage"),
        ("Characters given by levels", "STORY_UNLOCK_LOCATION_TABLE", None),
        ("Bonus Level", "BONUS_LEVEL_LOCATION_TABLE", None)),
    "lego_batman_2": (
        ("Story Completion", "STORY_LOCATION_TABLE", None),
        ("Minikits", "MINIKIT_LOCATION_TABLE", "minikit_percentage"),
        ("Super Hero", "SUPER_HERO_LOCATION_TABLE", "super_hero_percentage"),
        ("Citizens in Peril in levels", "LEVEL_PERIL_LOCATION_TABLE", "citizen_percentage"),
        ("Citizens in Peril in Gotham City", "HUB_PERIL_LOCATION_TABLE", "citizen_percentage"),
        ("Gold Bricks in Gotham City", "HUB_BRICK_LOCATION_TABLE", "gold_brick_percentage"),
        ("Character and vehicle purchases", "SHOP_LOCATION_TABLE", "characters_shop_percentage"),
        ("Extra purchases", "EXTRA_LOCATION_TABLE", "extras_shop_percentage"),
        ("Bonus Level", "BONUS_LEVEL_LOCATION_TABLE", None)),
    "lego_marvel": (
        ("Story Completion", "STORY_LOCATION_TABLE", None),
        ("Minikits", "MINIKIT_LOCATION_TABLE", "minikit_percentage"),
        ("True Believer in levels", "LEVEL_TRUE_BELIEVER_LOCATION_TABLE", "true_believer_percentage"),
        ("Stan Lee in Peril in levels", "LEVEL_PERIL_LOCATION_TABLE", "stan_lee_percentage"),
        ("Characters given by levels", "STORY_UNLOCK_LOCATION_TABLE", None),
        ("Mission completion", "MISSION_LOCATION_TABLE", None),
        ("True Believer in missions", "MISSION_TRUE_BELIEVER_LOCATION_TABLE", "true_believer_percentage"),
        ("Stan Lee in Peril in missions", "MISSION_PERIL_LOCATION_TABLE", "stan_lee_percentage"),
        ("Red Bricks", "RED_BRICK_LOCATION_TABLE", "red_brick_percentage"),
        ("Gold Bricks in Manhattan", "HUB_BRICK_LOCATION_TABLE", "gold_brick_percentage"),
        ("Quests", "QUEST_LOCATION_TABLE", "quest_percentage"),
        ("Photo quests", "PHOTO_LOCATION_TABLE", "quest_percentage"),
        ("Races", "RACE_LOCATION_TABLE", "race_percentage"),
        ("Stan Lee in Peril in Manhattan", "HUB_PERIL_LOCATION_TABLE", "stan_lee_percentage"),
        ("Character and vehicle purchases", "SHOP_LOCATION_TABLE", "characters_shop_percentage"),
        ("Extra purchases", "EXTRA_LOCATION_TABLE", "extras_shop_percentage"),
        ("Bonus Level", "BONUS_LEVEL_LOCATION_TABLE", None)),
    "lego_jurassic_world": (
        ("Story Completion", "STORY_LOCATION_TABLE", None),
        ("Minikits", "MINIKIT_LOCATION_TABLE", "minikit_percentage"),
        ("True Survivor in levels", "LEVEL_TRUE_SURVIVOR_LOCATION_TABLE", "true_survivor_percentage"),
        ("Amber Bricks", "AMBER_BRICK_LOCATION_TABLE", "amber_brick_percentage"),
        ("Characters given by levels", "STORY_UNLOCK_LOCATION_TABLE", None),
        ("Workers in peril", "PERIL_LOCATION_TABLE", "gold_brick_percentage"),
        ("Races", "RACE_LOCATION_TABLE", "gold_brick_percentage"),
        ("Photographs", "PHOTO_LOCATION_TABLE", "gold_brick_percentage"),
        ("Sick dinosaurs", "SICK_DINOSAUR_LOCATION_TABLE", "gold_brick_percentage"),
        ("Brawls", "BRAWL_LOCATION_TABLE", "gold_brick_percentage"),
        ("Quests", "QUEST_LOCATION_TABLE", "gold_brick_percentage"),
        ("Other Gold Bricks on the islands", "GOLD_BRICK_LOCATION_TABLE", "gold_brick_percentage"),
        ("Red Bricks", "RED_BRICK_LOCATION_TABLE", "red_brick_percentage"),
        ("Character and vehicle purchases", "SHOP_LOCATION_TABLE", "characters_shop_percentage"),
        ("Extra purchases", "EXTRA_LOCATION_TABLE", "extras_shop_percentage"),
        ("Bonus level completion", "BONUS_LOCATION_TABLE", None),
        ("True Survivor in bonus levels", "BONUS_TRUE_SURVIVOR_LOCATION_TABLE", "true_survivor_percentage")),
    "lego_marvel_avengers": (
        ("Story Completion", "STORY_LOCATION_TABLE", None),
        ("Minikits", "MINIKIT_LOCATION_TABLE", "minikit_percentage"),
        ("True Avenger", "TRUE_AVENGER_LOCATION_TABLE", "true_avenger_percentage"),
        ("Red Bricks", "RED_BRICK_LOCATION_TABLE", "red_brick_percentage"),
        ("Stan Lee in Peril in levels", "LEVEL_PERIL_LOCATION_TABLE", "stan_lee_percentage"),
        ("Stan Lee in Peril in the hubs", "HUB_PERIL_LOCATION_TABLE", "stan_lee_percentage"),
        ("Character and vehicle tokens", "TOKEN_LOCATION_TABLE", "token_percentage"),
        ("Characters given by the game", "GIVEN_LOCATION_TABLE", None),
        ("Gold Bricks in the hubs", "GOLD_BRICK_LOCATION_TABLE", "hub_percentage"),
        ("Quests", "QUEST_LOCATION_TABLE", "hub_percentage"),
        ("Character and vehicle purchases", "SHOP_LOCATION_TABLE", "characters_shop_percentage"),
        ("Extra purchases", "EXTRA_LOCATION_TABLE", "extras_shop_percentage"),
        ("DLC levels", "DLC_LOCATION_TABLE", None)),
}


class Option:
    """Stands in for Archipelago's option classes."""
    default = 0

    def __init__(self, value: int) -> None:
        self.value = value

    def __bool__(self) -> bool:
        return bool(self.value)


class Toggle(Option):
    pass


class DefaultOnToggle(Toggle):
    default = 1


class Region:
    def __init__(self, *_args) -> None:
        self.locations: set[str] = set()

    def add_locations(self, table, _type) -> None:
        self.locations |= set(table)

    def connect(self, *_args) -> None:
        pass


def load_world(folder: str):
    """The world's module and its World class."""
    blank = {name: type(name, (), {}) for name in ("Item", "Location", "World", "PerGameCommonOptions")}
    blank |= {name: type(name, (Option,), {}) for name in ("Choice", "Range")}
    blank["ItemClassification"] = types.SimpleNamespace(progression=1, useful=2, filler=0)
    stand_ins = {
        "BaseClasses": {**blank, "Region": Region}, "worlds": {"__path__": [str(ROOT / "worlds")]},
        "worlds.AutoWorld": blank, "Options": {**blank, "Toggle": Toggle, "DefaultOnToggle": DefaultOnToggle}}
    for name, contents in stand_ins.items():
        module = types.ModuleType(name)
        vars(module).update(contents)
        sys.modules[name] = module
    module = importlib.import_module(f"worlds.{folder}")
    [world] = [value for value in vars(module).values() if isinstance(value, type) and issubclass(value, blank["World"])
               and value is not blank["World"]]
    return module, world


def option_classes(world) -> dict[str, type]:
    """The world's own options, by the name used in a player's YAML file."""
    options = {}
    module = sys.modules[world.options_dataclass.__module__]
    for name, kind in world.options_dataclass.__annotations__.items():
        options[name] = getattr(module, kind) if isinstance(kind, str) else kind
    return options


def checks_with(world, options: dict[str, type], **changes: int) -> set[str]:
    """The checks a seed gets with these options, and the defaults for the rest."""
    instance = object.__new__(world)
    instance.player = 1
    instance.options = types.SimpleNamespace(
        **{name: kind(changes.get(name, kind.default)) for name, kind in options.items()})
    instance.multiworld = types.SimpleNamespace(regions=[])
    instance.create_regions()
    return set().union(*(region.locations for region in instance.multiworld.regions))


def option_name(name: str, kind: type) -> str:
    return f"{kind.display_name} (`{name}`)"


def choice_name(goal: str) -> str:
    return "DLC" if goal == "dlc" else goal.replace("_", " ").title()


def compact(names: list[str]) -> list[str]:
    """Joins names that only differ in a number that counts up."""
    result, index = [], 0
    while index < len(names):
        match = re.fullmatch(r"(.* )(\d+)", names[index])
        end = index + 1
        while match and end < len(names) and names[end] == f"{match[1]}{int(match[2]) + end - index}":
            end += 1
        if end - index > 2:
            result.append(f"{names[index]} to {int(match[2]) + end - index - 1}")
        else:
            result += names[index:end]
        index = end
    return result


def document(folder: str, rows: tuple) -> tuple[str, str]:
    """Writes the game's list. Returns its line and its section for CHECKS.md."""
    module, world = load_world(folder)
    options = option_classes(world)
    everything = set(world.location_name_to_id)
    default = checks_with(world, options)
    toggles = {name: kind for name, kind in options.items() if issubclass(kind, Toggle)}
    goals = {name.removeprefix("option_"): value for name, value in vars(options["goal"]).items()
             if name.startswith("option_")}

    removed_by, added_by, item_options = {}, {}, []
    for name, kind in toggles.items():
        changed = checks_with(world, options, **{name: 1 - kind.default})
        label = option_name(name, kind)
        if default - changed:
            removed_by[label] = default - changed
        if changed - default:
            added_by[f"turn on {label}"] = changed - default
        if changed == default:
            item_options.append((label, kind))
    for goal, value in goals.items():
        changed = checks_with(world, options, goal=value)
        assert default <= changed, goal
        if changed - default:
            added_by[f"choose the {choice_name(goal)} goal"] = changed - default

    seen: set[str] = set()
    percentage_sizes: dict[str, int] = {}
    table = ["| Check | Number | Can settings add or remove it? | Percentages goal |", "|---|---|---|---|"]
    lists = []
    for title, source, percentage in rows:
        attribute, _, pattern = source.partition("/")
        names = [name for name in getattr(module, attribute) if re.search(pattern, name)]
        group = set(names)
        assert names and not group & seen and group <= everything, (folder, title)
        seen |= group
        answers = []
        for label, removed in removed_by.items():
            if part := group & removed:
                amount = "" if part == group else f"{len(part)} of them: "
                answers.append(f"**Yes**, {amount}turn off {label}")
        adding = [label for label, added in added_by.items() if group & added]
        if adding:
            assert not group & default
            answers.append(f"**Yes**, off by default: {' or '.join(adding)}")
        answer = "; ".join(answers) or "No, always there"
        slider = "Not counted"
        if percentage:
            slider = option_name(percentage, options[percentage])
            percentage_sizes[percentage] = percentage_sizes.get(percentage, 0) + len(names)
        table.append(f"| {title} | {len(names)} | {answer} | {slider} |")
        lists += [f"## {title} ({len(names)})", "", f"Can settings add or remove it? {answer}.", "",
                  *(f"- {name}" for name in compact(names)), ""]
    assert seen == everything, (folder, sorted(everything - seen)[:5])
    # Each slider's own description gives the size of its group.
    for name, kind in options.items():
        if name.endswith("_percentage"):
            assert f"the {percentage_sizes[name]} " in " ".join(kind.__doc__.split()), (folder, name)

    game = world.game
    extra = f", plus {len(everything - default)} that are off by default" if everything - default else ""
    smallest = checks_with(world, options, **{name: 0 for name in toggles})
    goal_names = ", ".join(choice_name(goal) for goal in goals)
    path = f"checks/{folder}.md"
    section = [f"## {game}", "", f"{len(default)} checks with default settings{extra}. "
               f"With every optional kind turned off, {len(smallest)} are left. [Every check by name]({path}).", "", *table, "",
               f"Goals: {goal_names}.", ""]
    section += ["These settings change items, not checks: " + ", ".join(label for label, _kind in item_options) + ".", ""]
    (DOCS / path).write_text("\n".join([
        f"# {game}: every check", "",
        "Generated by `tools/generate_check_lists.py`; do not edit by hand. [CHECKS.md](../CHECKS.md) explains the settings.", "",
        f"{len(default)} checks with default settings{extra}.", "", *table, "", *lists]), encoding="utf-8", newline="\n")
    return f"| [{game}]({path}) | {len(default)} | {len(everything)} | {len(smallest)} |", "\n".join(section)


def main() -> None:
    (DOCS / "checks").mkdir(parents=True, exist_ok=True)
    results = [document(folder, rows) for folder, rows in GAMES.items()]
    assert {path.parent.name for path in (ROOT / "worlds").glob("*/__init__.py")} == set(GAMES)
    text = f"""# Every check in every game

Generated by `tools/generate_check_lists.py`; do not edit by hand. The numbers come from the worlds themselves.

| Game | Checks by default | With everything turned on | With every optional kind turned off |
|---|---|---|---|
{chr(10).join(result[0] for result in results)}

## What settings can and can't do

- **Add or remove a kind of check.** Only the settings named in the tables below do this. They work on a whole kind, not on
  single checks. Everything else is always there.
- **Change what your goal needs.** The goal never removes checks. A check your goal doesn't need still holds an item, which may be
  one that another player is waiting for.
  - *All Checks* needs every check in your seed, except the DLC of Batman 3 and Marvel's Avengers.
  - *Story Levels* (*Story Chapters* in The Complete Saga) needs only story levels.
  - *Percentages* needs a share of the kinds with a slider in the last column. At 0, that kind isn't needed. Kinds marked
    "Not counted" are never needed. Sliders do nothing with other goals.
  - *DLC* (Batman 3 and Marvel's Avengers only) needs every check in the six DLC levels.
- **Change the items.** Open Levels, Bundle Mode Unlocks and Randomize Extras change what you receive, not what you check.
  Buying an Extra stays a check either way.
- **Keep useful items away from single checks.** Archipelago's own `exclude_locations` setting works in every game. An
  excluded check stays in the game, and your goal may still need it, but it only holds filler. Use the exact names from the
  lists. Too many of them can stop a seed from generating.

Settings go in your player YAML file, under the game's name, with the names shown `like_this`:

```yaml
"LEGO Batman 3: Beyond Gotham":
  goal: percentages
  minikit_percentage: 50
  include_dlc: false
  exclude_locations:
    - Oa - Race 1
```

{chr(10).join(result[1] for result in results)}"""
    (DOCS / "CHECKS.md").write_text(text.rstrip() + "\n", encoding="utf-8", newline="\n")
    print("\n".join(result[0] for result in results))


if __name__ == "__main__":
    main()
