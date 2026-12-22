using System.Diagnostics;
using System.Security.Cryptography;

namespace LegoPirates;

/// <summary>Identifies the inspected Steam executable. This does not authorize memory reads.</summary>
internal static class GameExecutableIdentity
{
    // LEGOPirates.exe from the project owner's Steam install: 32-bit, image base 0x00400000.
    private const string InspectedSteamSha256 = "B6847508B286E9C049675F07D5A44491ACA05842284DF17335DCAD223CB86DD0";

    internal static (string Path, string Sha256, bool MatchesInspectedBinary) InspectCurrentProcess()
    {
        var path = Process.GetCurrentProcess().MainModule?.FileName
            ?? throw new InvalidOperationException("Could not determine the game executable path.");
        using var stream = File.OpenRead(path);
        var hash = Convert.ToHexString(SHA256.HashData(stream));
        return (path, hash, string.Equals(hash, InspectedSteamSha256, StringComparison.OrdinalIgnoreCase));
    }
}
