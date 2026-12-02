using System.Security.Claims;

namespace Api.Auth;

/// <summary>
/// AUTH_MODE Disabled (ADR-019): the lite profile of the local layer has no
/// identity provider. Every call is the fixed subject below and no token is
/// read. The start writes a warning; the front shows a banner.
/// </summary>
public static class DisabledAuthentication
{
    public const string Subject = "lite-profile-fixed-subject";

    internal static ClaimsPrincipal Principal() => new(new ClaimsIdentity(
        [new Claim(CurrentSubject.ClaimType, Subject)],
        authenticationType: "Disabled",
        nameType: CurrentSubject.ClaimType,
        roleType: ClaimTypes.Role));
}

internal sealed class DisabledAuthenticationMiddleware(RequestDelegate next)
{
    public Task InvokeAsync(HttpContext context)
    {
        context.User = DisabledAuthentication.Principal();
        return next(context);
    }
}
