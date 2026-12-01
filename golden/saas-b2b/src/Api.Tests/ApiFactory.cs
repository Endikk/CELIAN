using System.Net.Http.Headers;
using Api.Auth;
using Api.Configuration;
using Api.Caching;
using Api.Data;
using Api.Health;
using Api.Notes;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.AspNetCore.TestHost;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.DependencyInjection.Extensions;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace Api.Tests;

/// <summary>
/// The API in memory, in the Production environment of its image, with
/// doubles in place of the database, the cache and the key endpoint of the
/// issuer. The schema initializer never runs: no test reaches a real
/// database. The factory runs in Enforce mode with a test issuer; CreateClient
/// carries a valid token of the default subject, so the tests of the notes keep
/// their assertions (ADR-019).
/// </summary>
public sealed class ApiFactory : WebApplicationFactory<Program>
{
    public FakeNoteStore Store { get; } = new();

    public FakeCache Cache { get; } = new();

    public FakeDatabaseProbe Database { get; } = new();

    public TestKeys Keys { get; } = new();

    public FakeKeyServer KeyServer { get; } = new();

    public ManualTimeProvider Time { get; } = new();

    public LogCapture Logs { get; } = new();

    /// <summary>Keeps the cache the API registers itself, instead of the double.</summary>
    public bool KeepDefaultCache { get; init; }

    public TimeSpan? ReadinessTimeout { get; init; }

    public Action<IServiceCollection>? ExtraServices { get; init; }

    /// <summary>Values of app-config that replace the ones of the test issuer; a null value removes the key.</summary>
    public IReadOnlyDictionary<string, string?>? Settings { get; init; }

    /// <summary>The format of the keys the test issuer serves.</summary>
    public string KeysFormat { get; init; } = "jwks";

    /// <summary>A client with a valid token of the default subject.</summary>
    public new HttpClient CreateClient() => CreateClientFor(TestAuth.DefaultSubject);

    public HttpClient CreateClientFor(string subject)
    {
        var client = base.CreateClient();
        client.DefaultRequestHeaders.Authorization =
            new AuthenticationHeaderValue("Bearer", Keys.CreateToken(new TokenOptions { Subject = subject }));
        return client;
    }

    public HttpClient CreateAnonymousClient() => base.CreateClient();

    protected override void ConfigureWebHost(IWebHostBuilder builder)
    {
        builder.UseEnvironment(Environments.Production);
        KeyServer.Body = KeysFormat == "x509" ? Keys.X509Json() : Keys.JwksJson();
        builder.ConfigureAppConfiguration((_, configuration) =>
        {
            var values = new Dictionary<string, string?>
            {
                [AppConfigKeys.AuthMode] = "Enforce",
                [AppConfigKeys.AuthIssuer] = TestAuth.Issuer,
                [AppConfigKeys.AuthAudience] = TestAuth.Audience,
                [AppConfigKeys.AuthKeysUri] = TestAuth.KeysUri,
                [AppConfigKeys.AuthKeysFormat] = KeysFormat,
            };
            foreach (var (key, value) in Settings ?? new Dictionary<string, string?>())
            {
                values[key] = value;
            }

            configuration.AddInMemoryCollection(values);
        });
        builder.ConfigureLogging(logging => logging.AddProvider(Logs));
        builder.ConfigureTestServices(services =>
        {
            var initializers = services
                .Where(d => d.ServiceType == typeof(IHostedService) && d.ImplementationType == typeof(SchemaInitializer))
                .ToList();
            foreach (var initializer in initializers)
            {
                services.Remove(initializer);
            }

            services.RemoveAll<INoteStore>();
            services.AddSingleton<INoteStore>(Store);
            services.RemoveAll<IDatabaseProbe>();
            services.AddSingleton<IDatabaseProbe>(Database);
            if (!KeepDefaultCache)
            {
                services.RemoveAll<ICache>();
                services.AddSingleton<ICache>(Cache);
            }

            services.AddHttpClient(SigningKeyProvider.HttpClientName)
                .ConfigurePrimaryHttpMessageHandler(() => KeyServer);
            services.RemoveAll<TimeProvider>();
            services.AddSingleton<TimeProvider>(Time);

            if (ReadinessTimeout is { } timeout)
            {
                services.Configure<ReadinessOptions>(options => options.Timeout = timeout);
            }

            ExtraServices?.Invoke(services);
        });
    }

    protected override void Dispose(bool disposing)
    {
        if (disposing)
        {
            Keys.Dispose();
        }

        base.Dispose(disposing);
    }
}
