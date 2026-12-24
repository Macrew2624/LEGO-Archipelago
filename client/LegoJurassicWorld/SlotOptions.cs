using System.Text.Json;

namespace LegoJurassicWorld;

/// <summary>The player options the LEGO Jurassic World world sends in slot_data.</summary>
internal sealed record SlotOptions(
    int LogicVersion,
    string Goal,
    IReadOnlyList<int> Percentages,  // In the order of GameData.PercentageGroups.
    bool OpenLevels,
    bool BonusLevels,
    bool RandomizeExtras,
    IReadOnlyList<int> StartingLevels)
{
    public const string AllChecksGoal = "all_checks";
    public const string StoryLevelsGoal = "story_levels";
    public const string PercentagesGoal = "percentages";

    public static SlotOptions Default { get; } =
        new(0, AllChecksGoal, GameData.PercentageGroups.Select(_ => 100).ToArray(), false, true, false, Array.Empty<int>());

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
            GameData.PercentageGroups.Select(group => ReadPercentage(data, group.Option)).ToArray(),
            ReadFlag(data, "open_levels"),
            // This option only removes checks, so a missing key means on.
            !data.TryGetProperty("bonus_levels", out var bonus) || bonus.ValueKind != JsonValueKind.False,
            ReadFlag(data, "randomize_extras"),
            startingLevels);
    }

    /// <summary>Whether the reported checks reach the goal.</summary>
    public bool IsGoalComplete(IReadOnlySet<long> reported, IReadOnlySet<long>? serverLocations) => Goal switch
    {
        StoryLevelsGoal => GameData.StoryLocations.All(reported.Contains),
        // Matches the world: each group needs ceil(percentage x size / 100) of its checks.
        PercentagesGoal => GameData.PercentageGroups.Zip(Percentages).All(pair =>
        {
            var locations = BonusLevels ? pair.First.Locations : pair.First.Locations.Except(GameData.BonusLocations).ToArray();
            return locations.Count(reported.Contains) >= (pair.Second * locations.Length + 99) / 100;
        }),
        _ => serverLocations is not null && serverLocations.All(reported.Contains),
    };

    public override string ToString() =>
        $"goal={Goal}, " +
        string.Join(", ", GameData.PercentageGroups.Zip(Percentages).Select(pair => $"{pair.First.Option}={pair.Second}%")) +
        $", open_levels={OpenLevels}, bonus_levels={BonusLevels}, randomize_extras={RandomizeExtras}, " +
        $"starting_levels=[{string.Join(",", StartingLevels)}], logic_version={LogicVersion}";

    private static bool ReadFlag(JsonElement data, string name) =>
        data.TryGetProperty(name, out var value) && value.ValueKind == JsonValueKind.True;

    private static int ReadPercentage(JsonElement data, string name) =>
        data.TryGetProperty(name, out var value) && value.TryGetInt32(out var percentage)
            ? Math.Clamp(percentage, 0, 100) : 100;
}
