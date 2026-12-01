using System.Net;
using System.Net.Http.Headers;
using Microsoft.IdentityModel.Tokens;
using static Api.Tests.Http;

namespace Api.Tests;

/// <summary>
/// AU10 to AU13 (ADR-019, conditions 4 and 8): the API verifies every token by
/// the contract of ADR-013, with keys served as a key set or as certificates.
/// </summary>
public sealed class AuthTokenTests
{
    private static async Task<HttpResponseMessage> GetNotesAsync(ApiFactory api, string? token)
    {
        using var client = api.CreateAnonymousClient();
        using var request = new HttpRequestMessage(HttpMethod.Get, "/api/notes");
        if (token is not null)
        {
            request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", token);
        }

        return await client.SendAsync(request, Token);
    }

    [Theory]
    [InlineData("jwks")]
    [InlineData("x509")]
    public async Task A_valid_token_signed_by_a_published_key_is_accepted(string format)
    {
        await using var api = new ApiFactory { KeysFormat = format };

        using var response = await GetNotesAsync(api, api.Keys.CreateToken());

        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
        Assert.Equal([new Uri(TestAuth.KeysUri)], api.KeyServer.Requested);
    }

    [Fact]
    public async Task An_audience_list_that_holds_the_expected_value_is_accepted()
    {
        await using var api = new ApiFactory();

        using var response = await GetNotesAsync(api, api.Keys.CreateToken(new TokenOptions { Audience = null, Audiences = ["account", TestAuth.Audience] }));

        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
    }

    public static TheoryData<string, TokenOptions> BadTokens() => new()
    {
        { "HS256", new TokenOptions { Algorithm = SecurityAlgorithms.HmacSha256 } },
        { "RS384", new TokenOptions { Algorithm = SecurityAlgorithms.RsaSha384 } },
        { "RS512", new TokenOptions { Algorithm = SecurityAlgorithms.RsaSha512 } },
        { "a neighbour issuer", new TokenOptions { Issuer = TestAuth.Issuer + "2" } },
        { "an issuer prefix", new TokenOptions { Issuer = "https://issuer.test/realms" } },
        { "no audience", new TokenOptions { Audience = null } },
        { "a foreign audience", new TokenOptions { Audience = "another-api" } },
        { "an expired token", new TokenOptions { IssuedAgo = TimeSpan.FromHours(2), ExpiresIn = TimeSpan.FromHours(-1) } },
        { "an iat in the future", new TokenOptions { IssuedAgo = TimeSpan.FromHours(-1) } },
        { "an unknown kid", new TokenOptions { Kid = "unknown-kid" } },
        { "an empty subject", new TokenOptions { Subject = "" } },
        { "no subject", new TokenOptions { Subject = null } },
        { "a signature by another key under a known kid", new TokenOptions { UseOtherKey = true } },
    };

    [Theory]
    [MemberData(nameof(BadTokens))]
    public async Task A_token_that_breaks_the_contract_is_refused_without_detail(string reason, TokenOptions options)
    {
        await using var api = new ApiFactory();

        using var response = await GetNotesAsync(api, api.Keys.CreateToken(options));

        Assert.True(response.StatusCode == HttpStatusCode.Unauthorized, $"{reason}: expected 401, got {(int)response.StatusCode}");
        await AssertNoDetail(response);
    }

    [Fact]
    public async Task A_token_with_the_none_algorithm_is_refused()
    {
        await using var api = new ApiFactory();

        using var response = await GetNotesAsync(api, api.Keys.CreateUnsignedToken());

        Assert.Equal(HttpStatusCode.Unauthorized, response.StatusCode);
        await AssertNoDetail(response);
    }

    [Fact]
    public async Task A_request_without_a_token_or_with_garbage_is_refused()
    {
        await using var api = new ApiFactory();

        using var none = await GetNotesAsync(api, null);
        using var garbage = await GetNotesAsync(api, "not-a-token");

        Assert.Equal(HttpStatusCode.Unauthorized, none.StatusCode);
        Assert.Equal(HttpStatusCode.Unauthorized, garbage.StatusCode);
        await AssertNoDetail(none);
        await AssertNoDetail(garbage);
    }

    [Fact]
    public async Task An_unknown_kid_does_not_make_the_API_read_the_keys_again_and_again()
    {
        await using var api = new ApiFactory();
        var bad = api.Keys.CreateToken(new TokenOptions { Kid = "unknown-kid" });

        for (var i = 0; i < 5; i++)
        {
            using var response = await GetNotesAsync(api, bad);
            Assert.Equal(HttpStatusCode.Unauthorized, response.StatusCode);
        }

        Assert.Equal(1, api.KeyServer.Calls);
    }

    [Fact]
    public async Task A_key_published_later_is_found_once_the_refresh_delay_has_passed()
    {
        await using var api = new ApiFactory();
        using var first = await GetNotesAsync(api, api.Keys.CreateToken());
        api.KeyServer.Body = api.Keys.JwksJson("rotated-kid");
        var rotated = api.Keys.CreateToken(new TokenOptions { Kid = "rotated-kid" });

        using var tooSoon = await GetNotesAsync(api, rotated);
        api.Time.Advance(TimeSpan.FromMinutes(2));
        using var later = await GetNotesAsync(api, rotated);

        Assert.Equal(HttpStatusCode.OK, first.StatusCode);
        Assert.Equal(HttpStatusCode.Unauthorized, tooSoon.StatusCode);
        Assert.Equal(HttpStatusCode.OK, later.StatusCode);
        Assert.Equal(2, api.KeyServer.Calls);
    }

    [Fact]
    public async Task Keys_that_cannot_be_read_give_401_without_detail()
    {
        await using var api = new ApiFactory();
        api.KeyServer.Unreachable = true;

        using var response = await GetNotesAsync(api, api.Keys.CreateToken());

        Assert.Equal(HttpStatusCode.Unauthorized, response.StatusCode);
        await AssertNoDetail(response);
    }

    [Fact]
    public async Task Keys_younger_than_twice_the_maximum_age_are_kept_when_the_issuer_cannot_be_read()
    {
        await using var api = new ApiFactory();
        using var first = await GetNotesAsync(api, api.Keys.CreateToken());
        api.KeyServer.Unreachable = true;
        api.Time.Advance(TimeSpan.FromMinutes(90));

        using var later = await GetNotesAsync(api, api.Keys.CreateToken());

        Assert.Equal(HttpStatusCode.OK, first.StatusCode);
        Assert.Equal(HttpStatusCode.OK, later.StatusCode);
    }

    [Fact]
    public async Task Keys_older_than_twice_the_maximum_age_are_dropped_when_the_issuer_cannot_be_read()
    {
        await using var api = new ApiFactory();
        using var first = await GetNotesAsync(api, api.Keys.CreateToken());
        api.KeyServer.Unreachable = true;
        api.Time.Advance(TimeSpan.FromMinutes(121));

        using var later = await GetNotesAsync(api, api.Keys.CreateToken());

        Assert.Equal(HttpStatusCode.OK, first.StatusCode);
        Assert.Equal(HttpStatusCode.Unauthorized, later.StatusCode);
        await AssertNoDetail(later);
    }

    [Fact]
    public async Task A_key_answer_that_is_not_a_key_set_gives_401()
    {
        await using var api = new ApiFactory();
        _ = api.CreateAnonymousClient();
        api.KeyServer.Body = "<html>not keys</html>";

        using var response = await GetNotesAsync(api, api.Keys.CreateToken());

        Assert.Equal(HttpStatusCode.Unauthorized, response.StatusCode);
    }

    private static async Task AssertNoDetail(HttpResponseMessage response)
    {
        Assert.Equal("application/problem+json", ContentType(response)?.MediaType);
        Assert.Equal(["Bearer"], response.Headers.WwwAuthenticate.Select(h => h.ToString()));
        var body = await response.Content.ReadAsStringAsync(Token);
        Assert.DoesNotContain("IDX", body, StringComparison.Ordinal);
        Assert.DoesNotContain("error_description", body, StringComparison.Ordinal);
        Assert.DoesNotContain("Exception", body, StringComparison.Ordinal);
    }
}
