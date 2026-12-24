using System.ComponentModel;
using System.Diagnostics;
using System.Runtime.InteropServices;
using Reloaded.Mod.Interfaces;

namespace LegoLotr;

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
/// Reads and writes the game's live copy of its save data (layout in HANDOFF-LEGO-LORD-OF-THE-RINGS.md, "Save layout").
/// Each poll reports new checks, then makes the characters and Studs match the received items.
/// Checks found in a level without its Level Unlock are left unreported: they stay in the save data, so they are
/// reported by the first poll after the unlock arrives. The level itself is never locked, as the story leads
/// through it. What is found in Middle-earth can only be read while Middle-earth is loaded, and is reported then.
/// </summary>
internal sealed class GameState
{
    internal const int SaveBlockPointer = 0x15B86A0;

    // The world being played: world manager -> world -> scene -> room -> the room's record in the table of rooms.
    internal const int WorldManager = 0x15AE0A0, World = 0xB8, NextWorld = 0xBC, Scene = 0x48;
    internal const int SceneRoomSet = 0x49C, SceneRoom = 0x500, RoomRecord = 0x10;
    internal const int Rooms = 0x15BCC28, RoomCount = 0x15BCC34, RoomSize = 0xE0, RoomArea = 0x5B, RoomFlags = 0xD0;
    // The title screen's record, which changes as the films are finished. It belongs to the area of the Prologue, so its area
    // does not give it away, but every title screen has this flag.
    internal const int TitleRoom = 0x15BCC40, TitleFlag = 0x40000000;

    // Offsets in the save block.
    internal const int AreaRecords = 0xA2A8, AreaRecordSize = 24;
    internal const int BlacksmithFlags = 0xAA48;
    internal const int BoughtExtras = 0xAA5C;
    internal const int Studs = 0xAA80;  // 8 bytes.
    // A bit for each character says that completing a level gave it or put it on sale. The bytes say who is playable.
    internal const int AvailableCharacters = 0xCDEC, PlayableCharacters = AvailableCharacters + 0x80, CharacterCount = 1000;
    private const int MainEnd = PlayableCharacters + CharacterCount;

    // Area record fields. True Adventurer has two bytes; the game counts it when either is set.
    internal const int TrueAdventurer1 = 4, TrueAdventurer2 = 5, MinikitCount = 7, AreaFlags = 0xA, TreasureFlags = 0x10,
        DesignFlags = 0x11;
    internal const byte AreaComplete = 0x20, DesignFound = 0x01, TrowelDesignFound = 0x01;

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
            logger.WriteLine("[LegoLotr] Unexpected process layout; game memory access is disabled.");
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
                if (exception.Message != lastError) logger.WriteLine($"[LegoLotr] Game state poll failed: {exception.Message}");
                lastError = exception.Message;
            }
            try { await Task.Delay(PollInterval, cancellationToken); }
            catch (OperationCanceledException) { return; }
        }
    }

    internal async Task PollAsync()
    {
        if (_getState() is not { } state) return;
        // As soon as the game has read its characters, so that the first hub is already right. Without this patch the hubs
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
        var data = _memory.Read(block, MainEnd);

        NotePurchases(data, state);
        _shop.ShowForSale(_memory, ForSale(data));
        await ReportChecksAsync(data, state);
        if (_getState() is not { } current) return;
        ApplyCharacters(block, data, current);
        await PayStudsAsync(block, current);
        ApplyExtras(data, current);  // Last, so that a failure here stops nothing else.
    }

    private bool IsPlaying()
    {
        var manager = _memory.ReadVariable(WorldManager);
        if (manager == 0 || ReadInt(manager + NextWorld) != 0) return false;
        var world = ReadInt(manager + World);
        if (world == 0) return false;
        var scene = ReadInt(world + Scene);
        if (scene == 0 || ReadInt(scene + SceneRoomSet) == 0) return false;
        var room = ReadInt(scene + SceneRoom);
        if (room == 0) return false;
        var record = ReadInt(room + RoomRecord);
        var offset = record - _memory.ReadVariable(Rooms);
        if (record == 0 || offset < 0 || offset % RoomSize != 0 || offset / RoomSize >= _memory.ReadVariable(RoomCount)) return false;
        if (record == _memory.ReadVariable(TitleRoom) || (ReadInt(record + RoomFlags) & TitleFlag) != 0) return false;
        // Anything else is in no area or in one after the game's own.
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
            if (data[record + TrueAdventurer1] != 0 || data[record + TrueAdventurer2] != 0) await Report(level.TrueAdventurer);
            var minikits = Math.Min((int)data[record + MinikitCount], GameData.Minikits);
            for (var number = 0; number < minikits; number++) await Report(level.FirstMinikit + number);
            for (var number = 0; number < GameData.Treasures; number++)
                if (Bit(record + TreasureFlags, number)) await Report(level.FirstTreasure + number);
            if ((data[record + DesignFlags] & DesignFound) != 0) await Report(level.Design);
        }
        if (IsComplete(data, GameData.BonusLevelArea)) await Report(GameData.BonusLevel);
        var bought = _shop!.ReadBought(_memory);
        foreach (var character in GameData.Characters)
        {
            if (character.Starting) continue;
            if (character.Price > 0)
            {
                if (HubShopPatch.Has(bought, _characters!.IdOf(character))) await Report(character.Location);
            }
            // The Bonus Level has no Level Unlock.
            else if ((character.Level >= GameData.Levels.Length || state.Levels.Contains(character.Level)) &&
                     IsComplete(data, character.Area)) await Report(character.Location);
        }
        foreach (var (bit, location) in GameData.ExtraChecks)
            if (Bit(BoughtExtras, bit)) await Report(location);

        if ((data[BlacksmithFlags] & TrowelDesignFound) != 0)
            await Report(GameData.HubDesignChecks.First(design => design.Number == GameData.TrowelDesign).Location);
        if (HubPickups.TryRead(_memory) is { } pickups)
        {
            foreach (var number in pickups.Bricks) await Report(GameData.FirstHubBrick + number);
            foreach (var number in pickups.Quests) await Report(GameData.FirstQuest + number);
            foreach (var (number, location) in GameData.HubDesignChecks)
                if (pickups.Designs.Contains(number)) await Report(location);
        }
        foreach (var item in Backpack.OwnedItems(_memory))
            if (GameData.ForgeChecks.TryGetValue(item, out var location)) await Report(location);
    }

    /// <summary>
    /// The characters a player can buy or has bought. The game puts a level's characters on sale when it is completed. The
    /// Blacksmith has no level and is always on sale.
    /// </summary>
    private static bool IsOnSale(byte[] data, CharacterInfo character) =>
        character.Price > 0 && (character.Area < 0 || IsComplete(data, character.Area));

    /// <summary>
    /// The save's marks for characters as the shop should see them: a sold character is available once it is on sale, and
    /// unlocked once it is bought. The rest are as in the save.
    /// </summary>
    private byte[] ForSale(byte[] data)
    {
        var marks = data[AvailableCharacters..MainEnd];
        var bought = _shop!.ReadBought(_memory);
        foreach (var character in GameData.Characters)
        {
            if (character.Price == 0) continue;
            var id = _characters!.IdOf(character);
            var mask = (byte)(1 << (id % 8));
            marks[id / 8] = (byte)(IsOnSale(data, character) ? marks[id / 8] | mask : marks[id / 8] & ~mask);
            marks[PlayableCharacters - AvailableCharacters + id] = HubShopPatch.Has(bought, id) ? (byte)1 : (byte)0;
        }
        return marks;
    }

    private static bool IsComplete(byte[] data, int area) =>
        (data[AreaRecords + area * AreaRecordSize + AreaFlags] & AreaComplete) != 0;

    private void ApplyCharacters(int block, byte[] data, ReceivedState state)
    {
        var bought = _shop!.ReadBought(_memory);
        foreach (var character in GameData.Characters)
        {
            var id = _characters!.IdOf(character);
            // Logic counts on all three starting characters.
            var received = character.Starting || state.Characters.Contains(character.Position);
            var playable = received ? (byte)1 : (byte)0;
            if (data[PlayableCharacters + id] != playable) _memory.Write(block + PlayableCharacters + id, new[] { playable });

            // The bit without the byte is how the game marks a character as for sale. So it goes from one that is bought or
            // given by a level but not received, or the character menu would sell it. A level not completed yet still has to
            // set it, and the game skips that for a character that is playable already.
            if (!received && character.Area >= 0 && !IsComplete(data, character.Area)) continue;
            var hasBought = character.Price > 0 && HubShopPatch.Has(bought, id);
            // The game never marks the Blacksmith itself.
            if (!received && character.Area < 0 && !hasBought) continue;
            var available = received || character.Price > 0 && !hasBought;
            // Read again: the byte holds seven other characters' bits.
            var address = block + AvailableCharacters + id / 8;
            var mask = (byte)(1 << (id % 8));
            var bits = _memory.Read(address, 1)[0];
            var wanted = (byte)(available ? bits | mask : bits & ~mask);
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
    internal const int TablePointer = 0x15BC6A4, Count = 0x15BC6A8;
    // In a record: the save index, the area that gives it or puts it on sale, the price, and whether it is sold.
    internal const int RecordSize = 48, SaveIndex = 0, Area = 5, Price = 8, Flags = 0xC;
    internal const byte Sold = 0x04;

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
            if (id is < 0 or >= GameState.CharacterCount || (sbyte)data[record + Area] != character.Area || sold != character.Price > 0 ||
                sold && BitConverter.ToInt32(data, record + Price) != character.Price || ids.ContainsValue(id))
                throw new InvalidOperationException(
                    $"Entry {character.Position} of the game's collection is not the expected character; characters are not changed.");
            ids[character.Position] = id;
        }
        return new CharacterTable(ids);
    }
}

/// <summary>
/// Middle-earth sells a character only while "is this character unlocked?" is false, and items make that true. This sends
/// the calls behind the shop, and the unlocking itself, to replacements for the characters that are sold. They answer from
/// a set the client keeps of the characters bought in this seed, as the game has no mark of its own for that, and unlocking one
/// adds it to the set. The shop also reads the save's marks directly in places; those are sent to a copy the client keeps.
/// Every other caller (Free Play, the character grid, puzzles) still sees the received characters.
/// </summary>
internal sealed class HubShopPatch
{
    internal const int IsUnlocked = 0x9DFBC0;
    /// <summary>Holds the address of the save's marks: a bit for each available character, then a byte for each playable one.</summary>
    internal const int MarksPointer = 0x15BC5DC;
    internal const int MarksSize = GameState.PlayableCharacters - GameState.AvailableCharacters + GameState.CharacterCount;

    /// <summary>Addresses of the calls to IsUnlocked that only ask.</summary>
    internal static readonly int[] Questions =
    {
        0x433B19,  // Listing who is still for sale.
        0x436560,  // The prompt to buy one.
        0xC21300,  // The scripts' "Purchased" condition.
        0xC540B2,  // Choosing who walks around to be bought.
    };

    /// <summary>The call in the function that unlocks a character, which does nothing when it already is.</summary>
    internal const int Unlocking = 0x9DFD84;

    /// <summary>Addresses, inside instructions of the shop, of the marks pointer's address.</summary>
    internal static readonly int[] MarksReads =
    {
        0x4A3B82,  // Showing one that is for sale.
        0xC50456,  // Whether one may walk around to be bought.
        0xC5403B,  // Choosing who does.
    };

    private const int SetSize = (GameState.CharacterCount + 31) / 32 * 4;

    private readonly int _bought, _marks;

    private HubShopPatch(int bought, int marks) => (_bought, _marks) = (bought, marks);

    internal static HubShopPatch Apply(IGameMemory memory, CharacterTable characters)
    {
        // Another version of the game would differ here.
        foreach (var call in Questions.Append(Unlocking))
        {
            var bytes = memory.Read(memory.At(call), 5);
            if (bytes[0] != 0xE8 || call + 5 + BitConverter.ToInt32(bytes, 1) != IsUnlocked)
                throw new InvalidOperationException($"The game's code at 0x{call:X8} is not the expected call; the shop is not patched.");
        }
        foreach (var read in MarksReads)
            if (memory.ReadVariable(read) != memory.At(MarksPointer))
                throw new InvalidOperationException($"The game's code at 0x{read:X8} is not the expected read; the shop is not patched.");
        var sold = SetOf(GameData.Characters.Where(character => character.Price > 0).Select(characters.IdOf));
        var patch = new HubShopPatch(memory.AddData(SetSize), memory.AddData(MarksSize));
        // Until a save is read, the copy of the marks has nobody for sale.
        var pointer = memory.AddData(4);
        memory.Write(pointer, BitConverter.GetBytes(patch._marks));
        // The unlocking is sent away first, so that no purchase the hub offers can go unnoticed.
        var original = memory.At(IsUnlocked);
        var unlock = memory.AddCode(BuildReplacement(sold, patch._bought, original, add: true));
        var ask = memory.AddCode(BuildReplacement(sold, patch._bought, original, add: false));
        memory.PatchCode(memory.At(Unlocking + 1), unlock - memory.At(Unlocking + 5));
        foreach (var call in Questions) memory.PatchCode(memory.At(call + 1), ask - memory.At(call + 5));
        foreach (var read in MarksReads) memory.PatchCode(memory.At(read), pointer);
        return patch;
    }

    private static byte[] SetOf(IEnumerable<int> ids)
    {
        var set = new byte[SetSize];
        foreach (var id in ids) set[id / 8] |= (byte)(1 << (id % 8));
        return set;
    }

    internal void SetBought(IGameMemory memory, IEnumerable<int> ids) => memory.Write(_bought, SetOf(ids));

    /// <summary>Gives the shop these marks instead of the save's.</summary>
    internal void ShowForSale(IGameMemory memory, byte[] marks)
    {
        if (!memory.Read(_marks, MarksSize).AsSpan().SequenceEqual(marks)) memory.Write(_marks, marks);
    }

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
        Bytes(0x81, 0xF9); Number(GameState.CharacterCount);  // cmp ecx, 1000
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
    internal const int BoughtExtrasPointer = 0x15BC658;
    // Leads to the Extras: the address of the records, their number, and at +0x10 the flags of those switched on.
    internal const int ExtrasListPointer = 0x13AD678;
    // In a record: the address of the Extra's definition, which has its flags at +8, and whether it is switched on.
    internal const int RecordSize = 24, SwitchedOn = 0x16, DefinitionFlags = 8, ActiveFlags = 0x10;

    /// <summary>Addresses, inside the menu's instructions, of the pointer's address.</summary>
    internal static readonly int[] Reads =
    {
        0x9DCC5B, 0x9DCC74, 0x9DCDC9, 0x9DCDE3,  // Listing them.
        0xAAC9BA,  // Choosing one.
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
        int Int(int address) => BitConverter.ToInt32(memory.Read(address, 4));
        var list = memory.ReadVariable(ExtrasListPointer);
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
/// What was collected in Middle-earth. The game keeps it in an object that exists only while Middle-earth is loaded; at
/// other times the save has it in a form of its own.
/// </summary>
internal sealed record HubPickups(IReadOnlyList<int> Bricks, IReadOnlyList<int> Quests, IReadOnlyList<int> Designs)
{
    internal const int ObjectPointer = 0x13CAA94, Vtable = 0xE1F37C;
    // The records in the object, in the order of the pickups' numbers.
    internal const int RecordSize = 0x40, BrickRecords = 0x558, QuestRecords = 0x25D8, DesignRecords = 0x2D58, Flags = 0x18;
    internal const int Collected = 0x400, KindShift = 7, KindMask = 7, Brick = 1, Design = 2, Quest = 4;

    /// <summary>Null while Middle-earth is not loaded.</summary>
    internal static HubPickups? TryRead(IGameMemory memory)
    {
        int Int(int address) => BitConverter.ToInt32(memory.Read(address, 4));
        var pickups = memory.ReadVariable(ObjectPointer);
        if (pickups == 0 || Int(pickups) != memory.At(Vtable)) return null;
        int[] Read(int records, int count, int kind)
        {
            var data = memory.Read(pickups + records, count * RecordSize);
            return Enumerable.Range(0, count).Where(number =>
            {
                var flags = BitConverter.ToInt32(data, number * RecordSize + Flags);
                return (flags >> KindShift & KindMask) == kind && (flags & Collected) != 0;
            }).ToArray();
        }
        // The last design is the blacksmith's own.
        return new HubPickups(Read(BrickRecords, GameData.HubBricks, Brick), Read(QuestRecords, GameData.Quests, Quest),
            Read(DesignRecords, GameData.TrowelDesign, Design));
    }
}

/// <summary>
/// The treasures and Mithril items the player owns. The game stores them by the number of their item type, which depends
/// on the files that are loaded, so their names are looked up the way the game does.
/// </summary>
internal static class Backpack
{
    internal const int OwnerPointer = 0x13CB62C, Slots = 0x70, SlotCount = 96, SlotSize = 8, Owned = 4;
    internal const int ItemFilesPointer = 0x15BCC18;
    internal const int ItemTypeSize = 0x1E8, NameSize = 24;

    internal static IEnumerable<string> OwnedItems(IGameMemory memory)
    {
        int Int(int address) => BitConverter.ToInt32(memory.Read(address, 4));
        var owner = memory.ReadVariable(OwnerPointer);
        var slots = owner == 0 ? 0 : Int(owner + Slots);
        if (slots == 0) yield break;
        var data = memory.Read(slots, SlotCount * SlotSize);
        var owned = Enumerable.Range(0, SlotCount).Where(slot => data[slot * SlotSize + Owned] != 0)
            .Select(slot => BitConverter.ToInt32(data, slot * SlotSize)).Where(type => type >= 0).ToArray();
        if (owned.Length == 0) yield break;

        // Each file holds a table of item types; the numbers count on from one table to the next.
        var files = new List<(int First, int Count, int Types)>();
        var next = 0;
        var list = memory.ReadVariable(ItemFilesPointer);
        if (list == 0) yield break;
        for (var node = Int(list + 4); node != 0 && files.Count < 64; node = Int(node))
        {
            var file = Int(node + 8);
            var world = file == 0 ? 0 : Int(file + 4);
            var scene = world == 0 ? 0 : Int(world + GameState.Scene);
            if (scene == 0 || Int(scene + GameState.SceneRoomSet) == 0) yield break;  // Still loading: the numbers are not final.
            var table = Int(Int(scene + GameState.SceneRoom));
            if (table == 0) continue;
            files.Add((next, Int(table + 4), Int(table)));
            next += Int(table + 4);
        }
        foreach (var type in owned)
            foreach (var (first, count, types) in files)
                if (type >= first && type < first + count)
                {
                    var name = memory.Read(types + (type - first) * ItemTypeSize, NameSize);
                    var length = Array.IndexOf(name, (byte)0);
                    yield return System.Text.Encoding.ASCII.GetString(name, 0, length < 0 ? NameSize : length);
                }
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
