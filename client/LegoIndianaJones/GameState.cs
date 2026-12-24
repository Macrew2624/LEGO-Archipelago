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
    long PendingStuds,
    IReadOnlySet<int>? Extras);  // By purchase bit; null when this seed leaves Extras as in the normal game.

/// <summary>The game's memory. Tests replace it.</summary>
internal interface IGameMemory
{
    byte[] Read(int address, int size);
    void Write(int address, byte[] bytes);
    /// <summary>Allocates memory holding zeros and returns its address.</summary>
    int AddData(int size);
    /// <summary>Changes four bytes of the game's code, in memory only.</summary>
    void PatchCode(int address, int value);
}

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
    // The Extras the pause menu offers, by position in its list. The shop sets a bit here with the purchase bit.
    internal const int OwnedExtras = 0x9D4C;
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

    // Leads to the current world, whose record of the current level is at +0x12C. The game keeps the title screen's record at TitleLevel.
    internal const int WorldPointer = 0x933E94, WorldLevel = 0x12C, TitleLevel = 0xACC92C;

    private static readonly TimeSpan PollInterval = TimeSpan.FromMilliseconds(250);

    internal static IGameMemory Memory = new ProcessMemory();
    private static ExtrasMenuPatch? _extrasMenu;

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
                if (getState() is { } state && IsPlaying() && IsSaveReady(SaveBlock))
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

    /// <summary>
    /// Whether a save is being played. On the title screen the save data is an empty save, which loading a real one
    /// replaces, so Studs paid there would be lost.
    /// </summary>
    internal static bool IsPlaying()
    {
        int Int(int address) => BitConverter.ToInt32(Read(address, 4));
        var world = Int(WorldPointer);
        if (world == 0) return false;
        var level = Int(world + WorldLevel);
        return level != 0 && level != Int(TitleLevel);
    }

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

    internal static async Task ApplyItemsAsync(int block, ReceivedState state, bool shopOpen, Func<long, Task> studsPaid)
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
        ApplyExtras(block, state);  // Last, so that a failure here stops nothing else.
    }

    /// <summary>
    /// Makes the pause menu offer the received Extras instead of the bought ones. The save data is left alone, so the
    /// shop still sells a received Extra, and a bought one still counts towards the game's completion.
    /// </summary>
    private static void ApplyExtras(int block, ReceivedState state)
    {
        if (state.Extras is null && _extrasMenu is null) return;
        var owned = BitConverter.ToUInt64(Read(block + OwnedExtras, 8));
        var items = MenuBits(GameData.ExtraItemBits);
        var shown = state.Extras is null ? owned : (owned & ~items) | (MenuBits(state.Extras) & items);
        // The set is filled before the menu is sent to it.
        if (_extrasMenu is null) _extrasMenu = ExtrasMenuPatch.Apply(Memory, shown);
        else _extrasMenu.Show(Memory, shown);
        if (state.Extras is not null) ExtrasMenuPatch.SwitchOff(Memory, items & ~shown);
    }

    private static ulong MenuBits(IEnumerable<int> purchaseBits) =>
        purchaseBits.Aggregate(0UL, (bits, bit) => bits | 1UL << bit);

    private static bool IsShopOpen() => BitConverter.ToInt32(Read(ShopOpenFlag, 4)) != 0;

    private static void SetByte(int address, byte value)
    {
        if (Read(address, 1)[0] != value) Write(address, new[] { value });
    }

    private static byte[] Read(int address, int size) => Memory.Read(address, size);

    private static void Write(int address, byte[] bytes) => Memory.Write(address, bytes);
}

/// <summary>
/// The pause menu offers the Extras whose bit is set in the save's bought Extras, which it finds through a pointer. This
/// sends the menu's own reads of that pointer to a set the client keeps. Everything else still reads the save.
/// </summary>
internal sealed class ExtrasMenuPatch
{
    internal const int BoughtExtrasPointer = 0xACC2B8;
    // Leads to the Extras: the address of the records, their number, and at +0xC the flags of those switched on.
    internal const int ExtrasListPointer = 0x9353F4;
    // In a record: the address of the Extra's definition, which has its flags at +8, and whether it is switched on.
    internal const int RecordSize = 24, SwitchedOn = 0x14, DefinitionFlags = 8, ActiveFlags = 0xC;

    /// <summary>Addresses, inside the menu's instructions, of the pointer's address.</summary>
    internal static readonly int[] Reads =
    {
        0x5DCAD1,  // Choosing one.
        0x5DCBF2, 0x5DCC20, 0x5DCCFC, 0x5DCD17,  // Listing them.
    };

    private readonly int _set;

    private ExtrasMenuPatch(int set) => _set = set;

    internal static ExtrasMenuPatch Apply(IGameMemory memory, ulong shown)
    {
        foreach (var read in Reads)
            if (BitConverter.ToInt32(memory.Read(read, 4)) != BoughtExtrasPointer)
                throw new InvalidOperationException($"The game's code at 0x{read:X8} is not the expected read; the Extras menu is not patched.");
        // A pointer to the set, then the set.
        var address = memory.AddData(16);
        var patch = new ExtrasMenuPatch(address + 8);
        memory.Write(patch._set, BitConverter.GetBytes(shown));
        memory.Write(address, BitConverter.GetBytes(patch._set));
        foreach (var read in Reads) memory.PatchCode(read, address);
        return patch;
    }

    internal void Show(IGameMemory memory, ulong shown)
    {
        if (BitConverter.ToUInt64(memory.Read(_set, 8)) != shown) memory.Write(_set, BitConverter.GetBytes(shown));
    }

    /// <summary>Switches off the given Extras, such as one bought and switched on before the client connected.</summary>
    internal static void SwitchOff(IGameMemory memory, ulong extras)
    {
        int Int(int address) => BitConverter.ToInt32(memory.Read(address, 4));
        var list = Int(ExtrasListPointer);
        if (list == 0) return;
        var records = Int(list);
        var count = Int(list + 4);
        if (records == 0 || count is <= 0 or > 64) return;
        var data = memory.Read(records, count * RecordSize);
        var changed = false;
        var active = 0U;
        for (var index = 0; index < count; index++)
        {
            if (data[index * RecordSize + SwitchedOn] == 0) continue;
            if ((extras >> index & 1) != 0)
            {
                memory.Write(records + index * RecordSize + SwitchedOn, new byte[] { 0 });
                changed = true;
            }
            else active |= BitConverter.ToUInt32(memory.Read(BitConverter.ToInt32(data, index * RecordSize) + DefinitionFlags, 4));
        }
        if (changed) memory.Write(list + ActiveFlags, BitConverter.GetBytes(active));
    }
}

/// <summary>This process's own memory, read and written without crashing on an address that is not mapped.</summary>
internal sealed class ProcessMemory : IGameMemory
{
    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool ReadProcessMemory(IntPtr process, IntPtr address, [Out] byte[] buffer, nuint size, out nuint read);

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool WriteProcessMemory(IntPtr process, IntPtr address, byte[] buffer, nuint size, out nuint written);

    [DllImport("kernel32.dll")]
    private static extern IntPtr GetCurrentProcess();

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern IntPtr VirtualAlloc(IntPtr address, nuint size, uint allocationType, uint protection);

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool VirtualProtect(IntPtr address, nuint size, uint protection, out uint oldProtection);

    [DllImport("kernel32.dll")]
    private static extern bool FlushInstructionCache(IntPtr process, IntPtr address, nuint size);

    private const uint CommitAndReserve = 0x3000, ReadWrite = 0x04, ExecuteReadWrite = 0x40;

    public byte[] Read(int address, int size)
    {
        var buffer = new byte[size];
        if (!ReadProcessMemory(GetCurrentProcess(), new IntPtr(address), buffer, (nuint)size, out var read) || read != (nuint)size)
            throw new Win32Exception(Marshal.GetLastWin32Error(), $"Could not read game address 0x{address:X8}.");
        return buffer;
    }

    public void Write(int address, byte[] bytes)
    {
        if (!WriteProcessMemory(GetCurrentProcess(), new IntPtr(address), bytes, (nuint)bytes.Length, out var written) ||
            written != (nuint)bytes.Length)
            throw new Win32Exception(Marshal.GetLastWin32Error(), $"Could not write game address 0x{address:X8}.");
    }

    public int AddData(int size)
    {
        var address = VirtualAlloc(IntPtr.Zero, (nuint)size, CommitAndReserve, ReadWrite);
        if (address == IntPtr.Zero) throw new Win32Exception(Marshal.GetLastWin32Error(), "Could not allocate memory for data.");
        return address.ToInt32();
    }

    public void PatchCode(int address, int value)
    {
        var target = new IntPtr(address);
        if (!VirtualProtect(target, 4, ExecuteReadWrite, out var oldProtection))
            throw new Win32Exception(Marshal.GetLastWin32Error(), $"Could not unprotect game code at 0x{address:X8}.");
        // One write, as the game may be running this code.
        Marshal.WriteInt32(target, value);
        VirtualProtect(target, 4, oldProtection, out _);
        FlushInstructionCache(GetCurrentProcess(), target, 4);
    }
}
