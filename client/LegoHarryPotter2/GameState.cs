using System.ComponentModel;
using System.Diagnostics;
using System.Runtime.InteropServices;
using Reloaded.Mod.Interfaces;

namespace LegoHarryPotter2;

/// <summary>What the game should reflect from the items received so far (see CheckStore).</summary>
internal sealed record ReceivedState(
    IReadOnlySet<int> Levels,
    IReadOnlySet<int> CharacterSaveIndices,
    IReadOnlySet<long> CheckedLocations,
    long PendingStuds,
    IReadOnlySet<int>? Extras);  // By purchase bit; null when this seed leaves Extras as in the normal game.

/// <summary>The game's memory. Tests put a simulated save behind it.</summary>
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
/// Reads and writes the game's live copy of its save data (layout in HANDOFF-LEGO-HARRY-POTTER-2.md, "Save layout").
/// Each poll reports new checks, then makes the characters and Studs match the received items.
/// Checks found in a level without its Level Unlock are left unreported: they stay in the save data, so they are
/// reported by the first poll after the unlock arrives. The level itself is never locked, as the story leads
/// through it.
/// </summary>
internal sealed class GameState
{
    internal const int ImageBase = 0x00400000;
    internal const int SaveBlockPointer = ImageBase + 0xC54554;
    // Leads to the current room's record, which has the room's index (2 bytes). 0 until the first room loads.
    internal const int CurrentRoomPointer = ImageBase + 0xC5B33C, RoomIndex = 0x64;
    // Rooms outside a game: the two film rooms (the logos and the credits). The title screen is GameData.TitleRoom.
    internal static readonly int[] FilmRooms = { 0, 1 };
    // Lessons and bought spells, by index in the spell table (8 bytes). Not in the save block: the game copies them in
    // and out of the save file.
    internal const int LearnedSpells = ImageBase + 0xB06AB0;

    // Offsets in the save block.
    internal const int RoomRecords = 0x18, RoomRecordSize = 12, RoomFlags = 2;
    internal const int AreaRecords = 0x13C8, AreaRecordSize = 20;
    internal const int BoughtGoldBricks = 0x1A40;
    internal const int BoughtExtras = 0x1A50;  // 8 bytes, by position in the Extras menu.
    internal const int Studs = 0x1A70;  // 8 bytes.
    internal const int CharacterTokens = 0x3774, CharacterTokensSize = 0x74;
    internal const int CharacterStates = CharacterTokens + CharacterTokensSize, CharacterCount = 900;
    private const int MainEnd = CharacterStates + CharacterCount;

    // Area record fields. True Wizard has two bytes; the game counts it when either is set.
    internal const int TrueWizard1 = 4, TrueWizard2 = 5, AreaFlags = 10;
    internal const byte AreaComplete = 0x20, StudentSaved = 0x80;  // The low 4 bits are the crest pieces.
    // Room record flags.
    internal const byte RedBrickFound = 0x10, GoldBrickFound = 0x20, RoomStudentSaved = 0x40;

    private static readonly TimeSpan PollInterval = TimeSpan.FromMilliseconds(250);

    private readonly IGameMemory _memory;
    private readonly Func<ReceivedState?> _getState;
    private readonly Func<long, Task> _report;
    private readonly Func<long, Task> _studsPaid;

    private CharacterShopPatch? _characterShop;
    private ExtrasMenuPatch? _extrasMenu;

    /// <param name="getState">Returns null while the client should leave the game alone (no session prepared in
    /// this launch).</param>
    internal GameState(IGameMemory memory, Func<ReceivedState?> getState, Func<long, Task> reportLocation, Func<long, Task> studsPaid)
    {
        _memory = memory;
        _getState = getState;
        _report = reportLocation;
        _studsPaid = studsPaid;
    }

    /// <summary>Polls until cancelled.</summary>
    public async Task RunAsync(ILogger logger, CancellationToken cancellationToken)
    {
        if (IntPtr.Size != 4 || Process.GetCurrentProcess().MainModule?.BaseAddress != new IntPtr(ImageBase))
        {
            logger.WriteLine("[LegoHarryPotter2] Unexpected process layout; game memory access is disabled.");
            return;
        }
        string? lastError = null;
        while (!cancellationToken.IsCancellationRequested)
        {
            try
            {
                await PollAsync();
                lastError = null;
            }
            catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested) { return; }
            catch (Exception exception)
            {
                // Log each distinct failure once; a loading screen can make reads fail for a while.
                if (exception.Message != lastError) logger.WriteLine($"[LegoHarryPotter2] Game state poll failed: {exception.Message}");
                lastError = exception.Message;
            }
            try { await Task.Delay(PollInterval, cancellationToken); }
            catch (OperationCanceledException) { return; }
        }
    }

    internal async Task PollAsync()
    {
        if (_getState() is not { } state) return;
        // On the title screen the save block does not hold a save yet, or a save may be on its way in, which would
        // overwrite Studs paid now.
        if (!IsPlaying()) return;
        var block = ReadInt(SaveBlockPointer);
        if (block == 0) return;
        var data = _memory.Read(block, MainEnd);
        if (!GameData.StartingSaveIndices.All(index => data[CharacterStates + index] != 0)) return;

        // Without this patch the shop would not sell a received character, so a failure here stops the poll.
        _characterShop ??= CharacterShopPatch.Apply(_memory, Tokens(data), BoughtCharacters(state));
        await ReportSaveChecksAsync(data, state);
        await ReportPurchasesAsync(state);
        if (_getState() is not { } current) return;
        _characterShop.Show(_memory, Tokens(data), BoughtCharacters(current));
        ApplyCharacters(block, data, current);
        await PayStudsAsync(block, current);
        ApplyExtras(data, current);  // Last, so that a failure here stops nothing else.
    }

    private bool IsPlaying()
    {
        var record = ReadInt(CurrentRoomPointer);
        if (record == 0) return false;
        var room = BitConverter.ToInt16(_memory.Read(record + RoomIndex, 2));
        return room >= 0 && room != GameData.TitleRoom && !FilmRooms.Contains(room);
    }

    private static byte[] Tokens(byte[] data) => data[CharacterTokens..(CharacterTokens + CharacterTokensSize)];

    private static IEnumerable<int> BoughtCharacters(ReceivedState state) =>
        GameData.Characters.Where(character => state.CheckedLocations.Contains(character.Purchase))
            .Select(character => character.SaveIndex);

    private async Task ReportSaveChecksAsync(byte[] data, ReceivedState state)
    {
        bool Bit(int offset, int bit) => (data[offset + bit / 8] & (1 << (bit % 8))) != 0;
        async Task Report(long location)
        {
            if (!state.CheckedLocations.Contains(location)) await _report(location);
        }

        for (var index = 0; index < GameData.Levels.Length; index++)
        {
            if (!state.Levels.Contains(index)) continue;
            var level = GameData.Levels[index];
            var record = AreaRecords + level.Area * AreaRecordSize;
            var flags = data[record + AreaFlags];
            if ((flags & AreaComplete) != 0) await Report(level.Story);
            if (data[record + TrueWizard1] != 0 || data[record + TrueWizard2] != 0) await Report(level.TrueWizard);
            if ((flags & StudentSaved) != 0) await Report(level.Student);
            for (var piece = 0; piece < 4; piece++)
                if ((flags & (1 << piece)) != 0) await Report(level.FirstCrestPiece + piece);
        }
        foreach (var (area, location) in GameData.BonusLevels)
            if ((data[AreaRecords + area * AreaRecordSize + AreaFlags] & AreaComplete) != 0) await Report(location);
        foreach (var (room, flag, location) in GameData.RoomChecks)
            if ((data[RoomRecords + room * RoomRecordSize + RoomFlags] & flag) != 0) await Report(location);
        foreach (var character in GameData.Characters)
            if (Bit(CharacterTokens, character.SaveIndex) && (character.Level < 0 || state.Levels.Contains(character.Level)))
                await Report(character.Token);
        var spells = BitConverter.ToUInt64(_memory.Read(LearnedSpells, 8));
        foreach (var (bit, location) in GameData.SpellChecks)
            if ((spells >> bit & 1) != 0) await Report(location);
        foreach (var (bit, location) in GameData.ExtraChecks)
            if (Bit(BoughtExtras, bit)) await Report(location);
        foreach (var (bit, location) in GameData.GoldBrickChecks)
            if (Bit(BoughtGoldBricks, bit)) await Report(location);
    }

    private async Task ReportPurchasesAsync(ReceivedState state)
    {
        var bought = _characterShop!.Bought(_memory);
        foreach (var character in GameData.Characters)
            if (bought[character.SaveIndex] != 0 && !state.CheckedLocations.Contains(character.Purchase))
                await _report(character.Purchase);
    }

    private void ApplyCharacters(int block, byte[] data, ReceivedState state)
    {
        foreach (var character in GameData.Characters)
        {
            var value = state.CharacterSaveIndices.Contains(character.SaveIndex) ? (byte)1 : (byte)0;
            if (data[CharacterStates + character.SaveIndex] != value)
                _memory.Write(block + CharacterStates + character.SaveIndex, new[] { value });
        }
    }

    /// <summary>
    /// The save keeps which Extras were bought, for the shop, the checks and the game's own completion. The pause menu
    /// is shown the received ones instead, and an Extra that was not received is switched off.
    /// </summary>
    private void ApplyExtras(byte[] data, ReceivedState state)
    {
        if (state.Extras is null && _extrasMenu is null) return;
        var bought = BitConverter.ToUInt64(data, BoughtExtras);
        var items = Bits(GameData.ExtraItemBits);
        var shown = state.Extras is null ? bought : (bought & ~items) | (Bits(state.Extras) & items);
        // The set is filled before the menu is sent to it.
        if (_extrasMenu is null) _extrasMenu = ExtrasMenuPatch.Apply(_memory, shown);
        else _extrasMenu.Show(_memory, shown);
        if (state.Extras is not null) ExtrasMenuPatch.SwitchOff(_memory, items & ~shown);
    }

    private static ulong Bits(IEnumerable<int> bits) => bits.Aggregate(0UL, (set, bit) => set | 1UL << bit);

    private async Task PayStudsAsync(int block, ReceivedState state)
    {
        if (state.PendingStuds <= 0) return;
        var wallet = BitConverter.ToUInt64(_memory.Read(block + Studs, 8));
        _memory.Write(block + Studs, BitConverter.GetBytes(wallet + (ulong)state.PendingStuds));
        await _studsPaid(state.PendingStuds);
    }

    private int ReadInt(int address) => BitConverter.ToInt32(_memory.Read(address, 4));
}

/// <summary>
/// The game marks a bought character with the same byte that makes it playable, and its shop won't sell one that has
/// it. This sends the shop's own reads of the pointer to the tokens and those bytes to a copy the client keeps. There, the
/// tokens are the save's and the bytes say which characters were bought. A purchase sets its byte in the copy, so it is
/// noticed, and the character itself stays as it was. Everything else still reads the save.
/// </summary>
internal sealed class CharacterShopPatch
{
    internal const int TokensPointer = 0x10546E4;

    /// <summary>Addresses, inside the shop's instructions, of the pointer's address.</summary>
    internal static readonly int[] Reads =
    {
        0x42F49B,  // Listing the characters.
        0x488B74, 0x488C54,  // The name and price of the chosen one.
        0x40876E,  // Buying it.
    };

    private readonly int _tokens;

    private CharacterShopPatch(int tokens) => _tokens = tokens;

    internal static CharacterShopPatch Apply(IGameMemory memory, byte[] tokens, IEnumerable<int> bought)
    {
        // The game decrypts its code while starting, and another version of it would differ here.
        foreach (var read in Reads)
            if (BitConverter.ToInt32(memory.Read(read, 4)) != TokensPointer)
                throw new InvalidOperationException($"The game's code at 0x{read:X8} is not the expected read; the character shop is not patched.");
        // A pointer to the copy, then the copy, filled before the shop is sent to it.
        var address = memory.AddData(8 + GameState.CharacterTokensSize + GameState.CharacterCount);
        var patch = new CharacterShopPatch(address + 8);
        patch.Show(memory, tokens, bought);
        memory.Write(address, BitConverter.GetBytes(patch._tokens));
        foreach (var read in Reads) memory.PatchCode(read, address);
        return patch;
    }

    /// <summary>By save index: not 0 for a bought character.</summary>
    internal byte[] Bought(IGameMemory memory) =>
        memory.Read(_tokens + GameState.CharacterTokensSize, GameState.CharacterCount);

    /// <summary>Only ever adds bought characters, so a purchase made meanwhile is not lost.</summary>
    internal void Show(IGameMemory memory, byte[] tokens, IEnumerable<int> bought)
    {
        if (!memory.Read(_tokens, tokens.Length).AsSpan().SequenceEqual(tokens)) memory.Write(_tokens, tokens);
        var shown = Bought(memory);
        foreach (var index in bought)
            if (shown[index] == 0) memory.Write(_tokens + GameState.CharacterTokensSize + index, new byte[] { 1 });
    }
}

/// <summary>
/// The pause menu offers the Extras whose bit is set in the save's bought Extras, which it finds through a pointer. This
/// sends the menu's own reads of that pointer to a set the client keeps. Everything else still reads the save.
/// </summary>
internal sealed class ExtrasMenuPatch
{
    internal const int BoughtExtrasPointer = 0x10575F4;
    // Leads to the Extras: the address of the records, their number, and at +0x10 the flags of those switched on.
    internal const int ExtrasListPointer = 0xEDE918;
    // In a record: the address of the Extra's definition, which has its flags at +8, and whether it is switched on.
    internal const int RecordSize = 24, SwitchedOn = 0x13, DefinitionFlags = 8, ActiveFlags = 0x10;

    /// <summary>Addresses, inside the menu's instructions, of the pointer's address.</summary>
    internal static readonly int[] Reads =
    {
        0x7A5FE4,  // Choosing one.
        0x7A6322, 0x7A633F, 0x7A645D, 0x7A647C,  // Listing them.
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
        var active = 0UL;
        for (var index = 0; index < count; index++)
        {
            if (data[index * RecordSize + SwitchedOn] == 0) continue;
            if ((extras >> index & 1) != 0)
            {
                memory.Write(records + index * RecordSize + SwitchedOn, new byte[] { 0 });
                changed = true;
            }
            else active |= BitConverter.ToUInt64(memory.Read(BitConverter.ToInt32(data, index * RecordSize) + DefinitionFlags, 8));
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
