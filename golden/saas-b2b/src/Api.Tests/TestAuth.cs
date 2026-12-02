using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Security.Cryptography.X509Certificates;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Logging;
using Microsoft.IdentityModel.JsonWebTokens;
using Microsoft.IdentityModel.Tokens;

namespace Api.Tests;

/// <summary>Values of the test token issuer, the ones the factory writes in app-config.</summary>
public static class TestAuth
{
    public const string Issuer = "https://issuer.test/realms/app";

    public const string Audience = "saas-b2b-api";

    public const string KeysUri = "https://issuer.test/realms/app/keys";

    public const string DefaultSubject = "11111111-1111-4111-8111-111111111111";

    public const string Kid = "test-key-1";
}

/// <summary>What a test token holds; every field is open to a test that needs a bad token.</summary>
public sealed record TokenOptions
{
    public string? Subject { get; init; } = TestAuth.DefaultSubject;

    public string? Issuer { get; init; } = TestAuth.Issuer;

    public string? Audience { get; init; } = TestAuth.Audience;

    /// <summary>An audience list; replaces Audience when set.</summary>
    public string[]? Audiences { get; init; }

    public TimeSpan IssuedAgo { get; init; } = TimeSpan.FromMinutes(1);

    public TimeSpan ExpiresIn { get; init; } = TimeSpan.FromMinutes(5);

    public string Kid { get; init; } = TestAuth.Kid;

    public string Algorithm { get; init; } = SecurityAlgorithms.RsaSha256;

    public bool UseOtherKey { get; init; }
}

/// <summary>RSA keys of the test issuer, and the tokens they sign.</summary>
public sealed class TestKeys : IDisposable
{
    private readonly RSA _rsa = RSA.Create(2048);

    private readonly RSA _otherRsa = RSA.Create(2048);

    private readonly byte[] _secret = RandomNumberGenerator.GetBytes(64);

    private readonly JsonWebTokenHandler _handler = new();

    public string JwksJson(string kid = TestAuth.Kid)
    {
        var jwk = JsonWebKeyConverter.ConvertFromRSASecurityKey(new RsaSecurityKey(_rsa.ExportParameters(false)) { KeyId = kid });
        return JsonSerializer.Serialize(new { keys = new[] { new { kty = jwk.Kty, use = "sig", alg = "RS256", kid, n = jwk.N, e = jwk.E } } });
    }

    public string X509Json(string kid = TestAuth.Kid)
    {
        var request = new CertificateRequest("CN=issuer.test", _rsa, HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1);
        using var certificate = request.CreateSelfSigned(DateTimeOffset.UtcNow.AddDays(-1), DateTimeOffset.UtcNow.AddDays(30));
        return JsonSerializer.Serialize(new Dictionary<string, string> { [kid] = certificate.ExportCertificatePem() });
    }

    public string CreateToken(TokenOptions? options = null)
    {
        options ??= new TokenOptions();
        var now = DateTimeOffset.UtcNow;
        var claims = new Dictionary<string, object>
        {
            ["iat"] = now.Subtract(options.IssuedAgo).ToUnixTimeSeconds(),
            ["exp"] = now.Add(options.ExpiresIn).ToUnixTimeSeconds(),
        };
        if (options.Audiences is not null)
        {
            claims["aud"] = options.Audiences;
        }

        if (options.Subject is not null)
        {
            claims["sub"] = options.Subject;
        }

        var descriptor = new SecurityTokenDescriptor
        {
            Issuer = options.Issuer,
            Audience = options.Audience,
            Claims = claims,
            SigningCredentials = CredentialsFor(options),
        };
        return _handler.CreateToken(descriptor);
    }

    /// <summary>A token with the none algorithm: header and payload, no signature.</summary>
    public string CreateUnsignedToken()
    {
        var header = Base64UrlEncoder.Encode("""{"alg":"none","typ":"JWT","kid":"test-key-1"}""");
        var now = DateTimeOffset.UtcNow;
        var payload = Base64UrlEncoder.Encode(JsonSerializer.Serialize(new Dictionary<string, object>
        {
            ["iss"] = TestAuth.Issuer,
            ["aud"] = TestAuth.Audience,
            ["sub"] = TestAuth.DefaultSubject,
            ["iat"] = now.AddMinutes(-1).ToUnixTimeSeconds(),
            ["exp"] = now.AddMinutes(5).ToUnixTimeSeconds(),
        }));
        return $"{header}.{payload}.";
    }

    public void Dispose()
    {
        _rsa.Dispose();
        _otherRsa.Dispose();
    }

    private SigningCredentials CredentialsFor(TokenOptions options)
    {
        if (options.Algorithm == SecurityAlgorithms.HmacSha256)
        {
            return new SigningCredentials(new SymmetricSecurityKey(_secret) { KeyId = options.Kid }, SecurityAlgorithms.HmacSha256);
        }

        var rsa = options.UseOtherKey ? _otherRsa : _rsa;
        return new SigningCredentials(new RsaSecurityKey(rsa) { KeyId = options.Kid }, options.Algorithm);
    }
}

/// <summary>The key endpoint of the test issuer: answers from memory, counts the calls, can fail.</summary>
public sealed class FakeKeyServer : HttpMessageHandler
{
    public string Body { get; set; } = """{"keys":[]}""";

    public bool Unreachable { get; set; }

    public int Calls => _calls;

    public List<Uri> Requested { get; } = [];

    private int _calls;

    /// <summary>When set, an answer waits for this task: the issuer is slow until the test completes it.</summary>
    public TaskCompletionSource? Gate { get; set; }

    protected override HttpResponseMessage Send(HttpRequestMessage request, CancellationToken cancellationToken)
    {
        Gate?.Task.GetAwaiter().GetResult();
        return Answer(request);
    }

    protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
    {
        if (Gate is { } gate)
        {
            await gate.Task;
        }

        return Answer(request);
    }

    private HttpResponseMessage Answer(HttpRequestMessage request)
    {
        Interlocked.Increment(ref _calls);
        lock (Requested)
        {
            Requested.Add(request.RequestUri!);
        }

        if (Unreachable)
        {
            throw new HttpRequestException("The key server is not reachable.");
        }

        return new HttpResponseMessage(System.Net.HttpStatusCode.OK)
        {
            Content = new StringContent(Body, Encoding.UTF8, "application/json"),
        };
    }
}

/// <summary>A clock that moves when a test says so.</summary>
public sealed class ManualTimeProvider : TimeProvider
{
    private DateTimeOffset _now = DateTimeOffset.UtcNow;

    public override DateTimeOffset GetUtcNow() => _now;

    public void Advance(TimeSpan span) => _now = _now.Add(span);
}

/// <summary>Keeps every log entry, with its exception, to look for what must never be there.</summary>
public sealed class LogCapture : ILoggerProvider
{
    private readonly ConcurrentQueue<string> _entries = new();

    public IReadOnlyCollection<string> Entries => _entries.ToArray();

    public ILogger CreateLogger(string categoryName) => new CaptureLogger(categoryName, _entries);

    public void Dispose()
    {
    }

    private sealed class CaptureLogger(string category, ConcurrentQueue<string> entries) : ILogger
    {
        public IDisposable? BeginScope<TState>(TState state)
            where TState : notnull => null;

        public bool IsEnabled(LogLevel logLevel) => true;

        public void Log<TState>(LogLevel logLevel, EventId eventId, TState state, Exception? exception, Func<TState, Exception?, string> formatter) =>
            entries.Enqueue($"{logLevel} {category}: {formatter(state, exception)} {exception}");
    }
}
