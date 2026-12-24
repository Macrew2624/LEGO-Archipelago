using Reloaded.Hooks.ReloadedII.Interfaces;
using Reloaded.Mod.Interfaces;
using LegoStarWarsTCS.Template;
using LegoStarWarsTCS.Configuration;
#if DEBUG
using System.Diagnostics;
#endif

namespace LegoStarWarsTCS;

/// <summary>
/// Your mod logic goes here.
/// </summary>
public class Mod : ModBase // <= Do not Remove.
{
    private const long StudsItemId = 1_234_567_001;
    private const long SilverStudItemId = 1_234_567_002;
    private const long GoldStudItemId = 1_234_567_003;
    private const long BlueStudItemId = 1_234_567_004;
    private const long PurpleStudItemId = 1_234_567_005;
    private static readonly uint[] StudDenominationValues = { 10, 100, 1_000, 10_000 };
    private const long FirstChapterUnlockItemId = 1_234_567_100;
    private const int ChapterUnlockItemCount = 36;
    private const long FirstCharacterUnlockItemId = 1_234_567_200;
    private const long FirstExtraItemId = 1_234_567_700;
    private const int ExtraItemCount = 44;
    private const long FirstBonusLevelLocationId = 1_234_575_000;
    private const int BonusLevelLocationCount = 5;
    private static readonly string[] BonusLevelNames =
        { "Pod Race (Original)", "Gunship Cavalry (Original)", "A New Hope", "New Town", "LEGO City" };
    private const long FirstEpisodeBonusLocationId = 1_234_575_100;
    private const int EpisodeBonusLocationCount = 12;
    private const long FirstHintPurchaseLocationId = 1_234_576_000;
    private const int HintPurchaseLocationCount = 14;
    private const long FirstSuperStoryLocationId = 1_234_576_100;
    private const int SuperStoryLocationCount = 6;
    private const long FirstBountyMissionLocationId = 1_234_576_200;
    private const int BountyMissionLocationCount = 20;
    private const long FirstGoldBrickPurchaseLocationId = 1_234_576_300;
    private const int GoldBrickPurchaseLocationCount = 14;
    private const int CharacterUnlockItemCount = 124;
    private const long FirstVehicleUnlockItemId = 1_234_567_400;
    private const int VehicleUnlockItemCount = 21;
    private const long FirstFreePlayUnlockItemId = 1_234_567_500;
    private const int FreePlayUnlockItemCount = 36;
    private const long FirstChallengeUnlockItemId = 1_234_567_600;
    private const int ChallengeUnlockItemCount = 36;
    private const long FirstCollectibleLocationId = 1_234_568_000;
    private const int CollectibleLocationCount = 432;
    private const long FirstStoryLocationId = 1_234_569_000;
    private const int StoryLocationCount = 36;
    private const long FirstChallengeLocationId = 1_234_570_000;
    private const int ChallengeLocationCount = 36;
    private const long FirstShopPurchaseLocationId = 1_234_571_000;
    private const int ShopPurchaseLocationCount = 89;
    private const long FirstExtraShopPurchaseLocationId = 1_234_572_000;
    private const int ExtraShopPurchaseLocationCount = 44;
    private const long FirstLevelUnlockLocationId = 1_234_573_000;
    private const int LevelUnlockLocationCount = 55;
    private const long FirstSpecialUnlockLocationId = 1_234_574_000;
    private const int SpecialUnlockLocationCount = 2;
    private const int TotalCheckCount = CollectibleLocationCount + StoryLocationCount + ChallengeLocationCount +
        ShopPurchaseLocationCount + ExtraShopPurchaseLocationCount + LevelUnlockLocationCount +
        SpecialUnlockLocationCount;
    private static readonly string[] ChapterNames =
    {
        "Episode I - Chapter 1 - Negotiations", "Episode I - Chapter 2 - Invasion of Naboo",
        "Episode I - Chapter 3 - Escape from Naboo", "Episode I - Chapter 4 - Mos Espa Podrace",
        "Episode I - Chapter 5 - Retake Theed Palace", "Episode I - Chapter 6 - Darth Maul",
        "Episode II - Chapter 1 - Bounty Hunter Pursuit", "Episode II - Chapter 2 - Discovery on Kamino",
        "Episode II - Chapter 3 - Droid Factory", "Episode II - Chapter 4 - Jedi Battle",
        "Episode II - Chapter 5 - Gunship Cavalry", "Episode II - Chapter 6 - Count Dooku",
        "Episode III - Chapter 1 - Battle over Coruscant",
        "Episode III - Chapter 2 - Chancellor in Peril", "Episode III - Chapter 3 - General Grievous",
        "Episode III - Chapter 4 - Defense of Kashyyyk", "Episode III - Chapter 5 - Ruin of the Jedi",
        "Episode III - Chapter 6 - Darth Vader", "Episode IV - Chapter 1 - Secret Plans",
        "Episode IV - Chapter 2 - Through the Jundland Wastes", "Episode IV - Chapter 3 - Mos Eisley Spaceport",
        "Episode IV - Chapter 4 - Rescue the Princess", "Episode IV - Chapter 5 - Death Star Escape",
        "Episode IV - Chapter 6 - Rebel Attack", "Episode V - Chapter 1 - Hoth Battle",
        "Episode V - Chapter 2 - Escape from Echo Base", "Episode V - Chapter 3 - Falcon Flight",
        "Episode V - Chapter 4 - Dagobah", "Episode V - Chapter 5 - Cloud City Trap",
        "Episode V - Chapter 6 - Betrayal over Bespin", "Episode VI - Chapter 1 - Jabba's Palace",
        "Episode VI - Chapter 2 - The Great Pit of Carkoon", "Episode VI - Chapter 3 - Speeder Showdown",
        "Episode VI - Chapter 4 - The Battle of Endor", "Episode VI - Chapter 5 - Jedi Destiny",
        "Episode VI - Chapter 6 - Into the Death Star"
    };
    private static readonly int[] CharacterSaveIndices = GameStateProbe.RandomizedCharacterSaveIndices;
    private static readonly int[] VehicleSaveIndices = GameStateProbe.RandomizedVehicleSaveIndices;
    /// <summary>
    /// Provides access to the mod loader API.
    /// </summary>
    private readonly IModLoader _modLoader;

    /// <summary>
    /// Provides access to the Reloaded.Hooks API.
    /// </summary>
    /// <remarks>This is null if you remove dependency on Reloaded.SharedLib.Hooks in your mod.</remarks>
    private readonly IReloadedHooks? _hooks;

    /// <summary>
    /// Provides access to the Reloaded logger.
    /// </summary>
    private readonly ILogger _logger;

    /// <summary>
    /// Entry point into the mod, instance that created this class.
    /// </summary>
    private readonly IMod _owner;

    /// <summary>
    /// Provides access to this mod's configuration.
    /// </summary>
    private Config _configuration;

    /// <summary>
    /// The configuration of the currently executing mod.
    /// </summary>
    private readonly IModConfig _modConfig;
    private ArchipelagoConnection? _archipelagoConnection;
    private readonly CheckStore _checkStore = new();
    private readonly CancellationTokenSource _lifetime = new();
    private readonly SemaphoreSlim _connectionLock = new(1, 1);
    private bool _recognizedGameBuild;
    private volatile bool _playableUnlockRandomizationActive;
    private volatile bool _sessionReady;
    // Replaced as a whole on each connection, so readers on other threads never see a half-updated set.
    private volatile SlotOptions _slotOptions = SlotOptions.Default;
    // Every location in the connected slot, from the server; null until connected. Locations depend on
    // the slot's options, so the all-checks goal follows the server's list.
    private volatile IReadOnlySet<long>? _serverLocations;

    public Mod(ModContext context)
    {
        _modLoader = context.ModLoader;
        _hooks = context.Hooks;
        _logger = context.Logger;
        _owner = context.Owner;
        _configuration = context.Configuration;
        _modConfig = context.ModConfig;

        _logger.WriteLine($"[{_modConfig.ModId}] Loaded client assembly: '{typeof(Mod).Assembly.Location}'.");

        try
        {
            var identity = GameExecutableIdentity.InspectCurrentProcess();
            _recognizedGameBuild = identity.MatchesInspectedBinary;
            _logger.WriteLine(identity.MatchesInspectedBinary
                ? $"Recognized inspected game executable (SHA-256 {identity.Sha256})."
                : $"Unrecognized game executable at '{identity.Path}' (SHA-256 {identity.Sha256}); memory access is disabled.");
            if (identity.MatchesInspectedBinary)
            {
                _sessionReady = !_configuration.ConnectOnLaunch;
                _ = GameStateProbe.RunAsync(
                    _logger,
                    locationId => ReportLocationCheckAsync(locationId, _lifetime.Token),
                    () => _playableUnlockRandomizationActive ? _checkStore.UnlockedPlayableItemIndexes : null,
                    () => _playableUnlockRandomizationActive ? _checkStore.UnlockedChapterIndexes : null,
                    () => _playableUnlockRandomizationActive ? _checkStore.UnlockedFreePlayChapterIndexes : null,
                    () => _playableUnlockRandomizationActive ? _checkStore.UnlockedChallengeChapterIndexes : null,
                    () => _playableUnlockRandomizationActive && _slotOptions.RandomizeExtras ? _checkStore.UnlockedExtraSlots : null,
                    () => _checkStore.CompletedStoryChapterIndexes,
                    chapterIndex => _checkStore.MarkStoryChapterCompletedAsync(chapterIndex, _lifetime.Token),
                    () => _sessionReady ? _checkStore.PendingStuds : 0,
                    paid => _checkStore.TakePendingStudsAsync(paid, _lifetime.Token),
                    () => _configuration.LogGameStateDiagnostics && _sessionReady,
                    _lifetime.Token);
            }
        }
        catch (Exception exception)
        {
            _logger.WriteLine($"Could not identify game executable; memory access is disabled: {exception.Message}");
        }

#if DEBUG
        // Attaches debugger in debug mode; ignored in release.
        Debugger.Launch();
#endif

        // For more information about this template, please see
        // https://reloaded-project.github.io/Reloaded-II/ModTemplate/

        // If you want to implement e.g. unload support in your mod,
        // and some other neat features, override the methods in ModBase.

        // Without a recognized build no received item can take effect, and connecting would still
        // advance the item index, losing those items for good. Stay offline instead.
        if (_configuration.ConnectOnLaunch && !_recognizedGameBuild)
            _logger.WriteLine($"[{_modConfig.ModId}] Not connecting to Archipelago: received items cannot be applied to an unrecognized game executable.");
        else if (_configuration.ConnectOnLaunch)
            _ = ConnectToArchipelagoAsync(_configuration);
    }

    #region Standard Overrides
    public override void ConfigurationUpdated(Config configuration)
    {
        // Apply settings from configuration.
        // ... your code here.
        _configuration = configuration;
        _logger.WriteLine($"[{_modConfig.ModId}] Config Updated: Applying");
    }

    public override void Disposing()
    {
        // Cancelling ends the connect loop, whose finally block disposes the active connection.
        // Disposing it here as well would race that block.
        _lifetime.Cancel();
    }

    private async Task ConnectToArchipelagoAsync(Config configuration)
    {
        if (string.IsNullOrWhiteSpace(configuration.SlotName))
        {
            _logger.WriteLine($"[{_modConfig.ModId}] Archipelago slot name is empty; not connecting.");
            return;
        }

        while (!_lifetime.IsCancellationRequested)
        {
            var connection = new ArchipelagoConnection(_logger);
            connection.ItemReceived += ApplyReceivedItem;
            connection.SessionConnected += () =>
            {
                _slotOptions = SlotOptions.FromSlotData(connection.SlotData);
                _serverLocations = connection.ServerLocations;
                _logger.WriteLine($"[{_modConfig.ModId}] Slot options: {_slotOptions}");
                _playableUnlockRandomizationActive = true;
                _logger.WriteLine($"[{_modConfig.ModId}] Authenticated session active; randomized unlock enforcement is now enabled.");
            };
            connection.ItemIndexAdvanced += index => _ = PersistNextItemIndexAsync(index);

            try
            {
                await _connectionLock.WaitAsync(_lifetime.Token);
                try { _archipelagoConnection = connection; }
                finally { _connectionLock.Release(); }

                await connection.ConnectAsync(configuration,
                    async identity =>
                    {
                        var nextItemIndex = await _checkStore.PrepareForSessionAsync(
                            identity, ResetGameForNewSessionAsync, _lifetime.Token);
                        _sessionReady = true;
                        return nextItemIndex;
                    }, _lifetime.Token);
                await connection.ReplayLocationChecksAsync(_checkStore.Locations, _lifetime.Token);
                _logger.WriteLine($"[{_modConfig.ModId}] Local check progress: {_checkStore.Locations.Count}/{_serverLocations?.Count ?? TotalCheckCount} checks recorded.");
                if (IsGoalComplete())
                    await connection.ReportGoalCompletionAsync(_lifetime.Token);
                await connection.Completion;
                if (!_lifetime.IsCancellationRequested)
                    _logger.WriteLine($"[{_modConfig.ModId}] Archipelago connection closed; retrying in 5 seconds.");
            }
            catch (OperationCanceledException) when (_lifetime.IsCancellationRequested) { }
            catch (Exception exception)
            {
                _logger.WriteLine($"[{_modConfig.ModId}] Archipelago connection failed: {FormatExceptionChain(exception)}");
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

    private async Task PersistNextItemIndexAsync(long index)
    {
        try { await _checkStore.SetNextItemIndexAsync(index, _lifetime.Token); }
        catch (OperationCanceledException) { }
        catch (Exception exception)
        {
            _logger.WriteLine($"[{_modConfig.ModId}] Could not save received item progress: {exception.Message}");
        }
    }

    private Task ResetGameForNewSessionAsync()
    {
        if (!_recognizedGameBuild)
            throw new InvalidOperationException("Cannot reset save slots because the running game executable is not recognized.");

        var (backedUp, backupDirectory) = GameSaveResetter.BackUpAndRemoveAllSlots();
        GameStateProbe.ResetRandomizedProgressForNewSeed();
        _logger.WriteLine(backedUp > 0
            ? $"[{_modConfig.ModId}] Backed up and removed {backedUp} game save slot(s) for the new Archipelago session: {backupDirectory}"
            : $"[{_modConfig.ModId}] No game save files were present; reset randomized progress in memory for the new Archipelago session.");
        return Task.CompletedTask;
    }

    private void ApplyReceivedItem(long itemId, long sendingPlayerId, string gameName, long sourceLocationId)
    {
        if (itemId >= FirstChapterUnlockItemId && itemId < FirstChapterUnlockItemId + ChapterUnlockItemCount)
        {
            if (!_recognizedGameBuild)
                throw new InvalidOperationException("Cannot unlock a Story chapter safely: the running game executable is not recognized.");

            var chapterIndex = (int)(itemId - FirstChapterUnlockItemId);
            _checkStore.AddUnlockedChapter(chapterIndex);
            GameStateProbe.UnlockStoryChapter(chapterIndex);
            _logger.WriteLine($"[{_modConfig.ModId}] Unlocked Story: {ChapterNames[chapterIndex]} (received from location {sourceLocationId}).");
            if (_slotOptions.BundleModeUnlocks)
            {
                // With bundled mode unlocks the seed has no Free Play or Challenge items; the Chapter Unlock opens both.
                _checkStore.AddUnlockedFreePlayChapter(chapterIndex);
                _checkStore.AddUnlockedChallengeChapter(chapterIndex);
                _logger.WriteLine($"[{_modConfig.ModId}] Unlocked Free Play and Challenge mode: {ChapterNames[chapterIndex]} (bundled with its Chapter Unlock).");
            }
            return;
        }

        if (itemId >= FirstFreePlayUnlockItemId && itemId < FirstFreePlayUnlockItemId + FreePlayUnlockItemCount)
        {
            var chapterIndex = (int)(itemId - FirstFreePlayUnlockItemId);
            _checkStore.AddUnlockedFreePlayChapter(chapterIndex);
            _logger.WriteLine($"[{_modConfig.ModId}] Unlocked Free Play: {ChapterNames[chapterIndex]} (received from location {sourceLocationId}).");
            return;
        }

        if (itemId >= FirstChallengeUnlockItemId && itemId < FirstChallengeUnlockItemId + ChallengeUnlockItemCount)
        {
            var chapterIndex = (int)(itemId - FirstChallengeUnlockItemId);
            _checkStore.AddUnlockedChallengeChapter(chapterIndex);
            _logger.WriteLine($"[{_modConfig.ModId}] Unlocked Challenge mode: {ChapterNames[chapterIndex]} (received from location {sourceLocationId}).");
            return;
        }

        if (itemId >= FirstExtraItemId && itemId < FirstExtraItemId + ExtraItemCount)
        {
            var extraSlot = (int)(itemId - FirstExtraItemId);
            _checkStore.AddUnlockedExtra(extraSlot);
            _logger.WriteLine($"[{_modConfig.ModId}] Unlocked Extra slot {extraSlot} from location {sourceLocationId}.");
            return;
        }

        if (itemId >= FirstCharacterUnlockItemId && itemId < FirstCharacterUnlockItemId + CharacterUnlockItemCount)
        {
            if (!_recognizedGameBuild)
                throw new InvalidOperationException("Cannot apply a character unlock safely: the running game executable is not recognized.");

            var itemIndex = (int)(itemId - FirstCharacterUnlockItemId);
            var saveIndex = CharacterSaveIndices[itemIndex];
            _checkStore.AddUnlockedCharacter(saveIndex);
            _logger.WriteLine($"[{_modConfig.ModId}] Unlocked character index {saveIndex} from location {sourceLocationId}.");
            return;
        }

        if (itemId >= FirstVehicleUnlockItemId && itemId < FirstVehicleUnlockItemId + VehicleUnlockItemCount)
        {
            if (!_recognizedGameBuild)
                throw new InvalidOperationException("Cannot apply a vehicle unlock safely: the running game executable is not recognized.");

            var itemIndex = (int)(itemId - FirstVehicleUnlockItemId);
            var saveIndex = VehicleSaveIndices[itemIndex];
            _checkStore.AddUnlockedVehicle(saveIndex);
            _logger.WriteLine($"[{_modConfig.ModId}] Unlocked vehicle index {saveIndex} from location {sourceLocationId}.");
            return;
        }

        var studAmount = itemId switch
        {
            SilverStudItemId => 10u,
            GoldStudItemId => 100u,
            BlueStudItemId => 1_000u,
            PurpleStudItemId => 10_000u,
            StudsItemId => StudDenominationValues[Random.Shared.Next(StudDenominationValues.Length)],
            _ => 0u
        };
        if (studAmount == 0)
        {
            _logger.WriteLine($"[{_modConfig.ModId}] Received unsupported item {itemId}; no game effect was applied.");
            return;
        }

        if (!_recognizedGameBuild)
            throw new InvalidOperationException("Cannot apply Studs safely: the running game executable is not recognized.");

        _checkStore.AddPendingStuds(studAmount);
        _logger.WriteLine($"[{_modConfig.ModId}] Received {studAmount} Studs from location {sourceLocationId}; they are paid while a save is being played.");
    }

    /// <summary>Persists a detected location check and sends it when connected.</summary>
    internal async Task ReportLocationCheckAsync(long locationId, CancellationToken cancellationToken = default)
    {
        if (!await _checkStore.AddAsync(locationId, cancellationToken)) return;
        var locationName = GetLocationName(locationId);
        await _connectionLock.WaitAsync(cancellationToken);
        try
        {
            if (_archipelagoConnection is not null)
            {
                _logger.WriteLine($"[{_modConfig.ModId}] Check found: {locationName} (sending to Archipelago).");
                try
                {
                    await _archipelagoConnection.SendLocationCheckAsync(locationId, cancellationToken);
                    if (IsGoalComplete())
                        await _archipelagoConnection.ReportGoalCompletionAsync(cancellationToken);
                }
                catch (Exception exception) when (exception is not OperationCanceledException)
                {
                    // The check is already saved and is replayed on reconnect. Letting this escape
                    // would stop the game state probe that called us.
                    _logger.WriteLine($"[{_modConfig.ModId}] Could not send {locationName} now; it will be sent after reconnecting: {exception.Message}");
                }
            }
            else
                _logger.WriteLine($"[{_modConfig.ModId}] Check found: {locationName} (saved locally; will send after reconnecting).");
        }
        finally { _connectionLock.Release(); }
    }

    private static string GetLocationName(long locationId)
    {
        if (locationId >= FirstStoryLocationId && locationId < FirstStoryLocationId + StoryLocationCount)
            return $"{ChapterNames[(int)(locationId - FirstStoryLocationId)]} - Story Completion";
        if (locationId >= FirstChallengeLocationId && locationId < FirstChallengeLocationId + ChallengeLocationCount)
            return $"{ChapterNames[(int)(locationId - FirstChallengeLocationId)]} - Challenge Completion";
        if (locationId >= FirstShopPurchaseLocationId && locationId < FirstShopPurchaseLocationId + ShopPurchaseLocationCount)
            return $"Characters shop purchase slot {(int)(locationId - FirstShopPurchaseLocationId) + 1}";
        if (locationId >= FirstExtraShopPurchaseLocationId && locationId < FirstExtraShopPurchaseLocationId + ExtraShopPurchaseLocationCount)
            return $"Extras shop purchase slot {(int)(locationId - FirstExtraShopPurchaseLocationId) + 1}";
        if (locationId >= FirstLevelUnlockLocationId && locationId < FirstLevelUnlockLocationId + LevelUnlockLocationCount)
            return $"Level Completion character/vehicle unlock {(int)(locationId - FirstLevelUnlockLocationId) + 1}";
        if (locationId == FirstSpecialUnlockLocationId)
            return "All Minikits - Unlock Slave I";
        if (locationId == FirstSpecialUnlockLocationId + 1)
            return "Indiana Jones Trailer";
        if (locationId >= FirstBonusLevelLocationId && locationId < FirstBonusLevelLocationId + BonusLevelLocationCount)
            return $"Bonus Level - {BonusLevelNames[locationId - FirstBonusLevelLocationId]} Completion";
        if (locationId >= FirstHintPurchaseLocationId && locationId < FirstHintPurchaseLocationId + HintPurchaseLocationCount)
            return $"Purchase Hint {locationId - FirstHintPurchaseLocationId + 1}";
        if (locationId >= FirstSuperStoryLocationId && locationId < FirstSuperStoryLocationId + SuperStoryLocationCount)
            return $"Episode {locationId - FirstSuperStoryLocationId + 1} - Super Story Completion";
        if (locationId >= FirstBountyMissionLocationId && locationId < FirstBountyMissionLocationId + BountyMissionLocationCount)
            return $"Bounty Hunter Mission {locationId - FirstBountyMissionLocationId + 1}";
        if (locationId >= FirstGoldBrickPurchaseLocationId && locationId < FirstGoldBrickPurchaseLocationId + GoldBrickPurchaseLocationCount)
            return $"Purchase Gold Brick {locationId - FirstGoldBrickPurchaseLocationId + 1}";
        if (locationId >= FirstEpisodeBonusLocationId && locationId < FirstEpisodeBonusLocationId + EpisodeBonusLocationCount)
        {
            var offset = (int)(locationId - FirstEpisodeBonusLocationId);
            return $"Episode {offset / 2 + 1} - {(offset % 2 == 0 ? "Character" : "Minikit")} Bonus Completion";
        }
        if (locationId >= FirstCollectibleLocationId && locationId < FirstCollectibleLocationId + CollectibleLocationCount)
        {
            var offset = (int)(locationId - FirstCollectibleLocationId);
            var chapter = offset / 12;
            var check = offset % 12;
            var suffix = check < 10 ? $"Minikit {check + 1}" : check == 10 ? "True Jedi" : "Power Brick";
            return $"{ChapterNames[chapter]} - {suffix}";
        }
        return $"Unknown location {locationId}";
    }

    private static string FormatExceptionChain(Exception exception)
    {
        var details = new List<string>();
        for (var current = exception; current is not null; current = current.InnerException)
            details.Add($"{current.GetType().Name}: {current.Message}");
        return string.Join(" -> ", details);
    }

    private bool IsGoalComplete()
    {
        var options = _slotOptions;
        var reportedLocations = _checkStore.Locations.ToHashSet();
        return options.Goal switch
        {
            SlotOptions.StoryChaptersGoal => CountReported(reportedLocations, FirstStoryLocationId, StoryLocationCount) == StoryLocationCount,
            SlotOptions.PercentagesGoal => HasReachedPercentages(reportedLocations, options),
            _ => _serverLocations is { } serverLocations
                ? serverLocations.All(reportedLocations.Contains)
                : HasReportedAllChecks(reportedLocations),
        };
    }

    private static int CountReported(HashSet<long> reportedLocations, long firstLocationId, int count) =>
        Enumerable.Range(0, count).Count(index => reportedLocations.Contains(firstLocationId + index));

    // Matches the world: each group needs ceil(percentage x size / 100) of its checks.
    private static int Needed(int percentage, int size) => (percentage * size + 99) / 100;

    private static bool HasReachedPercentages(HashSet<long> reportedLocations, SlotOptions options)
    {
        var minikits = Enumerable.Range(0, CollectibleLocationCount)
            .Count(offset => offset % 12 < 10 && reportedLocations.Contains(FirstCollectibleLocationId + offset));
        return minikits >= Needed(options.MinikitPercentage, StoryLocationCount * 10) &&
            CountReported(reportedLocations, FirstChallengeLocationId, ChallengeLocationCount) >=
                Needed(options.ChallengePercentage, ChallengeLocationCount) &&
            CountReported(reportedLocations, FirstShopPurchaseLocationId, ShopPurchaseLocationCount) >=
                Needed(options.CharactersShopPercentage, ShopPurchaseLocationCount) &&
            CountReported(reportedLocations, FirstExtraShopPurchaseLocationId, ExtraShopPurchaseLocationCount) >=
                Needed(options.ExtrasShopPercentage, ExtraShopPurchaseLocationCount);
    }

    private static bool HasReportedAllChecks(HashSet<long> reportedLocations)
    {
        for (var index = 0; index < CollectibleLocationCount; index++)
            if (!reportedLocations.Contains(FirstCollectibleLocationId + index)) return false;
        for (var index = 0; index < StoryLocationCount; index++)
            if (!reportedLocations.Contains(FirstStoryLocationId + index)) return false;
        for (var index = 0; index < ChallengeLocationCount; index++)
            if (!reportedLocations.Contains(FirstChallengeLocationId + index)) return false;
        for (var index = 0; index < ShopPurchaseLocationCount; index++)
            if (!reportedLocations.Contains(FirstShopPurchaseLocationId + index)) return false;
        for (var index = 0; index < ExtraShopPurchaseLocationCount; index++)
            if (!reportedLocations.Contains(FirstExtraShopPurchaseLocationId + index)) return false;
        for (var index = 0; index < LevelUnlockLocationCount; index++)
            if (!reportedLocations.Contains(FirstLevelUnlockLocationId + index)) return false;
        for (var index = 0; index < SpecialUnlockLocationCount; index++)
            if (!reportedLocations.Contains(FirstSpecialUnlockLocationId + index)) return false;
        return true;
    }
    #endregion

    #region For Exports, Serialization etc.
#pragma warning disable CS8618 // Non-nullable field must contain a non-null value when exiting constructor. Consider declaring as nullable.
    public Mod() { }
#pragma warning restore CS8618
    #endregion
}
