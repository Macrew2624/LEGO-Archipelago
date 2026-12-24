using System.Text.Json;

namespace LegoMarvel;

/// <summary>The player options the LEGO Marvel Super Heroes world sends in slot_data.</summary>
internal sealed record SlotOptions(
    int LogicVersion,
    string Goal,
    int MinikitPercentage,
    int TrueBelieverPercentage,
    int StanLeePercentage,
    int RedBrickPercentage,
    int GoldBrickPercentage,
    int QuestPercentage,
    int RacePercentage,
    int CharactersShopPercentage,
    int ExtrasShopPercentage,
    bool OpenLevels,
    bool BonusLevels,
    bool RandomizeExtras,
    IReadOnlyList<int> StartingLevels)
{
    public const string AllChecksGoal = "all_checks";
    public const string StoryLevelsGoal = "story_levels";
    public const string PercentagesGoal = "percentages";

    public static SlotOptions Default { get; } =
        new(0, AllChecksGoal, 100, 100, 100, 100, 100, 100, 100, 100, 100, false, true, false, Array.Empty<int>());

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
            ReadPercentage(data, "minikit_percentage"),
            ReadPercentage(data, "true_believer_percentage"),
            ReadPercentage(data, "stan_lee_percentage"),
            ReadPercentage(data, "red_brick_percentage"),
            ReadPercentage(data, "gold_brick_percentage"),
            ReadPercentage(data, "quest_percentage"),
            ReadPercentage(data, "race_percentage"),
            ReadPercentage(data, "characters_shop_percentage"),
            ReadPercentage(data, "extras_shop_percentage"),
            ReadFlag(data, "open_levels"),
            // This option only removes a check, so a missing key means on.
            !data.TryGetProperty("bonus_levels", out var bonus) || bonus.ValueKind != JsonValueKind.False,
            ReadFlag(data, "randomize_extras"),
            startingLevels);
    }

    public override string ToString() =>
        $"goal={Goal}, minikit={MinikitPercentage}%, true_believer={TrueBelieverPercentage}%, stan_lee={StanLeePercentage}%, " +
        $"red_brick={RedBrickPercentage}%, gold_brick={GoldBrickPercentage}%, quest={QuestPercentage}%, race={RacePercentage}%, " +
        $"characters_shop={CharactersShopPercentage}%, extras_shop={ExtrasShopPercentage}%, " +
        $"open_levels={OpenLevels}, bonus_levels={BonusLevels}, randomize_extras={RandomizeExtras}, " +
        $"starting_levels=[{string.Join(",", StartingLevels)}], logic_version={LogicVersion}";

    private static bool ReadFlag(JsonElement data, string name) =>
        data.TryGetProperty(name, out var value) && value.ValueKind == JsonValueKind.True;

    private static int ReadPercentage(JsonElement data, string name) =>
        data.TryGetProperty(name, out var value) && value.TryGetInt32(out var percentage)
            ? Math.Clamp(percentage, 0, 100) : 100;
}
