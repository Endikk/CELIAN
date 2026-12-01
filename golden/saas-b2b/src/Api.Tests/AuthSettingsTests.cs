using Api.Auth;
using Api.Configuration;
using Microsoft.Extensions.Configuration;

namespace Api.Tests;

/// <summary>AU14 (ADR-019, conditions 7 and 8): the API refuses to start on bad authentication settings.</summary>
public sealed class AuthSettingsTests
{
    private static IConfiguration Config(params (string Key, string? Value)[] values) =>
        new ConfigurationBuilder()
            .AddInMemoryCollection(values.ToDictionary(v => v.Key, v => v.Value))
            .Build();

    private static (string, string?)[] Enforce(params (string, string?)[] overrides)
    {
        var values = new Dictionary<string, string?>
        {
            [AppConfigKeys.AuthMode] = "Enforce",
            [AppConfigKeys.AuthIssuer] = "https://issuer.test/realms/app",
            [AppConfigKeys.AuthAudience] = "saas-b2b-api",
            [AppConfigKeys.AuthKeysUri] = "https://issuer.test/keys",
            [AppConfigKeys.AuthKeysFormat] = "jwks",
        };
        foreach (var (key, value) in overrides)
        {
            values[key] = value;
        }

        return values.Select(v => (v.Key, v.Value)).ToArray();
    }

    [Fact]
    public void Enforce_reads_the_five_settings()
    {
        var settings = AuthSettings.Load(Config(Enforce()));

        Assert.Equal(AuthMode.Enforce, settings.Mode);
        Assert.Equal("https://issuer.test/realms/app", settings.Issuer);
        Assert.Equal("saas-b2b-api", settings.Audience);
        Assert.Equal(new Uri("https://issuer.test/keys"), settings.KeysUri);
        Assert.Equal(KeysFormat.Jwks, settings.KeysFormat);
    }

    [Fact]
    public void X509_is_a_known_keys_format()
    {
        var settings = AuthSettings.Load(Config(Enforce((AppConfigKeys.AuthKeysFormat, "x509"))));

        Assert.Equal(KeysFormat.X509, settings.KeysFormat);
    }

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    [InlineData("  ")]
    [InlineData("Off")]
    [InlineData("enforcing")]
    [InlineData("Enforce,Disabled")]
    public void A_missing_or_unknown_mode_stops_the_start(string? mode)
    {
        var error = Assert.Throws<AuthSettingsException>(() =>
            AuthSettings.Load(Config(Enforce((AppConfigKeys.AuthMode, mode)))));

        Assert.Contains(AppConfigKeys.AuthMode, error.Message, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("AUTH_ISSUER")]
    [InlineData("AUTH_AUDIENCE")]
    [InlineData("AUTH_KEYS_URI")]
    [InlineData("AUTH_KEYS_FORMAT")]
    public void Enforce_without_one_of_the_four_values_stops_the_start(string key)
    {
        var error = Assert.Throws<AuthSettingsException>(() => AuthSettings.Load(Config(Enforce((key, null)))));

        Assert.Contains(key, error.Message, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("jwk")]
    [InlineData("pem")]
    [InlineData("")]
    public void An_unknown_keys_format_stops_the_start(string format)
    {
        Assert.Throws<AuthSettingsException>(() =>
            AuthSettings.Load(Config(Enforce((AppConfigKeys.AuthKeysFormat, format)))));
    }

    [Theory]
    [InlineData("not a url")]
    [InlineData("/relative/path")]
    [InlineData("ftp://issuer.test/keys")]
    public void A_keys_address_that_is_not_http_or_https_stops_the_start(string uri)
    {
        Assert.Throws<AuthSettingsException>(() =>
            AuthSettings.Load(Config(Enforce((AppConfigKeys.AuthKeysUri, uri), (AppConfigKeys.AuthKeysAllowHttp, "true")))));
    }

    [Fact]
    public void A_keys_address_in_http_stops_the_start_without_the_local_setting()
    {
        var error = Assert.Throws<AuthSettingsException>(() =>
            AuthSettings.Load(Config(Enforce((AppConfigKeys.AuthKeysUri, "http://keycloak.test/keys")))));

        Assert.Contains(AppConfigKeys.AuthKeysAllowHttp, error.Message, StringComparison.Ordinal);
    }

    [Fact]
    public void A_keys_address_in_http_is_accepted_when_the_local_setting_says_true()
    {
        var settings = AuthSettings.Load(Config(Enforce(
            (AppConfigKeys.AuthKeysUri, "http://keycloak.test/keys"),
            (AppConfigKeys.AuthKeysAllowHttp, "true"))));

        Assert.True(settings.KeysAllowHttp);
    }

    [Theory]
    [InlineData("yes")]
    [InlineData("1")]
    public void The_http_setting_is_true_or_false_and_nothing_else(string value)
    {
        Assert.Throws<AuthSettingsException>(() =>
            AuthSettings.Load(Config(Enforce((AppConfigKeys.AuthKeysAllowHttp, value)))));
    }

    [Fact]
    public void Disabled_needs_no_other_value()
    {
        var settings = AuthSettings.Load(Config((AppConfigKeys.AuthMode, "Disabled")));

        Assert.Equal(AuthMode.Disabled, settings.Mode);
    }

    [Fact]
    public async Task The_API_does_not_start_on_a_missing_mode()
    {
        await using var api = new ApiFactory
        {
            Settings = new Dictionary<string, string?> { [AppConfigKeys.AuthMode] = null },
        };

        Assert.ThrowsAny<Exception>(() => api.CreateAnonymousClient());
        await Task.CompletedTask;
    }

    [Fact]
    public async Task The_API_does_not_start_on_keys_in_http_without_the_local_setting()
    {
        await using var api = new ApiFactory
        {
            Settings = new Dictionary<string, string?> { [AppConfigKeys.AuthKeysUri] = "http://issuer.test/keys" },
        };

        Assert.ThrowsAny<Exception>(() => api.CreateAnonymousClient());
        await Task.CompletedTask;
    }
}
