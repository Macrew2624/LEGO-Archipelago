namespace LegoStarWarsTCS;

/// <summary>
/// Interprets the game's status flags while a level-completion tally is shown.
/// The caller must also confirm the current level and Challenge mode state.
/// </summary>
internal static class FreePlayCompletionState
{
    // Mirrored from the reference PC client. These flags describe the status tally screen.
    internal const uint CharacterSwapEnabled = 0x40;
    internal const uint StoryMode = 0x08;
    internal const uint CharacterOrMinikitBonus = 0x100;
    internal const uint Superstory = 0x400;
    internal const uint SaveAndQuit = 0x800;

    private const uint RequiredFlags = CharacterSwapEnabled;
    private const uint DisallowedFlags = StoryMode | CharacterOrMinikitBonus | Superstory | SaveAndQuit;

    /// <summary>
    /// Returns true when the status screen flags indicate a Free Play completion tally.
    /// Challenge mode is not distinguishable from these flags and must be checked separately.
    /// </summary>
    internal static bool IsFreePlayCompletionTally(uint statusFlags, bool isChallengeMode)
    {
        return (statusFlags & RequiredFlags) != 0 &&
               (statusFlags & DisallowedFlags) == 0 &&
               !isChallengeMode;
    }
}
