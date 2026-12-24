using System.ComponentModel;
using System.Diagnostics;
using System.Runtime.InteropServices;
using Reloaded.Mod.Interfaces;

namespace LegoJurassicWorld;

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
/// HANDOFF-LEGO-JURASSIC-WORLD.md, "Collectables"). Each poll reports new checks, then makes the characters, Extras and Studs
/// match the received items.
/// Checks found in a level without its Level Unlock are left unreported: they stay in the save, so they are
/// reported by the first poll after the unlock arrives. The level itself is never locked, as the story leads
/// through it.
/// </summary>
internal sealed class GameState
{
    // The world being played: world manager -> world -> scene -> room -> the room's level.
    internal const int WorldManager = 0x2017118, World = 0xC8, NextWorld = 0xCC, Scene = 0x84;
    internal const int SceneLoaded = 0x678, SceneRoom = 0x704, RoomLevel = 0x10;
    // Areas and levels are kept in blocks: a block's address is at (first + 20 x block).
    internal const int AreaBlocks = 0x203CE10, AreasPerBlock = 100, AreaSize = 0x324, AreaName = 0x50;
    internal const int LevelBlocks = 0x204B4A8, LevelsPerBlock = 2000, LevelSize = 0x64, LevelName = 0x44, LevelArea = 0x58;
    internal const int BlockSize = 20;
    // A name's object: the address of the text, and the length.
    internal const int NameText = 0x14, NameLength = 0x1A;
    // The levels of the title screen start with this. They belong to the first level's area.
    internal const string TitleLevels = "Titles";

    // Studs: total with this visit's, the saved ones, and a flag saying that the total is set.
    internal const int StudsPointer = 0x1F24868, StudCounter = 0x98, SavedStuds = 0x58, StudsSet = 0x50;

    private static readonly TimeSpan PollInterval = TimeSpan.FromMilliseconds(250);

    private readonly IGameMemory _memory;
    private readonly Func<ReceivedState?> _getState;
    private readonly Func<long, Task> _report;
    private readonly Func<long, Task> _studsPaid;
    private readonly Dictionary<int, StateNames> _stateNames = new();
    private Dictionary<int, int>? _characterIds;
    private HubShopPatch? _shop;
    private string? _shopSession;
    private ExtrasPatch? _extras;
    private string? _extrasSession;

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
            logger.WriteLine("[LegoJurassicWorld] Unexpected process layout; game memory access is disabled.");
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
                if (exception.Message != lastError) logger.WriteLine($"[LegoJurassicWorld] Game state poll failed: {exception.Message}");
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

        var collectables = Collectables.Read(_memory, _stateNames);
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
                .Where(character => character.Sold && state.CheckedLocations.Contains(character.Location))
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
        // Neither the credits nor the areas in which the game's makers tested things.
        if (level == 0 || ReadShort(level + LevelArea) is not (>= 0 and var area) || !IsPlayed(AreaNameOf(area))) return false;
        var name = ReadInt(level + LevelName);
        if (name == 0 || ReadShort(name + NameLength) <= 1) return false;
        return ReadText(ReadInt(name + NameText), TitleLevels.Length) is { } start &&
            !start.Equals(TitleLevels, StringComparison.OrdinalIgnoreCase);
    }

    private readonly Dictionary<int, string> _areaNames = new();

    private string AreaNameOf(int area) => _areaNames.TryGetValue(area, out var name) ? name : _areaNames[area] =
        ReadText(Record(AreaBlocks, AreasPerBlock, AreaSize, area) + AreaName, 64) ?? "";

    private static bool IsPlayed(string area) =>
        LevelNamed(area) >= 0 || GameData.OtherAreas.Contains(area, StringComparer.OrdinalIgnoreCase);

    /// <summary>The index in GameData.Levels of the level with this area, or -1.</summary>
    private static int LevelNamed(string area) =>
        Array.FindIndex(GameData.Levels, info => info.Area.Equals(area, StringComparison.OrdinalIgnoreCase));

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
            if (id is < 0 or >= HubShopPatch.CharacterCount || ids.ContainsValue(id) || sold != character.Sold ||
                sold && BitConverter.ToInt32(data, Collectables.RecordPrice) != character.Price)
                throw new InvalidOperationException(
                    $"Character {character.Position} in the game's collection is not the expected one; characters are not changed.");
            ids[character.Position] = id;
        }
        return ids;
    }

    /// <summary>
    /// The shop patch notes every purchase as the game makes it. A sold character that is unlocked without having been received
    /// was bought too, before the patch was in place.
    /// </summary>
    private void NoteObtained(Collectables collectables, ReceivedState state)
    {
        foreach (var character in GameData.Characters)
            if (character.Sold && !state.Characters.Contains(character.Position) &&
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

        // The game gives the unsold ones as it completes their level.
        var bought = _shop!.ReadBought(_memory);
        foreach (var character in GameData.Characters)
            if (character.Sold ? HubShopPatch.Has(bought, _characterIds![character.Position])
                : found.ContainsKey(GameData.StoryLocations[character.Level]))
                found[character.Location] = character.Sold ? -1 : character.Level;
        foreach (var extra in GameData.Extras)
            if (collectables.TryGet(GameData.ExtraType, extra.Name, out var collectable) && collectable.Collected)
                found[extra.Location] = -1;

        foreach (var (location, level) in found)
            if ((level < 0 || state.Levels.Contains(level)) && !state.CheckedLocations.Contains(location)) await _report(location);
    }

    /// <summary>The index in GameData.Levels of the level a collectable belongs to, or -1.</summary>
    private int LevelOf(Collectable collectable)
    {
        var area = collectable.Area;
        if (area < 0 && collectable.Level >= 0) area = ReadShort(Record(LevelBlocks, LevelsPerBlock, LevelSize, collectable.Level) + LevelArea);
        return area < 0 ? -1 : LevelNamed(AreaNameOf(area));
    }

    private int Record(int blocks, int perBlock, int size, int index) =>
        _memory.ReadVariable(blocks + index / perBlock * BlockSize) + index % perBlock * size;

    private void ApplyCharacters(Collectables collectables, ReceivedState state)
    {
        var bought = _shop!.ReadBought(_memory);
        foreach (var character in GameData.Characters)
            // Logic counts on both starting characters.
            if (character.Starting || state.Characters.Contains(character.Position))
                SetCharacter(collectables, character.Name, true);
            // One still to be bought keeps the game's own state: not found yet, or for sale. One that a level gives stays
            // playable, as the story may count on it.
            else if (character.Sold && HubShopPatch.Has(bought, _characterIds![character.Position]))
                SetCharacter(collectables, character.Name, false);
        foreach (var dinosaur in GameData.Dinosaurs)
            if (state.Characters.Contains(dinosaur.Item)) SetCharacter(collectables, dinosaur.Name, true);
            else if (!dinosaur.AlwaysUnlocked) SetCharacter(collectables, dinosaur.Name, false);
    }

    private void SetCharacter(Collectables collectables, uint name, bool received)
    {
        if (!collectables.TryGet(GameData.CharacterType, name, out var character)) return;
        // Read again, as the game may have changed it since.
        character = Collectable.Read(_memory, character.Address, _stateNames);
        if (character.States.Names.Length <= Collectables.CollectedState)
            throw new InvalidOperationException("A character's states are not the expected ones.");
        var state = character.States.Names[received ? Collectables.CollectedState : Collectables.LockedState];
        if (character.PendingState != state)
            _memory.Write(character.Address + Collectable.PendingOffset, BitConverter.GetBytes((ulong)state));
        if (character.State != state)
            _memory.Write(character.Address + Collectable.StateOffset, BitConverter.GetBytes((ulong)state));
        // As the game does when it sets a state.
        if (!character.IsSet) _memory.Write(character.Address + Collectable.SetOffset, BitConverter.GetBytes(4));
    }

    /// <summary>
    /// The save keeps which Extras were bought, for the shop, the checks and the game's own completion. The pause menu, and
    /// everything that asks whether an Extra is on, goes by a table of the client's instead.
    /// </summary>
    private void ApplyExtras(Collectables collectables, ReceivedState state)
    {
        if (state.Extras is null && _extras is null) return;
        var extras = GameData.Extras.Select(extra => collectables.TryGet(GameData.ExtraType, extra.Name, out var collectable)
            ? collectable : throw new InvalidOperationException("The game does not list every Extra.")).ToArray();
        _extras ??= ExtrasPatch.Apply(_memory, extras.Select(extra => BitConverter.ToUInt64(
            _memory.Read(ReadInt(extra.Definition + Collectables.ExtraRecord) + Collectables.ExtraFlags, 8))).ToArray());
        // Another seed starts with every Extra off.
        _extras.Show(_memory, extras.Select((extra, number) => state.Extras?.Contains(number) ?? extra.Collected).ToArray(),
            _extrasSession != state.Session);
        _extrasSession = state.Session;
        // The game puts these together from the save again whenever it loads one or an Extra is bought.
        _extras.SetActiveFlags(_memory);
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

/// <summary>The names of the states a collectable can have, in order, and the index of the first that counts as collected.</summary>
internal sealed record StateNames(uint[] Names, int FirstCollected)
{
    // In a definition: the index, and a list with its length and the address of the names.
    private const int First = 0x20, List = 0x24, ListNames = 8;

    internal bool Collected(uint state) => Array.IndexOf(Names, state) is >= 0 and var index && index >= FirstCollected;

    internal static StateNames Read(IGameMemory memory, int definition)
    {
        var list = memory.ReadInt(definition + List);
        var count = list == 0 ? 0 : memory.ReadInt(list);
        if (count is < 0 or > 16) throw new InvalidOperationException("A collectable's states are not the expected ones.");
        var data = count == 0 ? Array.Empty<byte>() : memory.Read(memory.ReadInt(list + ListNames), count * 4);
        // FFFF, higher than any index, says that no state counts.
        return new(Enumerable.Range(0, count).Select(index => BitConverter.ToUInt32(data, index * 4)).ToArray(),
            BitConverter.ToUInt16(memory.Read(definition + First, 2)));
    }
}

/// <summary>One thing the game can collect, as its list has it.</summary>
internal readonly record struct Collectable(
    int Address, int Next, int Level, int Area, bool IsSet, int Definition, uint Name, uint PendingState, uint State, StateNames States)
{
    internal const int Size = 0x68, SetOffset = 0x50, PendingOffset = 0x58, StateOffset = 0x60;

    // The pending state is for something found in a level that is not finished yet; the game counts either.
    internal bool Collected => States.Collected(State) || States.Collected(PendingState);

    internal static Collectable Read(IGameMemory memory, int address, Dictionary<int, StateNames> stateNames)
    {
        var data = memory.Read(address, Size);
        int Int(int offset) => BitConverter.ToInt32(data, offset);
        var definition = Int(0x24);
        if (!stateNames.TryGetValue(definition, out var states)) stateNames[definition] = states = StateNames.Read(memory, definition);
        return new(address, Int(4), Int(0x30), Int(0x34), Int(SetOffset) != 0, definition, (uint)Int(0x28),
            (uint)Int(PendingOffset), (uint)Int(StateOffset), states);
    }
}

/// <summary>The game's list of collectables: linked lists, one for each type.</summary>
internal sealed class Collectables
{
    internal const int Registry = 0x1F2474C, FirstType = 0x7C;
    // In a type.
    internal const int NextType = 8, TypeName = 0xC, FirstOfType = 0x10;
    // In a definition: an Extra's record, and a character's record in the collection.
    internal const int ExtraRecord = 0x28, CollectionRecord = 0x30;
    internal const int LockedState = 0, CollectedState = 2;
    // In a character's record, which starts with its index, and in an Extra's.
    internal const int RecordPrice = 8, RecordFlags = 0x1C, ExtraFlags = 8;
    internal const byte Sold = 0x02;
    // Far more than the game has, in case the list is read while it changes.
    private const int MostTypes = 100, MostOfType = 10_000;

    private readonly Dictionary<uint, List<Collectable>> _types = new();
    private readonly Dictionary<(uint Type, uint Name), Collectable> _byName = new();

    internal static Collectables Read(IGameMemory memory, Dictionary<int, StateNames> stateNames)
    {
        int Int(int address) => BitConverter.ToInt32(memory.Read(address, 4));
        var result = new Collectables();
        var registry = memory.ReadVariable(Registry);
        if (registry == 0) throw new InvalidOperationException("The game has no list of collectables yet.");
        var type = Int(registry + FirstType);
        for (var types = 0; type != 0 && types < MostTypes; types++, type = Int(type + NextType))
        {
            var name = (uint)Int(type + TypeName);
            if (!GameData.Types.Contains(name)) continue;
            var list = result._types[name] = new List<Collectable>();
            for (var address = Int(type + FirstOfType); address != 0 && list.Count < MostOfType; address = list[^1].Next)
            {
                var collectable = Collectable.Read(memory, address, stateNames);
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
/// calls behind the hubs' shop, and the unlocking itself, to replacements for the characters it sells. They
/// go by a set the client keeps of the characters bought in this seed, as the game has no mark of its own for that, and
/// unlocking one adds it to the set. Every other caller (Free Play, the character grid) still sees the received
/// characters.
/// </summary>
internal sealed class HubShopPatch
{
    internal const int IsUnlocked = 0x1089290, Unlock = 0x11BA1B0;

    /// <summary>More than the game has. A set has a bit for each character's index.</summary>
    internal const int CharacterCount = 2048;

    /// <summary>Addresses of the calls to IsUnlocked that only ask.</summary>
    internal static readonly int[] Questions =
    {
        0x11CEB21, 0x11CEBA3,  // Which characters walk around a hub to be bought.
        0x11CB681,  // The prompt to buy one.
        0x11C52FC,  // The scripts' "Purchased" condition.
    };

    /// <summary>The calls to Unlock: buying a character, which the game charges if the answer is true, and being given one.</summary>
    internal static readonly int[] Unlockings = { 0x11BA238, 0x11BA28C, 0x11BA2A5 };

    private const int SetSize = CharacterCount / 8;

    private readonly int _bought;

    private HubShopPatch(int bought) => _bought = bought;

    internal static HubShopPatch Apply(IGameMemory memory, IReadOnlyDictionary<int, int> ids)
    {
        foreach (var call in Questions) GameCode.CheckCall(memory, call, IsUnlocked);
        foreach (var call in Unlockings) GameCode.CheckCall(memory, call, Unlock);
        var sold = SetOf(GameData.Characters.Where(character => character.Sold).Select(character => ids[character.Position]));
        var patch = new HubShopPatch(memory.AddData(SetSize));
        // The unlocking is sent away first, so that no purchase the hub offers can go unnoticed.
        var unlock = memory.AddCode(BuildUnlock(sold, patch._bought, memory.At(Unlock)));
        var ask = memory.AddCode(BuildQuestion(sold, patch._bought, memory.At(IsUnlocked)));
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
/// In this game, whether an Extra is on is one of the states in the save, above "bought", so switching on an Extra that was only
/// received would count as buying it. This keeps which Extras are offered and which are on in a table of the client's, and
/// sends everything that asks for either there, and the pause menu's switch. The shop still asks the save.
/// </summary>
internal sealed class ExtrasPatch
{
    // What an Extra changes goes by one set of flags in the manager, or by asking whether it is on.
    internal const int Manager = 0x1F24790, ActiveFlags = 0x98;
    internal const int IsBought = 0x11584A0, IsOn = 0x11584D0, IsOnByName = 0x116C9F0, IsOnByCheat = 0x116C980;
    internal const int Switch = 0x116CA90, Find = 0x10040C0, Changed = 0x116C710;

    /// <summary>Addresses of the pause menu's calls to IsBought, to IsOn and to Switch.</summary>
    internal static readonly int[] Offers = { 0x10C73EF, 0x10C7752 }, MenuStates = { 0x10C73FD, 0x10C7782 };
    internal const int Switching = 0x10C74E6;

    /// <summary>Every call to IsOnByName, and the only one to IsOnByCheat.</summary>
    internal static readonly int[] Askers =
        { 0x1088CD5, 0x1088E30, 0x108D269, 0x108D399, 0x109332E, 0x1093CF6, 0x109D1E8, 0x10F0138, 0x1129A96 };
    internal const int CheatAsker = 0xFCB469;

    // An entry: an Extra's name, whether it is offered, whether it is on, its place in the list of cheats, and its flags.
    internal const int EntrySize = 24, Offered = 4, On = 5, Cheat = 8, Flags = 16;

    private readonly int _table;

    private ExtrasPatch(int table) => _table = table;

    private static IEnumerable<(int Call, int Target)> Calls =>
        Offers.Select(call => (call, IsBought)).Concat(MenuStates.Select(call => (call, IsOn)))
            .Concat(Askers.Select(call => (call, IsOnByName))).Append((CheatAsker, IsOnByCheat)).Append((Switching, Switch));

    internal static ExtrasPatch Apply(IGameMemory memory, ulong[] flags)
    {
        foreach (var (call, target) in Calls) GameCode.CheckCall(memory, call, target);
        int count = GameData.Extras.Length, table = memory.AddData(count * EntrySize);
        for (var number = 0; number < count; number++)
            memory.Write(table + number * EntrySize, BitConverter.GetBytes(GameData.Extras[number].Name).Concat(new byte[4])
                .Concat(BitConverter.GetBytes((long)GameData.Extras[number].Cheat)).Concat(BitConverter.GetBytes(flags[number])).ToArray());
        var replacements = new Dictionary<int, int>
        {
            [IsBought] = memory.AddCode(BuildQuestion(ByCollectable, 0, Offered, table, count, memory.At(IsBought))),
            [IsOn] = memory.AddCode(BuildQuestion(ByCollectable, 0, On, table, count, memory.At(IsOn))),
            [IsOnByName] = memory.AddCode(BuildQuestion(ByNameAddress, 0, On, table, count, memory.At(IsOnByName))),
            [IsOnByCheat] = memory.AddCode(BuildQuestion(ByValue, Cheat, On, table, count, memory.At(IsOnByCheat))),
            [Switch] = memory.AddCode(BuildSwitch(table, count, memory.At(Switch), memory.At(Find), memory.At(Changed))),
        };
        // The switch comes last, so that nothing is switched on in the table while the save is still asked.
        foreach (var (call, target) in Calls) GameCode.SendCall(memory, call, replacements[target]);
        return new ExtrasPatch(table);
    }

    /// <summary>Sets which Extras the menu offers. One that is not offered is off.</summary>
    internal void Show(IGameMemory memory, bool[] offered, bool allOff)
    {
        for (var number = 0; number < offered.Length; number++)
        {
            var address = _table + number * EntrySize;
            var current = memory.Read(address + Offered, 2);
            var wanted = (byte)(offered[number] ? 1 : 0);
            if (current[1] != 0 && (allOff || !offered[number])) memory.Write(address + On, new byte[] { 0 });
            if (current[0] != wanted) memory.Write(address + Offered, new[] { wanted });
        }
    }

    internal void SetActiveFlags(IGameMemory memory)
    {
        var active = 0UL;
        var table = memory.Read(_table, GameData.Extras.Length * EntrySize);
        for (var entry = 0; entry < table.Length; entry += EntrySize)
            if (table[entry + On] != 0) active |= BitConverter.ToUInt64(table, entry + Flags);
        var address = memory.ReadVariable(Manager) + ActiveFlags;
        if (BitConverter.ToUInt64(memory.Read(address, 8)) != active) memory.Write(address, BitConverter.GetBytes(active));
    }

    // Instructions that load what an entry is found by into edx.
    internal static readonly byte[]
        ByValue = { 0x8B, 0x54, 0x24, 0x04 },                          // mov edx, [esp+4]
        ByNameAddress = { 0x8B, 0x54, 0x24, 0x04, 0x8B, 0x12 },        // mov edx, [esp+4]; mov edx, [edx]
        ByCollectable = { 0x8B, 0x54, 0x24, 0x04, 0x8B, 0x52, 0x28 };  // mov edx, [esp+4]; mov edx, [edx+28h]

    /// <summary>
    /// A thiscall function with one argument that answers with a byte of the entry whose <paramref name="key"/> field is what
    /// <paramref name="load"/> puts in edx. It jumps to the original, with ecx as it was, for anything not in the table.
    /// </summary>
    internal static byte[] BuildQuestion(byte[] load, int key, int answer, int table, int count, int original)
    {
        var code = new GameCode();
        code.Bytes(load);
        code.Bytes(0xB8).Number(table);            // mov eax, table
        code.Bytes(0x3B, 0x50, (byte)key);         // next: cmp edx, [eax+key]
        code.Bytes(0x74, 0x10);                    // je found
        code.Bytes(0x83, 0xC0, EntrySize);         // add eax, 24
        code.Bytes(0x3D).Number(table + count * EntrySize);  // cmp eax, end
        code.Bytes(0x75, 0xF1);                    // jne next
        code.Bytes(0x68).Number(original);         // push original
        code.Bytes(0xC3);                          // ret                     ; to it
        code.Bytes(0x0F, 0xB6, 0x40, (byte)answer);  // found: movzx eax, byte [eax+answer]
        code.Bytes(0xC2, 0x04, 0x00);              // ret 4
        return code.ToArray();
    }

    /// <summary>
    /// A thiscall function (address of a name, on) like Switch. It changes the table instead of the save, tells the game about it
    /// with the function that a change in the save calls, and then puts the active flags together from the table.
    /// </summary>
    internal static byte[] BuildSwitch(int table, int count, int original, int find, int changed)
    {
        var end = table + count * EntrySize;
        var code = new GameCode();
        code.Bytes(0x8B, 0x54, 0x24, 0x04);        // mov edx, [esp+4]
        code.Bytes(0x8B, 0x12);                    // mov edx, [edx]          ; the name
        code.Bytes(0xB8).Number(table);            // mov eax, table
        code.Bytes(0x3B, 0x10);                    // next: cmp edx, [eax]
        code.Bytes(0x74, 0x10);                    // je found
        code.Bytes(0x83, 0xC0, EntrySize);         // add eax, 24
        code.Bytes(0x3D).Number(end);              // cmp eax, end
        code.Bytes(0x75, 0xF2);                    // jne next
        code.Bytes(0x68).Number(original);         // push Switch
        code.Bytes(0xC3);                          // ret                     ; to it
        code.Bytes(0x80, 0x78, Offered, 0x00);     // found: cmp byte [eax+4], 0
        code.Bytes(0x74, 0x0D);                    // je done
        code.Bytes(0x80, 0x7C, 0x24, 0x08, 0x00);  // cmp byte [esp+8], 0
        code.Bytes(0x0F, 0x95, 0xC2);              // setne dl                ; on or off
        code.Bytes(0x3A, 0x50, On);                // cmp dl, [eax+5]
        code.Bytes(0x75, 0x03);                    // jne change
        code.Bytes(0xC2, 0x08, 0x00);              // done: ret 8
        code.Bytes(0x88, 0x50, On);                // change: mov [eax+5], dl
        code.Bytes(0x53, 0x57);                    // push ebx; push edi
        code.Bytes(0x0F, 0xB6, 0xDA);              // movzx ebx, dl
        code.Bytes(0x8B, 0xF9);                    // mov edi, ecx            ; the manager
        code.Bytes(0xFF, 0x74, 0x24, 0x0C);        // push [esp+0Ch]
        code.Bytes(0xB8).Number(find);             // mov eax, Find
        code.Bytes(0xFF, 0xD0);                    // call eax                ; the collectable
        code.Bytes(0x85, 0xC0);                    // test eax, eax
        code.Bytes(0x74, 0x18);                    // je flags
        code.Bytes(0x6A, 0x00);                    // push 0
        code.Bytes(0x83, 0xC3, 0x02);              // add ebx, 2              ; the new state: 3 is on, 2 off
        code.Bytes(0x53);                          // push ebx
        code.Bytes(0xBA).Number(5);                // mov edx, 5
        code.Bytes(0x29, 0xDA);                    // sub edx, ebx            ; the old one
        code.Bytes(0x52);                          // push edx
        code.Bytes(0x50);                          // push eax
        code.Bytes(0x8B, 0xCF);                    // mov ecx, edi
        code.Bytes(0xB8).Number(changed);          // mov eax, Changed
        code.Bytes(0xFF, 0xD0);                    // call eax
        code.Bytes(0x31, 0xC0);                    // flags: xor eax, eax
        code.Bytes(0x31, 0xD2);                    // xor edx, edx
        code.Bytes(0xB9).Number(table);            // mov ecx, table
        code.Bytes(0x80, 0x79, On, 0x00);          // entry: cmp byte [ecx+5], 0
        code.Bytes(0x74, 0x06);                    // je skip
        code.Bytes(0x0B, 0x41, Flags);             // or eax, [ecx+16]
        code.Bytes(0x0B, 0x51, Flags + 4);         // or edx, [ecx+20]
        code.Bytes(0x83, 0xC1, EntrySize);         // skip: add ecx, 24
        code.Bytes(0x81, 0xF9).Number(end);        // cmp ecx, end
        code.Bytes(0x75, 0xE9);                    // jne entry
        code.Bytes(0x89, 0x87).Number(ActiveFlags);      // mov [edi+98h], eax
        code.Bytes(0x89, 0x97).Number(ActiveFlags + 4);  // mov [edi+9Ch], edx
        code.Bytes(0x5F, 0x5B);                    // pop edi; pop ebx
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
