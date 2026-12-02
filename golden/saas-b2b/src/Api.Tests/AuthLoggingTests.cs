using System.Net.Http.Headers;
using static Api.Tests.Http;

namespace Api.Tests;

/// <summary>AU17 (ADR-019, condition 9): no token reaches a log line or an error answer.</summary>
public sealed class AuthLoggingTests
{
    private static string[] Segments(string token) => token.Split('.', StringSplitOptions.RemoveEmptyEntries);

    [Fact]
    public async Task No_token_is_written_to_the_logs_or_the_answers()
    {
        await using var api = new ApiFactory();
        var tokens = new[]
        {
            api.Keys.CreateToken(),
            api.Keys.CreateToken(new TokenOptions { UseOtherKey = true }),
            api.Keys.CreateToken(new TokenOptions { IssuedAgo = TimeSpan.FromHours(2), ExpiresIn = TimeSpan.FromHours(-1) }),
            api.Keys.CreateToken(new TokenOptions { Kid = "unknown-kid" }),
            api.Keys.CreateToken(new TokenOptions { Audience = "another-api" }),
        };
        var bodies = new List<string>();

        foreach (var token in tokens)
        {
            using var client = api.CreateAnonymousClient();
            client.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", token);
            using var response = await client.GetAsync("/api/notes", Token);
            bodies.Add(await response.Content.ReadAsStringAsync(Token));
        }

        var everything = string.Join('\n', api.Logs.Entries.Concat(bodies));
        foreach (var token in tokens)
        {
            Assert.DoesNotContain(token, everything, StringComparison.Ordinal);
            foreach (var segment in Segments(token))
            {
                Assert.DoesNotContain(segment, everything, StringComparison.Ordinal);
            }
        }
    }

    [Fact]
    public async Task A_refused_token_leaves_a_log_line_without_its_content()
    {
        await using var api = new ApiFactory();
        using var client = api.CreateAnonymousClient();
        client.DefaultRequestHeaders.Authorization =
            new AuthenticationHeaderValue("Bearer", api.Keys.CreateToken(new TokenOptions { Audience = "another-api" }));

        using var response = await client.GetAsync("/api/notes", Token);

        Assert.Contains(api.Logs.Entries, e => e.Contains("Token refused", StringComparison.Ordinal));
    }
}
