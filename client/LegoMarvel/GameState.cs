using System.ComponentModel;
using System.Diagnostics;
using System.Runtime.InteropServices;
using Reloaded.Mod.Interfaces;

namespace LegoMarvel;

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
    /// <summary>Where the executable is loaded. Windows may move it.</summary>
    int Base { get; }
    byte[] Read(int address, int size);
    void Write(int address, byte[] bytes);
    /// <summary>Puts machine code in new memory and returns its address.</summary>
    int AddCode(byte[] code);
    /// <summary>Returns the address of new zeroed memory for data.</summary>
    int AddData(int size);
    /// <summary>Replaces 4 bytes of the game's own code.</summary>
    void PatchCode(int address, int value);
}

internal static class GameMemoryExtensions
{
    /// <summary>The base the executable was made for. Every address written in this client counts from it.</summary>
    internal const int PreferredBase = 0x00400000;

    /// <summary>Where something in the executable is in this launch.</summary>
    internal static int At(this IGameMemory memory, int address) => address - PreferredBase + memory.Base;

    internal static int ReadInt(this IGameMemory memory, int address) => BitConverter.ToInt32(memory.Read(address, 4));

    /// <summary>Reads one of the game's variables, given its address in the executable as it was made.</summary>
    internal static int ReadVariable(this IGameMemory memory, int address) => memory.ReadInt(memory.At(address));
}

/// <summary>
/// Reads and writes the game's live copy of its save data (layout in HANDOFF-LEGO-MARVEL-SUPER-HEROES.md, "Save layout").
/// Each poll reports new checks, then makes the characters and Studs match the received items.
/// Checks found in a level without its Level Unlock are left unreported: they stay in the save data, so they are
/// reported by the first poll after the unlock arrives. The level itself is never locked, as the story leads
/// through it.
/// </summary>
internal sealed class GameState
{
    internal const int SaveBlockPointer = 0x19ADD78;

    // The world being played: world manager -> world -> scene -> room -> the room's record in the table of rooms.
    internal const int WorldManager = 0x19938AC, World = 0xB8, NextWorld = 0xBC, Scene = 0x30;
    internal const int SceneRoomSet = 0x5C4, SceneRoom = 0x630, RoomRecord = 0x10;
    internal const int Rooms = 0x19AFC0C, RoomCount = 0x19AFC18, RoomSize = 0x48, RoomArea = 0x3B;
    // The title screen's record, and a flag of the object that a record leads to. Either gives the title screen away.
    internal const int TitleRoom = 0x19AFC24, RoomDetails = 0x28, DetailsFlags = 0x28, TitleFlag = 0x40;

    // The rooms of each area: the save's numbers of its rooms, and how many there are.
    internal const int AreaDefinitions = 0x19AF76C, AreaDefinitionSize = 0x2AC, AreaRooms = 0x60, AreaRoomCount = 0x159;
    // The area that groups the places in Manhattan where Stan Lee is in peril, one room each, by their number.
    internal const int HubPerils = 1;

    // Offsets in the save block.
    internal const int RoomRecords = 0x28, RoomRecordSize = 0x34, RoomRecordCount = 300, RoomRecordFlags = 2;
    internal const byte RoomStanLee = 0x40;
    internal const int AreaRecords = 0x3D18, AreaRecordSize = 24;
    internal const int BoughtExtras = 0x44C4;
    internal const int Studs = 0x44F8;  // 8 bytes.
    // A bit for each character that was given, found or put on sale, and a byte for each playable one.
    internal const int AvailableCharacters = 0x13DEC, PlayableFromBits = 0x80;
    internal const int PlayableCharacters = AvailableCharacters + PlayableFromBits, CharacterCount = 1000;
    private const int MainEnd = PlayableCharacters + CharacterCount;

    // Area record fields. True Believer has two bytes; the game counts it when either is set.
    internal const int TrueBeliever1 = 4, TrueBeliever2 = 5, MinikitCount = 7, AreaFinds = 9, AreaFlags = 0xA;
    internal const byte RedBrickFound = 0x02, AreaComplete = 0x20, StanLeeSaved = 0x80;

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
        if (IntPtr.Size != 4 || _memory.Base == 0)
        {
            logger.WriteLine("[LegoMarvel] Unexpected process layout; game memory access is disabled.");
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
                if (exception.Message != lastError) logger.WriteLine($"[LegoMarvel] Game state poll failed: {exception.Message}");
                lastError = exception.Message;
            }
            try { await Task.Delay(PollInterval, cancellationToken); }
            catch (OperationCanceledException) { return; }
        }
    }

    internal async Task PollAsync()
    {
        if (_getState() is not { } state) return;
        // As soon as the game has read its characters, so that Manhattan is already right. Without this patch it
        // would not sell a received character, so a failure here stops the poll.
        if (_shop is null)
        {
            if (_memory.ReadVariable(WorldManager) == 0 || _memory.ReadVariable(TitleRoom) == 0) return;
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
        var block = _memory.ReadVariable(SaveBlockPointer);
        if (block == 0) return;
        if (_memory.ReadVariable(HubShopPatch.MarksPointer) != block + AvailableCharacters)
            throw new InvalidOperationException("The game's character marks are not where they should be in its save data; nothing is changed.");
        var data = _memory.Read(block, MainEnd);

        NotePurchases(data, state);
        _shop.ShowMarks(_memory, data.AsSpan(AvailableCharacters, PlayableFromBits).ToArray());
        await ReportChecksAsync(data, state);
        if (_getState() is not { } current) return;
        ApplyCharacters(block, data, current);
        await PayStudsAsync(block, current);
        ApplyExtras(data, current);  // Last, so that a failure here stops nothing else.
    }

    private bool IsPlaying()
    {
        var manager = _memory.ReadVariable(WorldManager);
        if (manager == 0 || _memory.ReadInt(manager + NextWorld) != 0) return false;
        var world = _memory.ReadInt(manager + World);
        if (world == 0) return false;
        var scene = _memory.ReadInt(world + Scene);
        if (scene == 0 || _memory.ReadInt(scene + SceneRoomSet) == 0) return false;
        var room = _memory.ReadInt(scene + SceneRoom);
        if (room == 0) return false;
        var record = _memory.ReadInt(room + RoomRecord);
        var offset = record - _memory.ReadVariable(Rooms);
        if (record == 0 || offset < 0 || offset % RoomSize != 0 || offset / RoomSize >= _memory.ReadVariable(RoomCount)) return false;
        if (record == _memory.ReadVariable(TitleRoom)) return false;
        var details = _memory.ReadInt(record + RoomDetails);
        if (details == 0 || (_memory.Read(details + DetailsFlags, 1)[0] & TitleFlag) != 0) return false;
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

        bool Complete(int area) => (data[AreaRecords + area * AreaRecordSize + AreaFlags] & AreaComplete) != 0;
        bool TrueBeliever(int area) => data[AreaRecords + area * AreaRecordSize + TrueBeliever1] != 0 ||
                                       data[AreaRecords + area * AreaRecordSize + TrueBeliever2] != 0;
        bool StanLee(int area) => (data[AreaRecords + area * AreaRecordSize + AreaFlags] & StanLeeSaved) != 0;

        for (var index = 0; index < GameData.Levels.Length; index++)
        {
            if (!state.Levels.Contains(index)) continue;
            var level = GameData.Levels[index];
            if (Complete(level.Area))
            {
                await Report(level.Story);
                foreach (var (from, location) in GameData.GivenChecks)
                    if (from == index) await Report(location);
            }
            if (TrueBeliever(level.Area)) await Report(level.TrueBeliever);
            if (StanLee(level.Area)) await Report(level.StanLee);
            var minikits = Math.Min((int)data[AreaRecords + level.Area * AreaRecordSize + MinikitCount], GameData.Minikits);
            for (var number = 0; number < minikits; number++) await Report(level.FirstMinikit + number);
        }
        // The missions and the Bonus Level have no Level Unlock.
        foreach (var mission in GameData.Missions)
        {
            if (Complete(mission.Area)) await Report(mission.Completion);
            if (TrueBeliever(mission.Area)) await Report(mission.TrueBeliever);
            if (StanLee(mission.Area)) await Report(mission.StanLee);
            if ((data[AreaRecords + mission.Area * AreaRecordSize + AreaFinds] & RedBrickFound) != 0) await Report(mission.RedBrick);
        }
        if (Complete(GameData.BonusLevelArea)) await Report(GameData.BonusLevel);
        var bought = _shop!.ReadBought(_memory);
        foreach (var character in GameData.Characters)
            if (character.Price > 0 && bought[_characters!.IdOf(character)] != 0) await Report(character.Location);
        foreach (var (bit, location) in GameData.ExtraChecks)
            if (Bit(BoughtExtras, bit)) await Report(location);

        if (TryReadHubPerilRooms() is { } rooms)
            foreach (var (number, location) in GameData.HubStanLeeChecks)
                if ((data[RoomRecords + rooms[number] * RoomRecordSize + RoomRecordFlags] & RoomStanLee) != 0) await Report(location);
        if (HubPickups.TryReadCollected(_memory) is not { } collected) return;
        foreach (var location in collected) await Report(location);
    }

    /// <summary>The save's numbers of the rooms where Stan Lee is in peril in Manhattan. Null if they are not as expected.</summary>
    private int[]? TryReadHubPerilRooms()
    {
        var definitions = _memory.ReadVariable(AreaDefinitions);
        if (definitions == 0) return null;
        var area = definitions + HubPerils * AreaDefinitionSize;
        var count = GameData.HubStanLeeChecks.Length;
        if (_memory.Read(area + AreaRoomCount, 1)[0] < count) return null;
        var data = _memory.Read(area + AreaRooms, count * 2);
        var rooms = Enumerable.Range(0, count).Select(number => (int)BitConverter.ToInt16(data, number * 2)).ToArray();
        return rooms.All(room => room is >= 0 and < RoomRecordCount) && rooms.Distinct().Count() == count ? rooms : null;
    }

    /// <summary>
    /// Makes received characters playable, and those that are sold but not received not playable. A character that the game gave stays
    /// playable even if it was not received: the story's steps in Manhattan may need it, and taking it away could strand the
    /// save. The game's other mark, that a character was found or is on sale, stays as it is, since collected tokens depend on
    /// it. There is one exception: the game does not put a character on sale that is playable when the level is completed.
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
            if (character.OnSaleAfter < 0 || !received ||
                (data[AreaRecords + character.OnSaleAfter * AreaRecordSize + AreaFlags] & AreaComplete) == 0) continue;
            // Read again: the byte holds seven other characters' bits.
            var address = block + AvailableCharacters + id / 8;
            var bits = _memory.Read(address, 1)[0];
            var wanted = (byte)(bits | 1 << (id % 8));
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
}

/// <summary>
/// The characters' save indices. The game gives them out while it starts, so they come from its own table of the collection,
/// which is in the order of COLLECTION.TXT. Every entry is compared with the data this client was made from.
/// </summary>
internal sealed class CharacterTable
{
    internal const int TablePointer = 0x19AF90C, Count = 0x19AF910;
    // In a record: the save index, the price, and whether it is sold.
    internal const int RecordSize = 48, SaveIndex = 0, Price = 8, Flags = 0xD;
    internal const byte Sold = 0x08;

    private readonly Dictionary<int, int> _ids;

    private CharacterTable(Dictionary<int, int> ids) => _ids = ids;

    /// <summary>The character's save index in this launch.</summary>
    internal int IdOf(CharacterInfo character) => _ids[character.Position];

    /// <summary>Null while the game has not filled the table yet.</summary>
    internal static CharacterTable? TryRead(IGameMemory memory)
    {
        var table = memory.ReadVariable(TablePointer);
        if (table == 0 || memory.ReadVariable(Count) < GameData.CollectionSize) return null;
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
/// The character grid is also the shop. In Manhattan it sells each character that has the save's "found or on sale" mark but is not
/// playable, and items make characters playable. So the grid is shown a copy of the marks in which only the characters
/// bought in this seed are playable. The unlocking itself, which does nothing for a playable character, and the questions about
/// character tokens are sent to replacements that answer from the same copy, for the characters that are sold. Unlocking one
/// notes it there, as the game has no mark of its own for a purchase. Every other caller still sees the received characters.
/// </summary>
internal sealed class HubShopPatch
{
    internal const int MarksPointer = 0x19AF84C;
    internal const int IsUnlocked = 0xBEF790;

    /// <summary>Addresses, inside the grid's instructions, of the pointer's address.</summary>
    internal static readonly int[] Reads =
    {
        0xB51AED,  // The prompt to buy one.
        0xB5359E,  // Whether an entry of the grid is for sale.
    };

    /// <summary>Addresses of the calls to IsUnlocked that ask whether a character token was collected.</summary>
    internal static readonly int[] Questions = { 0x41B2D9, 0x43504D, 0x4354DC, 0x435976, 0x4DE19F };

    /// <summary>The call in the function that unlocks a character, which does nothing when it already is.</summary>
    internal const int Unlocking = 0xBEF954;

    private const int SetSize = GameState.PlayableFromBits;

    // The copy: a bit for each character, then a byte for each one that is bought.
    private readonly int _marks;

    private HubShopPatch(int marks) => _marks = marks;

    internal static HubShopPatch Apply(IGameMemory memory, CharacterTable characters)
    {
        // Another version of the game would differ here.
        foreach (var call in Questions.Append(Unlocking))
        {
            var bytes = memory.Read(memory.At(call), 5);
            if (bytes[0] != 0xE8 || call + 5 + BitConverter.ToInt32(bytes, 1) != IsUnlocked)
                throw new InvalidOperationException($"The game's code at 0x{call:X8} is not the expected call; the shop is not patched.");
        }
        foreach (var read in Reads)
            if (memory.ReadVariable(read) != memory.At(MarksPointer))
                throw new InvalidOperationException($"The game's code at 0x{read:X8} is not the expected read; the shop is not patched.");

        var sold = new byte[SetSize];
        foreach (var id in GameData.Characters.Where(character => character.Price > 0).Select(characters.IdOf))
            sold[id / 8] |= (byte)(1 << (id % 8));
        // A pointer to the copy, then the copy.
        var pointer = memory.AddData(16 + SetSize + GameState.CharacterCount);
        var patch = new HubShopPatch(pointer + 16);
        memory.Write(pointer, BitConverter.GetBytes(patch._marks));
        // The unlocking is sent away first, so that no purchase the grid offers can go unnoticed.
        var original = memory.At(IsUnlocked);
        var bought = patch._marks + SetSize;
        var unlock = memory.AddCode(BuildReplacement(sold, bought, original, add: true));
        var ask = memory.AddCode(BuildReplacement(sold, bought, original, add: false));
        memory.PatchCode(memory.At(Unlocking + 1), unlock - memory.At(Unlocking + 5));
        foreach (var call in Questions) memory.PatchCode(memory.At(call + 1), ask - memory.At(call + 5));
        foreach (var read in Reads) memory.PatchCode(memory.At(read), pointer);
        return patch;
    }

    internal void SetBought(IGameMemory memory, IEnumerable<int> ids)
    {
        var bought = new byte[GameState.CharacterCount];
        foreach (var id in ids) bought[id] = 1;
        memory.Write(_marks + SetSize, bought);
    }

    /// <summary>A byte for each character, not 0 for the bought ones.</summary>
    internal byte[] ReadBought(IGameMemory memory) => memory.Read(_marks + SetSize, GameState.CharacterCount);

    internal void NoteBought(IGameMemory memory, int id)
    {
        if (memory.Read(_marks + SetSize + id, 1)[0] == 0) memory.Write(_marks + SetSize + id, new byte[] { 1 });
    }

    /// <summary>Copies the save's bits, which say who is found or on sale.</summary>
    internal void ShowMarks(IGameMemory memory, byte[] bits)
    {
        if (!memory.Read(_marks, SetSize).AsSpan().SequenceEqual(bits)) memory.Write(_marks, bits);
    }

    /// <summary>
    /// A cdecl function (save index, -1) like the original, which it jumps to for characters that are not sold. The set of
    /// those that are comes first in the function. With <paramref name="add"/>, it also notes the character as bought and
    /// answers whether it was before.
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
        Bytes(0x81, 0xF9); Number(GameState.CharacterCount);  // cmp ecx, 1000
        Bytes(0x73, 0x10);                    // jae original            ; -1 too
        Bytes(0x0F, 0xA3, 0x08);              // bt [eax], ecx
        Bytes(0x73, 0x0B);                    // jnc original
        Bytes(0x31, 0xC0);                    // xor eax, eax
        if (add) Bytes(0xB0, 0x01, 0x86, 0x81);  // mov al, 1; xchg al, [ecx+bought]
        else Bytes(0x90, 0x90, 0x8A, 0x81);      // nop; nop; mov al, [ecx+bought]
        Number(bought);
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
    internal const int BoughtExtrasPointer = 0x19AF8C4;
    // Leads to the Extras: the address of the records, their number, and at +0x10 the flags of those switched on.
    internal const int ExtrasListPointer = 0x14F9FB0;
    // In a record: the address of the Extra's definition, which has its flags at +8, and whether it is switched on.
    internal const int RecordSize = 24, SwitchedOn = 0x16, DefinitionFlags = 8, ActiveFlags = 0x10;

    /// <summary>Addresses, inside the menu's instructions, of the pointer's address.</summary>
    internal static readonly int[] Reads =
    {
        0xBEE714,  // Listing them.
        0xCA6747,  // Choosing one.
    };

    private readonly int _set;

    private ExtrasMenuPatch(int set) => _set = set;

    internal static ExtrasMenuPatch Apply(IGameMemory memory, ulong shown)
    {
        foreach (var read in Reads)
            if (memory.ReadVariable(read) != memory.At(BoughtExtrasPointer))
                throw new InvalidOperationException($"The game's code at 0x{read:X8} is not the expected read; the Extras menu is not patched.");
        // A pointer to the set, then the set.
        var address = memory.AddData(16);
        var patch = new ExtrasMenuPatch(address + 8);
        memory.Write(patch._set, BitConverter.GetBytes(shown));
        memory.Write(address, BitConverter.GetBytes(patch._set));
        foreach (var read in Reads) memory.PatchCode(memory.At(read), address);
        return patch;
    }

    internal void Show(IGameMemory memory, ulong shown)
    {
        if (BitConverter.ToUInt64(memory.Read(_set, 8)) != shown) memory.Write(_set, BitConverter.GetBytes(shown));
    }

    /// <summary>Switches off the given Extras, such as one bought and switched on before the client connected.</summary>
    internal static void SwitchOff(IGameMemory memory, ulong extras)
    {
        var list = memory.ReadVariable(ExtrasListPointer);
        if (list == 0) return;
        var records = memory.ReadInt(list);
        var count = memory.ReadInt(list + 4);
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
/// What was collected and completed in Manhattan. The game keeps it in an object it makes when it loads Manhattan and fills
/// from the save.
/// </summary>
internal static class HubPickups
{
    internal const int ObjectPointer = 0x181BD04;
    // One record for each pickup, in a list for each kind. The kind is also in its flags.
    internal const int RecordSize = 40, Flags = 0x1C, KindMask = 0x380, Collected = 0x400;

    internal static readonly (int List, int Kind, (int Number, long Location)[] Checks)[] Lists =
    {
        (0x40, 0x80, GameData.HubBrickChecks),
        (0x8B0, 0x200, GameData.QuestChecks),
        (0x15A8, 0x280, GameData.PhotoChecks),
        (0x1738, 0x300, GameData.RaceChecks),
    };

    /// <summary>The checks of what is collected. Null while Manhattan is not loaded, or if the object does not hold the expected
    /// kinds.</summary>
    internal static List<long>? TryReadCollected(IGameMemory memory)
    {
        var pickups = memory.ReadVariable(ObjectPointer);
        if (pickups == 0) return null;
        var collected = new List<long>();
        foreach (var (list, kind, checks) in Lists)
        {
            var data = memory.Read(pickups + list, checks.Length * RecordSize);
            foreach (var (number, location) in checks)
            {
                var flags = BitConverter.ToInt32(data, number * RecordSize + Flags);
                if ((flags & KindMask) != kind) return null;
                if ((flags & Collected) != 0) collected.Add(location);
            }
        }
        return collected;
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

    private static readonly int LoadedAt = Process.GetCurrentProcess().MainModule?.BaseAddress.ToInt32() ?? 0;

    public int Base => LoadedAt;

    /// <summary>Where something in the executable is in this launch.</summary>
    internal static int AddressOf(int address) => address - GameMemoryExtensions.PreferredBase + LoadedAt;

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
