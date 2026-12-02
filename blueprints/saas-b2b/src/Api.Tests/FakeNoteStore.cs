using System.Collections.Concurrent;
using Api.Notes;

namespace Api.Tests;

/// <summary>Notes kept in memory with their owner; records every call.</summary>
public sealed class FakeNoteStore : INoteStore
{
    private readonly ConcurrentDictionary<Guid, (Note Note, string Owner)> _notes = new();

    public static readonly DateTimeOffset Now = new(2026, 11, 24, 9, 30, 0, TimeSpan.Zero);

    public List<(Guid Id, string Body)> Inserted { get; } = [];

    public List<string> InsertedOwners { get; } = [];

    public int FindCalls { get; private set; }

    public List<int> ListLimits { get; } = [];

    public List<string> ListedOwners { get; } = [];

    public Exception? Failure { get; set; }

    /// <summary>Seeds a note that belongs to the default subject of the test tokens.</summary>
    public void Add(Note note) => Add(note, TestAuth.DefaultSubject);

    public void Add(Note note, string owner) => _notes[note.Id] = (note, owner);

    public Task<Note> InsertAsync(Guid id, string owner, string body, CancellationToken cancellationToken)
    {
        ThrowIfFailing();
        Inserted.Add((id, body));
        InsertedOwners.Add(owner);
        var note = new Note(id, body, Now);
        _notes[id] = (note, owner);
        return Task.FromResult(note);
    }

    public Task<Note?> FindAsync(Guid id, string owner, CancellationToken cancellationToken)
    {
        ThrowIfFailing();
        FindCalls++;
        var found = _notes.TryGetValue(id, out var entry) && entry.Owner == owner;
        return Task.FromResult(found ? entry.Note : null);
    }

    public Task<IReadOnlyList<Note>> ListRecentAsync(string owner, int limit, CancellationToken cancellationToken)
    {
        ThrowIfFailing();
        ListLimits.Add(limit);
        ListedOwners.Add(owner);
        IReadOnlyList<Note> notes = _notes.Values
            .Where(e => e.Owner == owner)
            .Select(e => e.Note)
            .OrderByDescending(n => n.CreatedAt)
            .ThenByDescending(n => n.Id)
            .Take(limit)
            .ToList();
        return Task.FromResult(notes);
    }

    private void ThrowIfFailing()
    {
        if (Failure is not null)
        {
            throw Failure;
        }
    }
}
