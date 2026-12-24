using System.Text.Json;

namespace LegoStarWarsTCS;

/// <summary>Persists locally detected location checks between game launches.</summary>
internal sealed class CheckStore
{
    private readonly string _path;
    private readonly HashSet<long> _locations;
    private readonly SemaphoreSlim _lock = new(1, 1);
    private long _nextItemIndex;
    // Studs received but not paid into a save yet.
    private long _pendingStuds;
    private string? _sessionIdentity;
    private readonly HashSet<int> _unlockedCharacterIndexes = new();
    private readonly HashSet<int> _unlockedVehicleIndexes = new();
    private readonly HashSet<int> _unlockedExtraSlots = new();
    private readonly HashSet<int> _unlockedChapterIndexes = new();
    private readonly HashSet<int> _unlockedFreePlayChapterIndexes = new();
    private readonly HashSet<int> _unlockedChallengeChapterIndexes = new();
    private readonly HashSet<int> _completedStoryChapterIndexes = new();

    private sealed class StoredState
    {
        public HashSet<long> Locations { get; set; } = new();
        public long NextItemIndex { get; set; }
        public long PendingStuds { get; set; }
        public string? SessionIdentity { get; set; }
        public HashSet<int> UnlockedCharacterIndexes { get; set; } = new();
        public HashSet<int> UnlockedVehicleIndexes { get; set; } = new();
        public HashSet<int> UnlockedExtraSlots { get; set; } = new();
        public HashSet<int> UnlockedChapterIndexes { get; set; } = new();
        public HashSet<int> UnlockedFreePlayChapterIndexes { get; set; } = new();
        public HashSet<int> UnlockedChallengeChapterIndexes { get; set; } = new();
        public HashSet<int> CompletedStoryChapterIndexes { get; set; } = new();
    }

    public CheckStore(string? path = null)
    {
        _path = path ?? Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
            "LEGO-Archipelago", "checked-locations.json");
        try
        {
            if (File.Exists(_path))
            {
                var json = File.ReadAllText(_path);
                try
                {
                    var state = JsonSerializer.Deserialize<StoredState>(json);
                    if (state is not null)
                    {
                        // A field written as null in the file deserializes to null despite the initializers.
                        _locations = state.Locations ?? new HashSet<long>();
                        _nextItemIndex = Math.Max(0, state.NextItemIndex);
                        _pendingStuds = Math.Max(0, state.PendingStuds);
                        _sessionIdentity = state.SessionIdentity;
                        _unlockedCharacterIndexes.UnionWith(state.UnlockedCharacterIndexes ?? Enumerable.Empty<int>());
                        _unlockedVehicleIndexes.UnionWith(state.UnlockedVehicleIndexes ?? Enumerable.Empty<int>());
                        _unlockedExtraSlots.UnionWith(state.UnlockedExtraSlots ?? Enumerable.Empty<int>());
                        _unlockedChapterIndexes.UnionWith(state.UnlockedChapterIndexes ?? Enumerable.Empty<int>());
                        _unlockedFreePlayChapterIndexes.UnionWith(state.UnlockedFreePlayChapterIndexes ?? Enumerable.Empty<int>());
                        _unlockedChallengeChapterIndexes.UnionWith(state.UnlockedChallengeChapterIndexes ?? Enumerable.Empty<int>());
                        _completedStoryChapterIndexes.UnionWith(state.CompletedStoryChapterIndexes ?? Enumerable.Empty<int>());
                        return;
                    }
                }
                catch (JsonException) { }
                _locations = JsonSerializer.Deserialize<HashSet<long>>(json) ?? new HashSet<long>();
            }
            else _locations = new HashSet<long>();
        }
        catch (Exception exception) when (exception is IOException or JsonException or UnauthorizedAccessException)
        {
            _locations = new HashSet<long>();
            PreserveUnreadableStore();
        }
    }

    /// <summary>Keeps an unreadable store file aside, since the next save would otherwise overwrite it.</summary>
    private void PreserveUnreadableStore()
    {
        try
        {
            if (File.Exists(_path))
                File.Copy(_path, $"{_path}.unreadable-{DateTime.UtcNow:yyyyMMdd-HHmmss}", overwrite: true);
        }
        catch (Exception exception) when (exception is IOException or UnauthorizedAccessException) { }
    }

    // Writers hold _lock, but readers such as the connection loop do not, so the set is also locked itself.
    public IReadOnlyCollection<long> Locations
    {
        get { lock (_locations) return _locations.ToArray(); }
    }

    private const string SessionIdentityPrefix = "save-wipe-v2|";
    private const string LegacySessionIdentityPrefix = "save-wipe-v1|";

    internal static string CreateSessionIdentity(string slotName, string seedName) =>
        $"{SessionIdentityPrefix}{slotName}|{seedName}";

    /// <summary>
    /// True when both identities name the same slot and seed. Identities stored by older builds
    /// ("save-wipe-v1|server|slot|seed") also included the server address, which is ignored here so
    /// existing progress survives the upgrade and later room port changes.
    /// </summary>
    private static bool IsSameSession(string? stored, string current)
    {
        if (stored is null) return false;
        if (string.Equals(stored, current, StringComparison.Ordinal)) return true;
        if (!stored.StartsWith(LegacySessionIdentityPrefix, StringComparison.Ordinal) ||
            !current.StartsWith(SessionIdentityPrefix, StringComparison.Ordinal))
            return false;
        // The server part ("ws://host:port") contains no '|', so the slot and seed start after the next one.
        var afterPrefix = stored.AsSpan(LegacySessionIdentityPrefix.Length);
        var separator = afterPrefix.IndexOf('|');
        return separator >= 0 &&
               afterPrefix[(separator + 1)..].SequenceEqual(current.AsSpan(SessionIdentityPrefix.Length));
    }

    public async Task<long> PrepareForSessionAsync(
        string sessionIdentity,
        Func<Task> resetForNewSession,
        CancellationToken cancellationToken = default)
    {
        await _lock.WaitAsync(cancellationToken);
        try
        {
            if (IsSameSession(_sessionIdentity, sessionIdentity))
            {
                if (!string.Equals(_sessionIdentity, sessionIdentity, StringComparison.Ordinal))
                {
                    // Same game stored under the legacy format: keep its progress and store the new identity.
                    _sessionIdentity = sessionIdentity;
                    await SaveAsync(cancellationToken);
                }
            }
            else
            {
                await resetForNewSession();
                lock (_locations) _locations.Clear();
                _nextItemIndex = 0;
                Interlocked.Exchange(ref _pendingStuds, 0);
                lock (_unlockedCharacterIndexes) _unlockedCharacterIndexes.Clear();
                lock (_unlockedVehicleIndexes) _unlockedVehicleIndexes.Clear();
                lock (_unlockedExtraSlots) _unlockedExtraSlots.Clear();
                lock (_unlockedChapterIndexes) _unlockedChapterIndexes.Clear();
                lock (_unlockedFreePlayChapterIndexes) _unlockedFreePlayChapterIndexes.Clear();
                lock (_unlockedChallengeChapterIndexes) _unlockedChallengeChapterIndexes.Clear();
                lock (_completedStoryChapterIndexes) _completedStoryChapterIndexes.Clear();
                _sessionIdentity = sessionIdentity;
                await SaveAsync(cancellationToken);
                return _nextItemIndex;
            }
            return _nextItemIndex;
        }
        finally { _lock.Release(); }
    }

    public long PendingStuds => Interlocked.Read(ref _pendingStuds);

    /// <summary>Keeps received Studs until a save is being played. Saved together with the item index after them.</summary>
    public void AddPendingStuds(long amount) => Interlocked.Add(ref _pendingStuds, amount);

    /// <summary>Removes Studs that were paid into the save.</summary>
    public async Task TakePendingStudsAsync(long amount, CancellationToken cancellationToken = default)
    {
        await _lock.WaitAsync(cancellationToken);
        try
        {
            Interlocked.Add(ref _pendingStuds, -Math.Min(amount, PendingStuds));
            await SaveAsync(cancellationToken);
        }
        finally { _lock.Release(); }
    }

    public IReadOnlyCollection<int> UnlockedCharacterIndexes
    {
        get { lock (_unlockedCharacterIndexes) return _unlockedCharacterIndexes.ToArray(); }
    }

    public IReadOnlyCollection<int> UnlockedPlayableItemIndexes
    {
        get
        {
            lock (_unlockedCharacterIndexes)
            lock (_unlockedVehicleIndexes)
                return _unlockedCharacterIndexes.Concat(_unlockedVehicleIndexes).Distinct().ToArray();
        }
    }

    public IReadOnlyCollection<int> UnlockedChapterIndexes
    {
        get { lock (_unlockedChapterIndexes) return _unlockedChapterIndexes.ToArray(); }
    }

    public void AddUnlockedChapter(int chapterIndex)
    {
        lock (_unlockedChapterIndexes) _unlockedChapterIndexes.Add(chapterIndex);
    }

    public IReadOnlyCollection<int> UnlockedFreePlayChapterIndexes
    {
        get { lock (_unlockedFreePlayChapterIndexes) return _unlockedFreePlayChapterIndexes.ToArray(); }
    }

    public IReadOnlyCollection<int> UnlockedChallengeChapterIndexes
    {
        get { lock (_unlockedChallengeChapterIndexes) return _unlockedChallengeChapterIndexes.ToArray(); }
    }

    public IReadOnlyCollection<int> CompletedStoryChapterIndexes
    {
        get { lock (_completedStoryChapterIndexes) return _completedStoryChapterIndexes.ToArray(); }
    }

    public async Task MarkStoryChapterCompletedAsync(int chapterIndex, CancellationToken cancellationToken = default)
    {
        await _lock.WaitAsync(cancellationToken);
        try
        {
            lock (_completedStoryChapterIndexes)
                if (!_completedStoryChapterIndexes.Add(chapterIndex)) return;
            await SaveAsync(cancellationToken);
        }
        finally { _lock.Release(); }
    }

    public void AddUnlockedFreePlayChapter(int chapterIndex)
    {
        lock (_unlockedFreePlayChapterIndexes) _unlockedFreePlayChapterIndexes.Add(chapterIndex);
    }

    public void AddUnlockedChallengeChapter(int chapterIndex)
    {
        lock (_unlockedChallengeChapterIndexes) _unlockedChallengeChapterIndexes.Add(chapterIndex);
    }

    public void AddUnlockedCharacter(int characterIndex)
    {
        lock (_unlockedCharacterIndexes) _unlockedCharacterIndexes.Add(characterIndex);
    }

    public void AddUnlockedVehicle(int vehicleIndex)
    {
        lock (_unlockedVehicleIndexes) _unlockedVehicleIndexes.Add(vehicleIndex);
    }

    public IReadOnlyCollection<int> UnlockedExtraSlots
    {
        get { lock (_unlockedExtraSlots) return _unlockedExtraSlots.ToArray(); }
    }

    public void AddUnlockedExtra(int extraSlot)
    {
        lock (_unlockedExtraSlots) _unlockedExtraSlots.Add(extraSlot);
    }

    public async Task SetNextItemIndexAsync(long nextItemIndex, CancellationToken cancellationToken = default)
    {
        await _lock.WaitAsync(cancellationToken);
        try { _nextItemIndex = Math.Max(_nextItemIndex, nextItemIndex); await SaveAsync(cancellationToken); }
        finally { _lock.Release(); }
    }

    public async Task<bool> AddAsync(long locationId, CancellationToken cancellationToken = default)
    {
        await _lock.WaitAsync(cancellationToken);
        try
        {
            lock (_locations)
                if (!_locations.Add(locationId)) return false;
            await SaveAsync(cancellationToken);
            return true;
        }
        finally { _lock.Release(); }
    }

    private async Task SaveAsync(CancellationToken cancellationToken)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(_path)!);
        var temporaryPath = _path + ".tmp";
        HashSet<long> locations;
        lock (_locations) locations = new HashSet<long>(_locations);
        HashSet<int> unlockedCharacters;
        lock (_unlockedCharacterIndexes) unlockedCharacters = new HashSet<int>(_unlockedCharacterIndexes);
        HashSet<int> unlockedVehicles;
        lock (_unlockedVehicleIndexes) unlockedVehicles = new HashSet<int>(_unlockedVehicleIndexes);
        HashSet<int> unlockedExtras;
        lock (_unlockedExtraSlots) unlockedExtras = new HashSet<int>(_unlockedExtraSlots);
        HashSet<int> unlockedChapters;
        lock (_unlockedChapterIndexes) unlockedChapters = new HashSet<int>(_unlockedChapterIndexes);
        HashSet<int> unlockedFreePlayChapters;
        lock (_unlockedFreePlayChapterIndexes) unlockedFreePlayChapters = new HashSet<int>(_unlockedFreePlayChapterIndexes);
        HashSet<int> unlockedChallengeChapters;
        lock (_unlockedChallengeChapterIndexes) unlockedChallengeChapters = new HashSet<int>(_unlockedChallengeChapterIndexes);
        HashSet<int> completedStoryChapters;
        lock (_completedStoryChapterIndexes) completedStoryChapters = new HashSet<int>(_completedStoryChapterIndexes);
        var state = new StoredState
        {
            Locations = locations,
            NextItemIndex = _nextItemIndex,
            PendingStuds = PendingStuds,
            SessionIdentity = _sessionIdentity,
            UnlockedCharacterIndexes = unlockedCharacters,
            UnlockedVehicleIndexes = unlockedVehicles,
            UnlockedExtraSlots = unlockedExtras,
            UnlockedChapterIndexes = unlockedChapters,
            UnlockedFreePlayChapterIndexes = unlockedFreePlayChapters,
            UnlockedChallengeChapterIndexes = unlockedChallengeChapters,
            CompletedStoryChapterIndexes = completedStoryChapters,
        };
        await File.WriteAllTextAsync(temporaryPath, JsonSerializer.Serialize(state), cancellationToken);
        File.Move(temporaryPath, _path, true);
    }
}
