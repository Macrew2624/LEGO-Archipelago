using Reloaded.Hooks.ReloadedII.Interfaces;
using Reloaded.Mod.Interfaces;
using LegoBatman.Template;
using LegoBatman.Configuration;

namespace LegoBatman;

/// <summary>
/// Archipelago client for LEGO Batman: The Videogame. Skeleton only: it identifies the game executable and
/// does nothing else yet. See HANDOFF-LEGO-BATMAN.md at the repository root for the plan; the finished
/// LEGO Star Wars TCS client (client/LegoStarWarsTCS) shows every piece this one still needs.
/// </summary>
public class Mod : ModBase // <= Do not Remove.
{
    private readonly IModLoader _modLoader;
    private readonly IReloadedHooks? _hooks;
    private readonly ILogger _logger;
    private readonly IMod _owner;
    private Config _configuration;
    private readonly IModConfig _modConfig;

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
            _logger.WriteLine(identity.MatchesInspectedBinary
                ? $"[{_modConfig.ModId}] Recognized inspected game executable (SHA-256 {identity.Sha256})."
                : $"[{_modConfig.ModId}] Unrecognized game executable at '{identity.Path}' (SHA-256 {identity.Sha256}).");
        }
        catch (Exception exception)
        {
            _logger.WriteLine($"[{_modConfig.ModId}] Could not identify game executable: {exception.Message}");
        }
        _logger.WriteLine($"[{_modConfig.ModId}] This client is a skeleton and does not connect to Archipelago yet.");
    }

    #region Standard Overrides
    public override void ConfigurationUpdated(Config configuration)
    {
        _configuration = configuration;
        _logger.WriteLine($"[{_modConfig.ModId}] Config Updated: Applying");
    }
    #endregion

    #region For Exports, Serialization etc.
#pragma warning disable CS8618 // Non-nullable field must contain a non-null value when exiting constructor. Consider declaring as nullable.
    public Mod() { }
#pragma warning restore CS8618
    #endregion
}
