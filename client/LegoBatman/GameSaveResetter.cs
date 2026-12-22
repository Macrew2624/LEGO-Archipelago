namespace LegoBatman;

/// <summary>Backs up and removes the LEGO Batman save-slot files for a fresh randomizer session.</summary>
internal static class GameSaveResetter
{
    internal static (int BackedUp, string? BackupDirectory) BackUpAndRemoveAllSlots()
    {
        var saveDirectory = Path.Combine(
            Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
            "Warner Bros. Interactive Entertainment", "LEGO Batman", "Saved Games");
        if (!Directory.Exists(saveDirectory)) return (0, null);

        var existingFiles = Directory.GetFiles(saveDirectory, "SaveGame*.LEGO Batman_SavedGame");
        if (existingFiles.Length == 0) return (0, null);

        var backupDirectory = Path.Combine(saveDirectory, $"ArchipelagoBackup-{DateTime.UtcNow:yyyyMMdd-HHmmss-fffffff}");
        Directory.CreateDirectory(backupDirectory);
        foreach (var saveFile in existingFiles)
            File.Move(saveFile, Path.Combine(backupDirectory, Path.GetFileName(saveFile)));
        return (existingFiles.Length, backupDirectory);
    }
}
