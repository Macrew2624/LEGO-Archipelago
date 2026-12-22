using System.Diagnostics;
using System.Security.Cryptography;

namespace LegoCloneWars;

/// <summary>Identifies the inspected Steam executable. This does not authorize memory reads.</summary>
internal static class GameExecutableIdentity
{
    // LEGOCloneWars.exe from the project owner's Steam install: 32-bit, image base 0x00400000.
    private const string InspectedSteamSha256 = "716F836DA4898230464E72E76F5935C738B3BD35177A91020E3B08FE3461A9E0";

    internal static (string Path, string Sha256, bool MatchesInspectedBinary) InspectCurrentProcess()
    {
        var path = Process.GetCurrentProcess().MainModule?.FileName
            ?? throw new InvalidOperationException("Could not determine the game executable path.");
        using var stream = File.OpenRead(path);
        var hash = Convert.ToHexString(SHA256.HashData(stream));
        return (path, hash, string.Equals(hash, InspectedSteamSha256, StringComparison.OrdinalIgnoreCase));
    }
}
