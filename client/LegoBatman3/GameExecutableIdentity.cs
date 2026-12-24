using System.Diagnostics;
using System.Security.Cryptography;

namespace LegoBatman3;

/// <summary>Identifies the inspected Steam executable. This does not authorize memory reads.</summary>
internal static class GameExecutableIdentity
{
    // LEGOBatman3.exe from the project owner's Steam install: 32-bit. Windows may load it at any address.
    private const string InspectedSteamSha256 = "5E2232F5070E6718AD0DE714F4BC1D138B2AB52042334AF074659E687C4EE6C8";

    internal static (string Path, string Sha256, bool MatchesInspectedBinary) InspectCurrentProcess()
    {
        var path = Process.GetCurrentProcess().MainModule?.FileName
            ?? throw new InvalidOperationException("Could not determine the game executable path.");
        using var stream = File.OpenRead(path);
        var hash = Convert.ToHexString(SHA256.HashData(stream));
        return (path, hash, string.Equals(hash, InspectedSteamSha256, StringComparison.OrdinalIgnoreCase));
    }
}
