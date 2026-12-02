using Api.Configuration;

namespace Api.Auth;

/// <summary>An authentication setting is missing or invalid. The message names it, never a token.</summary>
public sealed class AuthSettingsException(string message) : Exception(message);

public enum AuthMode
{
    Enforce,
    Disabled,
}

public enum KeysFormat
{
    Jwks,
    X509,
}

/// <summary>
/// How the API checks tokens (ADR-019): a mode, and in Enforce mode the issuer,
/// the audience and where to read the keys, in which format. Read at start; a
/// missing or unknown mode stops the API, so the default is a refusal.
/// </summary>
public sealed record AuthSettings(
    AuthMode Mode,
    string? Issuer,
    string? Audience,
    Uri? KeysUri,
    KeysFormat KeysFormat,
    bool KeysAllowHttp)
{
    public static AuthSettings Load(IConfiguration appConfig)
    {
        var mode = ParseMode(appConfig[AppConfigKeys.AuthMode]);
        if (mode == AuthMode.Disabled)
        {
            return new AuthSettings(mode, null, null, null, KeysFormat.Jwks, false);
        }

        var allowHttp = ParseAllowHttp(appConfig[AppConfigKeys.AuthKeysAllowHttp]);
        var issuer = Required(appConfig, AppConfigKeys.AuthIssuer);
        var audience = Required(appConfig, AppConfigKeys.AuthAudience);
        var keysUri = ParseKeysUri(Required(appConfig, AppConfigKeys.AuthKeysUri), allowHttp);
        var format = ParseFormat(Required(appConfig, AppConfigKeys.AuthKeysFormat));
        return new AuthSettings(mode, issuer, audience, keysUri, format, allowHttp);
    }

    private static AuthMode ParseMode(string? value) => value?.Trim() switch
    {
        "Enforce" => AuthMode.Enforce,
        "Disabled" => AuthMode.Disabled,
        _ => throw new AuthSettingsException($"{AppConfigKeys.AuthMode} in app-config must be Enforce or Disabled."),
    };

    private static string Required(IConfiguration appConfig, string key)
    {
        var value = appConfig[key];
        if (string.IsNullOrWhiteSpace(value))
        {
            throw new AuthSettingsException($"app-config has no value for {key}.");
        }

        return value.Trim();
    }

    private static KeysFormat ParseFormat(string value) => value switch
    {
        "jwks" => KeysFormat.Jwks,
        "x509" => KeysFormat.X509,
        _ => throw new AuthSettingsException($"{AppConfigKeys.AuthKeysFormat} in app-config must be jwks or x509."),
    };

    private static bool ParseAllowHttp(string? value)
    {
        if (string.IsNullOrWhiteSpace(value))
        {
            return false;
        }

        return value.Trim().ToLowerInvariant() switch
        {
            "true" => true,
            "false" => false,
            _ => throw new AuthSettingsException($"{AppConfigKeys.AuthKeysAllowHttp} in app-config must be true or false."),
        };
    }

    private static Uri ParseKeysUri(string value, bool allowHttp)
    {
        if (!Uri.TryCreate(value, UriKind.Absolute, out var uri) || (uri.Scheme != Uri.UriSchemeHttps && uri.Scheme != Uri.UriSchemeHttp))
        {
            throw new AuthSettingsException($"{AppConfigKeys.AuthKeysUri} in app-config must be an absolute http or https address.");
        }

        if (uri.Scheme == Uri.UriSchemeHttp && !allowHttp)
        {
            throw new AuthSettingsException(
                $"{AppConfigKeys.AuthKeysUri} in app-config is an http address: only the local layer admits it, with {AppConfigKeys.AuthKeysAllowHttp} set to true.");
        }

        return uri;
    }
}
