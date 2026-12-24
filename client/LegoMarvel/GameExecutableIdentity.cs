using System.Diagnostics;
using System.Security.Cryptography;

namespace LegoMarvel;

/// <summary>Identifies the inspected Steam executable. This does not authorize memory reads.</summary>
internal static class GameExecutableIdentity
{
    // LEGOMARVEL.exe from the project owner's Steam install: 32-bit. Windows may load it at any address.
    private const string InspectedSteamSha256 = "08B7018182EDF6CD0AB13EC337368FEBFAF0713E3B58BF04D2C6D87626C25856";

    internal static (string Path, string Sha256, bool MatchesInspectedBinary) InspectCurrentProcess()
    {
        var path = Process.GetCurrentProcess().MainModule?.FileName
            ?? throw new InvalidOperationException("Could not determine the game executable path.");
        using var stream = File.OpenRead(path);
        var hash = Convert.ToHexString(SHA256.HashData(stream));
        return (path, hash, string.Equals(hash, InspectedSteamSha256, StringComparison.OrdinalIgnoreCase));
    }
}
