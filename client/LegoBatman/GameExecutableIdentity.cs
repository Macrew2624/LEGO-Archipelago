using System.Diagnostics;
using System.Security.Cryptography;

namespace LegoBatman;

/// <summary>Identifies the inspected Steam executable. This does not authorize memory reads.</summary>
internal static class GameExecutableIdentity
{
    // LEGOBatman.exe from the project owner's Steam install (app 21000): 32-bit, image base 0x00400000.
    private const string InspectedSteamSha256 = "F9EF801CC39DF83CAC5F9C8F35B6724CD0587F8DF6754A9601BE7C35AA960716";

    internal static (string Path, string Sha256, bool MatchesInspectedBinary) InspectCurrentProcess()
    {
        var path = Process.GetCurrentProcess().MainModule?.FileName
            ?? throw new InvalidOperationException("Could not determine the game executable path.");
        using var stream = File.OpenRead(path);
        var hash = Convert.ToHexString(SHA256.HashData(stream));
        return (path, hash, string.Equals(hash, InspectedSteamSha256, StringComparison.OrdinalIgnoreCase));
    }
}
