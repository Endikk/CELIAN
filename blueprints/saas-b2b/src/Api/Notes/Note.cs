namespace Api.Notes;

/// <summary>The only business data of the golden repo (spec 001, data-model, "Note").</summary>
public sealed record Note(Guid Id, string Body, DateTimeOffset CreatedAt);

/// <summary>
/// Where notes are written and read; PostgreSQL in the API, a double in the
/// tests. A note belongs to the subject of the token that created it, and every
/// call names that owner: a note of another owner is not found (ADR-019,
/// condition 6).
/// </summary>
public interface INoteStore
{
    /// <summary>Writes a note whose id the API drew; the database sets created_at.</summary>
    Task<Note> InsertAsync(Guid id, string owner, string body, CancellationToken cancellationToken);

    Task<Note?> FindAsync(Guid id, string owner, CancellationToken cancellationToken);

    /// <summary>The most recent notes of the owner first.</summary>
    Task<IReadOnlyList<Note>> ListRecentAsync(string owner, int limit, CancellationToken cancellationToken);
}
