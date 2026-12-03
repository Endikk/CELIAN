using System.Security.Claims;

namespace Api.Auth;

/// <summary>The subject of the token, the owner of the notes (ADR-019, condition 6).</summary>
public static class CurrentSubject
{
    public const string ClaimType = "sub";

    /// <summary>The sub claim. The authorization policy lets no call through without one, so a missing claim is a bug.</summary>
    public static string Of(ClaimsPrincipal user) =>
        user.FindFirst(ClaimType)?.Value is { Length: > 0 } subject
            ? subject
            : throw new InvalidOperationException("The authenticated user has no sub claim.");
}
