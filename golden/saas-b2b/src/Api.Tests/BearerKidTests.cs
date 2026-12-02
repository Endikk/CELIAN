using Api.Auth;
using Microsoft.IdentityModel.Tokens;

namespace Api.Tests;

/// <summary>AU19: the kid read from an Authorization header, without verifying the token.</summary>
public sealed class BearerKidTests
{
    private static string Header(string json) => Base64UrlEncoder.Encode(json);

    [Fact]
    public void The_kid_of_a_bearer_token_is_read()
    {
        var token = $"{Header("""{"alg":"RS256","kid":"key-7"}""")}.payload.signature";

        Assert.Equal("key-7", BearerKid.From($"Bearer {token}"));
    }

    [Fact]
    public void The_scheme_is_read_without_regard_to_case()
    {
        var token = $"{Header("""{"kid":"key-7"}""")}.p.s";

        Assert.Equal("key-7", BearerKid.From($"bearer {token}"));
    }

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    [InlineData("Basic dXNlcjpwYXNz")]
    [InlineData("Bearer ")]
    [InlineData("Bearer not-a-token")]
    [InlineData("Bearer .payload.signature")]
    [InlineData("Bearer !!!.payload.signature")]
    public void A_header_that_holds_no_readable_token_gives_no_kid(string? authorization)
    {
        Assert.Null(BearerKid.From(authorization));
    }

    [Theory]
    [InlineData("""{"alg":"RS256"}""")]
    [InlineData("""{"kid":42}""")]
    [InlineData("""{"kid":null}""")]
    [InlineData("""["kid"]""")]
    [InlineData("not json")]
    public void A_header_without_a_string_kid_gives_no_kid(string json)
    {
        Assert.Null(BearerKid.From($"Bearer {Header(json)}.p.s"));
    }

    [Fact]
    public void A_very_oversizedheader_is_not_parsed()
    {
        var oversized = Header($$"""{"kid":"{{new string('a', 5000)}}"}""");

        Assert.Null(BearerKid.From($"Bearer {oversized}.p.s"));
    }
}
