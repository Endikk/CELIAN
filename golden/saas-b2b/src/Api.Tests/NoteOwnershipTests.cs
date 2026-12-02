using System.Net;
using Api.Notes;
using static Api.Tests.Http;

namespace Api.Tests;

/// <summary>AU16 (ADR-019, condition 6): a note belongs to the subject of the token, by the database and by the cache.</summary>
public sealed class NoteOwnershipTests
{
    private const string Alice = "aaaaaaaa-0000-4000-8000-000000000001";

    private const string Bob = "bbbbbbbb-0000-4000-8000-000000000002";

    private static readonly Note AliceNote = new(
        Guid.Parse("3f2b8c1e-5d4a-4e6b-9a7c-1d2e3f4a5b6c"),
        "Alice's note",
        new DateTimeOffset(2026, 11, 20, 8, 0, 0, TimeSpan.Zero));

    [Fact]
    public async Task A_created_note_belongs_to_the_subject_of_the_token()
    {
        await using var api = new ApiFactory();
        using var client = api.CreateClientFor(Alice);

        using var response = await PostJson(client, "/api/notes", """{"body": "mine"}""");

        Assert.Equal(HttpStatusCode.Created, response.StatusCode);
        Assert.Equal([Alice], api.Store.InsertedOwners);
    }

    [Fact]
    public async Task Another_subject_gets_404_for_a_note_in_the_database()
    {
        await using var api = new ApiFactory();
        api.Store.Add(AliceNote, Alice);
        using var bob = api.CreateClientFor(Bob);

        using var response = await bob.GetAsync($"/api/notes/{AliceNote.Id}", Token);

        Assert.Equal(HttpStatusCode.NotFound, response.StatusCode);
        Assert.Empty(api.Cache.Sets);
    }

    [Fact]
    public async Task Another_subject_gets_404_for_a_note_that_is_in_the_cache()
    {
        await using var api = new ApiFactory();
        api.Store.Add(AliceNote, Alice);
        using var alice = api.CreateClientFor(Alice);
        using var bob = api.CreateClientFor(Bob);
        using var warm = await alice.GetAsync($"/api/notes/{AliceNote.Id}", Token);
        Assert.Single(api.Cache.Sets);

        using var response = await bob.GetAsync($"/api/notes/{AliceNote.Id}", Token);
        using var again = await alice.GetAsync($"/api/notes/{AliceNote.Id}", Token);

        Assert.Equal(HttpStatusCode.NotFound, response.StatusCode);
        Assert.Equal(HttpStatusCode.OK, again.StatusCode);
        Assert.Equal("cache", (await ReadJson(again)).GetProperty("servedFrom").GetString());
    }

    [Fact]
    public async Task The_cache_key_holds_the_subject()
    {
        await using var api = new ApiFactory();
        api.Store.Add(AliceNote, Alice);
        using var alice = api.CreateClientFor(Alice);

        using var response = await alice.GetAsync($"/api/notes/{AliceNote.Id}", Token);

        var key = Assert.Single(api.Cache.Sets).Key;
        Assert.Contains(Alice, key, StringComparison.Ordinal);
        Assert.Contains(AliceNote.Id.ToString("D"), key, StringComparison.Ordinal);
    }

    [Fact]
    public async Task The_cache_key_cannot_be_forged_by_a_subject_that_holds_a_separator()
    {
        var forged = new Note(Guid.Parse("4f2b8c1e-5d4a-4e6b-9a7c-1d2e3f4a5b6c"), "forged", AliceNote.CreatedAt);
        await using var api = new ApiFactory();
        api.Store.Add(AliceNote, Alice);
        using var alice = api.CreateClientFor(Alice);
        using var warm = await alice.GetAsync($"/api/notes/{AliceNote.Id}", Token);
        api.Store.Add(forged, "x");
        using var attacker = api.CreateClientFor($"{Alice}:{AliceNote.Id}");

        using var response = await attacker.GetAsync($"/api/notes/{AliceNote.Id}", Token);

        Assert.Equal(HttpStatusCode.NotFound, response.StatusCode);
    }

    [Fact]
    public async Task The_list_shows_the_notes_of_the_subject_only()
    {
        await using var api = new ApiFactory();
        api.Store.Add(AliceNote, Alice);
        api.Store.Add(new Note(Guid.NewGuid(), "Bob's note", AliceNote.CreatedAt), Bob);
        using var bob = api.CreateClientFor(Bob);

        using var response = await bob.GetAsync("/api/notes", Token);

        var items = (await ReadJson(response)).GetProperty("items").EnumerateArray().ToArray();
        Assert.Equal(["Bob's note"], items.Select(i => i.GetProperty("body").GetString()));
        Assert.Equal([Bob], api.Store.ListedOwners);
    }
}
