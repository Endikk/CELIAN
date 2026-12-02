namespace Api.Configuration;

/// <summary>
/// Keys of the ConfigMap app-config, same names on both targets, read as
/// environment variables (contracts/layers.md, "app-config"). The API reads
/// the cache keys from step 19 (ADR-015, condition 17).
/// </summary>
public static class AppConfigKeys
{
    public const string DatabaseHost = "DATABASE_HOST";

    public const string DatabasePort = "DATABASE_PORT";

    public const string DatabaseName = "DATABASE_NAME";

    /// <summary>One of Disable, Allow, Prefer, Require, VerifyCA, VerifyFull (Npgsql SSL Mode).</summary>
    public const string DatabaseSslMode = "DATABASE_SSL_MODE";

    public const string CacheHost = "CACHE_HOST";

    public const string CachePort = "CACHE_PORT";

    /// <summary>One of Disable, VerifyCA, VerifyFull (research RS-11): Disable on the local layer.</summary>
    public const string CacheTlsMode = "CACHE_TLS_MODE";

    /// <summary>Path of the PEM bundle of the CA of the cache, mounted by the target layer; read under VerifyCA and VerifyFull only.</summary>
    public const string CacheTlsCaFile = "CACHE_TLS_CA_FILE";

    /// <summary>Enforce checks every token; Disabled checks none and is for the lite profile of the local layer only (ADR-019). Absent or unknown stops the API.</summary>
    public const string AuthMode = "AUTH_MODE";

    /// <summary>The iss claim that a token must carry, a value of the target (ADR-013).</summary>
    public const string AuthIssuer = "AUTH_ISSUER";

    /// <summary>A value that the aud claim of a token must hold (ADR-013).</summary>
    public const string AuthAudience = "AUTH_AUDIENCE";

    /// <summary>Where the API reads the public keys of the issuer.</summary>
    public const string AuthKeysUri = "AUTH_KEYS_URI";

    /// <summary>jwks (a JSON key set) or x509 (a JSON object of kid to PEM certificate).</summary>
    public const string AuthKeysFormat = "AUTH_KEYS_FORMAT";

    /// <summary>true admits an http:// address of keys. Only the local layer sets it, because the identity provider of the local layer speaks HTTP inside the cluster.</summary>
    public const string AuthKeysAllowHttp = "AUTH_KEYS_ALLOW_HTTP";
}
