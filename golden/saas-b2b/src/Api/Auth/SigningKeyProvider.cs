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
/// cannot turn the API into a client that floods the issuer. A key that cannot
/// be read gives no key, so the token is refused.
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

    private readonly object _gate = new();

    private IReadOnlyDictionary<string, SecurityKey>? _keys;

    private DateTimeOffset _loadedAt = DateTimeOffset.MinValue;

    private DateTimeOffset _lastAttempt = DateTimeOffset.MinValue;

    private bool _lastAttemptFailed;

    /// <summary>The keys that carry this kid; none when the kid is empty, unknown, or the keys cannot be read.</summary>
    public IEnumerable<SecurityKey> GetKeys(string? kid)
    {
        if (string.IsNullOrEmpty(kid))
        {
            return [];
        }

        lock (_gate)
        {
            var now = time.GetUtcNow();
            if (IsRefreshDue(now, kid))
            {
                Refresh(now);
            }

            if (now - _loadedAt >= MaxHeldAge)
            {
                return [];
            }

            return _keys is not null && _keys.TryGetValue(kid, out var key) ? [key] : [];
        }
    }

    private bool IsRefreshDue(DateTimeOffset now, string kid)
    {
        var wait = _lastAttemptFailed ? RetryAfterFailure : MinRefreshInterval;
        if (now - _lastAttempt < wait)
        {
            return false;
        }

        return _keys is null || now - _loadedAt >= MaxAge || !_keys.ContainsKey(kid);
    }

    private void Refresh(DateTimeOffset now)
    {
        _lastAttempt = now;
        try
        {
            var text = Download();
            _keys = settings.KeysFormat == KeysFormat.X509 ? ParseCertificates(text) : ParseKeySet(text);
            _loadedAt = now;
            _lastAttemptFailed = false;
        }
        catch (Exception error) when (error is HttpRequestException or TaskCanceledException or JsonException or ArgumentException
                                           or InvalidOperationException or System.Security.Cryptography.CryptographicException or IOException)
        {
            _lastAttemptFailed = true;
            logger.LogWarning("The keys of the issuer cannot be read ({Reason}); tokens are refused while no key is held.", error.GetType().Name);
        }
    }

    private string Download()
    {
        using var client = httpClients.CreateClient(HttpClientName);
        client.Timeout = RequestTimeout;
        using var request = new HttpRequestMessage(HttpMethod.Get, settings.KeysUri);
        using var response = client.Send(request, HttpCompletionOption.ResponseHeadersRead);
        response.EnsureSuccessStatusCode();
        using var stream = response.Content.ReadAsStream();
        using var buffer = new MemoryStream();
        var chunk = new byte[8192];
        int read;
        while ((read = stream.Read(chunk, 0, chunk.Length)) > 0)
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
}
