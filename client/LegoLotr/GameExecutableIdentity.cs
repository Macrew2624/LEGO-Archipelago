using System.Diagnostics;
using System.Security.Cryptography;

namespace LegoLotr;

/// <summary>Identifies the inspected Steam executable. This does not authorize memory reads.</summary>
internal static class GameExecutableIdentity
{
    // LEGOLOTR.exe from the project owner's Steam install: 32-bit. Windows may load it at any address.
    private const string InspectedSteamSha256 = "B8ADDDB3682029FE234A0D9FD91780377F475757CBC7025868C6BE393A4C7A1D";

    internal static (string Path, string Sha256, bool MatchesInspectedBinary) InspectCurrentProcess()
    {
        var path = Process.GetCurrentProcess().MainModule?.FileName
            ?? throw new InvalidOperationException("Could not determine the game executable path.");
        using var stream = File.OpenRead(path);
        var hash = Convert.ToHexString(SHA256.HashData(stream));
        return (path, hash, string.Equals(hash, InspectedSteamSha256, StringComparison.OrdinalIgnoreCase));
    }
}
