using System.Text.Json;

namespace LegoBatman;

/// <summary>
/// Persists, between game launches, the checks found and everything received from Archipelago. Received
/// unlocks are kept as state (not applied once and forgotten), so the game can be brought in line with them
/// at any time; Studs that could not be paid out yet wait in PendingStuds.
/// </summary>
internal sealed class CheckStore
{
    private readonly string _path;
    private readonly SemaphoreSlim _lock = new(1, 1);
    // Every field of _state is guarded by _stateLock; _lock only orders the file writes.
    private readonly object _stateLock = new();
    private StoredState _state = new();

    private sealed class StoredState
    {
        public string? SessionIdentity { get; set; }
        public long NextItemIndex { get; set; }
        public HashSet<long> Locations { get; set; } = new();
        public HashSet<int> UnlockedLevels { get; set; } = new();
        public HashSet<int> UnlockedFreePlayLevels { get; set; } = new();
        public HashSet<int> UnlockedSuits { get; set; } = new();
        public HashSet<int> UnlockedCharacterSaveIndices { get; set; } = new();
        public HashSet<int> UnlockedExtras { get; set; } = new();
        public long PendingStuds { get; set; }
    }

    public CheckStore(string? path = null)
    {
        // Its own file: the TCS client keeps checked-locations.json in the same folder.
        _path = path ?? Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
            "LEGO-Archipelago", "lego-batman-progress.json");
        try
        {
            if (File.Exists(_path))
                _state = Normalize(JsonSerializer.Deserialize<StoredState>(File.ReadAllText(_path)));
        }
        catch (Exception exception) when (exception is IOException or JsonException or UnauthorizedAccessException)
        {
            PreserveUnreadableStore();
            _state = new StoredState();
        }
    }

    private static StoredState Normalize(StoredState? state)
    {
        // A field written as null in the file deserializes to null despite the initializers.
        state ??= new StoredState();
        state.Locations ??= new();
        state.UnlockedLevels ??= new();
        state.UnlockedFreePlayLevels ??= new();
        state.UnlockedSuits ??= new();
        state.UnlockedCharacterSaveIndices ??= new();
        state.UnlockedExtras ??= new();
        state.NextItemIndex = Math.Max(0, state.NextItemIndex);
        state.PendingStuds = Math.Max(0, state.PendingStuds);
        return state;
    }

    private void PreserveUnreadableStore()
    {
        try
        {
            if (File.Exists(_path))
                File.Copy(_path, $"{_path}.unreadable-{DateTime.UtcNow:yyyyMMdd-HHmmss}", overwrite: true);
        }
        catch (Exception exception) when (exception is IOException or UnauthorizedAccessException) { }
    }

    internal static string CreateSessionIdentity(string slotName, string seedName) => $"batman-v1|{slotName}|{seedName}";

    public IReadOnlyCollection<long> Locations { get { lock (_stateLock) return _state.Locations.ToArray(); } }
    public IReadOnlyCollection<int> UnlockedLevels { get { lock (_stateLock) return _state.UnlockedLevels.ToArray(); } }
    public IReadOnlyCollection<int> UnlockedFreePlayLevels { get { lock (_stateLock) return _state.UnlockedFreePlayLevels.ToArray(); } }
    public IReadOnlyCollection<int> UnlockedSuits { get { lock (_stateLock) return _state.UnlockedSuits.ToArray(); } }
    public IReadOnlyCollection<int> UnlockedCharacterSaveIndices { get { lock (_stateLock) return _state.UnlockedCharacterSaveIndices.ToArray(); } }
    /// <summary>Received Extras, by the save bit of their purchase.</summary>
    public IReadOnlyCollection<int> UnlockedExtras { get { lock (_stateLock) return _state.UnlockedExtras.ToArray(); } }
    public long PendingStuds { get { lock (_stateLock) return _state.PendingStuds; } }

    /// <summary>
    /// Returns the next item index to ask the server for. A different slot or seed starts from nothing; the
    /// caller is told first, so it can set the game's save aside.
    /// </summary>
    public async Task<long> PrepareForSessionAsync(string sessionIdentity, Func<Task> resetForNewSession,
        CancellationToken cancellationToken = default)
    {
        await _lock.WaitAsync(cancellationToken);
        try
        {
            lock (_stateLock)
                if (string.Equals(_state.SessionIdentity, sessionIdentity, StringComparison.Ordinal))
                    return _state.NextItemIndex;
            await resetForNewSession();
            lock (_stateLock) _state = new StoredState { SessionIdentity = sessionIdentity };
            await SaveAsync(cancellationToken);
            return 0;
        }
        finally { _lock.Release(); }
    }

    /// <summary>Records a received item's lasting effect and the item index after it, in one write.</summary>
    public Task RecordItemAsync(ItemInfo item, long nextItemIndex, CancellationToken cancellationToken = default) =>
        UpdateAsync(state =>
        {
            switch (item.Kind)
            {
                case ItemKind.LevelUnlock: state.UnlockedLevels.Add(item.Value); break;
                case ItemKind.FreePlayUnlock: state.UnlockedFreePlayLevels.Add(item.Value); break;
                case ItemKind.Suit: state.UnlockedSuits.Add(item.Value); break;
                case ItemKind.Character:
                case ItemKind.Vehicle: state.UnlockedCharacterSaveIndices.Add(item.Value); break;
                case ItemKind.Extra: state.UnlockedExtras.Add(item.Value); break;
                case ItemKind.Studs: state.PendingStuds += item.Value; break;
            }
            state.NextItemIndex = Math.Max(state.NextItemIndex, nextItemIndex);
            return true;
        }, cancellationToken);

    public Task SetNextItemIndexAsync(long nextItemIndex, CancellationToken cancellationToken = default) =>
        UpdateAsync(state =>
        {
            if (nextItemIndex <= state.NextItemIndex) return false;
            state.NextItemIndex = nextItemIndex;
            return true;
        }, cancellationToken);

    /// <summary>Removes up to <paramref name="amount"/> pending Studs once the game has been paid them.</summary>
    public Task TakePendingStudsAsync(long amount, CancellationToken cancellationToken = default) =>
        UpdateAsync(state =>
        {
            state.PendingStuds = Math.Max(0, state.PendingStuds - amount);
            return true;
        }, cancellationToken);

    /// <summary>Saves a found check; false if it was already saved.</summary>
    public async Task<bool> AddLocationAsync(long locationId, CancellationToken cancellationToken = default)
    {
        var added = false;
        await UpdateAsync(state => added = state.Locations.Add(locationId), cancellationToken);
        return added;
    }

    private async Task UpdateAsync(Func<StoredState, bool> change, CancellationToken cancellationToken)
    {
        await _lock.WaitAsync(cancellationToken);
        try
        {
            bool changed;
            lock (_stateLock) changed = change(_state);
            if (changed) await SaveAsync(cancellationToken);
        }
        finally { _lock.Release(); }
    }

    private async Task SaveAsync(CancellationToken cancellationToken)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(_path)!);
        string json;
        lock (_stateLock) json = JsonSerializer.Serialize(_state);
        var temporaryPath = _path + ".tmp";
        await File.WriteAllTextAsync(temporaryPath, json, cancellationToken);
        File.Move(temporaryPath, _path, true);
    }
}
