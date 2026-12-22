using System.ComponentModel;
using System.Diagnostics;
using System.Runtime.InteropServices;
using Reloaded.Mod.Interfaces;

namespace LegoCloneWars;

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
    /// <summary>Puts machine code in new memory and returns its address.</summary>
    int AddCode(byte[] code);
    /// <summary>Returns the address of new zeroed memory for data.</summary>
    int AddData(int size);
    /// <summary>Replaces 4 bytes of the game's own code.</summary>
    void PatchCode(int address, int value);
}

/// <summary>
/// Reads and writes the game's live copy of its save data (layout in HANDOFF-LEGO-CLONE-WARS.md, "Save layout").
/// Each poll reports new checks, then makes the characters and Studs match the received items.
/// Checks found in a level without its Level Unlock are left unreported: they stay in the save data, so they are
/// reported by the first poll after the unlock arrives. The level itself is never locked, as the story leads
/// through it.
/// </summary>
internal sealed class GameState
{
    internal const int ImageBase = 0x00400000;
    internal const int SaveBlockPointer = ImageBase + 0xBBD8BC;
    internal const int CurrentWorldPointer = ImageBase + 0xBB4A20;
    internal const int PlanetProgressPointer = ImageBase + 0xA906C0;
    // In the object CurrentWorldPointer leads to: -1 on the title screen, 0 in the hub.
    internal const int CurrentArea = 0x218;

    // Offsets in the save block.
    internal const int AreaRecords = 0x5B84, AreaRecordSize = 20;
    internal const int RedBricks = 0x6208, BoughtExtras = 0x6210;  // 8 bytes each.
    internal const int Studs = 0x6230;  // 8 bytes.
    internal const int Missions = 0xB234;  // A byte per bounty hunter mission.
    // Characters the game itself unlocked, by purchase or by completing a level: a bit each. The bytes say who is
    // playable, and are the only ones that items change.
    internal const int GainedCharacters = 0xB248, PlayableCharacters = 0xB294, CharacterCount = 520;
    private const int MainEnd = PlayableCharacters + CharacterCount;

    // Area record fields. True Jedi has two bytes; the game counts it when either is set.
    internal const int TrueJedi1 = 4, TrueJedi2 = 5, MinikitCount = 7, AreaFlags = 10;
    internal const byte AreaComplete = 0x20;

    // In the object PlanetProgressPointer leads to: 16 bits each, by planet.
    internal const int SpaceMissions = 0x4A4, RepublicAssaults = 0x4A8, SeparatistAssaults = 0x4AC;

    private static readonly TimeSpan PollInterval = TimeSpan.FromMilliseconds(250);

    private readonly IGameMemory _memory;
    private readonly Func<ReceivedState?> _getState;
    private readonly Func<long, Task> _report;
    private readonly Func<long, Task> _studsPaid;
    private bool _shopPatched;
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
            logger.WriteLine("[LegoCloneWars] Unexpected process layout; game memory access is disabled.");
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
                if (exception.Message != lastError) logger.WriteLine($"[LegoCloneWars] Game state poll failed: {exception.Message}");
                lastError = exception.Message;
            }
            try { await Task.Delay(PollInterval, cancellationToken); }
            catch (OperationCanceledException) { return; }
        }
    }

    internal async Task PollAsync()
    {
        if (_getState() is not { } state) return;
        if (!_shopPatched)
        {
            // Without this patch the hub would not sell a received character, so a failure here stops the poll.
            HubShopPatch.Apply(_memory);
            _shopPatched = true;
        }
        // While a room loads there is no world, and a save may be on its way in, which would overwrite Studs paid now.
        // On the title screen the save block does not hold a save yet.
        var world = ReadInt(CurrentWorldPointer);
        if (world == 0 || ReadInt(world + CurrentArea) < 0) return;
        var block = ReadInt(SaveBlockPointer);
        if (block == 0) return;
        var data = _memory.Read(block, MainEnd);
        // Every save has someone playable from the start, but not always the same characters.
        if (!data.AsSpan(PlayableCharacters, CharacterCount).ContainsAnyExcept((byte)0)) return;

        await ReportChecksAsync(data, state);
        if (_getState() is not { } current) return;
        ApplyCharacters(block, data, current);
        await PayStudsAsync(block, current);
        ApplyExtras(data, current);  // Last, so that a failure here stops nothing else.
    }

    private async Task ReportChecksAsync(byte[] data, ReceivedState state)
    {
        bool Bit(int offset, int bit) => (data[offset + bit / 8] & (1 << (bit % 8))) != 0;
        async Task Report(long location)
        {
            if (!state.CheckedLocations.Contains(location)) await _report(location);
        }

        // Completed levels whose Level Unlock has arrived.
        var completed = new HashSet<int>();
        for (var index = 0; index < GameData.Levels.Length; index++)
        {
            if (!state.Levels.Contains(index)) continue;
            var level = GameData.Levels[index];
            var record = AreaRecords + level.Area * AreaRecordSize;
            if ((data[record + AreaFlags] & AreaComplete) != 0)
            {
                completed.Add(index);
                await Report(level.Story);
            }
            if (data[record + TrueJedi1] != 0 || data[record + TrueJedi2] != 0) await Report(level.TrueJedi);
            var minikits = Math.Min((int)data[record + MinikitCount], GameData.Minikits);
            for (var number = 0; number < minikits; number++) await Report(level.FirstMinikit + number);
        }
        foreach (var (location, levels) in GameData.StoryUnlocks)
            if (levels.Any(completed.Contains)) await Report(location);
        foreach (var (bit, location) in GameData.RedBrickChecks)
            if (Bit(RedBricks, bit)) await Report(location);
        foreach (var (bit, location) in GameData.ExtraChecks)
            if (Bit(BoughtExtras, bit)) await Report(location);
        foreach (var (index, location) in GameData.PurchaseChecks)
            if (Bit(GainedCharacters, index)) await Report(location);
        foreach (var (mission, location) in GameData.MissionChecks)
            if (data[Missions + mission] != 0) await Report(location);

        var progress = ReadInt(PlanetProgressPointer);
        if (progress == 0) return;
        var planets = _memory.Read(progress + SpaceMissions, SeparatistAssaults + 4 - SpaceMissions);
        foreach (var (set, bit, location) in GameData.PlanetChecks)
            if ((BitConverter.ToInt32(planets, set - SpaceMissions) & (1 << bit)) != 0) await Report(location);
    }

    private void ApplyCharacters(int block, byte[] data, ReceivedState state)
    {
        void Set(int index, bool playable)
        {
            var value = playable ? (byte)1 : (byte)0;
            if (data[PlayableCharacters + index] != value)
                _memory.Write(block + PlayableCharacters + index, new[] { value });
        }

        // A new game can start without Anakin, but logic counts on both. They come first, so someone is always playable.
        foreach (var index in GameData.StartingSaveIndices) Set(index, true);
        foreach (var index in GameData.CharacterSaveIndices) Set(index, state.CharacterSaveIndices.Contains(index));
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
/// The hub sells a character only while "is this character unlocked?" is false, and items make that true. This sends
/// the calls behind the hub shop, the characters walking around the hub, the unlocking itself, the planets that open
/// by owning a character, and the bounty hunter missions to a replacement. It answers from what the game itself
/// unlocked in this save. Every other caller (Free Play, the character grid, puzzles) still sees the received
/// characters.
/// </summary>
internal static class HubShopPatch
{
    internal const int IsUnlocked = 0x8EAB50;
    // Holds the address of GameState.GainedCharacters in the live save.
    internal const int GainedCharactersPointer = 0xFB4BDC;

    /// <summary>Addresses of the calls to IsUnlocked that are redirected.</summary>
    internal static readonly int[] Calls =
    {
        0x42C5E4,  // Bounty hunter missions: whether you have the target.
        0x483400, 0x492FB0, 0x4C3C64, 0x4EC7C6,  // Hub shop: the buy prompt and buying.
        0x4C9BBE, 0x4F17D0, 0x88CAC3,  // Hub characters: appearing, and being for sale.
        0x4DE950, 0x4DE9ED,  // Planets opened by owning a character.
        0x8EAC6D,  // Unlocking a character does nothing when it already is.
    };

    internal static void Apply(IGameMemory memory)
    {
        // The game decrypts its code while starting, and another version of it would differ here.
        foreach (var call in Calls)
        {
            var bytes = memory.Read(call, 5);
            if (bytes[0] != 0xE8 || call + 5 + BitConverter.ToInt32(bytes, 1) != IsUnlocked)
                throw new InvalidOperationException($"The game's code at 0x{call:X8} is not the expected call; the hub shop is not patched.");
        }
        var replacement = memory.AddCode(BuildReplacement(GainedCharactersPointer, IsUnlocked));
        foreach (var call in Calls) memory.PatchCode(call + 1, replacement - (call + 5));
    }

    /// <summary>
    /// A cdecl function (character index, -1) like the original, which it jumps to for characters that are not items.
    /// The bits of the characters that are items come first in the function.
    /// </summary>
    internal static byte[] BuildReplacement(int gainedCharactersPointer, int original)
    {
        var code = new List<byte>();
        void Bytes(params byte[] bytes) => code.AddRange(bytes);
        void Number(int value) => code.AddRange(BitConverter.GetBytes(value));

        const int TableSize = (GameState.CharacterCount + 31) / 32 * 4;
        var table = new byte[TableSize];
        foreach (var index in GameData.CharacterSaveIndices) table[index / 8] |= (byte)(1 << (index % 8));

        Bytes(0xE8); Number(TableSize);       // call past the table, which leaves its address on the stack
        Bytes(table);
        Bytes(0x58);                          // pop eax                 ; the table
        Bytes(0x8B, 0x4C, 0x24, 0x04);        // mov ecx, [esp+4]        ; the character
        Bytes(0x81, 0xF9); Number(GameState.CharacterCount);  // cmp ecx, 520
        Bytes(0x73, 0x17);                    // jae original            ; -1 too
        Bytes(0x0F, 0xA3, 0x08);              // bt [eax], ecx
        Bytes(0x73, 0x12);                    // jnc original
        Bytes(0x8B, 0x15); Number(gainedCharactersPointer);   // mov edx, [pointer]
        Bytes(0x85, 0xD2);                    // test edx, edx
        Bytes(0x74, 0x08);                    // je original             ; no save
        Bytes(0x31, 0xC0);                    // xor eax, eax
        Bytes(0x0F, 0xA3, 0x0A);              // bt [edx], ecx
        Bytes(0x11, 0xC0);                    // adc eax, eax
        Bytes(0xC3);                          // ret
        Bytes(0x68); Number(original);        // original: push original
        Bytes(0xC3);                          // ret                     ; to it
        return code.ToArray();
    }
}

/// <summary>
/// The pause menu offers the Extras whose bit is set in the save's bought Extras, which it finds through a pointer. This
/// sends the menu's own reads of that pointer to a set the client keeps. Everything else still reads the save.
/// </summary>
internal sealed class ExtrasMenuPatch
{
    internal const int BoughtExtrasPointer = 0xFBC1CC;
    // Leads to the Extras: the address of the records, their number, and at +0x10 the flags of those switched on.
    internal const int ExtrasListPointer = 0xE6E0BC;
    // In a record: the address of the Extra's definition, which has its flags at +8, and whether it is switched on.
    internal const int RecordSize = 24, SwitchedOn = 0x13, DefinitionFlags = 8, ActiveFlags = 0x10;

    /// <summary>Addresses, inside the menu's instructions, of the pointer's address.</summary>
    internal static readonly int[] Reads =
    {
        0x8EEFBD,  // Choosing one.
        0x8EFE9A, 0x8EFEB2, 0x8EFF80, 0x8EFF9A,  // Listing them.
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

    private const uint CommitAndReserve = 0x3000, ReadWrite = 0x04, ExecuteRead = 0x20, ExecuteReadWrite = 0x40;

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

    public int AddCode(byte[] code)
    {
        var address = VirtualAlloc(IntPtr.Zero, (nuint)code.Length, CommitAndReserve, ReadWrite);
        if (address == IntPtr.Zero) throw new Win32Exception(Marshal.GetLastWin32Error(), "Could not allocate memory for code.");
        Marshal.Copy(code, 0, address, code.Length);
        if (!VirtualProtect(address, (nuint)code.Length, ExecuteRead, out _))
            throw new Win32Exception(Marshal.GetLastWin32Error(), "Could not make the added code executable.");
        FlushInstructionCache(GetCurrentProcess(), address, (nuint)code.Length);
        return address.ToInt32();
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
