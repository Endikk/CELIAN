using System.Net;
using Api.Auth;
using Api.Configuration;
using static Api.Tests.Http;

namespace Api.Tests;

/// <summary>AU18 (ADR-019, condition 7): the lite profile runs with a fixed subject, a warning at start, and no check.</summary>
public sealed class AuthDisabledModeTests
{
    private static ApiFactory Disabled() => new()
    {
        Settings = new Dictionary<string, string?>
        {
            [AppConfigKeys.AuthMode] = "Disabled",
            [AppConfigKeys.AuthIssuer] = null,
            [AppConfigKeys.AuthAudience] = null,
            [AppConfigKeys.AuthKeysUri] = null,
            [AppConfigKeys.AuthKeysFormat] = null,
        },
    };

    [Fact]
    public async Task Calls_without_a_token_reach_the_notes_with_the_fixed_subject()
    {
        await using var api = Disabled();
        using var client = api.CreateAnonymousClient();

        using var created = await PostJson(client, "/api/notes", """{"body": "lite"}""");
        using var listed = await client.GetAsync("/api/notes", Token);

        Assert.Equal(HttpStatusCode.Created, created.StatusCode);
        Assert.Equal(HttpStatusCode.OK, listed.StatusCode);
        Assert.Equal([DisabledAuthentication.Subject], api.Store.InsertedOwners);
        Assert.Equal([DisabledAuthentication.Subject], api.Store.ListedOwners);
        Assert.Equal(0, api.KeyServer.Calls);
    }

    [Fact]
    public async Task A_token_is_ignored_and_does_not_change_the_subject()
    {
        await using var api = Disabled();
        using var client = api.CreateClientFor("someone-else");

        using var created = await PostJson(client, "/api/notes", """{"body": "lite"}""");

        Assert.Equal(HttpStatusCode.Created, created.StatusCode);
        Assert.Equal([DisabledAuthentication.Subject], api.Store.InsertedOwners);
    }

    [Fact]
    public async Task The_start_writes_a_warning_that_no_token_is_checked()
    {
        await using var api = Disabled();
        _ = api.CreateAnonymousClient();

        Assert.Contains(
            api.Logs.Entries,
            e => e.StartsWith("Warning", StringComparison.Ordinal) && e.Contains("AUTH_MODE is Disabled", StringComparison.Ordinal));
    }

    [Fact]
    public async Task Enforce_writes_no_such_warning()
    {
        await using var api = new ApiFactory();
        _ = api.CreateAnonymousClient();

        Assert.DoesNotContain(api.Logs.Entries, e => e.Contains("AUTH_MODE is Disabled", StringComparison.Ordinal));
    }
}
