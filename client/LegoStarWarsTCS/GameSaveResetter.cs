namespace LegoStarWarsTCS;

/// <summary>Backs up and removes the six TCS save-slot files for a fresh randomizer session.</summary>
internal static class GameSaveResetter
{
    private const string SaveFileSuffix = ".LEGO Star Wars - The Complete Saga_SavedGame";

    internal static (int BackedUp, string? BackupDirectory) BackUpAndRemoveAllSlots()
    {
        var saveDirectory = Path.Combine(
            Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
            "LucasArts", "LEGO Star Wars - The Complete Saga", "SavedGames");
        if (!Directory.Exists(saveDirectory)) return (0, null);

        var existingFiles = Enumerable.Range(0, 6)
            .Select(slot => Path.Combine(saveDirectory, $"SaveGame{slot}{SaveFileSuffix}"))
            .Where(File.Exists)
            .ToArray();
        if (existingFiles.Length == 0) return (0, null);

        var backupDirectory = Path.Combine(saveDirectory,
            $"ArchipelagoBackup-{DateTime.UtcNow:yyyyMMdd-HHmmss-fffffff}");
        Directory.CreateDirectory(backupDirectory);
        foreach (var saveFile in existingFiles)
            File.Move(saveFile, Path.Combine(backupDirectory, Path.GetFileName(saveFile)));

        return (existingFiles.Length, backupDirectory);
    }
}
