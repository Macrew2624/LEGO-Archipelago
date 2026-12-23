using System.Text.Json;

namespace LegoIndianaJones2;

/// <summary>The player options the LEGO Indiana Jones 2 world sends in slot_data.</summary>
internal sealed record SlotOptions(
    int LogicVersion,
    string Goal,
    int LevelsPercentage,
    int TrueAdventurerPercentage,
    int CharactersShopPercentage,
    int ExtrasShopPercentage,
    bool OpenLevels,
    bool RandomizeExtras,
    bool BonusLevels,
    bool LevelCreator,
    IReadOnlyList<int> StartingLevels)
{
    public const string AllChecksGoal = "all_checks";
    public const string StoryLevelsGoal = "story_levels";
    public const string PercentagesGoal = "percentages";

    public static SlotOptions Default { get; } =
        new(0, AllChecksGoal, 100, 100, 100, 100, false, false, true, true, Array.Empty<int>());

    // OpenLevels and StartingLevels need no client handling: the server sends those Level Unlocks as
    // starting items, which arrive like any received item. They are read so the log shows every option.

    public static SlotOptions FromSlotData(JsonElement? slotData)
    {
        if (slotData is not { ValueKind: JsonValueKind.Object } data) return Default;
        var startingLevels = new List<int>();
        if (data.TryGetProperty("starting_levels", out var levels) && levels.ValueKind == JsonValueKind.Array)
            foreach (var level in levels.EnumerateArray())
                if (level.TryGetInt32(out var index)) startingLevels.Add(index);
        return new SlotOptions(
            data.TryGetProperty("logic_version", out var version) && version.TryGetInt32(out var v) ? v : 0,
            data.TryGetProperty("goal", out var goal) && goal.ValueKind == JsonValueKind.String
                ? goal.GetString() ?? AllChecksGoal : AllChecksGoal,
            ReadPercentage(data, "levels_percentage"),
            ReadPercentage(data, "true_adventurer_percentage"),
            ReadPercentage(data, "characters_shop_percentage"),
            ReadPercentage(data, "extras_shop_percentage"),
            ReadFlag(data, "open_levels"),
            ReadFlag(data, "randomize_extras"),
            // These two only remove checks, so a seed that doesn't send them has the checks.
            !data.TryGetProperty("bonus_levels", out var bonus) || bonus.ValueKind != JsonValueKind.False,
            !data.TryGetProperty("level_creator", out var creator) || creator.ValueKind != JsonValueKind.False,
            startingLevels);
    }

    public override string ToString() =>
        $"goal={Goal}, levels={LevelsPercentage}%, true_adventurer={TrueAdventurerPercentage}%, " +
        $"characters_shop={CharactersShopPercentage}%, extras_shop={ExtrasShopPercentage}%, " +
        $"open_levels={OpenLevels}, " +
        $"randomize_extras={RandomizeExtras}, bonus_levels={BonusLevels}, level_creator={LevelCreator}, " +
        $"starting_levels=[{string.Join(",", StartingLevels)}], logic_version={LogicVersion}";

    private static bool ReadFlag(JsonElement data, string name) =>
        data.TryGetProperty(name, out var value) && value.ValueKind == JsonValueKind.True;

    private static int ReadPercentage(JsonElement data, string name) =>
        data.TryGetProperty(name, out var value) && value.TryGetInt32(out var percentage)
            ? Math.Clamp(percentage, 0, 100) : 100;
}
