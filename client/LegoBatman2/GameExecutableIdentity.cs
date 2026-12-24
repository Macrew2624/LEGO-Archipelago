using System.Diagnostics;
using System.Security.Cryptography;

namespace LegoBatman2;

/// <summary>Identifies the inspected Steam executable. This does not authorize memory reads.</summary>
internal static class GameExecutableIdentity
{
    // LEGOBatman2.exe from the project owner's Steam install: 32-bit, image base 0x00400000.
    private const string InspectedSteamSha256 = "D4C66368751FF99D21674CBC1D2F57CBA4B68241F848932EA77543BF701B43E4";

    internal static (string Path, string Sha256, bool MatchesInspectedBinary) InspectCurrentProcess()
    {
        var path = Process.GetCurrentProcess().MainModule?.FileName
            ?? throw new InvalidOperationException("Could not determine the game executable path.");
        using var stream = File.OpenRead(path);
        var hash = Convert.ToHexString(SHA256.HashData(stream));
        return (path, hash, string.Equals(hash, InspectedSteamSha256, StringComparison.OrdinalIgnoreCase));
    }
}
