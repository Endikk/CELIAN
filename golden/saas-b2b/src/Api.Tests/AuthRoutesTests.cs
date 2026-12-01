using System.Net;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Authorization.Infrastructure;
using Microsoft.AspNetCore.Routing;
using Microsoft.Extensions.DependencyInjection;
using static Api.Tests.Http;

namespace Api.Tests;

/// <summary>AU15 (ADR-019, condition 5): the API is closed by default, and only the two health routes are open.</summary>
public sealed class AuthRoutesTests
{
    private static readonly string[] PublicRoutes = ["/api/healthz", "/api/readyz"];

    [Fact]
    public async Task Only_the_two_health_routes_allow_anonymous_calls()
    {
        await using var api = new ApiFactory();
        _ = api.CreateAnonymousClient();
        var routes = api.Services.GetRequiredService<EndpointDataSource>().Endpoints.OfType<RouteEndpoint>().ToList();

        var open = routes
            .Where(e => e.Metadata.GetMetadata<IAllowAnonymous>() is not null)
            .Select(e => e.RoutePattern.RawText)
            .Order(StringComparer.Ordinal)
            .ToArray();

        Assert.NotEmpty(routes);
        Assert.Equal(PublicRoutes, open);
    }

    [Fact]
    public async Task The_fallback_policy_requires_an_authenticated_user()
    {
        await using var api = new ApiFactory();
        _ = api.CreateAnonymousClient();
        var provider = api.Services.GetRequiredService<IAuthorizationPolicyProvider>();

        var fallback = await provider.GetFallbackPolicyAsync();

        Assert.NotNull(fallback);
        Assert.Contains(fallback.Requirements, r => r is DenyAnonymousAuthorizationRequirement);
    }

    [Theory]
    [InlineData("GET", "/api/notes")]
    [InlineData("POST", "/api/notes")]
    [InlineData("GET", "/api/notes/3f2b8c1e-5d4a-4e6b-9a7c-1d2e3f4a5b6c")]
    public async Task A_note_route_without_a_token_answers_401_in_problem_details(string method, string path)
    {
        await using var api = new ApiFactory();
        using var client = api.CreateAnonymousClient();
        using var request = new HttpRequestMessage(new HttpMethod(method), path);
        if (method == "POST")
        {
            request.Content = new StringContent("""{"body":"x"}""", System.Text.Encoding.UTF8, "application/json");
        }

        using var response = await client.SendAsync(request, Token);

        Assert.Equal(HttpStatusCode.Unauthorized, response.StatusCode);
        Assert.Equal("application/problem+json", ContentType(response)?.MediaType);
        var problem = await ReadJson(response);
        Assert.Equal(401, problem.GetProperty("status").GetInt32());
        Assert.Empty(api.Store.Inserted);
        Assert.Equal(0, api.Store.FindCalls);
    }

    [Theory]
    [InlineData("/api/healthz")]
    [InlineData("/api/readyz")]
    public async Task A_health_route_answers_without_a_token(string path)
    {
        await using var api = new ApiFactory();
        using var client = api.CreateAnonymousClient();

        using var response = await client.GetAsync(path, Token);

        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
        Assert.Equal(0, api.KeyServer.Calls);
    }
}
