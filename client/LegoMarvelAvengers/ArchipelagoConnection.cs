using System.Net.WebSockets;
using System.Text;
using System.Text.Json;
using LegoMarvelAvengers.Configuration;
using Reloaded.Mod.Interfaces;

namespace LegoMarvelAvengers;

/// <summary>Archipelago websocket session and basic protocol state.</summary>
internal sealed class ArchipelagoConnection : IAsyncDisposable
{
    private const string GameName = GameData.GameName;
    private const int ClientGoalStatus = 30;
    private static readonly TimeSpan ProtocolResponseTimeout = TimeSpan.FromSeconds(30);
    private ClientWebSocket _socket = new();
    private readonly ILogger _logger;
    private readonly SemaphoreSlim _sendLock = new(1, 1);
    private readonly SemaphoreSlim _commandSignal = new(0);
    private readonly Queue<JsonElement> _commands = new();
    private readonly object _commandLock = new();
    private readonly HashSet<long> _checkedLocations = new();
    private readonly object _locationsLock = new();
    private Task? _receiveTask;
    private Task? _commandTask;
    private volatile bool _receiveEnded;
    private long _nextItemIndex;
    private CancellationTokenSource? _lifetime;
    private int _disposed;
    private readonly byte[] _receiveBuffer = new byte[8192];

    public ArchipelagoConnection(ILogger logger) => _logger = logger;
    /// <summary>
    /// A received item: item id, the location it came from, and the item index after it. The handler runs on
    /// the command loop and must save the item before returning, so an item is never counted but not kept.
    /// </summary>
    public event Action<long, long, long>? ItemReceived;
    public event Action? SessionConnected;
    /// <summary>The slot's options from the Connected packet, or null if it had none.</summary>
    public JsonElement? SlotData { get; private set; }
    /// <summary>Every location in this slot (checked or not), from the Connected packet.</summary>
    public IReadOnlySet<long>? ServerLocations { get; private set; }
    public Task Completion
    {
        get
        {
            var receiveTask = _receiveTask ?? Task.CompletedTask;
            var commandTask = _commandTask;
            return commandTask is null ? receiveTask : Task.WhenAll(receiveTask, commandTask);
        }
    }
    private void SetNextItemIndex(long index) => _nextItemIndex = Math.Max(0, index);

    public async Task ConnectAsync(Config config, Func<string, Task<long>>? prepareSession = null, CancellationToken cancellationToken = default)
    {
        _lifetime = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
        var token = _lifetime.Token;
        var serverAddress = CreateServerUri(config.Server);
        _logger.WriteLine($"Connecting to Archipelago at {serverAddress.GetLeftPart(UriPartial.Authority)}.");
        await ConnectWebSocketAsync(serverAddress, token);
        _logger.WriteLine("Archipelago WebSocket opened; waiting for RoomInfo.");
        _receiveTask = Task.Run(() => ReceiveLoopAsync(token), token);
        var roomInfo = await WaitForCommandAsync("RoomInfo", token);
        _logger.WriteLine("Archipelago RoomInfo received; preparing authenticated slot connection.");
        var sessionIdentity = (string?)null;
        if (prepareSession is not null)
        {
            var seedName = roomInfo.TryGetProperty("seed_name", out var seed) ? seed.GetString() : null;
            if (string.IsNullOrWhiteSpace(seedName))
                throw new InvalidDataException("Archipelago RoomInfo did not include a seed name; refusing to reuse saved item progress without a room identity.");
            // Slot and seed identify the game. The server address is left out: archipelago.gg moves a room
            // to a new port when it wakes from idle, and that must not count as a new game and wipe progress.
            sessionIdentity = CheckStore.CreateSessionIdentity(config.SlotName, seedName);
        }

        var connectPacket = new
        {
            cmd = "Connect", password = string.IsNullOrWhiteSpace(config.Password) ? null : config.Password,
            game = GameName, name = config.SlotName, uuid = Guid.NewGuid().ToString(),
            version = new { major = 0, minor = 6, build = 0, @class = "Version" },
            tags = Array.Empty<string>(), items_handling = 7, slot_data = true
        };
        var connectDiagnostic = JsonSerializer.Serialize(new[] { connectPacket });
        _logger.WriteLine($"Sending Archipelago Connect packet: {RedactPassword(connectDiagnostic)}");
        await SendPacketAsync(connectPacket, token);
        _logger.WriteLine("Archipelago Connect packet sent; waiting for authenticated Connected response.");

        using var connectedTimeout = CancellationTokenSource.CreateLinkedTokenSource(token);
        connectedTimeout.CancelAfter(ProtocolResponseTimeout);
        while (true)
        {
            JsonElement command;
            try { command = await ReadCommandAsync(connectedTimeout.Token); }
            catch (OperationCanceledException) when (!token.IsCancellationRequested)
            {
                throw new TimeoutException($"Archipelago did not send an authenticated Connected response within {ProtocolResponseTimeout.TotalSeconds:0} seconds after Connect.");
            }
            var name = GetCommandName(command);
            if (name == "ConnectionRefused")
                throw new InvalidOperationException($"Archipelago refused the connection: {command}");
            if (name == "Connected")
            {
                if (prepareSession is not null && sessionIdentity is not null)
                {
                    SetNextItemIndex(await prepareSession(sessionIdentity));
                }
                if (command.TryGetProperty("checked_locations", out var locations))
                    AddLocations(locations);
                if (command.TryGetProperty("slot_data", out var slotData) && slotData.ValueKind == JsonValueKind.Object)
                    SlotData = slotData.Clone();
                ServerLocations = ReadServerLocations(command);
                _logger.WriteLine($"Authenticated with Archipelago as '{config.SlotName}'.");
                SessionConnected?.Invoke();
                // Continue draining the receive queue for the lifetime of this session.
                // Messages received immediately after Connected may already be queued.
                _commandTask = Task.Run(() => ProcessCommandsAsync(token), token);
                return;
            }
            ProcessCommand(command);
        }
    }

    public async Task SendLocationCheckAsync(long locationId, CancellationToken cancellationToken = default)
    {
        lock (_locationsLock) if (_checkedLocations.Contains(locationId)) return;
        await SendPacketAsync(new { cmd = "LocationChecks", locations = new[] { locationId } }, cancellationToken);
        lock (_locationsLock) _checkedLocations.Add(locationId);
    }

    public async Task ReplayLocationChecksAsync(IEnumerable<long> locationIds, CancellationToken cancellationToken = default)
    {
        HashSet<long> checkedLocations;
        lock (_locationsLock) checkedLocations = new HashSet<long>(_checkedLocations);
        var pending = locationIds.Where(id => !checkedLocations.Contains(id)).Distinct().ToArray();
        if (pending.Length == 0) return;
        await SendPacketAsync(new { cmd = "LocationChecks", locations = pending }, cancellationToken);
        lock (_locationsLock) foreach (var id in pending) _checkedLocations.Add(id);
    }

    public Task ReportGoalCompletionAsync(CancellationToken cancellationToken = default) =>
        SendPacketAsync(new { cmd = "StatusUpdate", status = ClientGoalStatus }, cancellationToken);

    private async Task ReceiveLoopAsync(CancellationToken token)
    {
        try
        {
            while (!token.IsCancellationRequested && _socket.State == WebSocketState.Open)
            {
                using var packet = await ReceivePacketAsync(token);
                if (packet is null) break;
                if (packet.RootElement.ValueKind != JsonValueKind.Array) continue;
                foreach (var entry in packet.RootElement.EnumerateArray())
                {
                    var command = entry.Clone();
                    _logger.WriteLine($"Received Archipelago packet: {GetCommandName(command) ?? "(missing cmd)"}");
                    lock (_commandLock) _commands.Enqueue(command);
                    _commandSignal.Release();
                }
            }
        }
        catch (OperationCanceledException) { }
        catch (Exception exception) { _logger.WriteLine($"Archipelago receive loop ended: {exception.Message}"); }
        finally
        {
            // Wake a waiting command reader so it can observe that the socket ended.
            _receiveEnded = true;
            _commandSignal.Release();
        }
    }

    private async Task ProcessCommandsAsync(CancellationToken token)
    {
        while (!token.IsCancellationRequested)
        {
            var command = await ReadCommandAsync(token);
            ProcessCommand(command);
        }
    }

    private async Task<JsonElement> WaitForCommandAsync(string name, CancellationToken token)
    {
        using var timeout = CancellationTokenSource.CreateLinkedTokenSource(token);
        timeout.CancelAfter(ProtocolResponseTimeout);
        while (true)
        {
            JsonElement command;
            try { command = await ReadCommandAsync(timeout.Token); }
            catch (OperationCanceledException) when (!token.IsCancellationRequested)
            {
                throw new TimeoutException($"Archipelago did not send {name} within {ProtocolResponseTimeout.TotalSeconds:0} seconds after the WebSocket opened.");
            }
            if (GetCommandName(command) == name) return command;
            ProcessCommand(command);
        }
    }

    private async Task<JsonElement> ReadCommandAsync(CancellationToken token)
    {
        while (true)
        {
            await _commandSignal.WaitAsync(token);
            lock (_commandLock) if (_commands.TryDequeue(out var command)) return command;
            if (_receiveEnded)
                throw new EndOfStreamException("Archipelago closed the WebSocket connection.");
        }
    }

    private void ProcessCommand(JsonElement command)
    {
        switch (GetCommandName(command))
        {
            case "ReceivedItems":
                if (!command.TryGetProperty("index", out var indexElement) || !indexElement.TryGetInt64(out var index)) return;
                if (!command.TryGetProperty("items", out var items) || items.ValueKind != JsonValueKind.Array) return;
                if (index > _nextItemIndex)
                {
                    _logger.WriteLine($"ReceivedItems index mismatch (expected {_nextItemIndex}, got {index}); requesting item sync.");
                    _ = SendPacketAsync(new { cmd = "Sync" }, _lifetime?.Token ?? CancellationToken.None);
                    return;
                }
                var skip = (int)Math.Min(_nextItemIndex - index, items.GetArrayLength());
                foreach (var item in items.EnumerateArray().Skip(skip))
                {
                    var itemId = item.TryGetProperty("item", out var id) && id.TryGetInt64(out var parsedItem) ? parsedItem : 0;
                    var locationId = item.TryGetProperty("location", out var location) && location.TryGetInt64(out var parsedLocation)
                        ? parsedLocation : 0;
                    // A handler failure must not end the session: the command loop would stop, the
                    // connection would drop, and the same item would fail again on every reconnect.
                    try { ItemReceived?.Invoke(itemId, locationId, _nextItemIndex + 1); }
                    catch (Exception exception)
                    {
                        _logger.WriteLine($"Could not record received item {itemId} (index {_nextItemIndex}): {exception.Message}");
                    }
                    _nextItemIndex++;
                }
                break;
            case "RoomUpdate":
                if (command.TryGetProperty("checked_locations", out var checkedLocations)) AddLocations(checkedLocations);
                break;
            case "PrintJSON":
            case "Print": _logger.WriteLine($"[Archipelago] {command}"); break;
            case "InvalidPacket":
                _logger.WriteLine($"Archipelago rejected a packet as invalid: {command}");
                break;
        }
    }

    private static IReadOnlySet<long>? ReadServerLocations(JsonElement connected)
    {
        if (!connected.TryGetProperty("missing_locations", out var missing) || missing.ValueKind != JsonValueKind.Array ||
            !connected.TryGetProperty("checked_locations", out var done) || done.ValueKind != JsonValueKind.Array)
            return null;
        var all = new HashSet<long>();
        foreach (var value in missing.EnumerateArray().Concat(done.EnumerateArray()))
            if (value.TryGetInt64(out var id)) all.Add(id);
        return all;
    }

    private void AddLocations(JsonElement locations)
    {
        if (locations.ValueKind != JsonValueKind.Array) return;
        lock (_locationsLock)
            foreach (var value in locations.EnumerateArray())
                if (value.TryGetInt64(out var id)) _checkedLocations.Add(id);
    }

    private static string? GetCommandName(JsonElement command) =>
        command.TryGetProperty("cmd", out var cmd) ? cmd.GetString() : null;

    private static string RedactPassword(string packet)
    {
        using var document = JsonDocument.Parse(packet);
        var root = document.RootElement;
        if (root.ValueKind != JsonValueKind.Array || root.GetArrayLength() == 0) return packet;
        var command = root[0];
        var fields = new Dictionary<string, object?>();
        foreach (var field in command.EnumerateObject())
            fields[field.Name] = field.NameEquals("password") ? "<redacted>" : field.Value.Clone();
        return JsonSerializer.Serialize(new[] { fields });
    }

    private async Task ConnectWebSocketAsync(Uri address, CancellationToken token)
    {
        _socket = CreateWebSocket();
        try
        {
            await ConnectWithTimeoutAsync(_socket, address, token);
        }
        catch (Exception exception) when (address.Scheme == "ws" && !token.IsCancellationRequested &&
                                           exception is WebSocketException or HttpRequestException or TimeoutException)
        {
            // Archipelago's standard client retries a plain ws:// address with wss:// when
            // the endpoint responds like a TLS-only server. Hosted rooms can require this.
            _logger.WriteLine($"Plain WebSocket handshake failed ({exception.Message}); retrying {address.Host}:{address.Port} with TLS.");
            _socket.Dispose();
            _socket = CreateWebSocket();
            var secureAddress = new UriBuilder(address) { Scheme = "wss" }.Uri;
            await ConnectWithTimeoutAsync(_socket, secureAddress, token);
        }
    }

    private static async Task ConnectWithTimeoutAsync(ClientWebSocket socket, Uri address, CancellationToken token)
    {
        using var timeout = CancellationTokenSource.CreateLinkedTokenSource(token);
        timeout.CancelAfter(TimeSpan.FromSeconds(15));
        try
        {
            await socket.ConnectAsync(address, timeout.Token);
        }
        catch (OperationCanceledException) when (!token.IsCancellationRequested)
        {
            throw new TimeoutException($"WebSocket connection to {address} timed out after 15 seconds.");
        }
    }

    private static ClientWebSocket CreateWebSocket()
    {
        // Keep the handshake compatible with the .NET WebSocket defaults. Custom
        // per-message deflate negotiation previously caused the local AP server to
        // accept RoomInfo but never answer the subsequent Connect packet.
        return new ClientWebSocket();
    }

    private static Uri CreateServerUri(string server)
    {
        var address = server.Trim();
        if (string.IsNullOrWhiteSpace(address)) throw new ArgumentException("Archipelago server address is empty.", nameof(server));
        if (!address.Contains("://", StringComparison.Ordinal)) address = $"ws://{address}";
        if (!Uri.TryCreate(address, UriKind.Absolute, out var uri) || (uri.Scheme != "ws" && uri.Scheme != "wss"))
            throw new ArgumentException("Server must be host:port or a ws:// / wss:// address.", nameof(server));
        return uri;
    }

    private async Task SendPacketAsync<T>(T packet, CancellationToken token)
    {
        var bytes = Encoding.UTF8.GetBytes(JsonSerializer.Serialize(new[] { packet }));
        await _sendLock.WaitAsync(token);
        try
        {
            await _socket.SendAsync(bytes.AsMemory(), WebSocketMessageType.Text, WebSocketMessageFlags.EndOfMessage, token);
        }
        finally { _sendLock.Release(); }
    }

    private async Task<JsonDocument?> ReceivePacketAsync(CancellationToken token)
    {
        // Only the receive loop calls this, so the shared buffer is never used concurrently.
        using var message = new MemoryStream();
        WebSocketReceiveResult result;
        do
        {
            result = await _socket.ReceiveAsync(_receiveBuffer, token);
            if (result.MessageType == WebSocketMessageType.Close) return null;
            if (result.MessageType != WebSocketMessageType.Text) throw new InvalidDataException("Archipelago sent a non-text WebSocket message.");
            message.Write(_receiveBuffer, 0, result.Count);
        } while (!result.EndOfMessage);
        return JsonDocument.Parse(message.ToArray());
    }

    public async ValueTask DisposeAsync()
    {
        if (Interlocked.Exchange(ref _disposed, 1) != 0) return;
        _lifetime?.Cancel();
        // Faults from these tasks were already surfaced through Completion. Rethrowing them here
        // would escape the caller's finally block and end its reconnect loop.
        await AwaitIgnoringFaultsAsync(_receiveTask);
        await AwaitIgnoringFaultsAsync(_commandTask);
        if (_socket.State == WebSocketState.Open)
        {
            // A server that never answers the close handshake must not hang shutdown or reconnecting.
            using var closeTimeout = new CancellationTokenSource(TimeSpan.FromSeconds(2));
            try { await _socket.CloseAsync(WebSocketCloseStatus.NormalClosure, "Mod unloading", closeTimeout.Token); }
            catch (Exception exception) when (exception is WebSocketException or OperationCanceledException) { }
        }
        _socket.Dispose();
        _lifetime?.Dispose();
        _sendLock.Dispose();
        _commandSignal.Dispose();
    }

    private static async Task AwaitIgnoringFaultsAsync(Task? task)
    {
        if (task is null) return;
        try { await task; }
        catch (Exception) { }
    }
}
