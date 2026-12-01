using System.Globalization;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.AspNetCore.Authorization;
using Microsoft.Extensions.Options;
using Microsoft.IdentityModel.Tokens;

namespace Api.Auth;

public static class AuthServices
{
    /// <summary>Largest gap accepted between the clock of the issuer and the API, for exp and iat.</summary>
    public static readonly TimeSpan ClockSkew = TimeSpan.FromSeconds(30);

    /// <summary>Category of the handler of JwtBearer, silenced: its log lines carry the text of validation errors.</summary>
    public const string HandlerLogCategory = "Microsoft.AspNetCore.Authentication.JwtBearer.JwtBearerHandler";

    /// <summary>
    /// JwtBearer with the contract of ADR-013, and a fallback policy that asks for
    /// an authenticated user: a route added later is closed unless it says otherwise.
    /// </summary>
    public static IServiceCollection AddExampleAuthentication(this IServiceCollection services)
    {
        services.AddSingleton(provider => AuthSettings.Load(provider.GetRequiredService<IConfiguration>()));
        services.AddHttpClient(SigningKeyProvider.HttpClientName)
            .ConfigurePrimaryHttpMessageHandler(() => new SocketsHttpHandler { AllowAutoRedirect = false });
        services.AddSingleton<SigningKeyProvider>();
        services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme).AddJwtBearer();
        services.AddSingleton<IConfigureOptions<JwtBearerOptions>, ConfigureJwtBearer>();
        services.AddAuthorizationBuilder()
            .SetFallbackPolicy(new AuthorizationPolicyBuilder().RequireAuthenticatedUser().Build());
        return services;
    }

    /// <summary>Checks the settings (an invalid one stops the start), then puts authentication and authorization in the pipeline.</summary>
    public static WebApplication UseExampleAuthentication(this WebApplication app)
    {
        var settings = app.Services.GetRequiredService<AuthSettings>();
        if (settings.Mode == AuthMode.Disabled)
        {
            app.Logger.LogWarning(
                "AUTH_MODE is Disabled: no token is checked and every call is the subject {Subject}. This is for the lite profile of the local layer only.",
                DisabledAuthentication.Subject);
            app.UseMiddleware<DisabledAuthenticationMiddleware>();
        }
        else
        {
            app.UseAuthentication();
        }

        app.UseAuthorization();
        return app;
    }

    private sealed class ConfigureJwtBearer(
        AuthSettings settings,
        SigningKeyProvider keys,
        TimeProvider time,
        ILogger<ConfigureJwtBearer> logger) : IConfigureNamedOptions<JwtBearerOptions>
    {
        public void Configure(JwtBearerOptions options) => Configure(JwtBearerDefaults.AuthenticationScheme, options);

        public void Configure(string? name, JwtBearerOptions options)
        {
            if (name != JwtBearerDefaults.AuthenticationScheme || settings.Mode != AuthMode.Enforce)
            {
                return;
            }

            options.MapInboundClaims = false;
            options.SaveToken = false;
            options.TokenValidationParameters = new TokenValidationParameters
            {
                ValidateIssuer = true,
                ValidIssuer = settings.Issuer,
                ValidateAudience = true,
                ValidAudience = settings.Audience,
                ValidateLifetime = true,
                RequireExpirationTime = true,
                RequireSignedTokens = true,
                ValidateIssuerSigningKey = true,
                ValidAlgorithms = [SecurityAlgorithms.RsaSha256],
                ClockSkew = ClockSkew,
                IssuerSigningKeyResolver = (_, _, kid, _) => keys.GetKeys(kid),
            };
            options.Events = new JwtBearerEvents
            {
                OnMessageReceived = context => ReadKeysAsync(context),
                OnTokenValidated = context => CheckSubjectAndIssuedAt(context),
                OnAuthenticationFailed = context =>
                {
                    logger.LogWarning("Token refused ({Reason}).", context.Exception.GetType().Name);
                    return Task.CompletedTask;
                },
                OnChallenge = context => ChallengeAsync(context),
            };
        }

        /// <summary>
        /// Reads the keys, asynchronously, before the token is validated: the kid of the
        /// token header (not yet trusted, only used to know whether a read is due) tells
        /// whether the key is held. The validation then finds it in memory.
        /// </summary>
        private async Task ReadKeysAsync(MessageReceivedContext context)
        {
            var kid = BearerKid.From(context.Request.Headers.Authorization.ToString());
            try
            {
                await keys.EnsureKeysAsync(kid, context.HttpContext.RequestAborted);
            }
            catch (OperationCanceledException) when (context.HttpContext.RequestAborted.IsCancellationRequested)
            {
                // The caller left: nothing to answer, and the read goes on for the others.
            }
        }

        private Task CheckSubjectAndIssuedAt(TokenValidatedContext context)
        {
            var subject = context.Principal?.FindFirst(CurrentSubject.ClaimType)?.Value;
            var issuedAt = context.Principal?.FindFirst("iat")?.Value;
            if (string.IsNullOrWhiteSpace(subject))
            {
                return Refuse(context, "no sub claim");
            }

            if (!long.TryParse(issuedAt, NumberStyles.None, CultureInfo.InvariantCulture, out var seconds))
            {
                return Refuse(context, "no iat claim");
            }

            if (DateTimeOffset.FromUnixTimeSeconds(seconds) > time.GetUtcNow().Add(ClockSkew))
            {
                return Refuse(context, "iat in the future");
            }

            return Task.CompletedTask;
        }

        private Task Refuse(TokenValidatedContext context, string reason)
        {
            logger.LogWarning("Token refused ({Reason}).", reason);
            context.Fail(reason);
            return Task.CompletedTask;
        }

        /// <summary>401 in problem details and a bare Bearer challenge: no word on why the token was refused.</summary>
        private static Task ChallengeAsync(JwtBearerChallengeContext context)
        {
            context.HandleResponse();
            context.Response.Headers.WWWAuthenticate = JwtBearerDefaults.AuthenticationScheme;
            return Results.Problem(
                detail: "A valid access token is required.",
                statusCode: StatusCodes.Status401Unauthorized).ExecuteAsync(context.HttpContext);
        }
    }
}
