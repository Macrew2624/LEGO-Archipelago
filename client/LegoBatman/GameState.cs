using System.ComponentModel;
using System.Diagnostics;
using System.Runtime.InteropServices;
using Reloaded.Mod.Interfaces;

namespace LegoBatman;

/// <summary>What the game should reflect from the items received so far (see CheckStore).</summary>
internal sealed record ReceivedState(
    IReadOnlySet<int> Levels,
    IReadOnlySet<int> FreePlayLevels,
    IReadOnlySet<int> Suits,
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
/// Reads and writes the game's live copy of its save data (layout in HANDOFF-LEGO-BATMAN.md, "Save layout").
/// Each poll first reports any new checks, then makes the game match the received items: level and Free Play
/// access, suits and characters. Found checks are read before they are hidden again, so nothing is missed.
/// </summary>
internal static class GameState
{
    private const int ImageBase = 0x00400000;
    private const int StudPointerAddress = ImageBase + 0x6B08B0;
    private const int StudSaveOffset = 0x9BF8;

    // Save offsets.
    private const int LevelRecords = 0x97F4;
    private const int LevelRecordSize = 12;
    private const int HintBoughtBits = 0x9BA8;
    private const int ShopBoughtBits = 0x9BB0;
    // Two lists: the five Extras without a Red Brick and villain levels' Extras here, hero levels' at 0x9BD0 (LevelInfo.ExtraBit counts from here for both).
    private const int ExtraBoughtBits = 0x9BC0;
    private const int SuitBits = 0x9BDC;
    // The Extras the pause menu offers, by position in its list. The shop sets a bit here with the purchase bit.
    internal const int OwnedExtras = 0x9BE0;
    private const int Studs = 0x9BF8;
    private const int CharacterStates = 0x9CEC;
    private const int CitizenBits = 0x9E38;
    private const int AllCitizensRescued = 0x9E3C;
    private const int SaveEnd = 0x9E48;
    private const byte CharacterUnlocked = 3;

    // Level record fields.
    private const int TrueHeroStory = 0, TrueHeroFreePlay = 1, Unlocked = 2, StoryComplete = 3, Minikits = 5, RedBrick = 7;

    // Bit 0 is the Batsuit and bit 5 Robin's suit, which are always available; the eight suit items fill the rest.
    private const ushort BaseSuitBits = 0b0000_0000_0010_0001;
    private static int SuitBit(int suit) => suit < 4 ? suit + 1 : suit + 2;

    // Not 0 while any part of the shop is open.
    private const int ShopOpenFlag = ImageBase + 0x5CCD14;

    // While building the shop's list, the game marks every unlocked character as bought. This jump skips that for
    // locked ones (je +0x4D); making it unconditional (jmp +0x4D) leaves the bought bits to real purchases.
    private const int MarkUnlockedAsBoughtJump = 0x004E7406;
    private static readonly byte[] OriginalJump = { 0x74, 0x4D };
    private static readonly byte[] PatchedJump = { 0xEB, 0x4D };
    private const uint PageExecuteReadWrite = 0x40;

    // Leads to the current world, whose record of the current level is at +0x12C. The game keeps the title screen's record at TitleLevel.
    internal const int WorldPointer = 0x960894, WorldLevel = 0x12C, TitleLevel = 0xACA8A8;

    private static readonly TimeSpan PollInterval = TimeSpan.FromMilliseconds(250);

    internal static IGameMemory Memory = new ProcessMemory();
    private static ExtrasMenuPatch? _extrasMenu;

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool VirtualProtect(IntPtr address, nuint size, uint protection, out uint oldProtection);

    [DllImport("kernel32.dll")]
    private static extern bool FlushInstructionCache(IntPtr process, IntPtr address, nuint size);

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
            logger.WriteLine("[LegoBatman] Unexpected process layout; game memory access is disabled.");
            return;
        }
        string? lastError = null;
        // Null until the first poll with a prepared session: without one, the game is left as it is.
        bool? purchasesAreReal = null;
        while (!cancellationToken.IsCancellationRequested)
        {
            try
            {
                if (purchasesAreReal is null && getState() is not null)
                {
                    purchasesAreReal = TryStopFreePurchaseMarks(MarkUnlockedAsBoughtJump);
                    logger.WriteLine(purchasesAreReal.Value
                        ? "[LegoBatman] The shop no longer marks received characters as bought."
                        : "[LegoBatman] Could not change the shop code; character purchases will not be sent as checks.");
                }
                if (getState() is { } state && IsPlaying() && TryFindSaveBlock(out var block))
                {
                    await ReportChecksAsync(block, state, purchasesAreReal == true, reportLocation);
                    // Read the state again: reporting may have taken a while, and checks found meanwhile are
                    // in the store now, so they count as completed below.
                    if (getState() is { } current)
                        await ApplyItemsAsync(block, current, IsShopOpen(), studsPaid);
                }
                lastError = null;
            }
            catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested) { return; }
            catch (Exception exception)
            {
                // Log each distinct failure once; a loading screen can make reads fail for a while.
                if (exception.Message != lastError) logger.WriteLine($"[LegoBatman] Game state poll failed: {exception.Message}");
                lastError = exception.Message;
            }
            try { await Task.Delay(PollInterval, cancellationToken); }
            catch (OperationCanceledException) { return; }
        }
    }

    /// <summary>
    /// Finds the save block. Batman and Robin are unlocked in every loaded save, which tells a loaded save
    /// apart from a pointer that is not set up yet.
    /// </summary>
    private static bool TryFindSaveBlock(out int block)
    {
        block = 0;
        var studs = BitConverter.ToInt32(Read(StudPointerAddress, 4));
        if (studs < 0x10000) return false;
        block = studs - StudSaveOffset;
        var characters = Read(block + CharacterStates, 2);
        return characters[0] == CharacterUnlocked && characters[1] == CharacterUnlocked;
    }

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

    private static async Task ReportChecksAsync(int block, ReceivedState state, bool purchasesAreReal, Func<long, Task> report)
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
            if (At(record + TrueHeroStory) != 0 || At(record + TrueHeroFreePlay) != 0) await Report(level.TrueHero);
            if (At(record + RedBrick) != 0) await Report(level.RedBrick);
            for (var minikit = 0; minikit < Math.Min((int)At(record + Minikits), 10); minikit++)
                await Report(level.FirstMinikit + minikit);
            // Once all 25 are rescued the game reads only the flag after the bits.
            if (level.CitizenBit >= 0 && (Bit(CitizenBits, level.CitizenBit) || (At(AllCitizensRescued) & 1) != 0))
                await Report(level.Citizen);
            if (Bit(ExtraBoughtBits, level.ExtraBit)) await Report(level.ExtraPurchase);
        }
        for (var bit = 0; bit < GameData.ShopExtraLocationsByBit.Length; bit++)
            if (Bit(ExtraBoughtBits, bit)) await Report(GameData.ShopExtraLocationsByBit[bit]);
        foreach (var (bit, location) in GameData.Hints)
            if (Bit(HintBoughtBits, bit)) await Report(location);
        for (var bit = 0; purchasesAreReal && bit < GameData.ShopLocationsByBit.Length; bit++)
            if (Bit(ShopBoughtBits, bit)) await Report(GameData.ShopLocationsByBit[bit]);
        // From the saved Story checks, not the unlock's own byte or bit: that is already set when the
        // item came first, and suit bits are held to the received suits. A Story check found in this poll counts from the next one.
        foreach (var (location, stories) in GameData.StoryUnlocks)
            if (stories.Any(state.CheckedLocations.Contains)) await Report(location);
        // Assumed: a bonus level's record marks completion like a story level's.
        foreach (var (area, location) in GameData.BonusLevels)
            if (At(LevelRecords + area * LevelRecordSize + StoryComplete) != 0) await Report(location);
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

        var suits = BaseSuitBits;
        foreach (var suit in state.Suits) suits |= (ushort)(1 << SuitBit(suit));
        var currentSuits = BitConverter.ToUInt16(Read(block + SuitBits, 2));
        if (currentSuits != suits) Write(block + SuitBits, BitConverter.GetBytes(suits));

        // The game refuses to sell a character that is already unlocked, so while the shop is open, received
        // characters that were not bought yet are locked. They come back when the shop closes.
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
    /// shop still sells a received Extra, and a bought one still counts towards the game's completion. The menu never
    /// lists suit upgrades, which the game switches on when they are bought, so received ones are switched on here.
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
        if (state.Extras is not null) ExtrasMenuPatch.Switch(Memory, items & ~shown, items & shown);
    }

    /// <summary>Where the Extras menu lists the Extra with this purchase bit: Adaptive Difficulty, bits 0 to 19, then bits 128 to 142.</summary>
    internal static int MenuPosition(int purchaseBit) => purchaseBit < 128 ? purchaseBit + 1 : purchaseBit - 128 + 21;

    private static ulong MenuBits(IEnumerable<int> purchaseBits) =>
        purchaseBits.Aggregate(0UL, (bits, bit) => bits | 1UL << MenuPosition(bit));

    private static bool IsShopOpen() => BitConverter.ToInt32(Read(ShopOpenFlag, 4)) != 0;

    /// <summary>
    /// Changes the jump in memory only, never in the game's files. Returns false, changing nothing, when the
    /// expected instruction is not there.
    /// </summary>
    private static bool TryStopFreePurchaseMarks(int address)
    {
        var current = Read(address, OriginalJump.Length);
        if (current.SequenceEqual(PatchedJump)) return true;
        if (!current.SequenceEqual(OriginalJump)) return false;
        var pointer = new IntPtr(address);
        var size = (nuint)PatchedJump.Length;
        if (!VirtualProtect(pointer, size, PageExecuteReadWrite, out var oldProtection)) return false;
        try { Write(address, PatchedJump); }
        finally { VirtualProtect(pointer, size, oldProtection, out _); }
        FlushInstructionCache(GetCurrentProcess(), pointer, size);
        return true;
    }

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
    internal const int BoughtExtrasPointer = 0xABE2C0;
    // Leads to the Extras: the address of the records, their number, and at +0x10 the flags of those switched on.
    internal const int ExtrasListPointer = 0x960AF4;
    // In a record: the address of the Extra's definition, which has its flags at +8, and whether it is switched on.
    internal const int RecordSize = 28, SwitchedOn = 0x18, DefinitionFlags = 8, ActiveFlags = 0x10;
    // The definition's flag of a suit upgrade, such as Freeze Batarang.
    internal const ulong SuitUpgrade = 0x2000000;

    /// <summary>Addresses, inside the menu's instructions, of the pointer's address.</summary>
    internal static readonly int[] Reads =
    {
        0x5CEF2F,  // Choosing one.
        0x5CF127, 0x5CF14E, 0x5CF225, 0x5CF242,  // Listing them.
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

    /// <summary>
    /// Switches off the Extras in <paramref name="off"/>, such as one bought and switched on before the client
    /// connected, and switches on the suit upgrades in <paramref name="received"/>. Other Extras are the player's choice.
    /// </summary>
    internal static void Switch(IGameMemory memory, ulong off, ulong received)
    {
        int Int(int address) => BitConverter.ToInt32(memory.Read(address, 4));
        var list = Int(ExtrasListPointer);
        if (list == 0) return;
        var records = Int(list);
        var count = Int(list + 4);
        if (records == 0 || count is <= 0 or > 64) return;
        var data = memory.Read(records, count * RecordSize);
        var changed = false;
        var active = 0UL;
        for (var index = 0; index < count; index++)
        {
            var isOn = data[index * RecordSize + SwitchedOn] != 0;
            var isReceived = (received >> index & 1) != 0;
            if (!isOn && !isReceived) continue;
            var flags = BitConverter.ToUInt64(memory.Read(BitConverter.ToInt32(data, index * RecordSize) + DefinitionFlags, 8));
            var turnOn = isOn ? (off >> index & 1) == 0 : (flags & SuitUpgrade) != 0;
            if (turnOn != isOn)
            {
                memory.Write(records + index * RecordSize + SwitchedOn, new[] { turnOn ? (byte)1 : (byte)0 });
                changed = true;
            }
            if (turnOn) active |= flags;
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
