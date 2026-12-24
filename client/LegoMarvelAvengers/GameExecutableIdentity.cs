using System.Diagnostics;
using System.Security.Cryptography;

namespace LegoMarvelAvengers;

/// <summary>Identifies the inspected Steam executable. This does not authorize memory reads.</summary>
internal static class GameExecutableIdentity
{
    // LEGOMARVELAvengers.exe from the project owner's Steam install: 32-bit. Windows may load it at any address.
    private const string InspectedSteamSha256 = "BC7E7AD08C92DFB8D285A7E5C67AF8A0BFE767EB6651A3D5D8AD9DF20C927367";

    internal static (string Path, string Sha256, bool MatchesInspectedBinary) InspectCurrentProcess()
    {
        var path = Process.GetCurrentProcess().MainModule?.FileName
            ?? throw new InvalidOperationException("Could not determine the game executable path.");
        using var stream = File.OpenRead(path);
        var hash = Convert.ToHexString(SHA256.HashData(stream));
        return (path, hash, string.Equals(hash, InspectedSteamSha256, StringComparison.OrdinalIgnoreCase));
    }
}
