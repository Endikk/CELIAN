using System.Text.Json;
using Microsoft.IdentityModel.Tokens;

namespace Api.Auth;

/// <summary>
/// The kid in the header of the token of an Authorization header, read without
/// verifying anything. It only tells the key provider which key to have in memory;
/// the token itself is validated afterwards, so a forged kid costs at most one read
/// per MinRefreshInterval.
/// </summary>
public static class BearerKid
{
    private const string Scheme = "Bearer ";

    private const int MaxHeaderChars = 2048;

    /// <summary>The kid, or null when the header is not a bearer token with a readable JWT header.</summary>
    public static string? From(string? authorization)
    {
        if (authorization is null || !authorization.StartsWith(Scheme, StringComparison.OrdinalIgnoreCase))
        {
            return null;
        }

        var token = authorization.AsSpan(Scheme.Length).Trim();
        var end = token.IndexOf('.');
        if (end <= 0 || end > MaxHeaderChars)
        {
            return null;
        }

        try
        {
            var json = Base64UrlEncoder.DecodeBytes(token[..end].ToString());
            using var header = JsonDocument.Parse(json);
            return header.RootElement.ValueKind == JsonValueKind.Object
                && header.RootElement.TryGetProperty("kid", out var kid)
                && kid.ValueKind == JsonValueKind.String
                    ? kid.GetString()
                    : null;
        }
        catch (Exception error) when (error is FormatException or JsonException or ArgumentException)
        {
            return null;
        }
    }
}
