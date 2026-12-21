using System.Text.Json;

namespace LegoStarWarsTCS;

/// <summary>
/// The player options the world sends in slot_data. Seeds made before these options existed send
/// none of the keys, so every default matches the behavior those seeds were generated with.
/// </summary>
internal sealed record SlotOptions(
    string Goal,
    int MinikitPercentage,
    int ChallengePercentage,
    int CharactersShopPercentage,
    int ExtrasShopPercentage,
    bool BundleModeUnlocks,
    bool RandomizeExtras,
    bool OpenLevels)
{
    public const string AllChecksGoal = "all_checks";
    public const string StoryChaptersGoal = "story_chapters";
    public const string PercentagesGoal = "percentages";

    public static SlotOptions Default { get; } = new(AllChecksGoal, 100, 100, 100, 100, false, false, false);

    // OpenLevels needs no client handling: the server sends every chapter and mode unlock as a starting
    // item, which arrives and is applied like any received item. It is read so the client knows all options.

    public static SlotOptions FromSlotData(JsonElement? slotData)
    {
        if (slotData is not { ValueKind: JsonValueKind.Object } data) return Default;
        return new SlotOptions(
            data.TryGetProperty("goal", out var goal) && goal.ValueKind == JsonValueKind.String
                ? goal.GetString() ?? AllChecksGoal : AllChecksGoal,
            ReadPercentage(data, "minikit_percentage"),
            ReadPercentage(data, "challenge_percentage"),
            ReadPercentage(data, "characters_shop_percentage"),
            ReadPercentage(data, "extras_shop_percentage"),
            ReadFlag(data, "bundle_mode_unlocks"),
            ReadFlag(data, "randomize_extras"),
            ReadFlag(data, "open_levels"));
    }

    private static bool ReadFlag(JsonElement data, string name) =>
        data.TryGetProperty(name, out var value) && value.ValueKind == JsonValueKind.True;

    private static int ReadPercentage(JsonElement data, string name) =>
        data.TryGetProperty(name, out var value) && value.TryGetInt32(out var percentage)
            ? Math.Clamp(percentage, 0, 100) : 100;
}
