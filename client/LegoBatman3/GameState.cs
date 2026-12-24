using System.ComponentModel;
using System.Diagnostics;
using System.Runtime.InteropServices;
using Reloaded.Mod.Interfaces;

namespace LegoBatman3;

/// <summary>What the game should reflect from the items received so far (see CheckStore).</summary>
internal sealed record ReceivedState(
    string? Session,  // The slot and seed.
    IReadOnlySet<int> Levels,
    IReadOnlySet<int> Characters,  // By position in COLLECTION.TXT.
    IReadOnlySet<long> CheckedLocations,
    long PendingStuds,
    IReadOnlySet<int>? Extras);  // By number; null when this seed leaves Extras as in the normal game.

/// <summary>The game's memory. Tests put a simulated game behind it.</summary>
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
/// Reads and writes the game's live list of collectables, which its saves are made from (layout in
/// HANDOFF-LEGO-BATMAN-3.md, "Collectables"). Each poll reports new checks, then makes the characters, Extras and Studs
/// match the received items.
/// Checks found in a level without its Level Unlock are left unreported: they stay in the save, so they are
/// reported by the first poll after the unlock arrives. The level itself is never locked, as the story leads
/// through it.
/// </summary>
internal sealed class GameState
{
    // The world being played: world manager -> world -> scene -> room -> the room's level.
    internal const int WorldManager = 0x1D9AD50, World = 0xD4, NextWorld = 0xD8, Scene = 0x7C;
    internal const int SceneLoaded = 0x68C, SceneRoom = 0x714, RoomLevel = 0xC;
    // Areas and levels are kept in blocks: a block's address is at (first + 20 x block).
    internal const int AreaBlocks = 0x1DCA7A8, AreasPerBlock = 100, AreaSize = 0x2F0, AreaName = 0x4C;
    internal const int LevelBlocks = 0x1DD8E78, LevelsPerBlock = 2000, LevelSize = 0x60, LevelName = 0x40, LevelArea = 0x54;
    internal const int BlockSize = 20;
    // A name's object: the length, and the address of the text.
    internal const int NameLength = 0x16, NameText = 0x18;
    // The hub is the first area after the loading screen; the levels and the bonus level end the game's own.
    internal const int FirstArea = 1, LastArea = 21;
    // The levels of the title screen start with this. They belong to the first level's area.
    internal const string TitleLevels = "Titles";

    // Studs: total with this visit's, the saved ones, and a flag saying that the total is set.
    internal const int StudsPointer = 0x1C3FC34, StudCounter = 0x88, SavedStuds = 0x18, StudsSet = 0x28;

    private static readonly TimeSpan PollInterval = TimeSpan.FromMilliseconds(250);

    private readonly IGameMemory _memory;
    private readonly Func<ReceivedState?> _getState;
    private readonly Func<long, Task> _report;
    private readonly Func<long, Task> _studsPaid;
    private readonly Dictionary<int, uint[]> _statesOf = new();
    private Dictionary<int, int>? _characterIds;
    private HubShopPatch? _shop;
    private string? _shopSession;
    private ExtrasMenuPatch? _extrasMenu;
    private HashSet<long> _boughtExtras = new();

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
            logger.WriteLine("[LegoBatman3] Unexpected process layout; game memory access is disabled.");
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
                if (exception.Message != lastError) logger.WriteLine($"[LegoBatman3] Game state poll failed: {exception.Message}");
                lastError = exception.Message;
            }
            try { await Task.Delay(PollInterval, cancellationToken); }
            catch (OperationCanceledException) { return; }
        }
    }

    internal async Task PollAsync()
    {
        if (_getState() is not { } state) return;
        // From the first world on, the title screen's, so that the first hub is already right.
        var manager = _memory.ReadVariable(WorldManager);
        if (manager == 0 || ReadInt(manager + World) == 0) return;
        var playing = IsPlaying(manager);
        if (!playing && _shop is not null && _shopSession == state.Session) return;

        var collectables = Collectables.Read(_memory);
        // Without this patch the hubs would not sell a received character, so a failure here stops the poll.
        if (_shop is null)
        {
            _characterIds ??= ReadCharacterIds(collectables);
            _shop = HubShopPatch.Apply(_memory, _characterIds);
        }
        // Another seed on the same server starts without the purchases of the one before.
        if (_shopSession is null || _shopSession != state.Session)
        {
            _shop.SetBought(_memory, GameData.Characters
                .Where(character => IsTracked(character) && state.CheckedLocations.Contains(character.Location))
                .Select(character => _characterIds![character.Position]));
            _shopSession = state.Session;
        }
        // On the title screen the list does not hold a save yet, and while a room loads a save may be on its way in.
        if (!playing) return;

        NoteObtained(collectables, state);
        await ReportChecksAsync(collectables, state);
        if (_getState() is not { } current) return;
        ApplyCharacters(collectables, current);
        await PayStudsAsync(current);
        ApplyExtras(collectables, current);  // Last, so that a failure here stops nothing else.
    }

    private bool IsPlaying(int manager)
    {
        if (ReadInt(manager + NextWorld) != 0) return false;
        var scene = ReadInt(ReadInt(manager + World) + Scene);
        if (scene == 0 || ReadInt(scene + SceneLoaded) == 0) return false;
        var room = ReadInt(scene + SceneRoom);
        if (room == 0) return false;
        var level = ReadInt(room + RoomLevel);
        // The areas after the game's own are its makers' tests. Those of DLC are in blocks of their own.
        if (level == 0 || ReadShort(level + LevelArea) is not (>= FirstArea and <= LastArea or >= AreasPerBlock)) return false;
        var name = ReadInt(level + LevelName);
        if (name == 0 || ReadShort(name + NameLength) <= 1) return false;
        return ReadText(ReadInt(name + NameText), TitleLevels.Length) is { } start &&
            !start.Equals(TitleLevels, StringComparison.OrdinalIgnoreCase);
    }

    /// <summary>
    /// The characters' indices, by position in COLLECTION.TXT. The game gives the indices out while it starts, so they come from
    /// its own collection records. Every character is compared with the data this client was made from.
    /// </summary>
    private Dictionary<int, int> ReadCharacterIds(Collectables collectables)
    {
        var ids = new Dictionary<int, int>();
        foreach (var character in GameData.Characters)
        {
            if (!collectables.TryGet(GameData.CharacterType, character.Name, out var collectable))
                throw new InvalidOperationException($"The game does not list character {character.Position} yet.");
            var record = ReadInt(collectable.Definition + Collectables.CollectionRecord);
            var data = _memory.Read(record, Collectables.RecordFlags + 1);
            var id = BitConverter.ToInt16(data, 0);
            var sold = (data[Collectables.RecordFlags] & Collectables.Sold) != 0;
            if (id is < 0 or >= HubShopPatch.CharacterCount || ids.ContainsValue(id) || sold != character.Price > 0 ||
                sold && BitConverter.ToInt32(data, Collectables.RecordPrice) != character.Price)
                throw new InvalidOperationException(
                    $"Character {character.Position} in the game's collection is not the expected one; characters are not changed.");
            ids[character.Position] = id;
        }
        return ids;
    }

    /// <summary>Whether the client keeps its own note of when the game gave or sold this character.</summary>
    private static bool IsTracked(CharacterInfo character) => character.Source != CharacterSource.Level;

    /// <summary>
    /// The shop patch notes every purchase as the game makes it, and the characters the hubs give. One that is unlocked without
    /// having been received was obtained too, before the patch was in place.
    /// </summary>
    private void NoteObtained(Collectables collectables, ReceivedState state)
    {
        foreach (var character in GameData.Characters)
            if (IsTracked(character) && !state.Characters.Contains(character.Position) &&
                collectables.TryGet(GameData.CharacterType, character.Name, out var collectable) && collectable.Collected)
                _shop!.NoteBought(_memory, _characterIds![character.Position]);
    }

    private async Task ReportChecksAsync(Collectables collectables, ReceivedState state)
    {
        // Everything found, with the level that holds it back or -1.
        var found = new Dictionary<long, int>();
        foreach (var check in GameData.Checks)
            if (collectables.TryGet(check.Type, check.Name, out var collectable) && collectable.Collected)
                found[check.Location] = check.Level;

        // Which Minikits of a level were found does not matter, only how many.
        var minikits = new int[GameData.Levels.Length];
        foreach (var minikit in collectables.OfType(GameData.MinikitType))
            if (minikit.Collected && LevelOf(minikit) is >= 0 and var level && minikits[level] < GameData.Minikits)
                found[GameData.Levels[level].FirstMinikit + minikits[level]++] = level;
        foreach (var peril in collectables.OfType(GameData.PerilType))
            if (peril.Collected && LevelOf(peril) is >= 0 and var level) found[GameData.Levels[level].Peril] = level;

        var bought = _shop!.ReadBought(_memory);
        foreach (var character in GameData.Characters)
        {
            if (IsTracked(character) && HubShopPatch.Has(bought, _characterIds![character.Position]) || character.Source switch
                {
                    CharacterSource.Level or CharacterSource.Story => found.ContainsKey(GameData.StoryLocations[character.Level]),
                    CharacterSource.Perils => GameData.PerilLocations.All(found.ContainsKey),
                    CharacterSource.Quests => GameData.QuestLocations.All(found.ContainsKey),
                    _ => false,
                })
                found[character.Location] = character.Source == CharacterSource.Level ? character.Level : -1;
        }

        // Switching on an Extra marks it as bought for a moment (see ExtrasMenuPatch), so it has to be bought in two polls.
        var boughtExtras = GameData.Extras.Where(extra =>
            collectables.TryGet(GameData.ExtraType, extra.Name, out var collectable) && collectable.Collected)
            .Select(extra => extra.Location).ToHashSet();
        foreach (var location in boughtExtras)
            if (_boughtExtras.Contains(location)) found[location] = -1;
        _boughtExtras = boughtExtras;

        foreach (var (location, level) in found)
            if ((level < 0 || state.Levels.Contains(level)) && !state.CheckedLocations.Contains(location)) await _report(location);
    }

    private readonly Dictionary<int, int> _levelOfArea = new();

    /// <summary>The index in GameData.Levels of the level a collectable belongs to, or -1.</summary>
    private int LevelOf(Collectable collectable)
    {
        var area = collectable.Area;
        if (area < 0 && collectable.Level >= 0) area = ReadShort(Record(LevelBlocks, LevelsPerBlock, LevelSize, collectable.Level) + LevelArea);
        if (area < 0) return -1;
        if (_levelOfArea.TryGetValue(area, out var level)) return level;
        var name = ReadText(Record(AreaBlocks, AreasPerBlock, AreaSize, area) + AreaName, 64) ?? "";
        return _levelOfArea[area] =
            Array.FindIndex(GameData.Levels, info => info.Area.Equals(name, StringComparison.OrdinalIgnoreCase));
    }

    private int Record(int blocks, int perBlock, int size, int index) =>
        _memory.ReadVariable(blocks + index / perBlock * BlockSize) + index % perBlock * size;

    private void ApplyCharacters(Collectables collectables, ReceivedState state)
    {
        var bought = _shop!.ReadBought(_memory);
        foreach (var character in GameData.Characters)
        {
            // Logic counts on both starting characters.
            var received = character.Starting || state.Characters.Contains(character.Position);
            // One still to be bought keeps the game's own state: not found yet, or for sale.
            var toBuy = character.Source == CharacterSource.Shop && !HubShopPatch.Has(bought, _characterIds![character.Position]);
            SetCharacter(collectables, character.Name, received, toBuy);
        }
        foreach (var (name, position) in GameData.LinkedCharacters)
            SetCharacter(collectables, name, state.Characters.Contains(position), false);
    }

    private void SetCharacter(Collectables collectables, uint name, bool received, bool toBuy)
    {
        if (!collectables.TryGet(GameData.CharacterType, name, out var character)) return;
        // Read again, as the game may have changed it since.
        character = Collectable.Read(_memory, character.Address);
        if (!received && toBuy && !character.Collected) return;
        var states = StatesOf(character);
        var state = states[received ? Collectables.CollectedState : Collectables.LockedState];
        if (character.PendingState != state || character.State != state)
            _memory.Write(character.Address + Collectable.StatesOffset,
                BitConverter.GetBytes(state).Concat(BitConverter.GetBytes(state)).ToArray());
        var flags = (byte)(received ? character.Flags | Collectable.Committed : character.Flags & ~Collectable.CollectedMask);
        if (flags != character.Flags) _memory.Write(character.Address + Collectable.FlagsOffset, new[] { flags });
    }

    /// <summary>The names of a collectable's states, in order.</summary>
    private uint[] StatesOf(Collectable collectable)
    {
        if (_statesOf.TryGetValue(collectable.Definition, out var states)) return states;
        var list = ReadInt(collectable.Definition + Collectables.StateList);
        var count = ReadInt(list);
        if (count is < 3 or > 16) throw new InvalidOperationException("A collectable's states are not the expected ones.");
        var data = _memory.Read(ReadInt(list + 8), count * 4);
        return _statesOf[collectable.Definition] =
            Enumerable.Range(0, count).Select(index => BitConverter.ToUInt32(data, index * 4)).ToArray();
    }

    /// <summary>
    /// The save keeps which Extras were bought, for the shop, the checks and the game's own completion. The pause menu
    /// offers the received ones instead, and an Extra that was not received is switched off.
    /// </summary>
    private void ApplyExtras(Collectables collectables, ReceivedState state)
    {
        if (state.Extras is null && _extrasMenu is null) return;
        var extras = GameData.Extras.Select(extra => collectables.TryGet(GameData.ExtraType, extra.Name, out var collectable)
            ? collectable : throw new InvalidOperationException("The game does not list every Extra.")).ToArray();
        var shown = extras.Select((extra, number) => state.Extras?.Contains(number) ?? extra.Collected).ToArray();
        // The table is filled before the menu is sent to it.
        if (_extrasMenu is null) _extrasMenu = ExtrasMenuPatch.Apply(_memory, shown);
        else _extrasMenu.Show(_memory, shown);
        if (state.Extras is null) return;

        var changed = false;
        for (var number = 0; number < extras.Length; number++)
        {
            if (shown[number] || !IsSwitchedOn(extras[number])) continue;
            var off = BitConverter.GetBytes(StatesOf(extras[number])[Collectables.CollectedState]);
            _memory.Write(extras[number].Address + Collectable.StatesOffset, off.Concat(off).ToArray());
            changed = true;
        }
        if (!changed) return;
        // What is switched on also stands in one set of flags, which the game puts together like this.
        var active = 0UL;
        foreach (var extra in collectables.OfType(GameData.ExtraType))
            if (IsSwitchedOn(Collectable.Read(_memory, extra.Address)))
                active |= BitConverter.ToUInt64(
                    _memory.Read(ReadInt(extra.Definition + Collectables.ExtraRecord) + Collectables.ExtraFlags, 8));
        _memory.Write(_memory.ReadVariable(ExtrasMenuPatch.Manager) + ExtrasMenuPatch.ActiveFlags, BitConverter.GetBytes(active));
    }

    private bool IsSwitchedOn(Collectable extra)
    {
        var states = StatesOf(extra);
        return states.Length > Collectables.SwitchedOnState &&
            (extra.State == states[Collectables.SwitchedOnState] || extra.PendingState == states[Collectables.SwitchedOnState]);
    }

    private async Task PayStudsAsync(ReceivedState state)
    {
        if (state.PendingStuds <= 0) return;
        var holder = _memory.ReadVariable(StudsPointer);
        var counter = holder == 0 ? 0 : ReadInt(holder + StudCounter);
        if (counter == 0) return;
        // As the game sets them: the saved Studs, then the total, which every spending and finding goes to.
        var studs = BitConverter.GetBytes(BitConverter.ToUInt64(_memory.Read(counter + SavedStuds + 8, 8)) + (ulong)state.PendingStuds);
        if (ReadInt(counter + StudsSet) == 0) _memory.Write(counter + StudsSet, BitConverter.GetBytes(2));
        _memory.Write(counter + SavedStuds, studs.Concat(studs).ToArray());
        await _studsPaid(state.PendingStuds);
    }

    private int ReadInt(int address) => BitConverter.ToInt32(_memory.Read(address, 4));

    private int ReadShort(int address) => BitConverter.ToInt16(_memory.Read(address, 2));

    /// <summary>A text of the game, or as much of it as fits <paramref name="size"/>; null if there is none.</summary>
    private string? ReadText(int address, int size)
    {
        if (address == 0) return null;
        var text = System.Text.Encoding.Latin1.GetString(_memory.Read(address, size));
        var end = text.IndexOf('\0');
        return end < 0 ? text : text[..end];
    }
}

/// <summary>One thing the game can collect, as its list has it.</summary>
internal readonly record struct Collectable(
    int Address, int Next, int Level, int Area, byte Flags, int Definition, uint Name, uint PendingState, uint State)
{
    internal const int Size = 0x34, FlagsOffset = 0x14, StatesOffset = 0x2C;
    // The second bit is for something found in a level that is not finished yet; the game counts either.
    internal const byte Committed = 0x01, CollectedMask = 0x03;

    internal bool Collected => (Flags & CollectedMask) != 0;

    internal static Collectable Read(IGameMemory memory, int address)
    {
        var data = memory.Read(address, Size);
        int Int(int offset) => BitConverter.ToInt32(data, offset);
        return new(address, Int(4), Int(0xC), Int(0x10), data[FlagsOffset], Int(0x20), (uint)Int(0x24), (uint)Int(StatesOffset),
            (uint)Int(StatesOffset + 4));
    }
}

/// <summary>The game's list of collectables: linked lists, one for each type.</summary>
internal sealed class Collectables
{
    internal const int Registry = 0x1C3FB84, FirstType = 0x74;
    // In a type.
    internal const int NextType = 8, TypeName = 0xC, FirstOfType = 0x10;
    // In a definition: the names of its states, an Extra's record, and a character's record in the collection.
    internal const int StateList = 0x1C, ExtraRecord = 0x20, CollectionRecord = 0x2C;
    internal const int LockedState = 0, CollectedState = 2, SwitchedOnState = 3;
    // In a character's record, which starts with its index, and in an Extra's.
    internal const int RecordPrice = 8, RecordFlags = 0x1C, ExtraFlags = 8;
    internal const byte Sold = 0x02;
    // Far more than the game has, in case the list is read while it changes.
    private const int MostTypes = 100, MostOfType = 10_000;

    private readonly Dictionary<uint, List<Collectable>> _types = new();
    private readonly Dictionary<(uint Type, uint Name), Collectable> _byName = new();

    internal static Collectables Read(IGameMemory memory)
    {
        int Int(int address) => BitConverter.ToInt32(memory.Read(address, 4));
        var result = new Collectables();
        var registry = memory.ReadVariable(Registry);
        if (registry == 0) throw new InvalidOperationException("The game has no list of collectables yet.");
        var type = Int(registry + FirstType);
        for (var types = 0; type != 0 && types < MostTypes; types++, type = Int(type + NextType))
        {
            var name = (uint)Int(type + TypeName);
            var list = result._types[name] = new List<Collectable>();
            for (var address = Int(type + FirstOfType); address != 0 && list.Count < MostOfType; address = list[^1].Next)
            {
                var collectable = Collectable.Read(memory, address);
                list.Add(collectable);
                result._byName[(name, collectable.Name)] = collectable;
            }
        }
        return result;
    }

    internal IReadOnlyList<Collectable> OfType(uint type) => _types.TryGetValue(type, out var list) ? list : Array.Empty<Collectable>();

    internal bool TryGet(uint type, uint name, out Collectable collectable) => _byName.TryGetValue((type, name), out collectable);
}

/// <summary>
/// A hub sells a character only while "is this character unlocked?" is false, and items make that true. This sends the
/// calls behind the hubs' shop, and the unlocking itself, to replacements for the characters whose unlocking is a check. They
/// go by a set the client keeps of the characters obtained in this seed, as the game has no mark of its own for that, and
/// unlocking one adds it to the set. Every other caller (Free Play, the character grid, puzzles) still sees the received
/// characters.
/// </summary>
internal sealed class HubShopPatch
{
    internal const int IsUnlocked = 0xF4C420, Unlock = 0x10774E0;

    /// <summary>More than the game has. A set has a bit for each character's index.</summary>
    internal const int CharacterCount = 2048;

    /// <summary>Addresses of the calls to IsUnlocked that only ask.</summary>
    internal static readonly int[] Questions =
    {
        0x109145A, 0x10914CE,  // Which characters walk around a hub to be bought.
        0x108B6CE,  // The scripts' "Purchased" condition.
        0x10828AD,  // The prompt to buy one.
    };

    /// <summary>The calls to Unlock: buying a character, which the game charges if the answer is true, and being given one.</summary>
    internal static readonly int[] Unlockings = { 0x10775A8, 0x107760C };

    private const int SetSize = CharacterCount / 8;

    private readonly int _bought;

    private HubShopPatch(int bought) => _bought = bought;

    internal static HubShopPatch Apply(IGameMemory memory, IReadOnlyDictionary<int, int> ids)
    {
        foreach (var call in Questions) GameCode.CheckCall(memory, call, IsUnlocked);
        foreach (var call in Unlockings) GameCode.CheckCall(memory, call, Unlock);
        byte[] SetWhere(Func<CharacterInfo, bool> condition) =>
            SetOf(GameData.Characters.Where(condition).Select(character => ids[character.Position]));
        var patch = new HubShopPatch(memory.AddData(SetSize));
        // The unlocking is sent away first, so that no purchase the hub offers can go unnoticed.
        var unlock = memory.AddCode(BuildUnlock(SetWhere(character => character.Source != CharacterSource.Level), patch._bought, memory.At(Unlock)));
        var ask = memory.AddCode(BuildQuestion(SetWhere(character => character.Source == CharacterSource.Shop), patch._bought, memory.At(IsUnlocked)));
        foreach (var call in Unlockings) GameCode.SendCall(memory, call, unlock);
        foreach (var call in Questions) GameCode.SendCall(memory, call, ask);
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
    /// A cdecl function (index, -1) like IsUnlocked, which it jumps to for characters that are not sold. The set of those that
    /// are comes first in the function.
    /// </summary>
    internal static byte[] BuildQuestion(byte[] sold, int bought, int isUnlocked)
    {
        var code = new GameCode();
        code.Bytes(0xE8).Number(sold.Length);     // call past the set, which leaves its address on the stack
        code.Bytes(sold);
        code.Bytes(0x58);                          // pop eax                 ; the set
        code.Bytes(0x8B, 0x4C, 0x24, 0x04);        // mov ecx, [esp+4]        ; the character
        code.Bytes(0x81, 0xF9).Number(CharacterCount);  // cmp ecx, count
        code.Bytes(0x73, 0x12);                    // jae original            ; -1 too
        code.Bytes(0x0F, 0xA3, 0x08);              // bt [eax], ecx
        code.Bytes(0x73, 0x0D);                    // jnc original
        code.Bytes(0xBA).Number(bought);           // mov edx, bought
        code.Bytes(0x31, 0xC0);                    // xor eax, eax
        code.Bytes(0x0F, 0xA3, 0x0A);              // bt [edx], ecx
        code.Bytes(0x11, 0xC0);                    // adc eax, eax
        code.Bytes(0xC3);                          // ret
        code.Bytes(0x68).Number(isUnlocked);       // original: push IsUnlocked
        code.Bytes(0xC3);                          // ret                     ; to it
        return code.ToArray();
    }

    /// <summary>
    /// A thiscall function (index, mode) like Unlock, which answers whether the character was locked. This one answers whether
    /// the character was obtained just now, received or not, and adds it to the obtained ones. It jumps to the
    /// original for characters outside the set that comes first in the function.
    /// </summary>
    internal static byte[] BuildUnlock(byte[] tracked, int bought, int unlock)
    {
        var code = new GameCode();
        code.Bytes(0xE8).Number(tracked.Length);  // call past the set
        code.Bytes(tracked);
        code.Bytes(0x58);                          // pop eax                 ; the set
        code.Bytes(0x8B, 0x54, 0x24, 0x04);        // mov edx, [esp+4]        ; the character
        code.Bytes(0x81, 0xFA).Number(CharacterCount);  // cmp edx, count
        code.Bytes(0x73, 0x28);                    // jae original
        code.Bytes(0x0F, 0xA3, 0x10);              // bt [eax], edx
        code.Bytes(0x73, 0x23);                    // jnc original
        code.Bytes(0xB8).Number(bought);           // mov eax, bought
        code.Bytes(0x0F, 0xAB, 0x10);              // bts [eax], edx
        code.Bytes(0x72, 0x14);                    // jc already
        code.Bytes(0xFF, 0x74, 0x24, 0x08);        // push [esp+8]            ; the mode
        code.Bytes(0xFF, 0x74, 0x24, 0x08);        // push [esp+8]            ; the character
        code.Bytes(0xB8).Number(unlock);           // mov eax, Unlock
        code.Bytes(0xFF, 0xD0);                    // call eax                ; ecx is still the manager
        code.Bytes(0xB0, 0x01);                    // mov al, 1
        code.Bytes(0xC2, 0x08, 0x00);              // ret 8
        code.Bytes(0x31, 0xC0);                    // already: xor eax, eax
        code.Bytes(0xC2, 0x08, 0x00);              // ret 8
        code.Bytes(0x68).Number(unlock);           // original: push Unlock
        code.Bytes(0xC3);                          // ret                     ; to it
        return code.ToArray();
    }
}

/// <summary>
/// The pause menu offers the Extras that were bought, and switching one on works only for those. This sends the menu's
/// question to a table the client keeps, and has the switch take the menu's word for it. The shop still asks the save.
/// </summary>
internal sealed class ExtrasMenuPatch
{
    internal const int Manager = 0x1C3FC40, ActiveFlags = 0x88;
    internal const int IsBought = 0x1021600, SetOn = 0x1034470;

    /// <summary>Addresses of the menu's calls to IsBought: listing the Extras and choosing one.</summary>
    internal static readonly int[] Questions = { 0xF8EF2E, 0xF8F292 };

    /// <summary>The menu's call to SetOn.</summary>
    internal const int Switching = 0x1047549;

    private const int EntrySize = 8;

    private readonly int _table;

    private ExtrasMenuPatch(int table) => _table = table;

    internal static ExtrasMenuPatch Apply(IGameMemory memory, bool[] shown)
    {
        foreach (var question in Questions) GameCode.CheckCall(memory, question, IsBought);
        GameCode.CheckCall(memory, Switching, SetOn);
        // An Extra's name, then whether it is shown.
        var patch = new ExtrasMenuPatch(memory.AddData(GameData.Extras.Length * EntrySize));
        for (var number = 0; number < shown.Length; number++)
            memory.Write(patch._table + number * EntrySize, BitConverter.GetBytes(GameData.Extras[number].Name));
        patch.Show(memory, shown);
        var ask = memory.AddCode(BuildQuestion(patch._table, GameData.Extras.Length));
        var set = memory.AddCode(BuildSwitch(memory.At(SetOn)));
        GameCode.SendCall(memory, Switching, set);
        foreach (var question in Questions) GameCode.SendCall(memory, question, ask);
        return patch;
    }

    internal void Show(IGameMemory memory, bool[] shown)
    {
        for (var number = 0; number < shown.Length; number++)
        {
            var address = _table + number * EntrySize + 4;
            var wanted = (byte)(shown[number] ? 1 : 0);
            if (memory.Read(address, 1)[0] != wanted) memory.Write(address, new[] { wanted });
        }
    }

    /// <summary>A thiscall function (collectable) like IsBought, which answers from the table, and as the original for any
    /// Extra that is not in it.</summary>
    internal static byte[] BuildQuestion(int table, int count)
    {
        var code = new GameCode();
        code.Bytes(0x8B, 0x44, 0x24, 0x04);        // mov eax, [esp+4]        ; the collectable
        code.Bytes(0x8B, 0x50, 0x24);              // mov edx, [eax+24h]      ; its name
        code.Bytes(0xB9).Number(table);            // mov ecx, table
        code.Bytes(0x3B, 0x11);                    // next: cmp edx, [ecx]
        code.Bytes(0x74, 0x15);                    // je found
        code.Bytes(0x83, 0xC1, EntrySize);         // add ecx, 8
        code.Bytes(0x81, 0xF9).Number(table + count * EntrySize);  // cmp ecx, end
        code.Bytes(0x75, 0xF1);                    // jne next
        code.Bytes(0xF6, 0x40, 0x14, 0x03);        // test byte [eax+14h], 3
        code.Bytes(0x0F, 0x95, 0xC0);              // setne al
        code.Bytes(0xC2, 0x04, 0x00);              // ret 4
        code.Bytes(0x8A, 0x41, 0x04);              // found: mov al, [ecx+4]
        code.Bytes(0xC2, 0x04, 0x00);              // ret 4
        return code.ToArray();
    }

    /// <summary>A thiscall function (collectable, on) that calls SetOn with the collectable marked as bought.</summary>
    internal static byte[] BuildSwitch(int setOn)
    {
        var code = new GameCode();
        code.Bytes(0x56);                          // push esi
        code.Bytes(0x8B, 0x74, 0x24, 0x08);        // mov esi, [esp+8]        ; the collectable
        code.Bytes(0xFF, 0x76, 0x14);              // push [esi+14h]          ; its flags
        code.Bytes(0x83, 0x4E, 0x14, 0x01);        // or dword [esi+14h], 1
        code.Bytes(0xFF, 0x74, 0x24, 0x10);        // push [esp+10h]          ; on
        code.Bytes(0x56);                          // push esi
        code.Bytes(0xB8).Number(setOn);            // mov eax, SetOn
        code.Bytes(0xFF, 0xD0);                    // call eax                ; ecx is still the manager
        code.Bytes(0x5A);                          // pop edx
        code.Bytes(0x88, 0x56, 0x14);              // mov [esi+14h], dl
        code.Bytes(0x5E);                          // pop esi
        code.Bytes(0xC2, 0x08, 0x00);              // ret 8
        return code.ToArray();
    }
}

/// <summary>Machine code being put together, and changes to the game's calls.</summary>
internal sealed class GameCode
{
    private readonly List<byte> _code = new();

    internal GameCode Bytes(params byte[] bytes)
    {
        _code.AddRange(bytes);
        return this;
    }

    internal void Number(int value) => _code.AddRange(BitConverter.GetBytes(value));

    internal byte[] ToArray() => _code.ToArray();

    /// <summary>Another version of the game would differ here, or another mod got there first.</summary>
    internal static void CheckCall(IGameMemory memory, int call, int target)
    {
        var bytes = memory.Read(memory.At(call), 5);
        if (bytes[0] != 0xE8 || call + 5 + BitConverter.ToInt32(bytes, 1) != target)
            throw new InvalidOperationException($"The game's code at 0x{call:X8} is not the expected call; it is not patched.");
    }

    internal static void SendCall(IGameMemory memory, int call, int target) =>
        memory.PatchCode(memory.At(call + 1), target - memory.At(call + 5));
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
