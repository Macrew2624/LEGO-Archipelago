using System.Diagnostics;
using System.Security.Cryptography;

namespace LegoIndianaJones2;

/// <summary>Identifies the inspected Steam executable. This does not authorize memory reads.</summary>
internal static class GameExecutableIdentity
{
    // LEGOIndy2.exe from the project owner's Steam install: 32-bit, image base 0x00400000.
    private const string InspectedSteamSha256 = "B3D3A7871187DBB6BD5D357E93A8153585AC68FBE3A302BAE7E4CCB372D74EDE";

    internal static (string Path, string Sha256, bool MatchesInspectedBinary) InspectCurrentProcess()
    {
        var path = Process.GetCurrentProcess().MainModule?.FileName
            ?? throw new InvalidOperationException("Could not determine the game executable path.");
        using var stream = File.OpenRead(path);
        var hash = Convert.ToHexString(SHA256.HashData(stream));
        return (path, hash, string.Equals(hash, InspectedSteamSha256, StringComparison.OrdinalIgnoreCase));
    }
}
