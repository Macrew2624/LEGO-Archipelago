using System.Diagnostics;
using System.Security.Cryptography;

namespace LegoStarWarsTCS;

/// <summary>Identifies the inspected Steam executable. This does not authorize memory reads.</summary>
internal static class GameExecutableIdentity
{
    // Supplied by the project owner for their Steam executable, file version 1.0.0.0.
    private const string InspectedSteamSha256 = "085688E73561C61F4619FCF1F3006C56425CA365E80EA5FC0175BAB334CEC671";

    internal static (string Path, string Sha256, bool MatchesInspectedBinary) InspectCurrentProcess()
    {
        var path = Process.GetCurrentProcess().MainModule?.FileName
            ?? throw new InvalidOperationException("Could not determine the game executable path.");
        using var stream = File.OpenRead(path);
        var hash = Convert.ToHexString(SHA256.HashData(stream));
        return (path, hash, string.Equals(hash, InspectedSteamSha256, StringComparison.OrdinalIgnoreCase));
    }
}
