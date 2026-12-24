using Reloaded.Hooks.ReloadedII.Interfaces;
using Reloaded.Mod.Interfaces;
using LegoCityUndercover.Template;
using LegoCityUndercover.Configuration;

namespace LegoCityUndercover;

/// <summary>
/// Archipelago client for LEGO City Undercover. Keeps received items and found checks in
/// %LOCALAPPDATA%/LEGO-Archipelago/lego-city-undercover-progress.json; GameState finds checks in the game's save data
/// and makes the game match the received items, once a session has been prepared in this launch.
/// </summary>
public class Mod : ModBase // <= Do not Remove.
{
    private readonly IModLoader _modLoader;
    private readonly IReloadedHooks? _hooks;
    private readonly ILogger _logger;
    private readonly IMod _owner;
    private Config _configuration;
    private readonly IModConfig _modConfig;

    private readonly CheckStore _checkStore = new();
    private readonly CancellationTokenSource _lifetime = new();
    private readonly SemaphoreSlim _connectionLock = new(1, 1);
    private ArchipelagoConnection? _archipelagoConnection;
    private bool _recognizedGameBuild;
    // Replaced as a whole on each connection, so readers on other threads never see a half-updated set.
    private volatile SlotOptions _slotOptions = SlotOptions.Default;
    // Every location in the connected slot, from the server; null until connected.
    private volatile IReadOnlySet<long>? _serverLocations;
    // Set once this launch has connected to a slot: until then the loaded save may belong to another game.
    private volatile bool _sessionReady;

    public Mod(ModContext context)
    {
        _modLoader = context.ModLoader;
        _hooks = context.Hooks;
        _logger = context.Logger;
        _owner = context.Owner;
        _configuration = context.Configuration;
        _modConfig = context.ModConfig;

        Log($"Loaded client assembly: '{typeof(Mod).Assembly.Location}'.");
        try
        {
            var identity = GameExecutableIdentity.InspectCurrentProcess();
            _recognizedGameBuild = identity.MatchesInspectedBinary;
            Log(identity.MatchesInspectedBinary
                ? $"Recognized inspected game executable (SHA-256 {identity.Sha256})."
                : $"Unrecognized game executable at '{identity.Path}' (SHA-256 {identity.Sha256}).");
        }
        catch (Exception exception)
        {
            Log($"Could not identify game executable: {exception.Message}");
        }
        if (_recognizedGameBuild)
            _ = new GameState(ProcessMemory.OfGame(), GetReceivedState, location => ReportLocationCheckAsync(location, _lifetime.Token),
                paid => _checkStore.TakePendingStudsAsync(paid, _lifetime.Token)).RunAsync(_logger, _lifetime.Token);

        // Saved progress belongs to one seed, and a new seed sets the game's save aside: never do that to an
        // unrecognized executable, whose save layout this client was not written for.
        if (_configuration.ConnectOnLaunch && !_recognizedGameBuild)
            Log("Not connecting to Archipelago: the game executable is not the inspected Steam build.");
        else if (_configuration.ConnectOnLaunch)
            _ = ConnectToArchipelagoAsync(_configuration);
    }

    private void Log(string message) => _logger.WriteLine($"[{_modConfig.ModId}] {message}");

    #region Standard Overrides
    public override void ConfigurationUpdated(Config configuration)
    {
        _configuration = configuration;
        Log("Config Updated: Applying");
    }

    public override void Disposing()
    {
        // Cancelling ends the connect loop, whose finally block disposes the active connection.
        _lifetime.Cancel();
    }
    #endregion

    private async Task ConnectToArchipelagoAsync(Config configuration)
    {
        if (string.IsNullOrWhiteSpace(configuration.SlotName))
        {
            Log("Archipelago slot name is empty; not connecting.");
            return;
        }

        while (!_lifetime.IsCancellationRequested)
        {
            var connection = new ArchipelagoConnection(_logger);
            connection.ItemReceived += RecordReceivedItem;
            connection.SessionConnected += () =>
            {
                _slotOptions = SlotOptions.FromSlotData(connection.SlotData);
                _serverLocations = connection.ServerLocations;
                Log($"Slot options: {_slotOptions}");
                if (_slotOptions.LogicVersion != GameData.LogicVersion)
                    Log($"This seed was made with logic version {_slotOptions.LogicVersion}; this client expects {GameData.LogicVersion}.");
            };
            try
            {
                await _connectionLock.WaitAsync(_lifetime.Token);
                try { _archipelagoConnection = connection; }
                finally { _connectionLock.Release(); }

                await connection.ConnectAsync(configuration,
                    async identity =>
                    {
                        var next = await _checkStore.PrepareForSessionAsync(identity, ResetGameForNewSessionAsync, _lifetime.Token);
                        _sessionReady = true;
                        return next;
                    },
                    _lifetime.Token);
                await connection.ReplayLocationChecksAsync(_checkStore.Locations, _lifetime.Token);
                Log($"Local check progress: {_checkStore.Locations.Count(id => _serverLocations?.Contains(id) != false)}/{_serverLocations?.Count ?? GameData.LocationNames.Count} checks recorded.");
                LogReceivedState();
                if (IsGoalComplete())
                    await connection.ReportGoalCompletionAsync(_lifetime.Token);
                await connection.Completion;
                if (!_lifetime.IsCancellationRequested)
                    Log("Archipelago connection closed; retrying in 5 seconds.");
            }
            catch (OperationCanceledException) when (_lifetime.IsCancellationRequested) { }
            catch (Exception exception)
            {
                Log($"Archipelago connection failed: {FormatExceptionChain(exception)}");
            }
            finally
            {
                await connection.DisposeAsync();
                await _connectionLock.WaitAsync();
                try { if (ReferenceEquals(_archipelagoConnection, connection)) _archipelagoConnection = null; }
                finally { _connectionLock.Release(); }
            }

            if (!_lifetime.IsCancellationRequested)
            {
                try { await Task.Delay(TimeSpan.FromSeconds(5), _lifetime.Token); }
                catch (OperationCanceledException) { }
            }
        }
    }

    private async Task ResetGameForNewSessionAsync()
    {
        // The game keeps its saves in Steam's cloud storage, which it opens while starting.
        var storage = await SteamStorage.WaitAsync(TimeSpan.FromMinutes(1), _lifetime.Token);
        var (backedUp, backupDirectory) = GameSaveResetter.BackUpAndRemoveAllSlots(storage);
        Log(backedUp > 0
            ? $"New Archipelago seed: moved {backedUp} game save file(s) from Steam's storage to {backupDirectory}."
            : "New Archipelago seed: no game save files to set aside.");
        Log("Start a NEW GAME now: progress in a save loaded before connecting would be sent as checks.");
    }

    /// <summary>Runs on the connection's command loop; saving before returning keeps the item index honest.</summary>
    private void RecordReceivedItem(long itemId, long sourceLocationId, long nextItemIndex)
    {
        if (!GameData.Items.TryGetValue(itemId, out var item))
        {
            Log($"Received unknown item {itemId} from location {sourceLocationId}; ignored.");
            _checkStore.SetNextItemIndexAsync(nextItemIndex, _lifetime.Token).GetAwaiter().GetResult();
            return;
        }
        _checkStore.RecordItemAsync(item, nextItemIndex, _lifetime.Token).GetAwaiter().GetResult();
        Log($"Received {item.Name} (from location {sourceLocationId}).");
    }

    /// <summary>What the game should show; null until this launch has connected, so the game is left alone.</summary>
    private ReceivedState? GetReceivedState()
    {
        if (!_sessionReady) return null;
        return new ReceivedState(
            _checkStore.UnlockedLevels.ToHashSet(),
            _checkStore.UnlockedDisguises.ToHashSet(),
            _checkStore.UnlockedCharacters.ToHashSet(),
            _checkStore.Locations.ToHashSet(),
            _checkStore.PendingStuds,
            _slotOptions.RandomizeExtras ? _checkStore.UnlockedExtras.ToHashSet() : null);
    }

    private void LogReceivedState() =>
        Log($"Received so far: {_checkStore.UnlockedLevels.Count} Level Unlocks, " +
            $"{_checkStore.UnlockedDisguises.Count} Disguise Unlocks, {_checkStore.UnlockedCharacters.Count} characters and vehicles, " +
            $"{_checkStore.UnlockedExtras.Count} Extras, {_checkStore.PendingStuds} Studs waiting.");

    /// <summary>Saves a found check and sends it when connected.</summary>
    internal async Task ReportLocationCheckAsync(long locationId, CancellationToken cancellationToken = default)
    {
        if (!await _checkStore.AddLocationAsync(locationId, cancellationToken)) return;
        // Saved, but not in this seed because of its options, such as a token with Character Tokens off.
        if (_serverLocations?.Contains(locationId) == false) return;
        var locationName = GameData.LocationNames.TryGetValue(locationId, out var name) ? name : $"location {locationId}";
        await _connectionLock.WaitAsync(cancellationToken);
        try
        {
            if (_archipelagoConnection is null)
            {
                Log($"Check found: {locationName} (saved locally; will send after reconnecting).");
                return;
            }
            Log($"Check found: {locationName} (sending to Archipelago).");
            try
            {
                await _archipelagoConnection.SendLocationCheckAsync(locationId, cancellationToken);
                if (IsGoalComplete())
                    await _archipelagoConnection.ReportGoalCompletionAsync(cancellationToken);
            }
            catch (Exception exception) when (exception is not OperationCanceledException)
            {
                // The check is saved and is replayed on reconnect.
                Log($"Could not send {locationName} now; it will be sent after reconnecting: {exception.Message}");
            }
        }
        finally { _connectionLock.Release(); }
    }

    private bool IsGoalComplete()
    {
        var options = _slotOptions;
        var reported = _checkStore.Locations.ToHashSet();
        return options.Goal switch
        {
            SlotOptions.StoryLevelsGoal => GameData.StoryLocations.All(reported.Contains),
            SlotOptions.PercentagesGoal =>
                Count(reported, GameData.ShieldPieceLocations) >= Needed(options.ShieldPiecePercentage, GameData.ShieldPieceLocations.Length) &&
                Count(reported, GameData.CityHeroLocations) >= Needed(options.CityHeroPercentage, GameData.CityHeroLocations.Length) &&
                Count(reported, GameData.RedBrickLocations) >= Needed(options.RedBrickPercentage, GameData.RedBrickLocations.Length) &&
                Count(reported, GameData.CityLocations) >= Needed(options.CityPercentage, GameData.CityLocations.Length) &&
                Count(reported, GameData.ShopLocations) >= Needed(options.CharactersShopPercentage, GameData.ShopLocations.Length) &&
                Count(reported, GameData.ExtraLocations) >= Needed(options.ExtrasShopPercentage, GameData.ExtraLocations.Length),
            // The server's list follows the slot's options (tokens on or off); it is always known once connected.
            _ => _serverLocations is { } serverLocations && serverLocations.All(reported.Contains),
        };
    }

    private static int Count(HashSet<long> reported, long[] group) => group.Count(reported.Contains);

    // Matches the world: each group needs ceil(percentage x size / 100) of its checks.
    private static int Needed(int percentage, int size) => (percentage * size + 99) / 100;

    private static string FormatExceptionChain(Exception exception)
    {
        var details = new List<string>();
        for (var current = exception; current is not null; current = current.InnerException)
            details.Add($"{current.GetType().Name}: {current.Message}");
        return string.Join(" -> ", details);
    }

    #region For Exports, Serialization etc.
#pragma warning disable CS8618 // Non-nullable field must contain a non-null value when exiting constructor. Consider declaring as nullable.
    public Mod() { }
#pragma warning restore CS8618
    #endregion
}
