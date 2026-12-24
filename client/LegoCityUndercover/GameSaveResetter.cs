using System.Diagnostics;
using System.Runtime.InteropServices;

namespace LegoCityUndercover;

/// <summary>The storage the game keeps its saves in. Tests put a made-up one behind it.</summary>
internal interface ISaveStorage
{
    IReadOnlyList<(string Name, int Size)> List();
    byte[] Read(string name, int size);
    bool Delete(string name);
}

/// <summary>
/// Sets the game's saves aside for a fresh randomizer session. This game saves through Steam's
/// Remote Storage. Moving those files on disk would not work: Steam keeps its own list and would bring them back.
/// </summary>
internal static class GameSaveResetter
{
    // SavedGames/Slot1 and up. Each holds a game and the settings that go with it.
    private const string SlotPrefix = "SavedGames/Slot";

    private static string BackupRoot => Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "LEGO-Archipelago", "undercover-save-backups");

    /// <summary>Copies every save slot to a new folder, checks the copies, and only then removes the originals.</summary>
    internal static (int BackedUp, string? BackupDirectory) BackUpAndRemoveAllSlots(ISaveStorage storage, string? backupRoot = null)
    {
        var saves = storage.List()
            .Where(file => file.Name.Replace('\\', '/').StartsWith(SlotPrefix, StringComparison.OrdinalIgnoreCase)).ToArray();
        if (saves.Length == 0) return (0, null);

        var backupDirectory = Path.GetFullPath(Path.Combine(backupRoot ?? BackupRoot, $"{DateTime.UtcNow:yyyyMMdd-HHmmss-fffffff}"));
        foreach (var (name, size) in saves)
        {
            var target = Path.GetFullPath(Path.Combine(backupDirectory, name));
            if (!target.StartsWith(backupDirectory + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase))
                throw new InvalidOperationException($"Unexpected save file name '{name}'; no saves were removed.");
            var data = storage.Read(name, size);
            Directory.CreateDirectory(Path.GetDirectoryName(target)!);
            using (var file = new FileStream(target, FileMode.CreateNew))
            {
                file.Write(data);
                file.Flush(flushToDisk: true);
            }
            if (data.Length != size || !File.ReadAllBytes(target).AsSpan().SequenceEqual(data))
                throw new IOException($"Could not back up '{name}'; no saves were removed.");
        }
        foreach (var (name, _) in saves)
            if (!storage.Delete(name))
                throw new IOException($"Steam did not remove '{name}'. Copies of all saves are in {backupDirectory}.");
        return (saves.Length, backupDirectory);
    }
}

/// <summary>
/// Steam's Remote Storage, reached the way the game does it: through its import of SteamRemoteStorage and interface version
/// 012. The game's own calls gave the positions of the functions.
/// </summary>
internal sealed class SteamStorage : ISaveStorage
{
    // Holds the address of steam_api64.dll's SteamRemoteStorage.
    private const int SteamRemoteStorageImport = 0xC037C8;  // From where the executable is loaded.
    private const int FileRead = 1, FileDelete = 3, GetFileCount = 15, GetFileNameAndSize = 16;

    private readonly IntPtr _storage;

    private SteamStorage(IntPtr storage) => _storage = storage;

    /// <summary>Waits until the game has started Steam. Only call this in the inspected executable.</summary>
    internal static async Task<SteamStorage> WaitAsync(TimeSpan timeout, CancellationToken cancellationToken)
    {
        for (var waited = TimeSpan.Zero; waited < timeout; waited += TimeSpan.FromSeconds(1))
        {
            if (TryOpen() is { } storage) return storage;
            await Task.Delay(TimeSpan.FromSeconds(1), cancellationToken);
        }
        throw new TimeoutException("Steam's save storage did not become available, so the existing saves could not be set aside.");
    }

    private static unsafe SteamStorage? TryOpen()
    {
        var function = Marshal.ReadIntPtr(Process.GetCurrentProcess().MainModule!.BaseAddress + SteamRemoteStorageImport);
        if (function == IntPtr.Zero) return null;
        var storage = ((delegate* unmanaged[Cdecl]<IntPtr>)function)();
        return storage == IntPtr.Zero ? null : new SteamStorage(storage);
    }

    private IntPtr Function(int index) => Marshal.ReadIntPtr(Marshal.ReadIntPtr(_storage), index * IntPtr.Size);

    public unsafe IReadOnlyList<(string Name, int Size)> List()
    {
        var count = ((delegate* unmanaged[Thiscall]<IntPtr, int>)Function(GetFileCount))(_storage);
        var files = new List<(string, int)>();
        for (var index = 0; index < count; index++)
        {
            int size;
            var name = ((delegate* unmanaged[Thiscall]<IntPtr, int, int*, IntPtr>)Function(GetFileNameAndSize))(_storage, index, &size);
            if (Marshal.PtrToStringUTF8(name) is { Length: > 0 } text) files.Add((text, size));
        }
        return files;
    }

    public unsafe byte[] Read(string name, int size)
    {
        if (size == 0) return Array.Empty<byte>();
        var data = new byte[size];
        var text = Marshal.StringToCoTaskMemUTF8(name);
        try
        {
            int read;
            fixed (byte* buffer = data)
                read = ((delegate* unmanaged[Thiscall]<IntPtr, IntPtr, byte*, int, int>)Function(FileRead))(_storage, text, buffer, size);
            if (read != size) throw new IOException($"Steam returned {read} of {size} bytes of '{name}'; no saves were removed.");
        }
        finally { Marshal.FreeCoTaskMem(text); }
        return data;
    }

    public unsafe bool Delete(string name)
    {
        var text = Marshal.StringToCoTaskMemUTF8(name);
        try { return ((delegate* unmanaged[Thiscall]<IntPtr, IntPtr, byte>)Function(FileDelete))(_storage, text) != 0; }
        finally { Marshal.FreeCoTaskMem(text); }
    }
}
