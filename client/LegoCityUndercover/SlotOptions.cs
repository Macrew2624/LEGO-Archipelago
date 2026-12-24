using System.Text.Json;

namespace LegoCityUndercover;

/// <summary>The player options LEGO City Undercover world sends in slot_data.</summary>
internal sealed record SlotOptions(
    int LogicVersion,
    string Goal,
    int ShieldPiecePercentage,
    int CityHeroPercentage,
    int RedBrickPercentage,
    int CityPercentage,
    int CharactersShopPercentage,
    int ExtrasShopPercentage,
    bool CharacterTokens,
    bool OpenLevels,
    bool OpenDisguises,
    bool RandomizeExtras,
    IReadOnlyList<int> StartingLevels)
{
    public const string AllChecksGoal = "all_checks";
    public const string StoryLevelsGoal = "story_levels";
    public const string PercentagesGoal = "percentages";

    public static SlotOptions Default { get; } =
        new(0, AllChecksGoal, 100, 100, 100, 100, 100, 100, true, false, false, false, Array.Empty<int>());

    // OpenLevels, OpenDisguises and StartingLevels need no client handling: the server sends those unlocks as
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
            ReadPercentage(data, "shield_piece_percentage"),
            ReadPercentage(data, "city_hero_percentage"),
            ReadPercentage(data, "red_brick_percentage"),
            ReadPercentage(data, "city_percentage"),
            ReadPercentage(data, "characters_shop_percentage"),
            ReadPercentage(data, "extras_shop_percentage"),
            // A seed without the option has the tokens.
            !data.TryGetProperty("character_tokens", out var tokens) || tokens.ValueKind != JsonValueKind.False,
            ReadFlag(data, "open_levels"),
            ReadFlag(data, "open_disguises"),
            ReadFlag(data, "randomize_extras"),
            startingLevels);
    }

    public override string ToString() =>
        $"goal={Goal}, shield_pieces={ShieldPiecePercentage}%, city_hero={CityHeroPercentage}%, red_bricks={RedBrickPercentage}%, " +
        $"city={CityPercentage}%, characters_shop={CharactersShopPercentage}%, extras_shop={ExtrasShopPercentage}%, " +
        $"character_tokens={CharacterTokens}, open_levels={OpenLevels}, open_disguises={OpenDisguises}, randomize_extras={RandomizeExtras}, " +
        $"starting_levels=[{string.Join(",", StartingLevels)}], logic_version={LogicVersion}";

    private static bool ReadFlag(JsonElement data, string name) =>
        data.TryGetProperty(name, out var value) && value.ValueKind == JsonValueKind.True;

    private static int ReadPercentage(JsonElement data, string name) =>
        data.TryGetProperty(name, out var value) && value.TryGetInt32(out var percentage)
            ? Math.Clamp(percentage, 0, 100) : 100;
}
