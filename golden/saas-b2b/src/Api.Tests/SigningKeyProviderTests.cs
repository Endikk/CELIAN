using Api.Auth;
using Microsoft.Extensions.Logging.Abstractions;
using static Api.Tests.Http;

namespace Api.Tests;

/// <summary>
/// AU19 (ADR-019, condition 8, security review of 2026-12-01): the provider reads
/// the keys with an asynchronous call, one read at a time, and the lookup of a key
/// made inside the validation never waits for the network.
/// </summary>
public sealed class SigningKeyProviderTests : IDisposable
{
    private static readonly TimeSpan Patience = TimeSpan.FromSeconds(10);

    private readonly TestKeys _keys = new();

    private readonly FakeKeyServer _server = new();

    private readonly ManualTimeProvider _time = new();

    public SigningKeyProviderTests()
    {
        _server.Body = _keys.JwksJson();
    }

    public void Dispose() => _keys.Dispose();

    private SigningKeyProvider NewProvider()
    {
        var settings = new AuthSettings(AuthMode.Enforce, TestAuth.Issuer, TestAuth.Audience, new Uri(TestAuth.KeysUri), KeysFormat.Jwks, false);
        return new SigningKeyProvider(settings, new SingleHandlerClientFactory(_server), _time, NullLogger<SigningKeyProvider>.Instance);
    }

    [Fact]
    public async Task The_keys_are_read_by_an_asynchronous_call_then_served_from_memory()
    {
        var provider = NewProvider();

        await provider.EnsureKeysAsync(TestAuth.Kid, Token);
        var held = provider.GetKeys(TestAuth.Kid).ToList();

        Assert.Single(held);
        Assert.Equal(1, _server.Calls);
    }

    [Fact]
    public async Task A_lookup_made_while_the_issuer_is_slow_does_not_wait_for_it()
    {
        var provider = NewProvider();
        _server.Gate = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var read = provider.EnsureKeysAsync(TestAuth.Kid, Token);

        var lookup = Task.Run(() => provider.GetKeys(TestAuth.Kid).ToList());
        var finished = await Task.WhenAny(lookup, Task.Delay(Patience, Token));
        _server.Gate.SetResult();
        await read;

        Assert.Same(lookup, finished);
        Assert.Empty(await lookup);
    }

    [Fact]
    public async Task Callers_that_arrive_together_share_one_read()
    {
        var provider = NewProvider();
        _server.Gate = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);

        var reads = Enumerable.Range(0, 8).Select(_ => provider.EnsureKeysAsync(TestAuth.Kid, Token)).ToList();
        _server.Gate.SetResult();
        await Task.WhenAll(reads);

        Assert.Equal(1, _server.Calls);
        Assert.Single(provider.GetKeys(TestAuth.Kid));
    }

    [Fact]
    public async Task A_caller_that_gives_up_does_not_stop_the_read_the_others_wait_for()
    {
        var provider = NewProvider();
        _server.Gate = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var first = provider.EnsureKeysAsync(TestAuth.Kid, Token);
        using var cancellation = new CancellationTokenSource();
        var impatient = provider.EnsureKeysAsync(TestAuth.Kid, cancellation.Token);

        // The gate stays closed until the impatient caller has been seen giving up. Opening it
        // right after the cancellation raced: SemaphoreSlim removes a cancelled waiter on a
        // later continuation, and a release that came first handed it the semaphore, so the
        // caller finished without an exception (CI run 46767939091).
        await cancellation.CancelAsync();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => impatient);
        Assert.Empty(provider.GetKeys(TestAuth.Kid));

        _server.Gate.SetResult();
        await first;

        Assert.Single(provider.GetKeys(TestAuth.Kid));
        Assert.Equal(1, _server.Calls);
    }

    [Fact]
    public async Task An_unknown_kid_is_not_read_again_before_the_refresh_delay()
    {
        var provider = NewProvider();

        await provider.EnsureKeysAsync("unknown-kid", Token);
        await provider.EnsureKeysAsync("unknown-kid", Token);
        _time.Advance(SigningKeyProvider.MinRefreshInterval + TimeSpan.FromSeconds(1));
        await provider.EnsureKeysAsync("unknown-kid", Token);

        Assert.Empty(provider.GetKeys("unknown-kid"));
        Assert.Equal(2, _server.Calls);
    }

    [Fact]
    public async Task An_empty_kid_makes_no_read()
    {
        var provider = NewProvider();

        await provider.EnsureKeysAsync(null, Token);
        await provider.EnsureKeysAsync("", Token);

        Assert.Equal(0, _server.Calls);
        Assert.Empty(provider.GetKeys(null));
    }

    [Fact]
    public async Task Keys_that_cannot_be_read_leave_no_key_and_are_tried_again_after_the_short_delay()
    {
        var provider = NewProvider();
        _server.Unreachable = true;

        await provider.EnsureKeysAsync(TestAuth.Kid, Token);
        _server.Unreachable = false;
        await provider.EnsureKeysAsync(TestAuth.Kid, Token);
        _time.Advance(SigningKeyProvider.RetryAfterFailure + TimeSpan.FromSeconds(1));
        await provider.EnsureKeysAsync(TestAuth.Kid, Token);

        Assert.Equal(2, _server.Calls);
        Assert.Single(provider.GetKeys(TestAuth.Kid));
    }

    [Fact]
    public async Task A_request_with_garbage_or_no_token_makes_no_read_of_the_keys()
    {
        await using var api = new ApiFactory();
        using var client = api.CreateAnonymousClient();

        using var none = await client.GetAsync("/api/notes", Token);
        client.DefaultRequestHeaders.Authorization = new System.Net.Http.Headers.AuthenticationHeaderValue("Bearer", "not-a-token");
        using var garbage = await client.GetAsync("/api/notes", Token);

        Assert.Equal(System.Net.HttpStatusCode.Unauthorized, none.StatusCode);
        Assert.Equal(System.Net.HttpStatusCode.Unauthorized, garbage.StatusCode);
        Assert.Equal(0, api.KeyServer.Calls);
    }

    private sealed class SingleHandlerClientFactory(HttpMessageHandler handler) : IHttpClientFactory
    {
        public HttpClient CreateClient(string name) => new(handler, disposeHandler: false);
    }
}
