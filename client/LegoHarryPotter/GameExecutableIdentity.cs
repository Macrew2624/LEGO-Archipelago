using System.Diagnostics;
using System.Security.Cryptography;

namespace LegoHarryPotter;

/// <summary>Identifies the inspected Steam executable. This does not authorize memory reads.</summary>
internal static class GameExecutableIdentity
{
    // LEGOHarryPotter.exe from the project owner's Steam install: 32-bit, image base 0x00400000.
    private const string InspectedSteamSha256 = "6EE3DC4C3062972545F9FF4C3F6707E5D493A42E8E15FAF1452ABBE509854B00";

    internal static (string Path, string Sha256, bool MatchesInspectedBinary) InspectCurrentProcess()
    {
        var path = Process.GetCurrentProcess().MainModule?.FileName
            ?? throw new InvalidOperationException("Could not determine the game executable path.");
        using var stream = File.OpenRead(path);
        var hash = Convert.ToHexString(SHA256.HashData(stream));
        return (path, hash, string.Equals(hash, InspectedSteamSha256, StringComparison.OrdinalIgnoreCase));
    }
}
