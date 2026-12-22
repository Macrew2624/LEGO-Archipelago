"""Writes client/LegoBatman/GameData.cs from the LEGO Batman world's item and location tables.

Usage: python tools/generate_batman_client_data.py

The world (worlds/lego_batman/names.py) is the only source of names and ids; the client gets a generated
copy, so the two cannot drift apart. Rerun this after any change to names.py or the *_data.py modules.
"""

import importlib.util
import pathlib
import sys
import types

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORLD = ROOT / "worlds" / "lego_batman"
OUTPUT = ROOT / "client" / "LegoBatman" / "GameData.cs"


def load_names(world: pathlib.Path = WORLD):
    """Imports names.py as part of a stand-in package, so the world's Archipelago-only __init__ never runs."""
    package = types.ModuleType(f"{world.name}_world")
    package.__path__ = [str(world)]
    sys.modules[package.__name__] = package
    spec = importlib.util.spec_from_file_location(f"{package.__name__}.names", world / "names.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def cs_string(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def cs_long_array(values) -> str:
    return "{ " + ", ".join(f"{value}L" for value in values) + " }"


def main() -> None:
    n = load_names()
    base = n.BASE_ID
    item_rows = []
    for name, item_id in n.FILLER_ITEMS.items():
        item_rows.append((item_id, "Studs", {"Silver Stud": 10, "Gold Stud": 100, "Blue Stud": 1000,
                                             "Purple Stud": 10000}[name], name))
    for index, name in enumerate(n.LEVEL_UNLOCK_NAMES):
        item_rows.append((n.LEVEL_UNLOCK_ITEM_TABLE[name], "LevelUnlock", index, name))
    for index, name in enumerate(n.FREE_PLAY_UNLOCK_NAMES):
        item_rows.append((n.FREE_PLAY_UNLOCK_ITEM_TABLE[name], "FreePlayUnlock", index, name))
    for index, name in enumerate(n.SUIT_NAMES):
        item_rows.append((n.SUIT_ITEM_TABLE[name], "Suit", index, name))
    for entry in n.RANDOMIZED:
        name = n.unlock_item_name(entry)
        item_rows.append((n.CHARACTER_ITEM_TABLE[name], "Vehicle" if entry[3] else "Character", entry[1], name))

    loc = n.ALL_LOCATION_TABLE
    extra_index = {extra_id: table_index for _name, extra_id, table_index, _area in n.RED_BRICK_EXTRAS}
    # Citizen bits count only the levels with a citizen, in GAME.TXT supercounter order (which is level order).
    citizen_levels = [index for index, level in enumerate(n.LEVELS) if level[8]]
    # The game sells Extras from two lists, each numbered in the exe's Extras table order (level order). Hero
    # levels' Extras fill one, saved 16 bytes after the other. The villain levels' come after five Extras
    # that need no Red Brick (SHOP_EXTRAS, bits 0-4).
    extra_bits, hero_count, villain_count = [], 0, 0
    for level in n.LEVELS:
        if level[0] == "hero":
            extra_bits.append(16 * 8 + hero_count)
            hero_count += 1
        else:
            extra_bits.append(len(n.SHOP_EXTRAS) + villain_count)
            villain_count += 1
    extra_by_id = {extra_id: name for name, extra_id, _table_index, _area in n.RED_BRICK_EXTRAS}
    extra_item_bits = {extra_by_id[level[7]]: bit for level, bit in zip(n.LEVELS, extra_bits)}
    extra_item_bits.update({extra[0]: bit for bit, extra in enumerate(n.SHOP_EXTRAS)})
    item_rows += [(n.EXTRA_ITEM_TABLE[f"Extra: {name}"], "Extra", bit, f"Extra: {name}") for name, bit in extra_item_bits.items()]
    assert len(item_rows) == len(n.ITEM_NAME_TO_ID)
    level_rows = []
    for index, label in enumerate(n.LEVEL_LABELS):
        level = n.LEVELS[index]
        level_rows.append((level[5], loc[f"{label} - Story Completion"], loc[f"{label} - Minikit 1"],
                           loc[f"{label} - True Hero"], loc[f"{label} - Red Brick"],
                           loc.get(f"{label} - Citizen in Peril", 0),
                           loc[f"Purchase {next(e[0] for e in n.RED_BRICK_EXTRAS if e[1] == level[7])}"],
                           extra_index[level[7]],
                           citizen_levels.index(index) if index in citizen_levels else -1, extra_bits[index]))
    # Shop bits follow the order of the sale entries sorted by COLLECTION.TXT index.
    shop_entries = sorted(n.SHOP_ENTRIES, key=lambda entry: entry[7])
    story_unlock_rows = [
        (loc[f"Level Completion - Unlock {entry[2]}"],
         [loc[f"{n.LEVEL_LABELS[index]} - Story Completion"] for index in n.STORY_UNLOCK_LEVELS[entry[0]]])
        for entry in n.STORY_UNLOCK_ENTRIES]
    story_unlock_rows += [(loc[name], [loc[f"{n.LEVEL_LABELS[index]} - Story Completion"]])
                          for name, index in n.SUIT_UNLOCK_LEVELS.items()]
    bonus_rows = [(area, loc[f"Bonus Level - {name} Completion"]) for name, _file, area in n.BONUS_LEVELS]
    randomized_save_indices = sorted(entry[1] for entry in n.RANDOMIZED)
    minikits = [location_id for name, location_id in n.COLLECTIBLE_LOCATION_TABLE.items() if " - Minikit " in name]
    true_heroes = [location_id for name, location_id in n.COLLECTIBLE_LOCATION_TABLE.items() if name.endswith(" - True Hero")]
    lines = [
        "// <auto-generated>",
        "// Written by tools/generate_batman_client_data.py from worlds/lego_batman/names.py. Do not edit by hand.",
        "// </auto-generated>",
        "namespace LegoBatman;",
        "",
        "internal enum ItemKind { Studs, LevelUnlock, FreePlayUnlock, Suit, Character, Vehicle, Extra }",
        "",
        "/// <summary>An item: its kind and value (stud amount, level index, suit index, character save index, or an Extra's purchase bit).</summary>",
        "internal readonly record struct ItemInfo(ItemKind Kind, int Value, string Name);",
        "",
        "/// <summary>One story level: its AREAS.TXT index, the ids of its checks (0 when it has none), and the save bits",
        "/// of its citizen (-1 when it has none) and of its Extra's purchase.</summary>",
        "internal readonly record struct LevelInfo(int Area, long Story, long FirstMinikit, long TrueHero, long RedBrick,",
        "    long Citizen, long ExtraPurchase, int ExtraTableIndex, int CitizenBit, int ExtraBit);",
        "",
        "internal static class GameData",
        "{",
        f"    public const string GameName = {cs_string(n.GAME_NAME)};",
        f"    public const long BaseId = {base}L;",
        f"    public const int LogicVersion = {n.LOGIC_VERSION};",
        f"    public const int LevelCount = {len(n.LEVELS)};",
        "",
        "    public static readonly string[] LevelLabels =",
        "    {",
        *[f"        {cs_string(label)}," for label in n.LEVEL_LABELS],
        "    };",
        "",
        "    public static readonly LevelInfo[] Levels =",
        "    {",
        *[f"        new({a}, {b}L, {c}L, {d}L, {e}L, {f}L, {g}L, {h}, {i}, {j})," for a, b, c, d, e, f, g, h, i, j in level_rows],
        "    };",
        "",
        "    /// <summary>Characters shop location ids, in the order of the game's shop bought bits.</summary>",
        "    public static readonly long[] ShopLocationsByBit = "
        f"{cs_long_array(loc[f'Purchase {entry[2]}'] for entry in shop_entries)};",
        "",
        "    /// <summary>CHARS.TXT save indices of the characters and vehicles sold, in the same order.</summary>",
        "    public static readonly int[] ShopSaveIndicesByBit = { "
        + ", ".join(str(entry[1]) for entry in shop_entries) + " };",
        "",
        "    /// <summary>Purchase location ids of the Extras that need no Red Brick, in the order of their bought bits.</summary>",
        "    public static readonly long[] ShopExtraLocationsByBit = "
        f"{cs_long_array(loc[f'Purchase {entry[0]}'] for entry in n.SHOP_EXTRAS)};",
        "",
        "    /// <summary>Shop Hints that are checks, each with its bought bit.</summary>",
        "    public static readonly (int Bit, long Location)[] Hints =",
        "    {",
        *[f"        ({hint[0]}, {loc[f'Purchase Hint {hint[0] + 1}']}L)," for hint in n.HINTS],
        "    };",
        "",
        "    /// <summary>Story character, vehicle and suit unlock checks, each with the Story checks of the levels that give it.</summary>",
        "    public static readonly (long Location, long[] StoryLocations)[] StoryUnlocks =",
        "    {",
        *[f"        ({location}L, new[] {cs_long_array(stories)})," for location, stories in story_unlock_rows],
        "    };",
        "",
        "    public static readonly (int Area, long Location)[] BonusLevels =",
        "    {",
        *[f"        ({area}, {location}L)," for area, location in bonus_rows],
        "    };",
        "",
        "    /// <summary>CHARS.TXT save indices of every character and vehicle that is an item.</summary>",
        "    public static readonly int[] RandomizedSaveIndices = { " + ", ".join(map(str, randomized_save_indices)) + " };",
        f"    public const int SuitCount = {len(n.SUIT_NAMES)};",
        "",
        "    /// <summary>The purchase bits of the Extras that are items.</summary>",
        "    public static readonly int[] ExtraItemBits = { " + ", ".join(map(str, sorted(extra_item_bits.values()))) + " };",
        "",
        "    public static readonly IReadOnlyDictionary<long, ItemInfo> Items = new Dictionary<long, ItemInfo>",
        "    {",
        *[f"        [{item_id}L] = new(ItemKind.{kind}, {value}, {cs_string(name)}),"
          for item_id, kind, value, name in sorted(item_rows)],
        "    };",
        "",
        "    public static readonly IReadOnlyDictionary<long, string> LocationNames = new Dictionary<long, string>",
        "    {",
        *[f"        [{location_id}L] = {cs_string(name)},"
          for name, location_id in sorted(n.ALL_LOCATION_TABLE.items(), key=lambda pair: pair[1])],
        "    };",
        "",
        "    // Location groups the goal counts; the world counts the same groups.",
        f"    public static readonly long[] StoryLocations = {cs_long_array(n.STORY_LOCATION_TABLE.values())};",
        f"    public static readonly long[] MinikitLocations = {cs_long_array(minikits)};",
        f"    public static readonly long[] TrueHeroLocations = {cs_long_array(true_heroes)};",
        f"    public static readonly long[] ShopLocations = {cs_long_array(n.SHOP_LOCATION_TABLE.values())};",
        f"    public static readonly long[] ExtraLocations = {cs_long_array(n.EXTRA_LOCATION_TABLE.values())};",
        "}",
        "",
    ]
    OUTPUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {OUTPUT}: {len(item_rows)} items, {len(n.ALL_LOCATION_TABLE)} locations.")


if __name__ == "__main__":
    main()
