using System.ComponentModel;
using System.Diagnostics;
using System.Runtime.InteropServices;
using Reloaded.Mod.Interfaces;

namespace LegoIndianaJones;

/// <summary>What the game should reflect from the items received so far (see CheckStore).</summary>
internal sealed record ReceivedState(
    IReadOnlySet<int> Levels,
    IReadOnlySet<int> FreePlayLevels,
    IReadOnlySet<int> CharacterSaveIndices,
    IReadOnlySet<long> CheckedLocations,
    bool BundleModeUnlocks,
    long PendingStuds);

/// <summary>
/// Reads and writes the game's live copy of its save data (layout in HANDOFF-LEGO-INDIANA-JONES.md, "Save layout").
/// Each poll first reports any new checks, then makes the game match the received items: level and Free Play
/// access and characters. Found checks are read before they are hidden again, so nothing is missed.
/// </summary>
internal static class GameState
{
    private const int ImageBase = 0x00400000;
    // The save data's live copy never moves. Save offset 0 would be here.
    private const int SaveBlock = ImageBase + 0x5A3660;

    // Save offsets.
    private const int LevelRecords = 0x9854;
    private const int LevelRecordSize = 16;
    private const int ShopBoughtBits = 0x9D28;
    private const int ExtraBoughtBits = 0x9D38;
    private const int Studs = 0x9D60;
    private const int CharacterStates = 0x9E4C;
    private const int StarWarsBits = 0x9FA4;
    private const int AllStarWarsFound = 0x9FA6;
    private const int SaveEnd = 0x9FA8;
    private const byte CharacterUnlocked = 3;

    // Level record fields. True Adventurer has two bytes; the game counts it when either is set.
    private const int TrueAdventurer1 = 0, TrueAdventurer2 = 1, Unlocked = 2, StoryComplete = 3, ArtefactPieces = 5, Parcel = 7;

    // Not 0 while any part of the shop is open. (The shop object's category field keeps its value after leaving.)
    private const int ShopOpenFlag = ImageBase + 0x5C498C;

    private static readonly TimeSpan PollInterval = TimeSpan.FromMilliseconds(250);

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool ReadProcessMemory(IntPtr process, IntPtr address, [Out] byte[] buffer, nuint size, out nuint read);

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool WriteProcessMemory(IntPtr process, IntPtr address, byte[] buffer, nuint size, out nuint written);

    [DllImport("kernel32.dll")]
    private static extern IntPtr GetCurrentProcess();

    /// <summary>
    /// Polls until cancelled. <paramref name="getState"/> returns null while the client should leave the game
    /// alone (no session prepared in this launch).
    /// </summary>
    public static async Task RunAsync(
        ILogger logger,
        Func<ReceivedState?> getState,
        Func<long, Task> reportLocation,
        Func<long, Task> studsPaid,
        CancellationToken cancellationToken)
    {
        if (IntPtr.Size != 4 || Process.GetCurrentProcess().MainModule?.BaseAddress != new IntPtr(ImageBase))
        {
            logger.WriteLine("[LegoIndianaJones] Unexpected process layout; game memory access is disabled.");
            return;
        }
        string? lastError = null;
        while (!cancellationToken.IsCancellationRequested)
        {
            try
            {
                if (getState() is { } state && IsSaveReady(SaveBlock))
                {
                    await ReportChecksAsync(SaveBlock, state, reportLocation);
                    // Read the state again: reporting may have taken a while, and checks found meanwhile are
                    // in the store now, so they count as completed below.
                    if (getState() is { } current)
                        await ApplyItemsAsync(SaveBlock, current, IsShopOpen(), studsPaid);
                }
                lastError = null;
            }
            catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested) { return; }
            catch (Exception exception)
            {
                // Log each distinct failure once; a loading screen can make reads fail for a while.
                if (exception.Message != lastError) logger.WriteLine($"[LegoIndianaJones] Game state poll failed: {exception.Message}");
                lastError = exception.Message;
            }
            try { await Task.Delay(PollInterval, cancellationToken); }
            catch (OperationCanceledException) { return; }
        }
    }

    /// <summary>
    /// Indiana Jones and Satipo are unlocked in every save, which tells save data apart from memory that the
    /// game has not set up yet.
    /// </summary>
    private static bool IsSaveReady(int block) => GameData.StartingSaveIndices.All(
        index => Read(block + CharacterStates + index, 1)[0] == CharacterUnlocked);

    private static async Task ReportChecksAsync(int block, ReceivedState state, Func<long, Task> report)
    {
        var data = Read(block + LevelRecords, SaveEnd - LevelRecords);
        byte At(int offset) => data[offset - LevelRecords];
        bool Bit(int offset, int bit) => (At(offset + bit / 8) & (1 << (bit % 8))) != 0;
        async Task Report(long location)
        {
            if (location != 0 && !state.CheckedLocations.Contains(location)) await report(location);
        }

        for (var index = 0; index < GameData.Levels.Length; index++)
        {
            var level = GameData.Levels[index];
            var record = LevelRecords + level.Area * LevelRecordSize;
            // The client sets Story complete itself only for levels whose Story check is already saved.
            if (At(record + StoryComplete) != 0) await Report(level.Story);
            if (At(record + TrueAdventurer1) != 0 || At(record + TrueAdventurer2) != 0) await Report(level.TrueAdventurer);
            if ((At(record + Parcel) & 1) != 0) await Report(level.Parcel);
            for (var piece = 0; piece < Math.Min((int)At(record + ArtefactPieces), 10); piece++)
                await Report(level.FirstArtefactPiece + piece);
        }
        for (var bit = 0; bit < GameData.StarWarsLocationsByBit.Length; bit++)
            if (Bit(StarWarsBits, bit) || (At(AllStarWarsFound) & 1) != 0) await Report(GameData.StarWarsLocationsByBit[bit]);
        for (var bit = 0; bit < GameData.ExtraLocationsByBit.Length; bit++)
            if (Bit(ExtraBoughtBits, bit)) await Report(GameData.ExtraLocationsByBit[bit]);
        for (var bit = 0; bit < GameData.ShopLocationsByBit.Length; bit++)
            if (Bit(ShopBoughtBits, bit)) await Report(GameData.ShopLocationsByBit[bit]);
        foreach (var (area, location) in GameData.BonusLevels)
            if (At(LevelRecords + area * LevelRecordSize + StoryComplete) != 0) await Report(location);
        // From the saved completion checks, not the character's own byte: that is already set when the item
        // came first. A completion found in this poll counts from the next one.
        foreach (var (location, completions) in GameData.StoryUnlocks)
            if (completions.Any(state.CheckedLocations.Contains)) await Report(location);
    }

    private static async Task ApplyItemsAsync(int block, ReceivedState state, bool shopOpen, Func<long, Task> studsPaid)
    {
        for (var index = 0; index < GameData.Levels.Length; index++)
        {
            var level = GameData.Levels[index];
            var record = block + LevelRecords + level.Area * LevelRecordSize;
            SetByte(record + Unlocked, state.Levels.Contains(index) ? (byte)1 : (byte)0);
            // Story completion stays hidden until Free Play is unlocked, since it is what opens Free Play.
            var freePlay = state.CheckedLocations.Contains(level.Story) &&
                (state.BundleModeUnlocks ? state.Levels.Contains(index) : state.FreePlayLevels.Contains(index));
            SetByte(record + StoryComplete, freePlay ? (byte)1 : (byte)0);
        }

        // The game refuses to sell a character that is already unlocked, so while the shop is open,
        // received characters that were not bought yet are locked. They come back when the shop closes.
        var bought = Read(block + ShopBoughtBits, (GameData.ShopSaveIndicesByBit.Length + 7) / 8);
        foreach (var saveIndex in GameData.RandomizedSaveIndices)
        {
            var unlocked = state.CharacterSaveIndices.Contains(saveIndex);
            if (unlocked && shopOpen)
            {
                var bit = Array.IndexOf(GameData.ShopSaveIndicesByBit, saveIndex);
                unlocked = bit < 0 || (bought[bit / 8] & (1 << (bit % 8))) != 0;
            }
            SetByte(block + CharacterStates + saveIndex, unlocked ? CharacterUnlocked : (byte)0);
        }

        if (state.PendingStuds > 0)
        {
            var wallet = BitConverter.ToUInt32(Read(block + Studs, 4));
            var paid = (uint)Math.Min(state.PendingStuds, uint.MaxValue - wallet);
            if (paid > 0)
            {
                Write(block + Studs, BitConverter.GetBytes(wallet + paid));
                await studsPaid(paid);
            }
        }
    }

    private static bool IsShopOpen() => BitConverter.ToInt32(Read(ShopOpenFlag, 4)) != 0;

    private static void SetByte(int address, byte value)
    {
        if (Read(address, 1)[0] != value) Write(address, new[] { value });
    }

    private static byte[] Read(int address, int size)
    {
        var buffer = new byte[size];
        if (!ReadProcessMemory(GetCurrentProcess(), new IntPtr(address), buffer, (nuint)size, out var read) || read != (nuint)size)
            throw new Win32Exception(Marshal.GetLastWin32Error(), $"Could not read game address 0x{address:X8}.");
        return buffer;
    }

    private static void Write(int address, byte[] bytes)
    {
        if (!WriteProcessMemory(GetCurrentProcess(), new IntPtr(address), bytes, (nuint)bytes.Length, out var written) ||
            written != (nuint)bytes.Length)
            throw new Win32Exception(Marshal.GetLastWin32Error(), $"Could not write game address 0x{address:X8}.");
    }
}
