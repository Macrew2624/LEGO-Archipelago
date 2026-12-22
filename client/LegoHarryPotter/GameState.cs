using System.ComponentModel;
using System.Diagnostics;
using System.Runtime.InteropServices;
using Reloaded.Mod.Interfaces;

namespace LegoHarryPotter;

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
/// Reads and writes the game's live copy of its save data (layout in HANDOFF-LEGO-HARRY-POTTER.md, "Save layout").
/// Each poll reports new checks, then makes the characters and Studs match the received items.
/// Checks found in a level without its Level Unlock are left unreported: they stay in the save data, so they are
/// reported by the first poll after the unlock arrives. The level itself is never locked, as the story leads
/// through it.
/// </summary>
internal sealed class GameState
{
    internal const int ImageBase = 0x00400000;
    internal const int SaveBlockPointer = ImageBase + 0xB15080;
    internal const int CurrentRoomPointer = ImageBase + 0xB72448;
    // In the object the pointer above leads to. The shop pointer is 0 in rooms without shops.
    internal const int CurrentRoomIndex = 0x220, CurrentShop = 0x4F74;
    // In the shop object: the section whose menu is open (0 when none is), and the characters section.
    internal const int OpenSection = 0x8, CharacterSection = 0x10;

    // Offsets in the save block.
    internal const int RoomRecords = 0x1C, RoomRecordSize = 12, RoomFlags = 3;
    internal const int AreaRecords = 0x13CC, AreaRecordSize = 20;
    internal const int BoughtGoldBricks = 0x1A48;
    internal const int BoughtExtras = 0x1A58;  // 8 bytes, by position in the Extras menu.
    internal const int Studs = 0x1A78;  // 8 bytes.
    internal const int CharacterTokens = 0x6ABC;
    internal const int CharacterStates = 0x6B14;
    internal const int LearnedSpells = 0x6DD8;
    internal const int SuperBuilds = 0xE0E4;
    private const int MainEnd = LearnedSpells + 8;

    // Area record fields. True Wizard has two bytes; the game counts it when either is set.
    internal const int TrueWizard1 = 4, TrueWizard2 = 5, AreaFlags = 10;
    internal const byte AreaComplete = 0x20, StudentSaved = 0x80;  // The low 4 bits are the crest pieces.
    // Room record flags.
    internal const byte BuilderComplete = 0x01, RedBrickFound = 0x10, GoldBrickFound = 0x20, RoomStudentSaved = 0x40;

    private static readonly TimeSpan PollInterval = TimeSpan.FromMilliseconds(250);

    private readonly IGameMemory _memory;
    private readonly Func<ReceivedState?> _getState;
    private readonly Func<long, Task> _report;
    private readonly Func<long, Task> _studsPaid;

    // While the character shop is open: the wallet at the end of the last poll, and a character whose unlock
    // byte was set without the wallet having dropped yet. Null and -1 anywhere else.
    private ulong? _shopWallet;
    private int _unpaidCharacter = -1;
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
            logger.WriteLine("[LegoHarryPotter] Unexpected process layout; game memory access is disabled.");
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
                if (exception.Message != lastError) logger.WriteLine($"[LegoHarryPotter] Game state poll failed: {exception.Message}");
                lastError = exception.Message;
            }
            try { await Task.Delay(PollInterval, cancellationToken); }
            catch (OperationCanceledException) { return; }
        }
    }

    internal async Task PollAsync()
    {
        var world = ReadInt(CurrentRoomPointer);
        // On the title screen the save block does not hold a save yet, and while a room loads (index -1) a save may be
        // on its way in, which would overwrite Studs paid now.
        var room = world == 0 ? -1 : ReadInt(world + CurrentRoomIndex);
        if (room < 0 || room == GameData.TitleRoom || _getState() is not { } state) { LeaveShop(); return; }
        var block = ReadInt(SaveBlockPointer);
        if (block == 0) { LeaveShop(); return; }
        // Read before the save data, so that a purchase made just before the shop closed is in that data.
        var shopOpen = IsCharacterShopOpen(world);
        var data = _memory.Read(block, MainEnd);
        if (!GameData.StartingSaveIndices.All(index => data[CharacterStates + index] != 0)) { LeaveShop(); return; }

        await ReportSaveChecksAsync(block, data, state);
        // Also once after the shop closes: the last purchase may be newer than the last poll.
        if (_shopWallet is not null) await ReportPurchaseAsync(data, state);
        // Read the state again: checks found just now are in the store, so a purchase counts as bought below.
        if (_getState() is not { } current) return;
        ApplyCharacters(block, data, current, shopOpen);
        await PayStudsAsync(block, current);
        // While a purchase waits for its price, keep the wallet from before it.
        if (_unpaidCharacter < 0)
        {
            if (shopOpen) _shopWallet = BitConverter.ToUInt64(_memory.Read(block + Studs, 8));
            else LeaveShop();
        }
        ApplyExtras(data, current);  // Last, so that a failure here stops nothing else.
    }

    private void LeaveShop()
    {
        _shopWallet = null;
        _unpaidCharacter = -1;
    }

    private bool IsCharacterShopOpen(int world)
    {
        var shop = ReadInt(world + CurrentShop);
        if (shop == 0) return false;
        var section = ReadInt(shop + OpenSection);
        return section != 0 && section == ReadInt(shop + CharacterSection);
    }

    private async Task ReportSaveChecksAsync(int block, byte[] data, ReceivedState state)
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
        foreach (var (bit, location) in GameData.SpellChecks)
            if (Bit(LearnedSpells, bit)) await Report(location);
        foreach (var (bit, location) in GameData.ExtraChecks)
            if (Bit(BoughtExtras, bit)) await Report(location);
        foreach (var (bit, location) in GameData.GoldBrickChecks)
            if (Bit(BoughtGoldBricks, bit)) await Report(location);
        var builds = _memory.Read(block + SuperBuilds, 1)[0];
        for (var bit = 0; bit < GameData.SuperBuildLocations.Length; bit++)
            if ((builds & (1 << bit)) != 0) await Report(GameData.SuperBuildLocations[bit]);
    }

    /// <summary>
    /// The game has no separate mark for a bought character: buying one sets the same byte an item does. While
    /// the shop is open the client keeps that byte clear until the purchase, so a byte that turns up set, with the price gone
    /// from the wallet, is a purchase. Without the price it is something else, such as a save being loaded.
    /// </summary>
    private async Task ReportPurchaseAsync(byte[] data, ReceivedState state)
    {
        var waiting = _unpaidCharacter;
        _unpaidCharacter = -1;
        if (_shopWallet is not { } before) return;  // First poll in the shop: the bytes still show the items.
        var changed = GameData.Characters.Where(character =>
            data[CharacterStates + character.SaveIndex] != 0 && !state.CheckedLocations.Contains(character.Purchase)).ToArray();
        if (changed.Length != 1) return;
        var bought = changed[0];
        var wallet = BitConverter.ToUInt64(data, Studs);
        // Studs picked up in the same quarter second can hide a little of the price.
        var price = (ulong)bought.Price;
        if (wallet < before && before - wallet <= price && price - (before - wallet) <= price / 10)
            await _report(bought.Purchase);
        else if (waiting != bought.SaveIndex)
            _unpaidCharacter = bought.SaveIndex;  // The game sets the byte just before taking the Studs.
    }

    private void ApplyCharacters(int block, byte[] data, ReceivedState state, bool shopOpen)
    {
        foreach (var character in GameData.Characters)
        {
            if (character.SaveIndex == _unpaidCharacter) continue;
            // The shop refuses to sell a character that is unlocked, so while it is open only bought ones are.
            var unlocked = shopOpen ? state.CheckedLocations.Contains(character.Purchase)
                : state.CharacterSaveIndices.Contains(character.SaveIndex);
            var value = unlocked ? (byte)1 : (byte)0;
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
        if (state.PendingStuds <= 0 || _unpaidCharacter >= 0) return;
        var wallet = BitConverter.ToUInt64(_memory.Read(block + Studs, 8));
        _memory.Write(block + Studs, BitConverter.GetBytes(wallet + (ulong)state.PendingStuds));
        await _studsPaid(state.PendingStuds);
    }

    private int ReadInt(int address) => BitConverter.ToInt32(_memory.Read(address, 4));
}

/// <summary>
/// The pause menu offers the Extras whose bit is set in the save's bought Extras, which it finds through a pointer. This
/// sends the menu's own reads of that pointer to a set the client keeps. Everything else still reads the save.
/// </summary>
internal sealed class ExtrasMenuPatch
{
    internal const int BoughtExtrasPointer = 0xF723F8;
    // Leads to the Extras: the address of the records, their number, and at +0x10 the flags of those switched on.
    internal const int ExtrasListPointer = 0xE278F8;
    // In a record: the address of the Extra's definition, which has its flags at +8, and whether it is switched on.
    internal const int RecordSize = 20, SwitchedOn = 0x12, DefinitionFlags = 8, ActiveFlags = 0x10;

    /// <summary>Addresses, inside the menu's instructions, of the pointer's address.</summary>
    internal static readonly int[] Reads =
    {
        0x74DB5E, 0x74DB79,  // Choosing one.
        0x74E40C, 0x74E42D, 0x74E4D7, 0x74E4F4,  // Listing them.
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
