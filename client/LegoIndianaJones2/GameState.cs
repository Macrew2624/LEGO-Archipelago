using System.ComponentModel;
using System.Diagnostics;
using System.Runtime.InteropServices;
using Reloaded.Mod.Interfaces;

namespace LegoIndianaJones2;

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
    /// <summary>Sets or clears bits of 4 bytes, leaving the others as the game last wrote them.</summary>
    void SetBits(int address, int mask, bool on);
    /// <summary>Puts machine code in new memory and returns its address.</summary>
    int AddCode(byte[] code);
    /// <summary>Returns the address of new zeroed memory for data.</summary>
    int AddData(int size);
    /// <summary>Replaces 4 bytes of the game's own code.</summary>
    void PatchCode(int address, int value);
}

/// <summary>
/// Reads and writes the game's live copy of its save data (layout in HANDOFF-LEGO-INDIANA-JONES-2.md, "Save layout").
/// Each poll reports new checks, then makes the characters, Studs and Extras match the received items.
/// Checks found in a story or treasure level without its Level Unlock are left unreported: they stay in the save data, so they
/// are reported by the first poll after the unlock arrives. The level itself is never locked, as the story leads
/// through it.
/// </summary>
internal sealed class GameState
{
    internal const int ImageBase = 0x00400000;
    internal const int SaveBlockPointer = 0xF08080;

    // The room being played: its index in the table of rooms, and a pointer to its entry in the object WorldPointer leads to.
    // While a room loads, the two differ.
    internal const int CurrentRoom = 0x105B598, WorldPointer = 0x1059E0C, WorldRoom = 0x130;
    internal const int RoomTable = 0x105B564, RoomEntrySize = 0x510, RoomEntryFlags = 0x6C, RoomCount = 236;
    internal const int HubRoom = 0x40, TreasureRoom = 0x8000000;
    // Rooms outside a game: the title screen, the publisher and developer logos, the credits and the demo.
    internal static readonly int[] RoomsWithoutSave = { 51, 52, 232, 233, 234, 235 };

    // Offsets in the save block.
    internal const int RoomRecords = 0x1C, RoomRecordSize = 0x14C;
    internal const int TrueAdventurer1 = 0x141, TrueAdventurer2 = 0x142, RoomFlags = 0x143;
    internal const byte RoomComplete = 1;
    internal const int UsableExtras = 0x20FAC;  // A bit per position in the game's Extras list.
    internal const int Studs = 0x20FC8;  // 8 bytes.
    internal const int OwnedCharacters = 0x259B0, CharacterCount = 493;  // A byte each, with a bit for each hub.
    internal const int CreatorObjects = 0x3D5E4, CreatorObjectsSize = 64, LastCreatorObject = 0x1FE;
    // The Extras bought are not in the save block until the game saves.
    internal const int BoughtExtras = 0x10610B0;

    // The characters and vehicles placed in the current room.
    internal const int ObjectTable = 0x1055A44, ObjectCount = 0x1055A40, ObjectSize = 0x22D0, MostObjects = 512;
    internal const int ObjectFlags = 0x4C, ObjectState = 0x1CFC, ObjectCharacter = 0x1EC8;
    internal const int ObjectActive = 1, ObjectPlayed = 0x100, ObjectNotSwappable = 0x80;

    private static readonly TimeSpan PollInterval = TimeSpan.FromMilliseconds(250);

    private readonly IGameMemory _memory;
    private readonly Func<ReceivedState?> _getState;
    private readonly Func<long, Task> _report;
    private readonly Func<long, Task> _studsPaid;
    private PlayablePatch? _playable;
    // The objects this client closed, so that it only opens those again.
    private readonly HashSet<(int Address, int Character)> _closed = new();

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
            logger.WriteLine("[LegoIndianaJones2] Unexpected process layout; game memory access is disabled.");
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
                if (exception.Message != lastError) logger.WriteLine($"[LegoIndianaJones2] Game state poll failed: {exception.Message}");
                lastError = exception.Message;
            }
            try { await Task.Delay(PollInterval, cancellationToken); }
            catch (OperationCanceledException) { return; }
        }
    }

    internal async Task PollAsync()
    {
        if (_getState() is not { } state) return;
        // Without this patch every bought character would join treasure levels, so a failure here stops the poll. The table is
        // filled before the game is sent to it.
        if (_playable is null) _playable = PlayablePatch.Apply(_memory, state.CharacterSaveIndices);
        else _playable.Show(_memory, state.CharacterSaveIndices);

        // On the title screen the save block does not hold a save yet, and while a room loads a save may be on its way
        // in, which would overwrite Studs paid now.
        if (CurrentRoomFlags() is not { } roomFlags) return;
        var block = ReadInt(SaveBlockPointer);
        if (block == 0) return;
        var data = _memory.Read(block, CreatorObjects + CreatorObjectsSize);
        // Every save owns someone from the start.
        if (!data.AsSpan(OwnedCharacters, CharacterCount).ContainsAnyExcept((byte)0)) return;

        await ReportChecksAsync(data, state);
        if (_getState() is not { } current) return;
        await PayStudsAsync(block, current);
        ApplyHubCharacters((roomFlags & HubRoom) != 0, current);
        ApplyExtras(block, current);  // Last, so that a failure here stops nothing else.
    }

    /// <summary>The flags of the room being played; null when none is, or one is loading.</summary>
    private int? CurrentRoomFlags()
    {
        var room = ReadInt(CurrentRoom);
        var world = ReadInt(WorldPointer);
        if (room is < 0 or >= RoomCount || RoomsWithoutSave.Contains(room) || world == 0) return null;
        var entry = ReadInt(RoomTable) + room * RoomEntrySize;
        return ReadInt(world + WorldRoom) == entry ? ReadInt(entry + RoomEntryFlags) : null;
    }

    private async Task ReportChecksAsync(byte[] data, ReceivedState state)
    {
        async Task Report(long location)
        {
            if (!state.CheckedLocations.Contains(location)) await _report(location);
        }

        bool Complete(int room) => (data[RoomRecords + room * RoomRecordSize + RoomFlags] & RoomComplete) != 0;

        foreach (var level in GameData.Levels)
        {
            if (level.Unlock >= 0 && !state.Levels.Contains(level.Unlock)) continue;
            var record = RoomRecords + level.Room * RoomRecordSize;
            if (Complete(level.Room)) await Report(level.Completion);
            if (level.TrueAdventurer != 0 && (data[record + TrueAdventurer1] != 0 || data[record + TrueAdventurer2] != 0))
                await Report(level.TrueAdventurer);
        }
        foreach (var (character, hub, location) in GameData.PurchaseChecks)
            if ((data[OwnedCharacters + character] & (1 << hub)) != 0) await Report(location);
        var bought = ReadInt(BoughtExtras);
        foreach (var (bit, _, location) in GameData.Extras)
            if ((bought & (1 << bit)) != 0) await Report(location);

        foreach (var (room, location) in GameData.TutorialChecks)
            if (Complete(room)) await Report(location);
        var objects = 0;
        for (var id = 1; id <= LastCreatorObject; id++)
            if ((data[CreatorObjects + id / 8] & (1 << (id % 8))) != 0) objects++;
        for (var step = 0; step < GameData.ObjectChecks.Length; step++)
            if (objects >= (step + 1) * GameData.ObjectStep) await Report(GameData.ObjectChecks[step]);
    }

    private async Task PayStudsAsync(int block, ReceivedState state)
    {
        if (state.PendingStuds <= 0) return;
        var wallet = BitConverter.ToUInt64(_memory.Read(block + Studs, 8));
        _memory.Write(block + Studs, BitConverter.GetBytes(wallet + (ulong)state.PendingStuds));
        await _studsPaid(state.PendingStuds);
    }

    /// <summary>
    /// In a hub, closes the characters and vehicles that were not received: the game then neither lets a player switch to
    /// them nor get in. Whether one is for sale is a separate mark, which stays as the game set it. Other levels
    /// lend their characters, so nothing is closed there.
    /// </summary>
    private void ApplyHubCharacters(bool inHub, ReceivedState state)
    {
        if (!inHub)
        {
            _closed.Clear();  // Leaving the hub removed its objects.
            return;
        }
        var table = ReadInt(ObjectTable);
        var count = ReadInt(ObjectCount);
        if (table == 0 || count is <= 0 or > MostObjects) return;
        for (var index = 0; index < count; index++)
        {
            var address = table + index * ObjectSize;
            var flags = ReadInt(address + ObjectFlags);
            if ((flags & ObjectActive) == 0) continue;
            int character = BitConverter.ToInt16(_memory.Read(address + ObjectCharacter, 2));
            if (!PlayablePatch.IsItem(character)) continue;
            var closed = (ReadInt(address + ObjectState) & ObjectNotSwappable) != 0;
            if (state.CharacterSaveIndices.Contains(character))
            {
                if (_closed.Remove((address, character)) && closed) _memory.SetBits(address + ObjectState, ObjectNotSwappable, false);
            }
            // Whoever is being played stays playable, so that no player is stuck.
            else if (!closed && (flags & ObjectPlayed) == 0)
            {
                _memory.SetBits(address + ObjectState, ObjectNotSwappable, true);
                _closed.Add((address, character));
            }
        }
    }

    /// <summary>
    /// The game keeps which Extras were bought, for the shop, the checks and its own completion, apart from which ones the
    /// pause menu offers. Only the second follows the items. An Extra that was not received is switched off.
    /// </summary>
    private void ApplyExtras(int block, ReceivedState state)
    {
        if (state.Extras is null) return;
        int received = 0, items = 0;
        foreach (var (bit, position, _) in GameData.Extras)
        {
            items |= 1 << position;
            if (state.Extras.Contains(bit)) received |= 1 << position;
        }
        var usable = ReadInt(block + UsableExtras);
        if ((usable & items & ~received) != 0) _memory.SetBits(block + UsableExtras, items & ~received, false);
        if ((received & ~usable) != 0) _memory.SetBits(block + UsableExtras, received, true);
        ExtrasList.SwitchOff(_memory, items & ~received);
    }

    private int ReadInt(int address) => BitConverter.ToInt32(_memory.Read(address, 4));
}

/// <summary>
/// The game asks one function whether the player owns a character. The save's answer decides what is for sale and counts as
/// bought, so that stays. This sends only the calls that pick characters to play as to a replacement, which answers from
/// the received items in hubs and treasure levels. In story and bonus levels, and for characters that are not items, it asks
/// the original.
/// </summary>
internal sealed class PlayablePatch
{
    internal const int IsOwned = 0x8C2C40;
    internal const byte NotReceived = 0, Received = 1, AskOriginal = 2;

    /// <summary>Addresses of the calls to IsOwned that are redirected.</summary>
    internal static readonly int[] Calls =
    {
        0x78DC9A,  // Bringing back the last party.
        0x792E3A,  // Switching to someone nearby.
        0x51E6B3,  // Someone for a second player.
        0x568F28, 0x568F68, 0x8C30F4,  // The party for a treasure level: the second player, and the hub's list.
        0x810191, 0x8101ED, 0x8102B4, 0x81036B,  // The same: someone for each ability.
    };

    private static readonly HashSet<int> Items = GameData.CharacterSaveIndices.ToHashSet();

    private readonly int _table;
    private byte[] _shown;

    private PlayablePatch(int table, byte[] shown) => (_table, _shown) = (table, shown);

    internal static bool IsItem(int character) => Items.Contains(character);

    internal static PlayablePatch Apply(IGameMemory memory, IReadOnlySet<int> received)
    {
        // The game decrypts its code while starting, and another version of it would differ here.
        foreach (var call in Calls)
        {
            var bytes = memory.Read(call, 5);
            if (bytes[0] != 0xE8 || call + 5 + BitConverter.ToInt32(bytes, 1) != IsOwned)
                throw new InvalidOperationException($"The game's code at 0x{call:X8} is not the expected call; playable characters are not patched.");
        }
        var table = memory.AddData(GameState.CharacterCount);
        var patch = new PlayablePatch(table, BuildTable(received));
        memory.Write(table, patch._shown);
        var replacement = memory.AddCode(BuildReplacement(table, GameState.WorldPointer, IsOwned));
        foreach (var call in Calls) memory.PatchCode(call + 1, replacement - (call + 5));
        return patch;
    }

    internal void Show(IGameMemory memory, IReadOnlySet<int> received)
    {
        var table = BuildTable(received);
        if (table.AsSpan().SequenceEqual(_shown)) return;
        memory.Write(_table, table);
        _shown = table;
    }

    private static byte[] BuildTable(IReadOnlySet<int> received)
    {
        var table = new byte[GameState.CharacterCount];
        for (var index = 0; index < table.Length; index++)
            table[index] = !IsItem(index) ? AskOriginal : received.Contains(index) ? Received : NotReceived;
        return table;
    }

    /// <summary>A cdecl function (character index, hub or -1) like the original, which it jumps to when it has no answer.</summary>
    internal static byte[] BuildReplacement(int table, int worldPointer, int original)
    {
        var code = new List<byte>();
        var jumps = new List<int>();
        void Bytes(params byte[] bytes) => code.AddRange(bytes);
        void Number(int value) => code.AddRange(BitConverter.GetBytes(value));
        void ToOriginal(byte condition) { Bytes(condition, 0); jumps.Add(code.Count); }

        Bytes(0xA1); Number(worldPointer);                         // mov eax, [world]
        Bytes(0x85, 0xC0); ToOriginal(0x74);                       // test eax, eax; je original
        Bytes(0x8B, 0x80); Number(GameState.WorldRoom);            // mov eax, [eax+130h]       ; the room's entry
        Bytes(0x85, 0xC0); ToOriginal(0x74);                       // test eax, eax; je original
        Bytes(0xF7, 0x40, GameState.RoomEntryFlags); Number(GameState.HubRoom | GameState.TreasureRoom);
        ToOriginal(0x74);                                          // test [eax+6Ch], flags; je original
        Bytes(0x8B, 0x44, 0x24, 0x04);                             // mov eax, [esp+4]          ; the character
        Bytes(0x3D); Number(GameState.CharacterCount);             // cmp eax, 493
        ToOriginal(0x73);                                          // jae original              ; -1 too
        Bytes(0x0F, 0xB6, 0x80); Number(table);                    // movzx eax, byte [eax+table]
        Bytes(0x83, 0xF8, AskOriginal); ToOriginal(0x74);          // cmp eax, 2; je original
        Bytes(0xC3);                                               // ret
        foreach (var jump in jumps) code[jump - 1] = checked((byte)(code.Count - jump));
        Bytes(0x68); Number(original);                             // original: push original
        Bytes(0xC3);                                               // ret                       ; to it
        return code.ToArray();
    }
}

/// <summary>The game's list of Extras, which holds the ones that are switched on.</summary>
internal static class ExtrasList
{
    // Leads to the list: the address of the records, their number, and at +0x10 the 8 bytes of flags of those switched on.
    internal const int ListPointer = 0xECB440, ActiveFlags = 0x10;
    // In a record: the address of the Extra's definition, which has its flags at +8, and whether it is switched on.
    internal const int RecordSize = 0x1C, SwitchedOn = 0x18, DefinitionFlags = 8;

    /// <summary>Switches off the Extras at the given positions, such as one switched on before the client connected.</summary>
    internal static void SwitchOff(IGameMemory memory, int positions)
    {
        int Int(int address) => BitConverter.ToInt32(memory.Read(address, 4));
        var list = Int(ListPointer);
        if (list == 0) return;
        var records = Int(list);
        var count = Int(list + 4);
        if (records == 0 || count is <= 0 or > 32) return;
        var data = memory.Read(records, count * RecordSize);
        ulong off = 0, on = 0;
        for (var index = 0; index < count; index++)
        {
            if (data[index * RecordSize + SwitchedOn] == 0) continue;
            var flags = BitConverter.ToUInt64(memory.Read(BitConverter.ToInt32(data, index * RecordSize) + DefinitionFlags, 8));
            if ((positions >> index & 1) == 0)
            {
                on |= flags;
                continue;
            }
            memory.Write(records + index * RecordSize + SwitchedOn, new byte[] { 0 });
            off |= flags;
        }
        off &= ~on;
        if ((int)off != 0) memory.SetBits(list + ActiveFlags, (int)off, false);
        if ((int)(off >> 32) != 0) memory.SetBits(list + ActiveFlags + 4, (int)(off >> 32), false);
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

    public void SetBits(int address, int mask, bool on)
    {
        Read(address, 4);  // Throws if the address is not mapped.
        // Atomic, as the game keeps its own flags in the same number.
        unsafe
        {
            ref var value = ref *(int*)address;
            if (on) Interlocked.Or(ref value, mask);
            else Interlocked.And(ref value, ~mask);
        }
    }
}
