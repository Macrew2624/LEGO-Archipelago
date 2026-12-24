using System.Diagnostics;
using System.Security.Cryptography;

namespace LegoJurassicWorld;

/// <summary>Identifies the inspected Steam executable. This does not authorize memory reads.</summary>
internal static class GameExecutableIdentity
{
    // LEGOJurassicWorld.exe from the project owner's Steam install: 32-bit. Windows may load it at any address.
    private const string InspectedSteamSha256 = "946EDB4F67F47931702FE92410CC6DC33004C7BBD7B60CAA929CE224D31C7367";

    internal static (string Path, string Sha256, bool MatchesInspectedBinary) InspectCurrentProcess()
    {
        var path = Process.GetCurrentProcess().MainModule?.FileName
            ?? throw new InvalidOperationException("Could not determine the game executable path.");
        using var stream = File.OpenRead(path);
        var hash = Convert.ToHexString(SHA256.HashData(stream));
        return (path, hash, string.Equals(hash, InspectedSteamSha256, StringComparison.OrdinalIgnoreCase));
    }
}
