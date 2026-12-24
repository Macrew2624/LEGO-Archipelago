using System.Buffers.Binary;
using System.ComponentModel;
using System.Diagnostics;
using System.Runtime.InteropServices;
using Reloaded.Mod.Interfaces;

namespace LegoStarWarsTCS;

/// <summary>Detects saved Free Play collectible checks and applies Studs in the recognized TCS Steam build.</summary>
internal static class GameStateProbe
{
    // Addresses translated from the GOG map documented by the Archipelago TCS client.
    private const int ImageBase = 0x00400000;
    private const int CurrentArea = 0x007FD2C1;
    private const int CharacterSwapEnabled = 0x0093B2A4;
    private const int ChapterDoorMode = 0x0087951C;
    private const int ChallengeMode = 0x00856C08;
    private const int GameState = 0x00925394;
    private const int SaveStudCount = 0x0086E4DC;
    // Leads to the current world. In it: the current level's record (its name is at +0x40), then the level's number.
    private const int WorldPointer = 0x00802C54, WorldLevel = 0x128, LevelName = 0x40;
    private static readonly byte[] TitleLevelName = "titles\0"u8.ToArray();
    private const int UnlockedCharacters = 0x0086E5C0;
    // Super Story records: best time (float), best studs, then a byte the game sets on completion.
    private const int SuperStoryCompleteAddress = 0x0086E45C;
    private const int SuperStoryStride = 12;
    private const int SuperStoryCount = 6;
    private const long FirstSuperStoryLocationId = 1_234_576_100;
    // One byte per Bounty Hunter mission, in LEVELS/MISSIONS.TXT order; the best times come before them.
    private const int BountyMissionCompleteAddress = 0x0086E5AC;
    private const int BountyMissionCount = 20;
    private const long FirstBountyMissionLocationId = 1_234_576_200;
    private const int GoldBrickPurchaseFlags = 0x0086E4C0;
    private const int GoldBrickPurchaseFlagBytes = 2;
    private const int GoldBrickPurchaseCount = 14;
    private const long FirstGoldBrickPurchaseLocationId = 1_234_576_300;
    // Hints shop purchase bits. The first five Hints are free and never get a bit, so they are not checks.
    private const int HintPurchaseFlags = 0x0086E49C;
    private const int HintPurchaseFlagBytes = 2;
    private const int FirstPaidHintSlot = 5;
    private const int HintSlotCount = 14;
    private const long FirstHintPurchaseLocationId = 1_234_576_000;
    private const int CharacterShopPurchaseFlags = 0x0086E4A8;
    private const int CharacterShopPurchaseFlagBytes = 12;
    private const int ExtraShopPurchaseFlags = 0x0086E4B8;
    private const int ExtraShopPurchaseFlagBytes = 6;
    private const int IndyTrailerWatchedAddress = 0x0086E4E5;
    private const int AnakinsFlightSaveDataAddress = 0x0086E3AC;
    private const int ActiveShopTypeAddress = 0x008801AC;
    private const byte CantinaShopGameState = 8;
    private const byte CharactersShopType = 1;
    private const byte ExtrasShopType = 2;
    // Per-area save records start at Negotiations (area 0) and are 12 bytes apart; byte +1 is completion.
    // Anakin's Flight (area 58) at AnakinsFlightSaveDataAddress follows the same layout.
    private const int FirstAreaSaveDataAddress = 0x0086E0F4;
    private const int AreaSaveDataStride = 12;
    // Bonus-room levels: Pod Race (Original), Gunship Cavalry (Original), A New Hope, New Town, LEGO City.
    private static readonly byte[] BonusLevelAreaIds = { 4, 15, 29, 57, 59 };
    // Character Bonus then Minikit Bonus for Episodes I to VI.
    private static readonly byte[] EpisodeBonusAreaIds = { 8, 9, 18, 19, 27, 28, 37, 38, 46, 47, 55, 56 };
    private const long FirstBonusLevelLocationId = 1_234_575_000;
    private const long FirstEpisodeBonusLocationId = 1_234_575_100;
    // Extras: one bit per Extra in the unlocked array (Extra id = Extras shop slot), plus a per-Extra
    // "enabled" toggle. Steam addresses converted from the reference TCS client's GOG addresses.
    private const int UnlockedExtrasAddress = 0x0086E4C8;
    private const int ExtraEnabledBaseAddress = 0x007F3DA0;
    private const int ExtraEnabledStride = 0x20;
    private const int ExtrasShopActiveIndexAddress = 0x0087BF0C;
    private const int RandomizedExtraCount = 44;
    private const long FirstLocationId = 1_234_568_000;
    private const long FirstStoryLocationId = 1_234_569_000;
    private const long FirstChallengeLocationId = 1_234_570_000;
    private const long FirstShopPurchaseLocationId = 1_234_571_000;
    private const int ShopPurchaseLocationCount = 89;
    private const long FirstExtraShopPurchaseLocationId = 1_234_572_000;
    private const int ExtraShopPurchaseLocationCount = 44;
    private const long FirstLevelUnlockLocationId = 1_234_573_000;
    private const int AnakinsFlightUnlockOffset = 54;
    private const long FirstSpecialUnlockLocationId = 1_234_574_000;
    private static readonly IReadOnlyDictionary<int, int[]> LevelCompletionUnlockOffsets = new Dictionary<int, int[]>
    {
        [0] = new[] { 0 }, [1] = new[] { 1 }, [2] = new[] { 2, 3 }, [3] = new[] { 4 },
        [4] = new[] { 3, 5, 6, 7 }, [5] = Array.Empty<int>(), [6] = new[] { 8 },
        [7] = new[] { 9, 10 }, [8] = new[] { 11, 12, 6, 13 }, [9] = new[] { 14, 6, 9, 11, 15 },
        [10] = new[] { 53 }, [11] = new[] { 9, 11, 16 }, [12] = new[] { 17, 18, 19, 20 },
        [13] = new[] { 19, 20, 6, 21 }, [14] = new[] { 19, 22 }, [15] = new[] { 16, 23 },
        [16] = new[] { 19, 16 }, [17] = new[] { 19, 20 }, [18] = new[] { 24, 25, 26, 13, 6 },
        [19] = new[] { 27, 28, 13, 6 }, [20] = new[] { 27, 28, 6, 13, 29, 23 },
        [21] = new[] { 30, 31, 23, 6, 13, 28 }, [22] = new[] { 29, 23, 24, 27, 6, 13 },
        [23] = new[] { 32, 33 }, [24] = new[] { 34 }, [25] = new[] { 35, 36, 13, 23 },
        [26] = new[] { 37, 32 }, [27] = new[] { 38, 6, 39, 16 }, [28] = new[] { 40, 6 },
        [29] = new[] { 41, 42, 23, 6, 13 }, [30] = new[] { 43, 23, 44, 13, 6, 45 },
        [31] = new[] { 46, 44, 23, 45, 13, 6, 47 }, [32] = new[] { 48, 49 },
        [33] = new[] { 50, 48, 6, 23, 13, 51 }, [34] = new[] { 44, 52 }, [35] = new[] { 37, 32 }
    };
    private const int ChecksPerChapter = 12;
    private const uint MaximumStudCount = 4_000_000_000;
    private const byte ChapterTallyState = 0;
    private const byte PlayingState = 1;
    private const byte InLevelCutsceneState = 2;

    // Save-data bases are translated from the upstream GOG map to this Steam build (-0x20).
    // The local world order matches all 36 chapter entries, including area 10 (Bounty Hunter Pursuit).
    private static readonly IReadOnlyDictionary<byte, ChapterInfo> ChapterAreas = new Dictionary<byte, ChapterInfo>
    {
        [0] = new(0, 0x0086E0F4), [1] = new(1, 0x0086E100), [2] = new(2, 0x0086E10C),
        [3] = new(3, 0x0086E118), [5] = new(4, 0x0086E130), [6] = new(5, 0x0086E13C),
        [10] = new(6, 0x0086E16C), [11] = new(7, 0x0086E178), [12] = new(8, 0x0086E184),
        [13] = new(9, 0x0086E190), [14] = new(10, 0x0086E19C), [16] = new(11, 0x0086E1B4),
        [20] = new(12, 0x0086E1E4), [21] = new(13, 0x0086E1F0), [22] = new(14, 0x0086E1FC),
        [23] = new(15, 0x0086E208), [24] = new(16, 0x0086E214), [25] = new(17, 0x0086E220),
        [30] = new(18, 0x0086E25C), [31] = new(19, 0x0086E268), [32] = new(20, 0x0086E274),
        [33] = new(21, 0x0086E280), [34] = new(22, 0x0086E28C), [35] = new(23, 0x0086E298),
        [39] = new(24, 0x0086E2C8), [40] = new(25, 0x0086E2D4), [41] = new(26, 0x0086E2E0),
        [42] = new(27, 0x0086E2EC), [43] = new(28, 0x0086E2F8), [44] = new(29, 0x0086E304),
        [48] = new(30, 0x0086E334), [49] = new(31, 0x0086E340), [50] = new(32, 0x0086E34C),
        [51] = new(33, 0x0086E358), [52] = new(34, 0x0086E364), [53] = new(35, 0x0086E370)
    };
    private static readonly IReadOnlyDictionary<int, int> ChapterIndexToSaveDataAddress =
        ChapterAreas.Values.ToDictionary(chapter => chapter.ChapterIndex, chapter => chapter.SaveDataAddress);
    internal static readonly int[] RandomizedCharacterSaveIndices = { 71, 99, 80, 98, 77, 8, 93, 75, 66, 97, 79, 12, 62, 78, 10, 74, 96, 73, 89, 16, 23, 207, 190, 28, 56, 33, 34, 29, 143, 24, 156, 157, 25, 35, 57, 27, 129, 201, 141, 161, 162, 26, 206, 223, 40, 17, 100, 67, 70, 68, 65, 276, 254, 101, 76, 269, 268, 61, 2, 304, 86, 280, 281, 95, 69, 81, 59, 94, 84, 82, 83, 85, 315, 316, 103, 64, 60, 72, 87, 88, 90, 91, 63, 92, 13, 20, 53, 9, 22, 51, 171, 172, 48, 49, 50, 14, 131, 142, 107, 58, 45, 204, 192, 158, 193, 205, 102, 185, 196, 212, 186, 7, 199, 194, 6, 211, 197, 213, 225, 195, 226, 227, 314, 317 };
    internal static readonly int[] RandomizedVehicleSaveIndices = { 259, 272, 3, 285, 221, 291, 36, 39, 32, 38, 261, 277, 292, 293, 295, 37, 128, 182, 209, 198, 11 };
    private static readonly int[] RandomizedPlayableSaveIndices = RandomizedCharacterSaveIndices
        .Concat(RandomizedVehicleSaveIndices).Distinct().ToArray();
    private static readonly int[] ShopSlotPlayableSaveIndices =
    {
        17, 100, 67, 70, 68, 65, 276, 254, 101, 76, 269, 268, 61, 2, 304, 86, 280, 281, 95, 69,
        81, 59, 94, 84, 82, 83, 85, 315, 316, 103, 64, 60, 72, 87, 88, 90, 91, 63, 92, 13,
        20, 53, 9, 22, 51, 171, 172, 48, 49, 50, 14, 131, 142, 107, 58, 45, 204, 192, 158, 193,
        205, 102, 185, 196, 212, 186, 7, 199, 194, 6, 211, 197, 213, 225, 195, 226, 227, 314, 317, 261,
        277, 292, 293, 295, 37, 128, 182, 209, 198
    };
    private static int _seedResetEpoch;

    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool ReadProcessMemory(
        IntPtr process,
        IntPtr address,
        [Out] byte[] buffer,
        nuint size,
        out nuint bytesRead);

    // Single-byte overload so the hundreds of byte reads per tick do not each allocate an array.
    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool ReadProcessMemory(
        IntPtr process,
        IntPtr address,
        out byte value,
        nuint size,
        out nuint bytesRead);

    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool WriteProcessMemory(
        IntPtr process,
        IntPtr address,
        byte[] buffer,
        nuint size,
        out nuint bytesWritten);

    [DllImport("kernel32.dll")]
    private static extern IntPtr GetCurrentProcess();

    /// <summary>
    /// Whether a save is being played. On the title screen the save data is an empty save, which loading a real one
    /// replaces, so Studs paid there would be lost.
    /// </summary>
    private static bool IsPlaying()
    {
        var world = (int)ReadUInt32(WorldPointer);
        if (world == 0) return false;
        var level = (int)ReadUInt32(world + WorldLevel);
        return level != 0 && !Read(level + LevelName, TitleLevelName.Length).AsSpan().SequenceEqual(TitleLevelName);
    }

    /// <summary>Adds Studs to the save and returns how many fitted.</summary>
    private static uint GrantWalletStuds(long amount)
    {
        var current = ReadUInt32(SaveStudCount);
        if (amount <= 0 || current >= MaximumStudCount) return 0;
        var paid = (uint)Math.Min(amount, MaximumStudCount - current);
        var updated = current + paid;
        var bytes = new byte[sizeof(uint)];
        BinaryPrimitives.WriteUInt32LittleEndian(bytes, updated);
        if (!WriteProcessMemory(GetCurrentProcess(), new IntPtr(SaveStudCount), bytes, (nuint)bytes.Length, out var written) ||
            written != (nuint)bytes.Length)
            throw new Win32Exception(Marshal.GetLastWin32Error(), "Could not update the saved Studs total.");
        return paid;
    }

    internal static void ResetRandomizedProgressForNewSeed()
    {
        EnsureSupportedProcess();
        // Per-area save bytes +0..+7: unlocked, complete, Story True Jedi, Free Play True Jedi,
        // Minikit gold brick acquired, Minikit count, Power Brick, Challenge complete
        // (field order from the reference client's AreaSaveData layout). +4 must be cleared with the
        // Minikit count, or an old seed's gold bricks would satisfy the All Minikits check.
        var areaProgressOffsets = new[] { 0, 1, 2, 3, 4, 5, 6, 7 };
        foreach (var chapter in ChapterAreas.Values)
        {
            foreach (var offset in areaProgressOffsets)
                WriteByte(chapter.SaveDataAddress + offset, 0);
        }
        foreach (var offset in areaProgressOffsets)
            WriteByte(AnakinsFlightSaveDataAddress + offset, 0);
        foreach (var area in BonusLevelAreaIds.Concat(EpisodeBonusAreaIds))
        {
            foreach (var offset in areaProgressOffsets)
                WriteByte(AreaSaveDataAddress(area) + offset, 0);
        }
        WriteByte(IndyTrailerWatchedAddress, 0);

        var zeroStuds = new byte[sizeof(uint)];
        if (!WriteProcessMemory(GetCurrentProcess(), new IntPtr(SaveStudCount), zeroStuds, (nuint)zeroStuds.Length, out var written) ||
            written != (nuint)zeroStuds.Length)
            throw new Win32Exception(Marshal.GetLastWin32Error(), "Could not reset the saved Studs total.");

        foreach (var itemIndex in RandomizedPlayableSaveIndices)
            WriteByte(UnlockedCharacters + itemIndex, 0);

        for (var index = 0; index < CharacterShopPurchaseFlagBytes; index++)
            WriteByte(CharacterShopPurchaseFlags + index, 0);
        for (var index = 0; index < ExtraShopPurchaseFlagBytes; index++)
            WriteByte(ExtraShopPurchaseFlags + index, 0);
        for (var index = 0; index < HintPurchaseFlagBytes; index++)
            WriteByte(HintPurchaseFlags + index, 0);
        for (var index = 0; index < GoldBrickPurchaseFlagBytes; index++)
            WriteByte(GoldBrickPurchaseFlags + index, 0);
        for (var index = 0; index < SuperStoryCount; index++)
            WriteByte(SuperStoryCompleteAddress + index * SuperStoryStride, 0);
        for (var index = 0; index < BountyMissionCount; index++)
            WriteByte(BountyMissionCompleteAddress + index, 0);

        Interlocked.Increment(ref _seedResetEpoch);
    }

    internal static void UnlockStoryChapter(int chapterIndex)
    {
        EnsureSupportedProcess();
        if (ChapterIndexToSaveDataAddress.TryGetValue(chapterIndex, out var address))
            WriteByte(address, 1);
    }

    internal static async Task RunAsync(
        ILogger logger,
        Func<long, Task> reportLocationCheckAsync,
        Func<IReadOnlyCollection<int>?> getPlayableItemUnlocks,
        Func<IReadOnlyCollection<int>?> getChapterUnlocks,
        Func<IReadOnlyCollection<int>?> getFreePlayUnlocks,
        Func<IReadOnlyCollection<int>?> getChallengeUnlocks,
        Func<IReadOnlyCollection<int>?> getUnlockedExtras,
        Func<IReadOnlyCollection<int>> getCompletedStoryChapterIndexes,
        Func<int, Task> markStoryChapterCompletedAsync,
        Func<long> getPendingStuds,
        Func<long, Task> studsPaid,
        Func<bool> isCheckDetectionActive,
        CancellationToken cancellationToken)
    {
        try { EnsureSupportedProcess(); }
        catch (InvalidOperationException exception)
        {
            logger.WriteLine($"Chapter detection disabled: {exception.Message}");
            return;
        }

        logger.WriteLine("Game state probe started; unlock enforcement and configured check detection will activate once the session is ready.");
        string? previous = null;
        GameSample? previousSample = null;
        byte? tallyArea = null;
        TallyMode? tallyMode = null;
        var consecutiveTallySamples = 0;
        var completedStoryChapters = new HashSet<int>();
        var reportedSavedStoryChapters = new HashSet<int>();
        var savedCollectibleProgress = new Dictionary<int, CollectibleProgress>();
        var reportedShopPurchases = new HashSet<int>();
        // Every location this probe has already handed off. The periodic saved-state scan re-derives
        // Story, level unlock and special checks from scratch, so without this each scan would report
        // them all again. A location is only remembered once the report succeeded, so a failed report
        // is retried on the next scan. Level unlock offsets shared between chapters dedupe here too.
        var reportedLocations = new HashSet<long>();
        var sendLocationCheckAsync = reportLocationCheckAsync;
        reportLocationCheckAsync = async locationId =>
        {
            if (reportedLocations.Contains(locationId)) return;
            await sendLocationCheckAsync(locationId);
            reportedLocations.Add(locationId);
        };
        var itemEnforcementTicks = 0;
        var savedStoryScanTicks = 0;
        var observedSeedResetEpoch = Volatile.Read(ref _seedResetEpoch);
        string? lastLoggedFailure = null;
        while (!cancellationToken.IsCancellationRequested)
        {
            try
            {
                var currentSeedResetEpoch = Volatile.Read(ref _seedResetEpoch);
                if (currentSeedResetEpoch != observedSeedResetEpoch)
                {
                    observedSeedResetEpoch = currentSeedResetEpoch;
                    previous = null;
                    previousSample = null;
                    tallyArea = null;
                    tallyMode = null;
                    consecutiveTallySamples = 0;
                    completedStoryChapters.Clear();
                    reportedSavedStoryChapters.Clear();
                    savedCollectibleProgress.Clear();
                    reportedShopPurchases.Clear();
                    reportedLocations.Clear();
                    savedStoryScanTicks = 0;
                }

                var sample = ReadSample();
                if (sample.GameState == CantinaShopGameState || ++itemEnforcementTicks >= 5)
                {
                    itemEnforcementTicks = 0;
                    if (getPlayableItemUnlocks() is { } unlockedPlayableItems)
                        EnforcePlayableUnlocks(unlockedPlayableItems, sample.GameState);
                    if (getUnlockedExtras() is { } unlockedExtras)
                        EnforceExtraUnlocks(unlockedExtras, sample.GameState);
                }
                if (getChapterUnlocks() is { } unlockedChapters)
                    EnforceChapterUnlocks(unlockedChapters, logger);
                if (getPendingStuds() is > 0 and var pendingStuds && IsPlaying() && GrantWalletStuds(pendingStuds) is > 0 and var paidStuds)
                {
                    await studsPaid(paidStuds);
                    logger.WriteLine($"Paid {paidStuds} received Studs into the save.");
                }

                var detectLocationChecks = isCheckDetectionActive();
                var isMappedChapter = ChapterAreas.TryGetValue(sample.Area, out var mappedChapter);
                var freePlayUnlocks = getFreePlayUnlocks();
                var challengeUnlocks = getChallengeUnlocks();
                if (detectLocationChecks && isMappedChapter && ReadByte(mappedChapter.SaveDataAddress + 1) != 0)
                {
                    if (completedStoryChapters.Add(mappedChapter.ChapterIndex))
                        await markStoryChapterCompletedAsync(mappedChapter.ChapterIndex);
                    if (reportedSavedStoryChapters.Add(mappedChapter.ChapterIndex))
                    {
                        logger.WriteLine($"Detected saved Story completion for area {sample.Area}; reporting its Story and saved collectible checks.");
                        await reportLocationCheckAsync(FirstStoryLocationId + mappedChapter.ChapterIndex);
                        await ReportLevelCompletionUnlockChecksAsync(logger, reportLocationCheckAsync, mappedChapter.ChapterIndex);
                        await ReportSavedCollectibleChecksAsync(logger, reportLocationCheckAsync, sample.Area, mappedChapter);
                    }
                }

                if (detectLocationChecks && ++savedStoryScanTicks >= 5)
                {
                    savedStoryScanTicks = 0;
                    await ReportShopPurchaseChecksAsync(logger, reportLocationCheckAsync, reportedShopPurchases);
                    await ReportExtraShopPurchaseChecksAsync(logger, reportLocationCheckAsync, reportedShopPurchases);
                    await ReportHintPurchaseChecksAsync(logger, reportLocationCheckAsync, reportedShopPurchases);
                    await ReportGoldBrickPurchaseChecksAsync(logger, reportLocationCheckAsync, reportedShopPurchases);
                    foreach (var (area, chapter) in ChapterAreas)
                    {
                        if (ReadByte(chapter.SaveDataAddress + 1) != 0 && completedStoryChapters.Add(chapter.ChapterIndex))
                            await markStoryChapterCompletedAsync(chapter.ChapterIndex);

                        var progress = ReadCollectibleProgress(chapter);
                        if (!savedCollectibleProgress.TryGetValue(chapter.ChapterIndex, out var previousProgress) ||
                            previousProgress != progress)
                        {
                            savedCollectibleProgress[chapter.ChapterIndex] = progress;
                            await ReportSavedCollectibleChecksAsync(logger, reportLocationCheckAsync, area, chapter);
                        }
                    }
                    await ReportSavedStoryCompletionChecksAsync(reportLocationCheckAsync, completedStoryChapters);
                    await ReportSpecialUnlockChecksAsync(logger, reportLocationCheckAsync);
                }

                if (detectLocationChecks)
                {
                    // Record any newly completed story chapter before EnforceChapterModeAvailability
                    // clears SaveDataAddress + 1 on chapters whose Free Play / Challenge mode is still locked.
                    foreach (var chapter in ChapterAreas.Values)
                    {
                        if (ReadByte(chapter.SaveDataAddress + 1) != 0 && completedStoryChapters.Add(chapter.ChapterIndex))
                            await markStoryChapterCompletedAsync(chapter.ChapterIndex);
                    }
                }

                completedStoryChapters.Clear();
                completedStoryChapters.UnionWith(getCompletedStoryChapterIndexes());

                if (detectLocationChecks)
                {
                    foreach (var (area, chapter) in ChapterAreas)
                    {
                        if (completedStoryChapters.Contains(chapter.ChapterIndex) &&
                            reportedSavedStoryChapters.Add(chapter.ChapterIndex))
                        {
                            await reportLocationCheckAsync(FirstStoryLocationId + chapter.ChapterIndex);
                            await ReportLevelCompletionUnlockChecksAsync(logger, reportLocationCheckAsync, chapter.ChapterIndex);
                            await ReportSavedCollectibleChecksAsync(logger, reportLocationCheckAsync, area, chapter);
                        }
                    }
                }

                if (freePlayUnlocks is not null && challengeUnlocks is not null)
                    EnforceChapterModeAvailability(completedStoryChapters, freePlayUnlocks, challengeUnlocks, sample.GameState, logger);
                if (isMappedChapter && freePlayUnlocks is not null && challengeUnlocks is not null)
                    EnforceModeUnlocks(sample, mappedChapter, freePlayUnlocks, challengeUnlocks, logger);
                if (detectLocationChecks)
                {
                    if (!string.Equals(sample.ToString(), previous, StringComparison.Ordinal))
                    {
                        logger.WriteLine($"[Game state] {sample}");
                        previous = sample.ToString();
                    }

                    var validFreePlayChapter = sample.CharacterSwapEnabled &&
                        sample.ChapterDoorMode == 1 && sample.ChallengeMode == 0 &&
                        isMappedChapter && freePlayUnlocks?.Contains(mappedChapter.ChapterIndex) == true;
                    var validChallengeChapter = sample.ChapterDoorMode == 2 && sample.ChallengeMode != 3 &&
                        isMappedChapter && challengeUnlocks?.Contains(mappedChapter.ChapterIndex) == true;
                    var validStoryChapter = !sample.CharacterSwapEnabled &&
                        sample.ChapterDoorMode == 0 && sample.ChallengeMode == 0 &&
                        isMappedChapter;
                    var currentTallyMode = validChallengeChapter ? TallyMode.Challenge :
                        validFreePlayChapter ? TallyMode.FreePlay :
                        validStoryChapter ? TallyMode.Story : (TallyMode?)null;
                    if (sample.GameState == ChapterTallyState && currentTallyMode is not null &&
                        ((previousSample is { } before && before.Area == sample.Area &&
                          (before.GameState is PlayingState or InLevelCutsceneState)) ||
                         (tallyArea == sample.Area && tallyMode == currentTallyMode)))
                    {
                        tallyArea = sample.Area;
                        tallyMode = currentTallyMode;
                        consecutiveTallySamples++;
                    }
                    else
                    {
                        tallyArea = null;
                        tallyMode = null;
                        consecutiveTallySamples = 0;
                    }

                    if (consecutiveTallySamples == 3 && currentTallyMode is { } mode &&
                        ChapterAreas.TryGetValue(sample.Area, out var chapter))
                    {
                        // Free Play and Story tallies both report the chapter's saved collectibles.
                        if (mode == TallyMode.Challenge)
                            await ReportChallengeCompletionAsync(logger, reportLocationCheckAsync, sample.Area, chapter);
                        else
                            await ReportSavedCollectibleChecksAsync(logger, reportLocationCheckAsync, sample.Area, chapter);
                        consecutiveTallySamples++;
                    }
                }

                previousSample = sample;
            }
            catch (Win32Exception exception)
            {
                logger.WriteLine($"Chapter detection stopped: {exception.Message}");
                return;
            }
            catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested) { return; }
            catch (Exception exception)
            {
                // Anything else (for example a failed check-store write) is retried on the next tick.
                // Without this catch it would end the fire-and-forget probe silently. Log each distinct
                // failure once so a persistent fault does not flood the log every 10 ms.
                var failure = $"{exception.GetType().Name}: {exception.Message}";
                if (!string.Equals(failure, lastLoggedFailure, StringComparison.Ordinal))
                {
                    logger.WriteLine($"Game state probe error (will keep retrying): {failure}");
                    lastLoggedFailure = failure;
                }
            }

            try { await Task.Delay(TimeSpan.FromMilliseconds(10), cancellationToken); }
            catch (OperationCanceledException) { return; }
        }
    }

    private readonly record struct GameSample(
        byte Area,
        bool CharacterSwapEnabled,
        uint ChapterDoorMode,
        uint ChallengeMode,
        byte GameState)
    {
        public override string ToString() =>
            $"area={Area}; characterSwap={CharacterSwapEnabled}; doorMode={ChapterDoorMode}; " +
            $"challenge={ChallengeMode}; gameState={GameState}";
    }

    private readonly record struct ChapterInfo(int ChapterIndex, int SaveDataAddress);
    private readonly record struct CollectibleProgress(byte Minikits, byte StoryTrueJedi, byte FreePlayTrueJedi, byte PowerBrick);
    private enum TallyMode { Story, FreePlay, Challenge }

    private static CollectibleProgress ReadCollectibleProgress(ChapterInfo chapter) => new(
        ReadByte(chapter.SaveDataAddress + 5), ReadByte(chapter.SaveDataAddress + 2),
        ReadByte(chapter.SaveDataAddress + 3), ReadByte(chapter.SaveDataAddress + 6));

    private static async Task ReportShopPurchaseChecksAsync(
        ILogger logger,
        Func<long, Task> reportLocationCheckAsync,
        HashSet<int> reportedPurchases)
    {
        var flags = Read(CharacterShopPurchaseFlags, CharacterShopPurchaseFlagBytes);
        for (var shopSlot = 0; shopSlot < ShopPurchaseLocationCount; shopSlot++)
        {
            if ((flags[shopSlot / 8] & (1 << (shopSlot % 8))) == 0 || !reportedPurchases.Add(shopSlot)) continue;

            var locationId = FirstShopPurchaseLocationId + shopSlot;
            logger.WriteLine($"Detected Characters shop purchase slot {shopSlot}; reporting location {locationId}.");
            await reportLocationCheckAsync(locationId);
        }
    }

    private static async Task ReportHintPurchaseChecksAsync(
        ILogger logger,
        Func<long, Task> reportLocationCheckAsync,
        HashSet<int> reportedPurchases)
    {
        var flags = Read(HintPurchaseFlags, HintPurchaseFlagBytes);
        for (var slot = FirstPaidHintSlot; slot < HintSlotCount; slot++)
        {
            if ((flags[slot / 8] & (1 << (slot % 8))) == 0 || !reportedPurchases.Add(2000 + slot)) continue;

            var locationId = FirstHintPurchaseLocationId + slot;
            logger.WriteLine($"Detected Hints shop purchase slot {slot}; reporting location {locationId}.");
            await reportLocationCheckAsync(locationId);
        }
    }

    private static async Task ReportGoldBrickPurchaseChecksAsync(
        ILogger logger,
        Func<long, Task> reportLocationCheckAsync,
        HashSet<int> reportedPurchases)
    {
        var flags = Read(GoldBrickPurchaseFlags, GoldBrickPurchaseFlagBytes);
        for (var slot = 0; slot < GoldBrickPurchaseCount; slot++)
        {
            if ((flags[slot / 8] & (1 << (slot % 8))) == 0 || !reportedPurchases.Add(3000 + slot)) continue;

            var locationId = FirstGoldBrickPurchaseLocationId + slot;
            logger.WriteLine($"Detected Gold Brick shop purchase slot {slot}; reporting location {locationId}.");
            await reportLocationCheckAsync(locationId);
        }
    }

    private static async Task ReportExtraShopPurchaseChecksAsync(
        ILogger logger,
        Func<long, Task> reportLocationCheckAsync,
        HashSet<int> reportedPurchases)
    {
        var flags = Read(ExtraShopPurchaseFlags, ExtraShopPurchaseFlagBytes);
        for (var slot = 0; slot < ExtraShopPurchaseLocationCount; slot++)
        {
            if ((flags[slot / 8] & (1 << (slot % 8))) == 0 || !reportedPurchases.Add(1000 + slot)) continue;

            var locationId = FirstExtraShopPurchaseLocationId + slot;
            logger.WriteLine($"Detected Extras shop purchase slot {slot}; reporting location {locationId}.");
            await reportLocationCheckAsync(locationId);
        }
    }

    private static async Task ReportSavedStoryCompletionChecksAsync(
        Func<long, Task> reportLocationCheckAsync,
        IReadOnlyCollection<int> completedStoryChapters)
    {
        foreach (var chapter in ChapterAreas.Values)
        {
            if (!completedStoryChapters.Contains(chapter.ChapterIndex)) continue;
            var locationId = FirstStoryLocationId + chapter.ChapterIndex;
            await reportLocationCheckAsync(locationId);
            await ReportLevelCompletionUnlockChecksAsync(null, reportLocationCheckAsync, chapter.ChapterIndex);
        }
    }

    private static async Task ReportLevelCompletionUnlockChecksAsync(
        ILogger? logger,
        Func<long, Task> reportLocationCheckAsync,
        int chapterIndex)
    {
        if (!LevelCompletionUnlockOffsets.TryGetValue(chapterIndex, out var offsets)) return;
        foreach (var offset in offsets)
        {
            var locationId = FirstLevelUnlockLocationId + offset;
            await reportLocationCheckAsync(locationId);
            logger?.WriteLine($"Reported level completion character/vehicle unlock check for chapter {chapterIndex} (location {locationId}).");
        }
    }

    private static async Task ReportSpecialUnlockChecksAsync(
        ILogger logger,
        Func<long, Task> reportLocationCheckAsync)
    {
        if (ReadByte(AnakinsFlightSaveDataAddress + 1) != 0)
        {
            var locationId = FirstLevelUnlockLocationId + AnakinsFlightUnlockOffset;
            await reportLocationCheckAsync(locationId);
        }

        if (ReadByte(IndyTrailerWatchedAddress) != 0)
        {
            await reportLocationCheckAsync(FirstSpecialUnlockLocationId + 1);
        }

        for (var index = 0; index < BonusLevelAreaIds.Length; index++)
        {
            if (ReadByte(AreaSaveDataAddress(BonusLevelAreaIds[index]) + 1) != 0)
                await reportLocationCheckAsync(FirstBonusLevelLocationId + index);
        }
        for (var index = 0; index < EpisodeBonusAreaIds.Length; index++)
        {
            if (ReadByte(AreaSaveDataAddress(EpisodeBonusAreaIds[index]) + 1) != 0)
                await reportLocationCheckAsync(FirstEpisodeBonusLocationId + index);
        }

        for (var index = 0; index < SuperStoryCount; index++)
        {
            if (ReadByte(SuperStoryCompleteAddress + index * SuperStoryStride) != 0)
                await reportLocationCheckAsync(FirstSuperStoryLocationId + index);
        }
        for (var index = 0; index < BountyMissionCount; index++)
        {
            if (ReadByte(BountyMissionCompleteAddress + index) != 0)
                await reportLocationCheckAsync(FirstBountyMissionLocationId + index);
        }

        var allMinikitsComplete = ChapterAreas.Values.All(chapter =>
            ReadByte(chapter.SaveDataAddress + 4) != 0 || ReadByte(chapter.SaveDataAddress + 5) >= 10);
        if (allMinikitsComplete)
        {
            await reportLocationCheckAsync(FirstSpecialUnlockLocationId);
        }
    }

    private static async Task ReportChallengeCompletionAsync(
        ILogger logger,
        Func<long, Task> reportLocationCheckAsync,
        byte area,
        ChapterInfo chapter)
    {
        if (ReadByte(chapter.SaveDataAddress + 7) == 0) return;
        var locationId = FirstChallengeLocationId + chapter.ChapterIndex;
        logger.WriteLine($"Detected saved Challenge completion for area {area}; reporting location {locationId}.");
        await reportLocationCheckAsync(locationId);
    }

    private static async Task ReportSavedCollectibleChecksAsync(
        ILogger logger,
        Func<long, Task> reportLocationCheckAsync,
        byte area,
        ChapterInfo chapter)
    {
        var minikitCount = ReadByte(chapter.SaveDataAddress + 5);
        var trueJediStory = ReadByte(chapter.SaveDataAddress + 2);
        var trueJediFreePlay = ReadByte(chapter.SaveDataAddress + 3);
        var powerBrickCollected = ReadByte(chapter.SaveDataAddress + 6);
        var chapterName = $"area {area}";
        for (var minikit = 1; minikit <= Math.Min(10, (int)minikitCount); minikit++)
        {
            var locationId = FirstLocationId + chapter.ChapterIndex * ChecksPerChapter + minikit - 1;
            logger.WriteLine($"Detected saved {chapterName} Minikit {minikit}; reporting location {locationId}.");
            await reportLocationCheckAsync(locationId);
        }

        if (trueJediStory > 0 || trueJediFreePlay > 0)
        {
            var locationId = FirstLocationId + chapter.ChapterIndex * ChecksPerChapter + 10;
            logger.WriteLine($"Detected saved {chapterName} True Jedi; reporting location {locationId}.");
            await reportLocationCheckAsync(locationId);
        }

        if (powerBrickCollected == 1)
        {
            var locationId = FirstLocationId + chapter.ChapterIndex * ChecksPerChapter + 11;
            logger.WriteLine($"Detected saved {chapterName} Power Brick; reporting location {locationId}.");
            await reportLocationCheckAsync(locationId);
        }
    }

    private static GameSample ReadSample()
    {
        var area = ReadByte(CurrentArea);
        var characterSwap = ReadUInt32(CharacterSwapEnabled) != 0;
        var doorMode = ReadUInt32(ChapterDoorMode);
        var challengeMode = ReadUInt32(ChallengeMode);
        var gameState = ReadByte(GameState);
        return new GameSample(area, characterSwap, doorMode, challengeMode, gameState);
    }

    private static byte ReadByte(int address)
    {
        if (!ReadProcessMemory(GetCurrentProcess(), new IntPtr(address), out var value, sizeof(byte), out var bytesRead) ||
            bytesRead != sizeof(byte))
            throw new Win32Exception(Marshal.GetLastWin32Error(), $"Could not read game address 0x{address:X8}.");
        return value;
    }

    private static uint ReadUInt32(int address) =>
        BinaryPrimitives.ReadUInt32LittleEndian(Read(address, sizeof(uint)));

    private static void WriteByte(int address, byte value)
    {
        var bytes = new[] { value };
        if (!WriteProcessMemory(GetCurrentProcess(), new IntPtr(address), bytes, (nuint)bytes.Length, out var written) ||
            written != (nuint)bytes.Length)
            throw new Win32Exception(Marshal.GetLastWin32Error(), $"Could not update game address 0x{address:X8}.");
    }

    private static void WriteUInt32(int address, uint value)
    {
        var bytes = new byte[sizeof(uint)];
        BinaryPrimitives.WriteUInt32LittleEndian(bytes, value);
        if (!WriteProcessMemory(GetCurrentProcess(), new IntPtr(address), bytes, (nuint)bytes.Length, out var written) ||
            written != (nuint)bytes.Length)
            throw new Win32Exception(Marshal.GetLastWin32Error(), $"Could not update game address 0x{address:X8}.");
    }

    private static void EnforcePlayableUnlocks(IReadOnlyCollection<int> unlockedPlayableItems, byte gameState)
    {
        EnsureSupportedProcess();
        var unlocked = unlockedPlayableItems as HashSet<int> ?? new HashSet<int>(unlockedPlayableItems);
        // The shop will not sell a character that is already unlocked, so while the character shop is open every
        // received character that was not bought yet is locked. They come back when the shop closes.
        if (gameState == CantinaShopGameState && ReadByte(ActiveShopTypeAddress) == CharactersShopType)
            unlocked = WithoutUnboughtShopCharacters(unlocked, Read(CharacterShopPurchaseFlags, CharacterShopPurchaseFlagBytes));
        foreach (var characterIndex in RandomizedPlayableSaveIndices)
        {
            var address = UnlockedCharacters + characterIndex;
            var value = unlocked.Contains(characterIndex) ? (byte)0x03 : (byte)0x00;
            if (ReadByte(address) != value) WriteByte(address, value);
        }
    }

    private static HashSet<int> WithoutUnboughtShopCharacters(HashSet<int> unlocked, byte[] purchaseFlags)
    {
        var available = new HashSet<int>(unlocked);
        for (var slot = 0; slot < ShopSlotPlayableSaveIndices.Length; slot++)
            if ((purchaseFlags[slot / 8] & (1 << (slot % 8))) == 0) available.Remove(ShopSlotPlayableSaveIndices[slot]);
        return available;
    }

    private static int AreaSaveDataAddress(byte area) => FirstAreaSaveDataAddress + area * AreaSaveDataStride;

    /// <summary>
    /// With randomized Extras, an Extra is unlocked only once its item arrives; buying it in the shop is
    /// just a check. Locked Extras are also switched off in case they were enabled before.
    /// </summary>
    private static void EnforceExtraUnlocks(IReadOnlyCollection<int> unlockedExtraSlots, byte gameState)
    {
        EnsureSupportedProcess();
        var unlocked = unlockedExtraSlots as HashSet<int> ?? new HashSet<int>(unlockedExtraSlots);
        var purchaseFlags = Read(ExtraShopPurchaseFlags, ExtraShopPurchaseFlagBytes);
        // An Extra received but not yet bought must look locked while the
        // shop cursor is on it, or the shop will not sell it and its check could never be sent.
        int? shopTemporarilyLockedSlot = null;
        if (gameState == CantinaShopGameState && ReadByte(ActiveShopTypeAddress) == ExtrasShopType)
        {
            var activeSlot = ReadByte(ExtrasShopActiveIndexAddress);
            if (activeSlot < RandomizedExtraCount && (purchaseFlags[activeSlot / 8] & (1 << (activeSlot % 8))) == 0)
                shopTemporarilyLockedSlot = activeSlot;
        }

        var current = Read(UnlockedExtrasAddress, ExtraShopPurchaseFlagBytes);
        var desired = (byte[])current.Clone();
        for (var slot = 0; slot < RandomizedExtraCount; slot++)
        {
            var mask = (byte)(1 << (slot % 8));
            if (unlocked.Contains(slot) && slot != shopTemporarilyLockedSlot)
            {
                desired[slot / 8] |= mask;
                continue;
            }
            desired[slot / 8] &= (byte)~mask;
            var enabledAddress = ExtraEnabledBaseAddress + slot * ExtraEnabledStride;
            if (ReadByte(enabledAddress) != 0) WriteByte(enabledAddress, 0);
        }
        // Bits past slot 43 (Adaptive Difficulty) keep whatever the game set.
        for (var index = 0; index < desired.Length; index++)
        {
            if (desired[index] != current[index]) WriteByte(UnlockedExtrasAddress + index, desired[index]);
        }
    }

    private static void EnforceChapterUnlocks(IReadOnlyCollection<int> unlockedChapterIndexes, ILogger logger)
    {
        EnsureSupportedProcess();
        var unlocked = unlockedChapterIndexes as HashSet<int> ?? new HashSet<int>(unlockedChapterIndexes);
        foreach (var (chapterIndex, address) in ChapterIndexToSaveDataAddress)
        {
            var value = unlocked.Contains(chapterIndex) ? (byte)1 : (byte)0;
            var current = ReadByte(address);
            if (current == value) continue;
            WriteByte(address, value);
            if (current != 0 && value == 0)
                logger.WriteLine($"Blocked locked Story chapter index {chapterIndex} by clearing its game availability flag.");
        }
    }

    private static void EnforceModeUnlocks(
        GameSample sample,
        ChapterInfo chapter,
        IReadOnlyCollection<int> freePlayUnlocks,
        IReadOnlyCollection<int> challengeUnlocks,
        ILogger logger)
    {
        var freePlayAllowed = freePlayUnlocks.Contains(chapter.ChapterIndex);
        var challengeAllowed = challengeUnlocks.Contains(chapter.ChapterIndex);
        if (sample.ChapterDoorMode == 1 && !freePlayAllowed)
        {
            logger.WriteLine($"Blocked Free Play for chapter index {chapter.ChapterIndex}; its Free Play Unlock has not been received. ({sample})");
            WriteUInt32(ChapterDoorMode, 0);
            WriteUInt32(CharacterSwapEnabled, 0);
        }
        else if (sample.ChapterDoorMode == 2 && !challengeAllowed)
        {
            logger.WriteLine($"Blocked Challenge mode for chapter index {chapter.ChapterIndex}; its Challenge Unlock has not been received. ({sample})");
            WriteUInt32(ChapterDoorMode, 0);
            WriteUInt32(ChallengeMode, 0);
            WriteUInt32(CharacterSwapEnabled, 0);
        }
    }

    private static void EnforceChapterModeAvailability(
        IReadOnlyCollection<int> completedStoryChapters,
        IReadOnlyCollection<int> freePlayUnlocks,
        IReadOnlyCollection<int> challengeUnlocks,
        byte gameState,
        ILogger logger)
    {
        var completed = completedStoryChapters as HashSet<int> ?? new HashSet<int>(completedStoryChapters);
        var freePlay = freePlayUnlocks as HashSet<int> ?? new HashSet<int>(freePlayUnlocks);
        var challenge = challengeUnlocks as HashSet<int> ?? new HashSet<int>(challengeUnlocks);
        var allowAllEpisodesShopUnlocks = completed.Count == ChapterAreas.Count &&
            gameState == CantinaShopGameState && ReadByte(ActiveShopTypeAddress) == CharactersShopType;
        foreach (var chapter in ChapterAreas.Values)
        {
            var modeUnlocked = freePlay.Contains(chapter.ChapterIndex) || challenge.Contains(chapter.ChapterIndex);
            var shouldBeComplete = allowAllEpisodesShopUnlocks || (completed.Contains(chapter.ChapterIndex) && modeUnlocked);
            var desired = shouldBeComplete ? (byte)1 : (byte)0;
            var completionAddress = chapter.SaveDataAddress + 1;
            var current = ReadByte(completionAddress);
            if (current == desired) continue;
            WriteByte(completionAddress, desired);
            if (current != 0 && desired == 0)
                logger.WriteLine($"Withheld vanilla mode access for chapter index {chapter.ChapterIndex} until a Free Play or Challenge Unlock is received.");
        }
    }

    private static void EnsureSupportedProcess()
    {
        if (IntPtr.Size != 4)
            throw new InvalidOperationException("the inspected game requires a 32-bit process.");

        var imageBase = Process.GetCurrentProcess().MainModule?.BaseAddress;
        if (imageBase != new IntPtr(ImageBase))
            throw new InvalidOperationException($"unexpected image base '{imageBase}'.");
    }

    private static byte[] Read(int address, int size)
    {
        var buffer = new byte[size];
        if (!ReadProcessMemory(GetCurrentProcess(), new IntPtr(address), buffer, (nuint)size, out var bytesRead) ||
            bytesRead != (nuint)size)
            throw new Win32Exception(Marshal.GetLastWin32Error(), $"Could not read game address 0x{address:X8}.");
        return buffer;
    }
}
