using System.Diagnostics;
using System.Security.Cryptography;

namespace LegoCityUndercover;

/// <summary>Identifies the inspected Steam executable. This does not authorize memory reads.</summary>
internal static class GameExecutableIdentity
{
    // LEGOLCUR_DX11.exe from the project owner's Steam install: 64-bit, and Windows picks where to load it.
    private const string InspectedSteamSha256 = "624FED07274BBD105D1D571ECB97A290DF6F6F0AFF76898C516890DA6D136F76";

    internal static (string Path, string Sha256, bool MatchesInspectedBinary) InspectCurrentProcess()
    {
        var path = Process.GetCurrentProcess().MainModule?.FileName
            ?? throw new InvalidOperationException("Could not determine the game executable path.");
        using var stream = File.OpenRead(path);
        var hash = Convert.ToHexString(SHA256.HashData(stream));
        return (path, hash, string.Equals(hash, InspectedSteamSha256, StringComparison.OrdinalIgnoreCase));
    }
}
