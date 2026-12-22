namespace LegoHarryPotter2;

/// <summary>Sets the LEGO Harry Potter: Years 5-7 saves aside for a fresh randomizer session.</summary>
internal static class GameSaveResetter
{
    // The game's settings folder. The executable names its save folder "SavedGames".
    private static string GameFolder => Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "WB Games", "LEGO Harry Potter 2");

    /// <summary>
    /// Moves everything in SavedGames, whatever it is called, into a backup folder beside it. The game's own
    /// settings (pcconfig.txt, Mappings.dat) are outside SavedGames and stay.
    /// </summary>
    internal static (int BackedUp, string? BackupDirectory) BackUpAndRemoveAllSlots(string? gameFolder = null)
    {
        gameFolder ??= GameFolder;
        var saveDirectory = Path.Combine(gameFolder, "SavedGames");
        if (!Directory.Exists(saveDirectory)) return (0, null);
        var entries = Directory.GetFileSystemEntries(saveDirectory);
        if (entries.Length == 0) return (0, null);

        var backupDirectory = Path.Combine(gameFolder, $"ArchipelagoBackup-{DateTime.UtcNow:yyyyMMdd-HHmmss-fffffff}");
        Directory.CreateDirectory(backupDirectory);
        foreach (var entry in entries)
        {
            var target = Path.Combine(backupDirectory, Path.GetFileName(entry));
            if (Directory.Exists(entry)) Directory.Move(entry, target);
            else File.Move(entry, target);
        }
        return (entries.Length, backupDirectory);
    }
}
