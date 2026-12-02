using System.Security.Cryptography.X509Certificates;
using System.Text.Json;
using Microsoft.IdentityModel.Tokens;

namespace Api.Auth;

/// <summary>
/// The public keys of the issuer, read by the API itself at AUTH_KEYS_URI in
/// the format of AUTH_KEYS_FORMAT, with no discovery document (ADR-019). Keys
/// are kept in memory. They are read again when they are an hour old, or when a
/// token names a kid that is not held, but never twice within MinRefreshInterval
/// (a failed read is retried after RetryAfterFailure): a stream of forged kids
/// cannot turn the API into a client that floods the issuer. The read is
/// asynchronous and one at a time (EnsureKeysAsync, called before the token is
/// validated); the lookup inside the validation (GetKeys) only reads memory, so
/// no thread waits for the network. A key that cannot be read gives no key, so
/// the token is refused, and keys older than MaxHeldAge are no longer served.
/// </summary>
public sealed class SigningKeyProvider(
    AuthSettings settings,
    IHttpClientFactory httpClients,
    TimeProvider time,
    ILogger<SigningKeyProvider> logger)
{
    public const string HttpClientName = "auth-keys";

    public static readonly TimeSpan MaxAge = TimeSpan.FromHours(1);

    /// <summary>Keys older than this are not served, whether or not the last read failed: a revoked key does not stay trusted for ever.</summary>
    public static readonly TimeSpan MaxHeldAge = 2 * MaxAge;

    public static readonly TimeSpan MinRefreshInterval = TimeSpan.FromSeconds(60);

    public static readonly TimeSpan RetryAfterFailure = TimeSpan.FromSeconds(5);

    public static readonly TimeSpan RequestTimeout = TimeSpan.FromSeconds(5);

    private const int MaxResponseBytes = 1024 * 1024;

    private readonly SemaphoreSlim _reading = new(1, 1);

    private volatile KeyState _state = KeyState.Empty;

    /// <summary>The keys that carry this kid; none when the kid is empty, unknown, too old, or the keys cannot be read. Reads memory only.</summary>
    public IEnumerable<SecurityKey> GetKeys(string? kid)
    {
        var state = _state;
        if (string.IsNullOrEmpty(kid) || state.Keys is null || time.GetUtcNow() - state.LoadedAt >= MaxHeldAge)
        {
            return [];
        }

        return state.Keys.TryGetValue(kid, out var key) ? [key] : [];
    }

    /// <summary>
    /// Reads the keys when a read is due for this kid. Callers that arrive while a read
    /// runs wait for it without holding a thread, then see its result. A caller that
    /// gives up (cancellation) leaves the read to the others.
    /// </summary>
    public async Task EnsureKeysAsync(string? kid, CancellationToken cancellationToken)
    {
        if (string.IsNullOrEmpty(kid) || !IsRefreshDue(_state, time.GetUtcNow(), kid))
        {
            return;
        }

        await _reading.WaitAsync(cancellationToken).ConfigureAwait(false);
        try
        {
            var now = time.GetUtcNow();
            if (IsRefreshDue(_state, now, kid))
            {
                await RefreshAsync(now).ConfigureAwait(false);
            }
        }
        finally
        {
            _reading.Release();
        }
    }

    private static bool IsRefreshDue(KeyState state, DateTimeOffset now, string kid)
    {
        var wait = state.LastAttemptFailed ? RetryAfterFailure : MinRefreshInterval;
        if (now - state.LastAttempt < wait)
        {
            return false;
        }

        return state.Keys is null || now - state.LoadedAt >= MaxAge || !state.Keys.ContainsKey(kid);
    }

    private async Task RefreshAsync(DateTimeOffset now)
    {
        var previous = _state;
        try
        {
            var text = await DownloadAsync().ConfigureAwait(false);
            var keys = settings.KeysFormat == KeysFormat.X509 ? ParseCertificates(text) : ParseKeySet(text);
            _state = new KeyState(keys, now, now, false);
        }
        catch (Exception error) when (error is HttpRequestException or OperationCanceledException or JsonException or ArgumentException
                                           or InvalidOperationException or System.Security.Cryptography.CryptographicException or IOException)
        {
            _state = previous with { LastAttempt = now, LastAttemptFailed = true };
            logger.LogWarning("The keys of the issuer cannot be read ({Reason}); tokens are refused while no key is held.", error.GetType().Name);
        }
    }

    private async Task<string> DownloadAsync()
    {
        using var timeout = new CancellationTokenSource(RequestTimeout);
        using var client = httpClients.CreateClient(HttpClientName);
        client.Timeout = RequestTimeout;
        using var request = new HttpRequestMessage(HttpMethod.Get, settings.KeysUri);
        using var response = await client.SendAsync(request, HttpCompletionOption.ResponseHeadersRead, timeout.Token).ConfigureAwait(false);
        response.EnsureSuccessStatusCode();
        await using var stream = await response.Content.ReadAsStreamAsync(timeout.Token).ConfigureAwait(false);
        using var buffer = new MemoryStream();
        var chunk = new byte[8192];
        int read;
        while ((read = await stream.ReadAsync(chunk, timeout.Token).ConfigureAwait(false)) > 0)
        {
            buffer.Write(chunk, 0, read);
            if (buffer.Length > MaxResponseBytes)
            {
                throw new IOException("The answer with the keys is too large.");
            }
        }

        return System.Text.Encoding.UTF8.GetString(buffer.GetBuffer(), 0, (int)buffer.Length);
    }

    private static Dictionary<string, SecurityKey> ParseKeySet(string text)
    {
        var keys = new Dictionary<string, SecurityKey>(StringComparer.Ordinal);
        foreach (var key in new JsonWebKeySet(text).Keys)
        {
            var isSigning = string.IsNullOrEmpty(key.Use) || key.Use == "sig";
            if (key.Kty == JsonWebAlgorithmsKeyTypes.RSA && isSigning && !string.IsNullOrEmpty(key.Kid))
            {
                keys[key.Kid] = key;
            }
        }

        return keys;
    }

    private static Dictionary<string, SecurityKey> ParseCertificates(string text)
    {
        using var document = JsonDocument.Parse(text);
        if (document.RootElement.ValueKind != JsonValueKind.Object)
        {
            throw new JsonException("The certificates are not a JSON object.");
        }

        var keys = new Dictionary<string, SecurityKey>(StringComparer.Ordinal);
        foreach (var entry in document.RootElement.EnumerateObject())
        {
            if (entry.Value.ValueKind != JsonValueKind.String)
            {
                continue;
            }

            var certificate = X509Certificate2.CreateFromPem(entry.Value.GetString());
            if (certificate.GetRSAPublicKey() is not null)
            {
                keys[entry.Name] = new X509SecurityKey(certificate, entry.Name);
            }
        }

        return keys;
    }

    /// <summary>What the provider holds, replaced as a whole: a reader never sees keys and dates that do not belong together.</summary>
    private sealed record KeyState(
        IReadOnlyDictionary<string, SecurityKey>? Keys,
        DateTimeOffset LoadedAt,
        DateTimeOffset LastAttempt,
        bool LastAttemptFailed)
    {
        public static readonly KeyState Empty = new(null, DateTimeOffset.MinValue, DateTimeOffset.MinValue, false);
    }
}
