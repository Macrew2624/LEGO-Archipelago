using System.ComponentModel;
using System.Diagnostics;
using System.Runtime.InteropServices;
using Reloaded.Mod.Interfaces;

namespace LegoCityUndercover;

/// <summary>What the game should reflect from the items received so far (see CheckStore).</summary>
internal sealed record ReceivedState(
    IReadOnlySet<int> Levels,
    IReadOnlySet<int> Disguises,
    IReadOnlySet<int> Characters,  // And vehicles, by position in the game's collection table.
    IReadOnlySet<long> CheckedLocations,
    long PendingStuds,
    IReadOnlySet<int>? Extras);  // By saved bit; null when this seed leaves Extras as in the normal game.

/// <summary>The game's memory. Tests put a simulated save behind it.</summary>
internal interface IGameMemory
{
    /// <summary>Where the game's executable is, which differs from launch to launch.</summary>
    long ImageBase { get; }
    byte[] Read(long address, int size);
    void Write(long address, byte[] bytes);
    /// <summary>Puts machine code in new memory, near enough to the executable for its jumps, and returns its address.</summary>
    long AddCode(byte[] code);
    /// <summary>Returns the address of new zeroed memory for data, near enough to the executable for its reads.</summary>
    long AddData(int size);
    /// <summary>Replaces 4 or 8 bytes of the game's own code at once.</summary>
    void PatchCode(long address, byte[] bytes);
}

internal static class GameMemoryExtensions
{
    internal static int ReadInt(this IGameMemory memory, long address) => BitConverter.ToInt32(memory.Read(address, 4));
    internal static long ReadPointer(this IGameMemory memory, long address) => BitConverter.ToInt64(memory.Read(address, 8));
    /// <summary>A pointer in the executable's own data.</summary>
    internal static long ReadGlobal(this IGameMemory memory, int offset) => memory.ReadPointer(memory.ImageBase + offset);
}

/// <summary>
/// Reads and writes the game's live copy of its save data (layout in HANDOFF-LEGO-CITY-UNDERCOVER.md, "Save layout").
/// Each poll reports new checks, then makes the characters, vehicles, Extras and Studs match the received items.
/// What was found in a level without its Level Unlock, or won with a disguise without its Disguise Unlock, is left unreported:
/// it stays in the save data, so it is reported by the first poll after the unlock arrives. Nothing is locked in the game
/// itself, as the story leads through the levels and gives the disguises.
/// </summary>
internal sealed class GameState
{
    // Every address of the game here is an offset from where its executable is loaded.
    internal const int SaveBlockPointer = 0x1C7F160;

    // The world being played: world manager -> world -> scene -> room -> the room's record in the table of rooms.
    internal const int WorldManager = 0x1C6A768, World = 0x178, PendingWorld1 = 0x180, PendingWorld2 = 0x188, Scene = 0x98;
    internal const int SceneLoaded = 0xB18, SceneRoom = 0xBB0, RoomRecord = 0x18;
    internal const int Rooms = 0x1C7EB80, RoomCount = 0x1C7EB6C, RoomSize = 0x188;
    internal const int RoomArea = 0xAB, RoomExtra = 0x169, RoomFlags = 0x170;
    internal const uint TitleScreen = 0x40000000;
    internal const int AreaCount = 0x1C7D438;

    // Offsets in the save block.
    internal const int RoomRecords = 0, RoomRecordSize = 0x34, MaxRooms = 0x4B0;
    internal const int AreaRecords = 0xF3EC, AreaRecordSize = 20;
    internal const int ShopBricks = 0xFA68;     // 16 bits.
    internal const int RedBricks = 0xFA70;      // 64 bits, by Extra.
    internal const int StationBricks = 0xFA78;  // 10 bits.
    internal const int BoughtExtras = 0xFA80;   // 64 bits.
    internal const int Studs = 0xFB10;          // 8 bytes.
    // The characters and vehicles: a bit for each token found, and at +0x80 a byte for each one bought or given.
    internal const int Characters = 0x122E0;
    private const int MainEnd = Characters + CharacterTable.BlockSize;

    // Area record fields. LEGO City Hero has two bytes; the game counts it when either is set.
    internal const int CityHero1 = 4, CityHero2 = 5, AreaRedBrick = 9, AreaFlags = 0xA;
    internal const byte RedBrickFound = 0x02, AreaComplete = 0x20;  // The low four bits of AreaFlags are the shield pieces.
    internal const int RoomRedBrick = 0x2A;
    internal const byte RoomRedBrickFound = 0x10;

    // The city's objectives: manager -> +0x978 -> pointer to the bits of those done.
    internal const int ObjectiveManager = 0x17ECA28, ObjectivesDone = 0x978;

    // The script variables: manager -> blocks and their number; block -> name, variables and their number.
    internal const int ScriptManager = 0x17ECA08, ScriptBlocks = 0xE0, ScriptBlockCount = 0xE8, ScriptBlockSize = 24;
    internal const int BlockVariables = 8, BlockVariableCount = 0x10, VariableName = 0xC, VariableValue = 0x10;

    private static readonly TimeSpan PollInterval = TimeSpan.FromMilliseconds(250);

    private readonly IGameMemory _memory;
    private readonly Func<ReceivedState?> _getState;
    private readonly Func<long, Task> _report;
    private readonly Func<long, Task> _studsPaid;
    private CharacterTable? _characters;
    private CharactersPatch? _charactersPatch;
    private ExtrasMenuPatch? _extrasMenu;
    private RedBrickPlaces? _redBricks;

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
        if (IntPtr.Size != 8)
        {
            logger.WriteLine("[LegoCityUndercover] Unexpected process layout; game memory access is disabled.");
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
                if (exception.Message != lastError) logger.WriteLine($"[LegoCityUndercover] Game state poll failed: {exception.Message}");
                lastError = exception.Message;
            }
            try { await Task.Delay(PollInterval, cancellationToken); }
            catch (OperationCanceledException) { return; }
        }
    }

    internal async Task PollAsync()
    {
        if (_getState() is not { } state) return;
        // As soon as the game has read its characters, so that a loaded save is right from its first moment.
        _characters ??= CharacterTable.TryRead(_memory);
        if (_characters is null) return;
        var received = _characters.ReceivedBytes(state.Characters);
        if (_charactersPatch is null) _charactersPatch = CharactersPatch.Apply(_memory, _characters, received);
        else _charactersPatch.SetReceived(_memory, received);

        // On the title screen the save block does not hold a save yet, and while a world loads a save may be on its way
        // in, which would overwrite Studs paid now.
        if (!IsPlaying()) return;
        var block = _memory.ReadGlobal(SaveBlockPointer);
        if (block == 0) return;
        var data = _memory.Read(block, MainEnd);

        _charactersPatch.SetOwned(_memory, _characters.OwnedBlock(data.AsSpan(Characters, CharacterTable.BlockSize), received));
        await ReportSavedChecksAsync(data, state);
        await ReportCityChecksAsync(state);
        await ReportStoryStepsAsync(state);
        if (_getState() is not { } current) return;
        await PayStudsAsync(block, current);
        ApplyExtras(data, current);  // Last, so that a failure here stops nothing else.
    }

    private bool IsPlaying()
    {
        var manager = _memory.ReadGlobal(WorldManager);
        if (manager == 0 || _memory.ReadPointer(manager + PendingWorld1) != 0 || _memory.ReadPointer(manager + PendingWorld2) != 0) return false;
        var world = _memory.ReadPointer(manager + World);
        if (world == 0) return false;
        var scene = _memory.ReadPointer(world + Scene);
        if (scene == 0 || _memory.ReadPointer(scene + SceneLoaded) == 0) return false;
        var room = _memory.ReadPointer(scene + SceneRoom);
        if (room == 0) return false;
        var record = _memory.ReadPointer(room + RoomRecord);
        var offset = record - _memory.ReadGlobal(Rooms);
        if (record == 0 || offset < 0 || offset % RoomSize != 0 || offset / RoomSize >= _memory.ReadInt(_memory.ImageBase + RoomCount)) return false;
        var area = (sbyte)_memory.Read(record + RoomArea, 1)[0];
        return area >= 0 && area < _memory.ReadInt(_memory.ImageBase + AreaCount) &&
            ((uint)_memory.ReadInt(record + RoomFlags) & TitleScreen) == 0;
    }

    private static bool Bit(byte[] data, int offset, int bit) => (data[offset + bit / 8] & (1 << (bit % 8))) != 0;

    private async Task ReportAsync(ReceivedState state, long location)
    {
        if (!state.CheckedLocations.Contains(location)) await _report(location);
    }

    private async Task ReportSavedChecksAsync(byte[] data, ReceivedState state)
    {
        bool Open(int level) => level < 0 || state.Levels.Contains(level);

        for (var index = 0; index < GameData.Levels.Length; index++)
        {
            if (!Open(index)) continue;
            var level = GameData.Levels[index];
            var record = AreaRecords + level.Area * AreaRecordSize;
            if ((data[record + AreaFlags] & AreaComplete) != 0) await ReportAsync(state, level.Story);
            if (data[record + CityHero1] != 0 || data[record + CityHero2] != 0) await ReportAsync(state, level.CityHero);
            for (var piece = 0; piece < GameData.ShieldPieces; piece++)
                if ((data[record + AreaFlags] & 1 << piece) != 0) await ReportAsync(state, level.FirstShieldPiece + piece);
        }
        foreach (var character in GameData.Sold)
        {
            var id = _characters!.IdOf(character.Position);
            if (data[Characters + CharacterTable.Unlocked + id] != 0) await ReportAsync(state, character.Purchase);
            if (Open(character.Level) && Bit(data, Characters, id)) await ReportAsync(state, character.Token);
        }
        foreach (var (position, location) in GameData.Given)
            if (data[Characters + CharacterTable.Unlocked + _characters!.IdOf(position)] != 0) await ReportAsync(state, location);
        _redBricks ??= RedBrickPlaces.Read(_memory);
        foreach (var extra in GameData.Extras)
        {
            if (Bit(data, BoughtExtras, extra.Bit)) await ReportAsync(state, extra.Purchase);
            if (Open(extra.Level) && _redBricks.IsFound(data, extra.Bit)) await ReportAsync(state, extra.RedBrick);
        }
        for (var number = 0; number < GameData.ShopBricks; number++)
            if (Bit(data, ShopBricks, number)) await ReportAsync(state, GameData.FirstShopBrick + number);
        for (var number = 0; number < GameData.StationBricks; number++)
            if (Bit(data, StationBricks, number)) await ReportAsync(state, GameData.FirstStationBrick + number);
    }

    private async Task ReportCityChecksAsync(ReceivedState state)
    {
        var manager = _memory.ReadGlobal(ObjectiveManager);
        var list = manager == 0 ? 0 : _memory.ReadPointer(manager + ObjectivesDone);
        var bits = list == 0 ? 0 : _memory.ReadPointer(list);
        if (bits == 0) return;
        var done = _memory.Read(bits, (GameData.ObjectiveCount + 31) / 32 * 4);
        foreach (var brick in GameData.CityBricks)
            if (Bit(done, 0, brick.Bit) && (brick.Disguise < 0 || state.Disguises.Contains(brick.Disguise)))
                await ReportAsync(state, brick.Location);
    }

    private async Task ReportStoryStepsAsync(ReceivedState state)
    {
        if (GameData.StorySteps.All(step => state.CheckedLocations.Contains(step.Location))) return;
        var manager = _memory.ReadGlobal(ScriptManager);
        if (manager == 0) return;
        var blocks = _memory.ReadPointer(manager + ScriptBlocks);
        var count = _memory.ReadInt(manager + ScriptBlockCount);
        if (blocks == 0 || count is <= 0 or > 10_000) return;
        var data = _memory.Read(blocks, count * ScriptBlockSize);
        for (var block = 0; block < data.Length; block += ScriptBlockSize)
        {
            if (BitConverter.ToUInt32(data, block) != GameData.StoryStepBlock) continue;
            var number = BitConverter.ToUInt16(data, block + BlockVariableCount);
            var variables = _memory.Read(BitConverter.ToInt64(data, block + BlockVariables), number * 8);
            var done = new HashSet<uint>();
            for (var index = 0; index < number; index++)
            {
                var variable = _memory.Read(BitConverter.ToInt64(variables, index * 8), VariableValue + 1);
                if (variable[VariableValue] != 0) done.Add(BitConverter.ToUInt32(variable, VariableName));
            }
            foreach (var (variable, location) in GameData.StorySteps)
                if (done.Contains(variable)) await ReportAsync(state, location);
            return;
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
        var items = Bits(GameData.Extras.Select(extra => extra.Bit));
        var shown = state.Extras is null ? bought : (bought & ~items) | (Bits(state.Extras) & items);
        // The set is filled before the menu is sent to it.
        if (_extrasMenu is null) _extrasMenu = ExtrasMenuPatch.Apply(_memory, shown);
        else _extrasMenu.Show(_memory, shown);
        if (state.Extras is not null) ExtrasMenuPatch.SwitchOff(_memory, items & ~shown);
    }

    private static ulong Bits(IEnumerable<int> bits) => bits.Aggregate(0UL, (set, bit) => set | 1UL << bit);

    private async Task PayStudsAsync(long block, ReceivedState state)
    {
        if (state.PendingStuds <= 0) return;
        var wallet = BitConverter.ToUInt64(_memory.Read(block + Studs, 8));
        _memory.Write(block + Studs, BitConverter.GetBytes(wallet + (ulong)state.PendingStuds));
        await _studsPaid(state.PendingStuds);
    }
}

/// <summary>
/// The characters' and vehicles' save indices. The game gives them out while it starts, so they come from its own table of the
/// collection, which is in the order of COLLECTION.TXT. Every price is compared with the data this client was made from.
/// </summary>
internal sealed class CharacterTable
{
    internal const int TablePointer = 0x11827B8, Count = 0x11827C2;
    internal const int RecordSize = 0x2C, SaveIndex = 0, Price = 4;
    // The save's block of characters: a bit for each token, a byte for each one unlocked, and marks for new ones.
    internal const int BlockSize = 0x580, Unlocked = 0x80, CharacterCount = 0x400;

    private readonly Dictionary<int, int> _ids;

    private CharacterTable(Dictionary<int, int> ids) => _ids = ids;

    /// <summary>The save index, in this launch, of a position in the collection.</summary>
    internal int IdOf(int position) => _ids[position];

    /// <summary>Null while the game has not filled the table yet.</summary>
    internal static CharacterTable? TryRead(IGameMemory memory)
    {
        var table = memory.ReadGlobal(TablePointer);
        if (table == 0 || BitConverter.ToUInt16(memory.Read(memory.ImageBase + Count, 2)) < GameData.CollectionSize) return null;
        var data = memory.Read(table, GameData.CollectionSize * RecordSize);
        // An index of -1 may still be filled in.
        int Id(int position) => BitConverter.ToInt16(data, position * RecordSize + SaveIndex);
        var positions = GameData.Sold.Select(character => character.Position).Concat(GameData.Given.Select(given => given.Position)).ToArray();
        if (positions.Any(position => Id(position) == -1)) return null;

        var ids = new Dictionary<int, int>();
        foreach (var position in positions)
        {
            if (Id(position) is < 0 or >= CharacterCount || ids.ContainsValue(Id(position)))
                throw new InvalidOperationException(
                    $"Entry {position} of the game's collection has an unexpected save index; characters are not changed.");
            ids[position] = Id(position);
        }
        foreach (var character in GameData.Sold)
            if (BitConverter.ToInt32(data, character.Position * RecordSize + Price) != character.Price)
                throw new InvalidOperationException(
                    $"Entry {character.Position} of the game's collection is not the expected character; characters are not changed.");
        return new CharacterTable(ids);
    }

    /// <summary>A byte for each save index: whether it was received.</summary>
    internal byte[] ReceivedBytes(IReadOnlySet<int> received)
    {
        var bytes = new byte[CharacterCount];
        foreach (var position in received)
            if (_ids.TryGetValue(position, out var id)) bytes[id] = 1;
        return bytes;
    }

    /// <summary>A bit for each save index: whether it is an item.</summary>
    internal byte[] ItemBits()
    {
        var bits = new byte[CharacterCount / 8];
        foreach (var character in GameData.Sold) bits[IdOf(character.Position) / 8] |= (byte)(1 << (IdOf(character.Position) % 8));
        return bits;
    }

    /// <summary>The save's block as it would be if receiving an item, and nothing else, unlocked it.</summary>
    internal byte[] OwnedBlock(ReadOnlySpan<byte> saved, byte[] received)
    {
        var block = saved.ToArray();
        foreach (var character in GameData.Sold)
        {
            var id = IdOf(character.Position);
            block[Unlocked + id] = received[id];
            var mask = (byte)(1 << (id % 8));
            block[id / 8] = (byte)(received[id] != 0 ? block[id / 8] | mask : block[id / 8] & ~mask);
        }
        return block;
    }
}

/// <summary>
/// The save's own marks keep saying what was bought, for the shops, the tokens, the checks and the game's 100%. What can be
/// used is decided here instead:
/// - "Is this unlocked?", which everything in the city and the levels asks, answers for an item from the received ones.
/// - One menu serves the shops, the disguise booths and the vehicle call points, and reads the save's marks itself. Its reads
///   are sent through a pointer of the client's, which leads to a block with the received items while the menu is a booth or
///   call point, and to the save while it is a shop.
/// </summary>
internal sealed class CharactersPatch
{
    /// <summary>The game's pointer to the save's block of characters.</summary>
    internal const int BlockPointer = 0x1C7CBB8;

    /// <summary>In "is this unlocked?", the instruction that loads the block, and the one after it.</summary>
    internal const int Question = 0x88C0B8, AfterQuestion = 0x88C0BF;

    /// <summary>The menu, which has its kind at +0x14A4, and the only call to it.</summary>
    internal const int Menu = 0x25E4B0, MenuCall = 0x25E49F, MenuKind = 0x14A4;
    internal const int VehicleCallPoint = 2, DisguiseBooth = 3;

    /// <summary>The menu's count of what is unlocked, which is given the menu's kind, and the calls to it.</summary>
    internal const int MenuCount = 0x2653C0;
    internal static readonly int[] MenuCountCalls = { 0x25DE41, 0x2638F2, 0x26C7FD };

    /// <summary>The menu's loads of the block.</summary>
    internal static readonly int[] MenuLoads =
    {
        0x25EA11, 0x264ED3, 0x265453, 0x26547B, 0x265B19, 0x265DF3, 0x265F29, 0x266117, 0x267FD2, 0x268220, 0x26BF49, 0x26E00F,
        0x2716CD, 0x27222B, 0x2724BA,
    };

    // The client's data: the menu's pointer, a bit for each item, a byte for each received one, and the block with those.
    private const int ItemsOffset = 0x10, ReceivedOffset = 0x100, OwnedOffset = 0x500;
    private const int DataSize = OwnedOffset + CharacterTable.BlockSize;

    private readonly long _data;
    private byte[] _received;
    private byte[] _owned = new byte[CharacterTable.BlockSize];

    private CharactersPatch(long data, byte[] received)
    {
        _data = data;
        _received = received;
    }

    internal static CharactersPatch Apply(IGameMemory memory, CharacterTable characters, byte[] received)
    {
        var image = memory.ImageBase;
        // Another version of the game would differ here.
        CheckLoad(memory, Question, BlockPointer, register: 0x0D);
        foreach (var load in MenuLoads) CheckLoad(memory, load, BlockPointer);
        CheckCall(memory, MenuCall, Menu);
        foreach (var call in MenuCountCalls) CheckCall(memory, call, MenuCount);

        var data = memory.AddData(DataSize);
        memory.Write(data, memory.Read(image + BlockPointer, 8));
        memory.Write(data + ItemsOffset, characters.ItemBits());
        memory.Write(data + ReceivedOffset, received);
        var patch = new CharactersPatch(data, received);

        var question = memory.AddCode(BuildQuestion(image + BlockPointer, data + ItemsOffset, data + ReceivedOffset, image + AfterQuestion));
        var menu = memory.AddCode(BuildMenuEntry(image + BlockPointer, data + OwnedOffset, data, image + Menu, kindInObject: true));
        var count = memory.AddCode(BuildMenuEntry(image + BlockPointer, data + OwnedOffset, data, image + MenuCount, kindInObject: false));

        // The menu's pointer is kept right before anything reads it.
        memory.PatchCode(image + MenuCall + 1, Relative(menu, image + MenuCall + 5));
        foreach (var call in MenuCountCalls) memory.PatchCode(image + call + 1, Relative(count, image + call + 5));
        foreach (var load in MenuLoads) memory.PatchCode(image + load + 3, Relative(data, image + load + 7));
        // A jump over the whole instruction, two bytes to spare, and the first byte of the next one as it was.
        var jump = memory.Read(image + Question, 8);
        jump[0] = 0xE9;
        Relative(question, image + Question + 5).CopyTo(jump, 1);
        jump[5] = 0x66;
        jump[6] = 0x90;
        memory.PatchCode(image + Question, jump);
        return patch;
    }

    /// <summary>Checks for a 7-byte load of a 64-bit register from <paramref name="target"/>.</summary>
    internal static void CheckLoad(IGameMemory memory, int address, int target, byte? register = null)
    {
        var bytes = memory.Read(memory.ImageBase + address, 7);
        if (bytes[0] is not (0x48 or 0x4C) || bytes[1] != 0x8B || (bytes[2] & 0xC7) != 0x05 || register is not null && bytes[2] != register ||
            address + 7 + BitConverter.ToInt32(bytes, 3) != target)
            throw new InvalidOperationException($"The game's code at +0x{address:X} is not the expected load; nothing is patched there.");
    }

    private static void CheckCall(IGameMemory memory, int address, int target)
    {
        var bytes = memory.Read(memory.ImageBase + address, 5);
        if (bytes[0] != 0xE8 || address + 5 + BitConverter.ToInt32(bytes, 1) != target)
            throw new InvalidOperationException($"The game's code at +0x{address:X} is not the expected call; characters are not patched.");
    }

    /// <summary>The distance the processor adds to the address of the next instruction.</summary>
    internal static byte[] Relative(long target, long next) => BitConverter.GetBytes(checked((int)(target - next)));

    internal void SetReceived(IGameMemory memory, byte[] received)
    {
        if (received.AsSpan().SequenceEqual(_received)) return;
        memory.Write(_data + ReceivedOffset, received);
        _received = received;
    }

    internal void SetOwned(IGameMemory memory, byte[] block)
    {
        if (block.AsSpan().SequenceEqual(_owned)) return;
        memory.Write(_data + OwnedOffset, block);
        _owned = block;
    }

    /// <summary>
    /// Replaces "load the save's block into rcx" in a function that then reads the byte at rcx + 0x80 + rsi, where rsi is the
    /// character. For an item, rcx becomes the address that makes that the received one. Only rax is free to use.
    /// </summary>
    internal static byte[] BuildQuestion(long blockPointer, long items, long received, long back)
    {
        var code = new List<byte>();
        void Bytes(params byte[] bytes) => code.AddRange(bytes);
        void Address(long value) => code.AddRange(BitConverter.GetBytes(value));

        Bytes(0x48, 0xB8); Address(blockPointer);     // mov rax, blockPointer
        Bytes(0x48, 0x8B, 0x08);                      // mov rcx, [rax]
        Bytes(0x48, 0x85, 0xC9);                      // test rcx, rcx
        Bytes(0x74, 0x25);                            // jz back
        Bytes(0x81, 0xFE); code.AddRange(BitConverter.GetBytes(CharacterTable.CharacterCount));  // cmp esi, 0x400
        Bytes(0x73, 0x1D);                            // jae back
        Bytes(0x48, 0xB8); Address(items);            // mov rax, items
        Bytes(0x0F, 0xA3, 0x30);                      // bt [rax], esi
        Bytes(0x73, 0x0E);                            // jnc back
        Bytes(0x48, 0xB8); Address(received);         // mov rax, received
        Bytes(0x48, 0x8D, 0x48, 0x80);                // lea rcx, [rax-0x80]
        Bytes(0xFF, 0x25, 0, 0, 0, 0); Address(back); // back: jmp [rip]
        return code.ToArray();
    }

    /// <summary>
    /// Runs before one of the menu's functions: points the menu at the received items if its kind is a booth or call point, and
    /// at the save if not. The kind is in the object in rcx, or is ecx itself. The functions take nothing in rax or rdx.
    /// </summary>
    internal static byte[] BuildMenuEntry(long blockPointer, long owned, long pointer, long function, bool kindInObject)
    {
        var code = new List<byte>();
        void Bytes(params byte[] bytes) => code.AddRange(bytes);
        void Address(long value) => code.AddRange(BitConverter.GetBytes(value));

        if (kindInObject)
        {
            Bytes(0x8B, 0x81);                        // mov eax, [rcx+0x14A4]
            code.AddRange(BitConverter.GetBytes(MenuKind));
        }
        else Bytes(0x89, 0xC8);                       // mov eax, ecx
        Bytes(0x83, 0xE8, VehicleCallPoint);          // sub eax, 2
        Bytes(0x83, 0xF8, DisguiseBooth - VehicleCallPoint);  // cmp eax, 1
        Bytes(0x77, 0x0C);                            // ja shop
        Bytes(0x48, 0xB8); Address(owned);            // mov rax, owned
        Bytes(0xEB, 0x0D);                            // jmp store
        Bytes(0x48, 0xB8); Address(blockPointer);     // shop: mov rax, blockPointer
        Bytes(0x48, 0x8B, 0x00);                      // mov rax, [rax]
        Bytes(0x48, 0xBA); Address(pointer);          // store: mov rdx, pointer
        Bytes(0x48, 0x89, 0x02);                      // mov [rdx], rax
        Bytes(0xFF, 0x25, 0, 0, 0, 0); Address(function);  // jmp [rip]
        return code.ToArray();
    }
}

/// <summary>
/// Where the save keeps each Extra's Red Brick, which the game decides from its data files while it starts: in the record of a
/// level, in the record of a room, or as a bit of its own. A new game's save says nothing else, so all three are read.
/// </summary>
internal sealed class RedBrickPlaces
{
    // In an Extra's record.
    internal const int ExtraArea = 0x13, ExtraRoom = 0x14;

    private readonly List<int>[] _areas = new List<int>[64], _rooms = new List<int>[64];

    private RedBrickPlaces()
    {
        for (var bit = 0; bit < 64; bit++) (_areas[bit], _rooms[bit]) = (new(), new());
    }

    internal static RedBrickPlaces Read(IGameMemory memory)
    {
        var places = new RedBrickPlaces();
        var (records, count) = ExtrasMenuPatch.ReadList(memory);
        for (var bit = 0; bit < count; bit++)
        {
            var record = memory.Read(records + bit * ExtrasMenuPatch.RecordSize, ExtrasMenuPatch.RecordSize);
            var area = (sbyte)record[ExtraArea];
            var room = BitConverter.ToInt16(record, ExtraRoom);
            if (area >= 0) places._areas[bit].Add(area);
            else if (room is >= 0 and < GameState.MaxRooms) places._rooms[bit].Add(room);
        }
        // Other rooms can hold the same brick.
        var rooms = memory.ReadGlobal(GameState.Rooms);
        var number = Math.Clamp(memory.ReadInt(memory.ImageBase + GameState.RoomCount), 0, GameState.MaxRooms);
        var data = rooms == 0 ? Array.Empty<byte>() : memory.Read(rooms, number * GameState.RoomSize);
        for (var room = 0; room < data.Length / GameState.RoomSize; room++)
        {
            var bit = (sbyte)data[room * GameState.RoomSize + GameState.RoomExtra];
            if (bit >= 0 && bit < 64 && places._rooms[bit].Count > 0) places._rooms[bit].Add(room);
        }
        return places;
    }

    internal bool IsFound(byte[] save, int bit) =>
        (BitConverter.ToUInt64(save, GameState.RedBricks) >> bit & 1) != 0 ||
        _areas[bit].Any(area => (save[GameState.AreaRecords + area * GameState.AreaRecordSize + GameState.AreaRedBrick] & GameState.RedBrickFound) != 0) ||
        _rooms[bit].Any(room => (save[GameState.RoomRecords + room * GameState.RoomRecordSize + GameState.RoomRedBrick] & GameState.RoomRedBrickFound) != 0);
}

/// <summary>
/// The pause menu offers the Extras whose bit is set in the save's bought Extras, which it finds through a pointer. This
/// sends the menu's own reads of that pointer to a set the client keeps. Everything else still reads the save.
/// </summary>
internal sealed class ExtrasMenuPatch
{
    internal const int BoughtExtrasPointer = 0x1C7E850;
    // Leads to the Extras: the address of the records, their number at +8, and at +0x18 the flags of those switched on.
    internal const int ExtrasListPointer = 0x11755F8, ListCount = 8, ActiveFlags = 0x18;
    // In a record: the address of the Extra's definition, which has its flags at +0x10, and whether it is switched on.
    internal const int RecordSize = 0x20, SwitchedOn = 0x1A, DefinitionFlags = 0x10;

    /// <summary>The menu's loads of the pointer.</summary>
    internal static readonly int[] Loads =
    {
        0x7F16AE,  // Choosing one.
        0x7F0C06, 0x7F0D5B,  // Listing them.
    };

    private readonly long _set;

    private ExtrasMenuPatch(long set) => _set = set;

    internal static ExtrasMenuPatch Apply(IGameMemory memory, ulong shown)
    {
        foreach (var load in Loads) CharactersPatch.CheckLoad(memory, load, BoughtExtrasPointer);
        // A pointer to the set, then the set.
        var address = memory.AddData(16);
        var patch = new ExtrasMenuPatch(address + 8);
        memory.Write(patch._set, BitConverter.GetBytes(shown));
        memory.Write(address, BitConverter.GetBytes(patch._set));
        foreach (var load in Loads)
            memory.PatchCode(memory.ImageBase + load + 3, CharactersPatch.Relative(address, memory.ImageBase + load + 7));
        return patch;
    }

    internal void Show(IGameMemory memory, ulong shown)
    {
        if (BitConverter.ToUInt64(memory.Read(_set, 8)) != shown) memory.Write(_set, BitConverter.GetBytes(shown));
    }

    /// <summary>The address and number of the Extras' records; no records before the game has them.</summary>
    internal static (long Records, int Count) ReadList(IGameMemory memory)
    {
        var list = memory.ReadGlobal(ExtrasListPointer);
        if (list == 0) return (0, 0);
        var records = memory.ReadPointer(list);
        var count = memory.ReadInt(list + ListCount);
        return records == 0 || count is <= 0 or > 64 ? (0, 0) : (records, count);
    }

    /// <summary>Switches off the given Extras, such as one the shop switched on when it was bought.</summary>
    internal static void SwitchOff(IGameMemory memory, ulong extras)
    {
        var (records, count) = ReadList(memory);
        if (count == 0) return;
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
            else active |= BitConverter.ToUInt64(memory.Read(BitConverter.ToInt64(data, index * RecordSize) + DefinitionFlags, 8));
        }
        if (changed) memory.Write(memory.ReadGlobal(ExtrasListPointer) + ActiveFlags, BitConverter.GetBytes(active));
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
    // Memory is given out in steps of this size. The game's code reaches 2 GB either way; this looks half as far.
    private const long Step = 0x10000, Reach = 0x40000000;

    public long ImageBase { get; }
    private readonly long _imageEnd;

    internal ProcessMemory(long imageBase, long imageSize)
    {
        ImageBase = imageBase;
        _imageEnd = imageBase + imageSize;
    }

    internal static ProcessMemory OfGame()
    {
        var module = Process.GetCurrentProcess().MainModule
            ?? throw new InvalidOperationException("Could not determine where the game is loaded.");
        return new ProcessMemory(module.BaseAddress.ToInt64(), module.ModuleMemorySize);
    }

    public byte[] Read(long address, int size)
    {
        var buffer = new byte[size];
        if (!ReadProcessMemory(GetCurrentProcess(), new IntPtr(address), buffer, (nuint)size, out var read) || read != (nuint)size)
            throw new Win32Exception(Marshal.GetLastWin32Error(), $"Could not read game address 0x{address:X}.");
        return buffer;
    }

    public void Write(long address, byte[] bytes)
    {
        if (!WriteProcessMemory(GetCurrentProcess(), new IntPtr(address), bytes, (nuint)bytes.Length, out var written) ||
            written != (nuint)bytes.Length)
            throw new Win32Exception(Marshal.GetLastWin32Error(), $"Could not write game address 0x{address:X}.");
    }

    public long AddCode(byte[] code)
    {
        var address = new IntPtr(AddData(code.Length));
        Marshal.Copy(code, 0, address, code.Length);
        if (!VirtualProtect(address, (nuint)code.Length, ExecuteRead, out _))
            throw new Win32Exception(Marshal.GetLastWin32Error(), "Could not make the added code executable.");
        FlushInstructionCache(GetCurrentProcess(), address, (nuint)code.Length);
        return address.ToInt64();
    }

    public long AddData(int size)
    {
        // Windows refuses an address in use, so the first free one near the executable is taken.
        for (var distance = Step; distance < Reach; distance += Step)
            foreach (var candidate in new[] { ImageBase - distance, (_imageEnd + Step - 1) / Step * Step + distance })
            {
                if (candidate <= 0) continue;
                var address = VirtualAlloc(new IntPtr(candidate), (nuint)size, CommitAndReserve, ReadWrite);
                if (address != IntPtr.Zero) return address.ToInt64();
            }
        throw new InvalidOperationException("There is no free memory near the game's code.");
    }

    public void PatchCode(long address, byte[] bytes)
    {
        var target = new IntPtr(address);
        if (!VirtualProtect(target, (nuint)bytes.Length, ExecuteReadWrite, out var oldProtection))
            throw new Win32Exception(Marshal.GetLastWin32Error(), $"Could not unprotect game code at 0x{address:X}.");
        // One write, as the game may be running this code.
        if (bytes.Length == 8) Marshal.WriteInt64(target, BitConverter.ToInt64(bytes));
        else if (bytes.Length == 4) Marshal.WriteInt32(target, BitConverter.ToInt32(bytes));
        else throw new ArgumentException("Code is replaced 4 or 8 bytes at a time.", nameof(bytes));
        VirtualProtect(target, (nuint)bytes.Length, oldProtection, out _);
        FlushInstructionCache(GetCurrentProcess(), target, (nuint)bytes.Length);
    }
}
