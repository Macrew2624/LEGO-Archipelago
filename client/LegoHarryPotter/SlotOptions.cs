using System.Text.Json;

namespace LegoHarryPotter;

/// <summary>The player options the LEGO Harry Potter world sends in slot_data.</summary>
internal sealed record SlotOptions(
    int LogicVersion,
    string Goal,
    int CrestPercentage,
    int TrueWizardPercentage,
    int CharactersShopPercentage,
    int ExtrasShopPercentage,
    bool OpenLevels,
    bool BonusLevels,
    bool CharacterTokens,
    bool RandomizeExtras,
    IReadOnlyList<int> StartingLevels)
{
    public const string AllChecksGoal = "all_checks";
    public const string StoryLevelsGoal = "story_levels";
    public const string PercentagesGoal = "percentages";

    public static SlotOptions Default { get; } =
        new(0, AllChecksGoal, 100, 100, 100, 100, false, true, true, false, Array.Empty<int>());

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
            ReadPercentage(data, "crest_percentage"),
            ReadPercentage(data, "true_wizard_percentage"),
            ReadPercentage(data, "characters_shop_percentage"),
            ReadPercentage(data, "extras_shop_percentage"),
            ReadFlag(data, "open_levels"),
            !data.TryGetProperty("bonus_levels", out var bonus) || bonus.ValueKind != JsonValueKind.False,
            // Seeds from before this option have the token checks.
            !data.TryGetProperty("character_tokens", out var tokens) || tokens.ValueKind != JsonValueKind.False,
            // Seeds from before this option do not send it, and have no Extra items.
            ReadFlag(data, "randomize_extras"),
            startingLevels);
    }

    public override string ToString() =>
        $"goal={Goal}, crests={CrestPercentage}%, true_wizard={TrueWizardPercentage}%, " +
        $"characters_shop={CharactersShopPercentage}%, extras_shop={ExtrasShopPercentage}%, " +
        $"open_levels={OpenLevels}, bonus_levels={BonusLevels}, character_tokens={CharacterTokens}, " +
        $"randomize_extras={RandomizeExtras}, " +
        $"starting_levels=[{string.Join(",", StartingLevels)}], logic_version={LogicVersion}";

    private static bool ReadFlag(JsonElement data, string name) =>
        data.TryGetProperty(name, out var value) && value.ValueKind == JsonValueKind.True;

    private static int ReadPercentage(JsonElement data, string name) =>
        data.TryGetProperty(name, out var value) && value.TryGetInt32(out var percentage)
            ? Math.Clamp(percentage, 0, 100) : 100;
}
