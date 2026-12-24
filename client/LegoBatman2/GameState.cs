using System.ComponentModel;
using System.Diagnostics;
using System.Runtime.InteropServices;
using Reloaded.Mod.Interfaces;

namespace LegoBatman2;

/// <summary>What the game should reflect from the items received so far (see CheckStore).</summary>
internal sealed record ReceivedState(
    string? Session,  // The slot and seed.
    IReadOnlySet<int> Levels,
    IReadOnlySet<int> Characters,  // By position in the game's collection table.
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
/// Reads and writes the game's live copy of its save data (layout in HANDOFF-LEGO-BATMAN-2.md, "Save layout").
/// Each poll reports new checks, then makes the characters and Studs match the received items.
/// Checks found in a level without its Level Unlock are left unreported: they stay in the save data, so they are
/// reported by the first poll after the unlock arrives. The level itself is never locked, as the story leads
/// through it.
/// </summary>
internal sealed class GameState
{
    internal const int ImageBase = 0x00400000;
    internal const int SaveBlockPointer = 0x1394764;

    // The world being played: world manager -> world -> scene -> room -> the room's record in the table of rooms.
    internal const int WorldManager = 0x1389EB8, World = 0xB0, NextWorld = 0xB4, Scene = 0x48;
    internal const int SceneRoomSet = 0x464, SceneRoom = 0x4C8, RoomRecord = 0xC;
    internal const int Rooms = 0x1399850, RoomCount = 0x139985C, RoomSize = 0xE8, RoomArea = 0x67, RoomFlags = 0xD8;
    // The title screen's record. It belongs to the area of the first level, so its area does not give it away, but it has
    // this flag.
    internal const int TitleRoom = 0x1399868, TitleFlag = 0x40000000;

    // Offsets in the save block.
    internal const int AreaRecords = 0xA29C, AreaRecordSize = 20;
    internal const int BoughtExtras = 0xA92C;
    internal const int Studs = 0xA948;  // 8 bytes.
    // A bit for each available character, and a byte for each playable one. Buying a character sets both.
    internal const int AvailableCharacters = 0xCCB4, PlayableCharacters = AvailableCharacters + 0x74, CharacterCount = 900;
    private const int MainEnd = PlayableCharacters + CharacterCount;

    // Area record fields. Super Hero has two bytes; the game counts it when either is set.
    internal const int SuperHero1 = 4, SuperHero2 = 5, MinikitCount = 7, AreaFlags = 0xA;
    internal const byte AreaComplete = 0x20, CitizenSaved = 0x80;

    private static readonly TimeSpan PollInterval = TimeSpan.FromMilliseconds(250);

    private readonly IGameMemory _memory;
    private readonly Func<ReceivedState?> _getState;
    private readonly Func<long, Task> _report;
    private readonly Func<long, Task> _studsPaid;
    private CharacterTable? _characters;
    private HubShopPatch? _shop;
    private string? _shopSession;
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
            logger.WriteLine("[LegoBatman2] Unexpected process layout; game memory access is disabled.");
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
                if (exception.Message != lastError) logger.WriteLine($"[LegoBatman2] Game state poll failed: {exception.Message}");
                lastError = exception.Message;
            }
            try { await Task.Delay(PollInterval, cancellationToken); }
            catch (OperationCanceledException) { return; }
        }
    }

    internal async Task PollAsync()
    {
        if (_getState() is not { } state) return;
        // As soon as the game has read its characters, so that Gotham City is already right. Without this patch it
        // would not sell a received character, so a failure here stops the poll.
        if (_shop is null)
        {
            if (ReadInt(WorldManager) == 0 || ReadInt(TitleRoom) == 0) return;
            _characters ??= CharacterTable.TryRead(_memory);
            if (_characters is null) return;
            _shop = HubShopPatch.Apply(_memory, _characters);
        }
        // Another seed on the same server starts without the purchases of the one before.
        if (_shopSession is null || _shopSession != state.Session)
        {
            _shop.SetBought(_memory, GameData.Characters
                .Where(character => character.Price > 0 && state.CheckedLocations.Contains(character.Location))
                .Select(_characters!.IdOf));
            _shopSession = state.Session;
        }
        // On the title screen the save block does not hold a save yet, and while a room loads a save may be on its way
        // in, which would overwrite Studs paid now.
        if (!IsPlaying()) return;
        var block = ReadInt(SaveBlockPointer);
        if (block == 0) return;
        var data = _memory.Read(block, MainEnd);

        NotePurchases(data, state);
        await ReportChecksAsync(data, state);
        if (_getState() is not { } current) return;
        ApplyCharacters(block, data, current);
        await PayStudsAsync(block, current);
        ApplyExtras(data, current);  // Last, so that a failure here stops nothing else.
    }

    private bool IsPlaying()
    {
        var manager = ReadInt(WorldManager);
        if (manager == 0 || ReadInt(manager + NextWorld) != 0) return false;
        var world = ReadInt(manager + World);
        if (world == 0) return false;
        var scene = ReadInt(world + Scene);
        if (scene == 0 || ReadInt(scene + SceneRoomSet) == 0) return false;
        var room = ReadInt(scene + SceneRoom);
        if (room == 0) return false;
        var record = ReadInt(room + RoomRecord);
        var offset = record - ReadInt(Rooms);
        if (record == 0 || offset < 0 || offset % RoomSize != 0 || offset / RoomSize >= ReadInt(RoomCount)) return false;
        if (record == ReadInt(TitleRoom) || (ReadInt(record + RoomFlags) & TitleFlag) != 0) return false;
        // Anything else is in no area.
        return (sbyte)_memory.Read(record + RoomArea, 1)[0] is >= 0 and <= GameData.BonusLevelArea;
    }

    /// <summary>
    /// The shop patch notes every purchase as the game makes it. A sold character that is playable without having been
    /// received was bought too, before the patch was in place.
    /// </summary>
    private void NotePurchases(byte[] data, ReceivedState state)
    {
        foreach (var character in GameData.Characters)
            if (character.Price > 0 && !state.Characters.Contains(character.Position) &&
                data[PlayableCharacters + _characters!.IdOf(character)] != 0)
                _shop!.NoteBought(_memory, _characters.IdOf(character));
    }

    private async Task ReportChecksAsync(byte[] data, ReceivedState state)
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
            if ((data[record + AreaFlags] & AreaComplete) != 0) await Report(level.Story);
            if (data[record + SuperHero1] != 0 || data[record + SuperHero2] != 0) await Report(level.SuperHero);
            if ((data[record + AreaFlags] & CitizenSaved) != 0) await Report(level.Citizen);
            var minikits = Math.Min((int)data[record + MinikitCount], GameData.Minikits);
            for (var number = 0; number < minikits; number++) await Report(level.FirstMinikit + number);
        }
        // The Bonus Level has no Level Unlock.
        if ((data[AreaRecords + GameData.BonusLevelArea * AreaRecordSize + AreaFlags] & AreaComplete) != 0) await Report(GameData.BonusLevel);
        var bought = _shop!.ReadBought(_memory);
        foreach (var character in GameData.Characters)
            if (character.Price > 0 && HubShopPatch.Has(bought, _characters!.IdOf(character))) await Report(character.Location);
        foreach (var (bit, location) in GameData.ExtraChecks)
            if (Bit(BoughtExtras, bit)) await Report(location);

        if (HubPickups.TryReadCollected(_memory) is not { } collected) return;
        foreach (var (number, location) in GameData.HubBrickChecks)
            if (collected.Contains(number)) await Report(location);
        foreach (var (number, location) in GameData.HubCitizenChecks)
            if (collected.Contains(number)) await Report(location);
    }

    /// <summary>
    /// Makes received characters playable, and those that are sold but not received not playable. The bit without the byte would
    /// put a character up for sale in the character menu, so the two always change together. A hero that the story gave stays
    /// playable even if it was not received: the story's steps in Gotham City may need that hero, and taking it away could strand the save.
    /// </summary>
    private void ApplyCharacters(int block, byte[] data, ReceivedState state)
    {
        foreach (var character in GameData.Characters)
        {
            var received = character.Starting || state.Characters.Contains(character.Position);
            if (!received && character.Price == 0) continue;
            var id = _characters!.IdOf(character);
            var playable = received ? (byte)1 : (byte)0;
            if (data[PlayableCharacters + id] != playable) _memory.Write(block + PlayableCharacters + id, new[] { playable });
            // Read again: the byte holds seven other characters' bits.
            var address = block + AvailableCharacters + id / 8;
            var mask = (byte)(1 << (id % 8));
            var bits = _memory.Read(address, 1)[0];
            var wanted = (byte)(received ? bits | mask : bits & ~mask);
            if (bits != wanted) _memory.Write(address, new[] { wanted });
        }
    }

    /// <summary>
    /// The save keeps which Extras were bought, for the shop, the checks and the game's own completion. The pause menu
    /// is shown the received ones instead, and an Extra that was not received is switched off.
    /// </summary>
    private void ApplyExtras(byte[] data, ReceivedState state)
    {
        if (state.Extras is null && _extrasMenu is null) return;
        ulong bought = BitConverter.ToUInt32(data, BoughtExtras);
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
/// The characters' save indices. The game gives them out while it starts, so they come from its own table of the collection,
/// which is in the order of COLLECTION.TXT. Every entry is compared with the data this client was made from.
/// </summary>
internal sealed class CharacterTable
{
    internal const int TablePointer = 0x139951C, Count = 0x1399520;
    // In a record: the save index, the price, and whether it is sold.
    internal const int RecordSize = 32, SaveIndex = 0, Price = 4, Flags = 8;
    internal const byte Sold = 0x04;

    private readonly Dictionary<int, int> _ids;

    private CharacterTable(Dictionary<int, int> ids) => _ids = ids;

    /// <summary>The character's save index in this launch.</summary>
    internal int IdOf(CharacterInfo character) => _ids[character.Position];

    /// <summary>Null while the game has not filled the table yet.</summary>
    internal static CharacterTable? TryRead(IGameMemory memory)
    {
        int Int(int address) => BitConverter.ToInt32(memory.Read(address, 4));
        var table = Int(TablePointer);
        if (table == 0 || Int(Count) < GameData.CollectionSize) return null;
        var data = memory.Read(table, GameData.CollectionSize * RecordSize);
        var ids = new Dictionary<int, int>();
        foreach (var character in GameData.Characters)
        {
            var record = character.Position * RecordSize;
            var id = BitConverter.ToInt16(data, record + SaveIndex);
            var sold = (data[record + Flags] & Sold) != 0;
            if (id is < 0 or >= GameState.CharacterCount || sold != character.Price > 0 ||
                sold && BitConverter.ToInt32(data, record + Price) != character.Price || ids.ContainsValue(id))
                throw new InvalidOperationException(
                    $"Entry {character.Position} of the game's collection is not the expected character; characters are not changed.");
            ids[character.Position] = id;
        }
        return new CharacterTable(ids);
    }
}

/// <summary>
/// Gotham City sells a character only while "is this character unlocked?" is false, and items make that true. This sends
/// the calls behind the shop, and the unlocking itself, to replacements for the characters that are sold. They answer from
/// a set the client keeps of the characters bought in this seed, as the game has no mark of its own for that, and unlocking one
/// adds it to the set. Every other caller (Free Play, the character grid, puzzles) still sees the received characters.
/// </summary>
internal sealed class HubShopPatch
{
    internal const int IsUnlocked = 0x8F6940;

    /// <summary>Addresses of the calls to IsUnlocked that only ask.</summary>
    internal static readonly int[] Questions =
    {
        0x442FFA, 0x443104,  // Which bosses are still in Gotham City.
        0x4821C8,  // The prompt to buy one.
        0x4B305F,  // Which enemies to meet at random.
        0xB33738, 0xB33884,  // The scripts' "Purchased" conditions, for characters and for vehicles.
    };

    /// <summary>The call in the function that unlocks a character, which does nothing when it already is.</summary>
    internal const int Unlocking = 0x8F6AB4;

    private const int SetSize = (GameState.CharacterCount + 31) / 32 * 4;

    private readonly int _bought;

    private HubShopPatch(int bought) => _bought = bought;

    internal static HubShopPatch Apply(IGameMemory memory, CharacterTable characters)
    {
        // Another version of the game would differ here.
        foreach (var call in Questions.Append(Unlocking))
        {
            var bytes = memory.Read(call, 5);
            if (bytes[0] != 0xE8 || call + 5 + BitConverter.ToInt32(bytes, 1) != IsUnlocked)
                throw new InvalidOperationException($"The game's code at 0x{call:X8} is not the expected call; the shop is not patched.");
        }
        var sold = SetOf(GameData.Characters.Where(character => character.Price > 0).Select(characters.IdOf));
        var patch = new HubShopPatch(memory.AddData(SetSize));
        // The unlocking is sent away first, so that no purchase Gotham City offers can go unnoticed.
        var unlock = memory.AddCode(BuildReplacement(sold, patch._bought, IsUnlocked, add: true));
        var ask = memory.AddCode(BuildReplacement(sold, patch._bought, IsUnlocked, add: false));
        memory.PatchCode(Unlocking + 1, unlock - (Unlocking + 5));
        foreach (var call in Questions) memory.PatchCode(call + 1, ask - (call + 5));
        return patch;
    }

    private static byte[] SetOf(IEnumerable<int> ids)
    {
        var set = new byte[SetSize];
        foreach (var id in ids) set[id / 8] |= (byte)(1 << (id % 8));
        return set;
    }

    internal void SetBought(IGameMemory memory, IEnumerable<int> ids) => memory.Write(_bought, SetOf(ids));

    internal byte[] ReadBought(IGameMemory memory) => memory.Read(_bought, SetSize);

    internal static bool Has(byte[] set, int id) => (set[id / 8] & (1 << (id % 8))) != 0;

    internal void NoteBought(IGameMemory memory, int id)
    {
        var current = memory.Read(_bought + id / 8, 1)[0];
        var wanted = (byte)(current | 1 << (id % 8));
        if (current != wanted) memory.Write(_bought + id / 8, new[] { wanted });
    }

    /// <summary>
    /// A cdecl function (save index, -1) like the original, which it jumps to for characters that are not sold. The set of
    /// those that are comes first in the function. With <paramref name="add"/>, it also adds the character to the bought ones
    /// and answers whether it was there before.
    /// </summary>
    internal static byte[] BuildReplacement(byte[] sold, int bought, int original, bool add)
    {
        var code = new List<byte>();
        void Bytes(params byte[] bytes) => code.AddRange(bytes);
        void Number(int value) => code.AddRange(BitConverter.GetBytes(value));

        Bytes(0xE8); Number(sold.Length);     // call past the set, which leaves its address on the stack
        Bytes(sold);
        Bytes(0x58);                          // pop eax                 ; the set
        Bytes(0x8B, 0x4C, 0x24, 0x04);        // mov ecx, [esp+4]        ; the character
        Bytes(0x81, 0xF9); Number(GameState.CharacterCount);  // cmp ecx, 900
        Bytes(0x73, 0x12);                    // jae original            ; -1 too
        Bytes(0x0F, 0xA3, 0x08);              // bt [eax], ecx
        Bytes(0x73, 0x0D);                    // jnc original
        Bytes(0xBA); Number(bought);          // mov edx, bought
        Bytes(0x31, 0xC0);                    // xor eax, eax
        if (add) Bytes(0x0F, 0xAB, 0x0A);     // bts [edx], ecx
        else Bytes(0x0F, 0xA3, 0x0A);         // bt [edx], ecx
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
    internal const int BoughtExtrasPointer = 0x13994CC;
    // Leads to the Extras: the address of the records, their number, and at +0x10 the flags of those switched on.
    internal const int ExtrasListPointer = 0x11A2D18;
    // In a record: the address of the Extra's definition, which has its flags at +8, and whether it is switched on.
    internal const int RecordSize = 24, SwitchedOn = 0x16, DefinitionFlags = 8, ActiveFlags = 0x10;

    /// <summary>Addresses, inside the menu's instructions, of the pointer's address.</summary>
    internal static readonly int[] Reads =
    {
        0x8F531B, 0x8F5334, 0x8F5489, 0x8F54A3,  // Listing them.
        0x9B1B5A,  // Choosing one.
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

/// <summary>
/// What was collected in Gotham City. The game keeps it in an object it makes when it starts and fills from the save.
/// </summary>
internal static class HubPickups
{
    internal const int ObjectPointer = 0x11BD8EC;
    // One record for each pickup: the Red Bricks first, then the Gold Bricks and citizens by number.
    internal const int RecordSize = 16, RedBricks = 20, Flags = 12;
    internal const int KindMask = 3, Brick = 1, Citizen = 2, Collected = 4;

    /// <summary>The numbers of the collected Gold Bricks and citizens. Null while there is no such object, or if it does not
    /// hold the expected kinds.</summary>
    internal static HashSet<int>? TryReadCollected(IGameMemory memory)
    {
        var pickups = BitConverter.ToInt32(memory.Read(ObjectPointer, 4));
        if (pickups == 0) return null;
        var count = GameData.HubBrickChecks.Concat(GameData.HubCitizenChecks).Max(check => check.Number) + 1;
        var data = memory.Read(pickups + RedBricks * RecordSize, count * RecordSize);
        int FlagsOf(int number) => BitConverter.ToInt32(data, number * RecordSize + Flags);
        if (GameData.HubBrickChecks.Any(check => (FlagsOf(check.Number) & KindMask) != Brick) ||
            GameData.HubCitizenChecks.Any(check => (FlagsOf(check.Number) & KindMask) != Citizen)) return null;
        return Enumerable.Range(0, count).Where(number => (FlagsOf(number) & Collected) != 0).ToHashSet();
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
