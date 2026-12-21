using System.ComponentModel;
using LegoStarWarsTCS.Template.Configuration;

namespace LegoStarWarsTCS.Configuration;

/// <summary>
/// User-configurable settings for connecting this mod to an Archipelago session.
/// </summary>
public class Config : Configurable<Config>
{
    [Category("Archipelago")]
    [DisplayName("Connect on launch")]
    [Description("Connect to the configured Archipelago room when the game mod loads.")]
    [DefaultValue(false)]
    public bool ConnectOnLaunch { get; set; } = false;

    [Category("Game Detection")]
    [DisplayName("Detect Story and collectible checks")]
    [Description("Report Story Completion from saved chapter progress, plus saved collectibles and Challenge Completion checks.")]
    [DefaultValue(false)]
    public bool LogGameStateDiagnostics { get; set; } = false;

    [Category("Archipelago")]
    [DisplayName("Server")]
    [Description("Archipelago server address, including port (for example: archipelago.gg:38281).")]
    [DefaultValue("localhost:38281")]
    public string Server { get; set; } = "localhost:38281";

    [Category("Archipelago")]
    [DisplayName("Slot name")]
    [Description("The player slot name from the Archipelago game session.")]
    [DefaultValue("")]
    public string SlotName { get; set; } = "";

    [Category("Archipelago")]
    [DisplayName("Password")]
    [Description("Optional password for the Archipelago room.")]
    [DefaultValue("")]
    public string Password { get; set; } = "";
}

/// <summary>
/// Allows customization of how Reloaded II presents this mod's settings.
/// </summary>
public class ConfiguratorMixin : ConfiguratorMixinBase
{
}
