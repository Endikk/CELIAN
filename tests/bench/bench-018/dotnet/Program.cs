// BENCH-018, option A: the API prototype in ASP.NET Core 10.
// The behaviour of golden/saas-b2b/src/Api, cut down to what the benchmark
// measures, with the same contract as the FastAPI and Django prototypes:
// - GET /api/healthz: the process answers, nothing else is touched;
// - GET /api/readyz: the notes table exists, Postgres answers SELECT 1 and
//   Valkey answers PING, each within 2 s, checked side by side;
// - GET /api/notes and POST /api/notes: behind an RS256 token checked against a
//   test public key (iss, aud, exp, iat and sub required, 30 s of clock skew);
//   a note belongs to the sub of the token.
// Settings come from the environment and the files of the Secrets db-auth and
// cache-auth, as in the golden repo. The schema script runs in the background
// until it succeeds. Per-request logs are off, as in the two other prototypes.
using System.Globalization;
using System.Security.Claims;
using System.Security.Cryptography;
using System.Text.Json;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.AspNetCore.Authorization;
using Microsoft.IdentityModel.Tokens;
using Npgsql;
using NpgsqlTypes;
using StackExchange.Redis;

var builder = WebApplication.CreateBuilder(args);
builder.Logging.AddFilter("Microsoft.AspNetCore", LogLevel.Warning);
builder.Services.AddProblemDetails();

var dataSource = NpgsqlDataSource.Create(new NpgsqlConnectionStringBuilder
{
    Host = Settings.Env("DATABASE_HOST"),
    Port = int.Parse(Settings.Env("DATABASE_PORT"), NumberStyles.None, CultureInfo.InvariantCulture),
    Database = Settings.Env("DATABASE_NAME"),
    Username = Settings.SecretFile("/run/secrets/db-auth/username"),
    Password = Settings.SecretFile("/run/secrets/db-auth/password"),
    SslMode = SslMode.Disable,
    Timeout = 2,
    ApplicationName = "bench-018-dotnet",
});
builder.Services.AddSingleton(dataSource);

var cacheOptions = new ConfigurationOptions
{
    Password = Settings.SecretFile("/run/secrets/cache-auth/password"),
    ClientName = "bench-018-dotnet",
    AbortOnConnectFail = false,
    BacklogPolicy = BacklogPolicy.FailFast,
    ConnectTimeout = 2000,
    AsyncTimeout = 1000,
    SyncTimeout = 1000,
    CommandMap = CommandMap.Create(new HashSet<string> { "CONFIG" }, available: false),
    TieBreaker = "",
    ConfigurationChannel = "",
};
cacheOptions.EndPoints.Add(
    Settings.Env("CACHE_HOST"),
    int.Parse(Settings.Env("CACHE_PORT"), NumberStyles.None, CultureInfo.InvariantCulture));
var cache = await ConnectionMultiplexer.ConnectAsync(cacheOptions);
builder.Services.AddSingleton<IConnectionMultiplexer>(cache);

builder.Services.AddSingleton<SchemaState>();
builder.Services.AddHostedService<SchemaInitializer>();

var signingKey = RSA.Create();
signingKey.ImportFromPem(File.ReadAllText(Settings.Env("AUTH_PUBLIC_KEY_FILE")));
builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme).AddJwtBearer(options =>
{
    options.MapInboundClaims = false;
    options.SaveToken = false;
    options.TokenValidationParameters = new TokenValidationParameters
    {
        ValidateIssuer = true,
        ValidIssuer = Settings.Env("AUTH_ISSUER"),
        ValidateAudience = true,
        ValidAudience = Settings.Env("AUTH_AUDIENCE"),
        ValidateLifetime = true,
        RequireExpirationTime = true,
        RequireSignedTokens = true,
        ValidateIssuerSigningKey = true,
        IssuerSigningKey = new RsaSecurityKey(signingKey),
        ValidAlgorithms = [SecurityAlgorithms.RsaSha256],
        ClockSkew = Settings.ClockSkew,
    };
    options.Events = new JwtBearerEvents
    {
        OnTokenValidated = context =>
        {
            var subject = context.Principal?.FindFirst("sub")?.Value;
            var issuedAt = context.Principal?.FindFirst("iat")?.Value;
            if (string.IsNullOrWhiteSpace(subject) || !long.TryParse(issuedAt, NumberStyles.None, CultureInfo.InvariantCulture, out _))
            {
                context.Fail("sub and iat are required");
            }

            return Task.CompletedTask;
        },
        OnChallenge = context =>
        {
            context.HandleResponse();
            context.Response.Headers.WWWAuthenticate = JwtBearerDefaults.AuthenticationScheme;
            return Results.Problem(detail: "A valid access token is required.", statusCode: StatusCodes.Status401Unauthorized)
                .ExecuteAsync(context.HttpContext);
        },
    };
});
builder.Services.AddAuthorizationBuilder()
    .SetFallbackPolicy(new AuthorizationPolicyBuilder().RequireAuthenticatedUser().Build());

var app = builder.Build();
app.UseExceptionHandler();
app.UseStatusCodePages();
app.UseAuthentication();
app.UseAuthorization();

app.MapGet("/api/healthz", () => TypedResults.Ok(new HealthResponse("ok"))).AllowAnonymous();

app.MapGet("/api/readyz", async (NpgsqlDataSource db, IConnectionMultiplexer redis, SchemaState schema, CancellationToken cancellationToken) =>
{
    var checks = await Task.WhenAll(
        Settings.CheckAsync(async token =>
        {
            if (!schema.IsReady)
            {
                return false;
            }

            await using var command = db.CreateCommand("SELECT 1");
            return await command.ExecuteScalarAsync(token) is 1;
        }, cancellationToken),
        Settings.CheckAsync(async _ =>
        {
            await redis.GetDatabase().PingAsync();
            return true;
        }, cancellationToken));
    var body = new ReadinessResponse(checks[0] && checks[1] ? "ready" : "unavailable", checks[0] ? "ok" : "error", checks[1] ? "ok" : "error");
    return checks[0] && checks[1] ? Results.Ok(body) : Results.Json(body, statusCode: StatusCodes.Status503ServiceUnavailable);
}).AllowAnonymous();

app.MapGet("/api/notes", async (HttpRequest request, ClaimsPrincipal user, NpgsqlDataSource db, CancellationToken cancellationToken) =>
{
    var values = request.Query["limit"];
    var limit = Notes.DefaultLimit;
    if (values.Count > 1 || (values.Count == 1 && !Notes.TryParseLimit(values[0], out limit)))
    {
        return Results.ValidationProblem(new Dictionary<string, string[]> { ["limit"] = ["Must be an integer from 1 to 50."] });
    }

    await using var command = db.CreateCommand(
        "SELECT id, body, created_at FROM notes WHERE owner = $1 ORDER BY created_at DESC, id DESC LIMIT $2");
    command.Parameters.Add(new NpgsqlParameter<string> { TypedValue = Notes.Owner(user), NpgsqlDbType = NpgsqlDbType.Text });
    command.Parameters.Add(new NpgsqlParameter<int> { TypedValue = limit });
    await using var reader = await command.ExecuteReaderAsync(cancellationToken);
    var items = new List<NoteResponse>(limit);
    while (await reader.ReadAsync(cancellationToken))
    {
        items.Add(new NoteResponse(reader.GetGuid(0), reader.GetString(1), reader.GetFieldValue<DateTimeOffset>(2)));
    }

    return Results.Ok(new NoteListResponse(items));
});

app.MapPost("/api/notes", async (HttpRequest request, ClaimsPrincipal user, NpgsqlDataSource db, CancellationToken cancellationToken) =>
{
    if (!request.HasJsonContentType())
    {
        return Results.Problem(detail: "Send the note as application/json.", statusCode: StatusCodes.Status415UnsupportedMediaType);
    }

    var json = await Notes.ReadBoundedAsync(request, cancellationToken);
    if (json is null)
    {
        return Results.Problem(detail: $"The request body is limited to {Notes.MaxRequestBytes} bytes.", statusCode: StatusCodes.Status413PayloadTooLarge);
    }

    var error = Notes.ParseBody(json.Value, out var body);
    if (error is not null)
    {
        return Results.ValidationProblem(new Dictionary<string, string[]> { ["body"] = [error] });
    }

    var id = Guid.NewGuid();
    await using var command = db.CreateCommand("INSERT INTO notes (id, owner, body) VALUES ($1, $2, $3) RETURNING created_at");
    command.Parameters.Add(new NpgsqlParameter<Guid> { TypedValue = id });
    command.Parameters.Add(new NpgsqlParameter<string> { TypedValue = Notes.Owner(user), NpgsqlDbType = NpgsqlDbType.Text });
    command.Parameters.Add(new NpgsqlParameter<string> { TypedValue = body!, NpgsqlDbType = NpgsqlDbType.Text });
    var createdAt = (DateTime)(await command.ExecuteScalarAsync(cancellationToken))!;
    return Results.Created($"/api/notes/{id:D}", new NoteResponse(id, body!, new DateTimeOffset(createdAt, TimeSpan.Zero)));
});

app.Run();

public sealed record HealthResponse(string Status);

public sealed record ReadinessResponse(string Status, string Database, string Cache);

public sealed record NoteResponse(Guid Id, string Body, DateTimeOffset CreatedAt);

public sealed record NoteListResponse(IReadOnlyList<NoteResponse> Items);

public static class Settings
{
    public static readonly TimeSpan ClockSkew = TimeSpan.FromSeconds(30);

    public static readonly TimeSpan CheckTimeout = TimeSpan.FromSeconds(2);

    public static string Env(string key) =>
        Environment.GetEnvironmentVariable(key) is { Length: > 0 } value
            ? value.Trim()
            : throw new InvalidOperationException($"{key} is not set.");

    public static string SecretFile(string path) => File.ReadAllText(path).TrimEnd('\r', '\n');

    /// <summary>True when the check answers yes within 2 s; any failure is an error, without detail.</summary>
    public static async Task<bool> CheckAsync(Func<CancellationToken, Task<bool>> check, CancellationToken cancellationToken)
    {
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
        deadline.CancelAfter(CheckTimeout);
        try
        {
            return await check(deadline.Token).WaitAsync(deadline.Token);
        }
        catch (Exception) when (!cancellationToken.IsCancellationRequested)
        {
            return false;
        }
    }
}

public static class Notes
{
    public const int DefaultLimit = 20;

    public const int MaxLimit = 50;

    public const int MaxBodyCharacters = 500;

    public const int MaxRequestBytes = 16 * 1024;

    public static string Owner(ClaimsPrincipal user) => user.FindFirst("sub")!.Value;

    public static bool TryParseLimit(string? value, out int limit) =>
        int.TryParse(value, NumberStyles.None, CultureInfo.InvariantCulture, out limit) && limit is >= 1 and <= MaxLimit;

    /// <summary>The request body, or null when it exceeds the limit.</summary>
    public static async Task<ReadOnlyMemory<byte>?> ReadBoundedAsync(HttpRequest request, CancellationToken cancellationToken)
    {
        if (request.ContentLength > MaxRequestBytes)
        {
            return null;
        }

        var buffer = new byte[MaxRequestBytes + 1];
        var total = 0;
        int read;
        while ((read = await request.Body.ReadAsync(buffer.AsMemory(total), cancellationToken)) > 0)
        {
            total += read;
            if (total > MaxRequestBytes)
            {
                return null;
            }
        }

        return buffer.AsMemory(0, total);
    }

    /// <summary>Reads {"body": "..."}, the only accepted shape; null when valid, else the error.</summary>
    public static string? ParseBody(ReadOnlyMemory<byte> json, out string? body)
    {
        body = null;
        JsonDocument document;
        try
        {
            document = JsonDocument.Parse(json, new JsonDocumentOptions { MaxDepth = 8 });
        }
        catch (JsonException)
        {
            return "Send a JSON object with a 'body' field.";
        }

        using (document)
        {
            var root = document.RootElement;
            if (root.ValueKind != JsonValueKind.Object || root.EnumerateObject().Count() != 1
                || !root.TryGetProperty("body", out var value) || value.ValueKind != JsonValueKind.String)
            {
                return "Send a JSON object whose only field is 'body', a string.";
            }

            var text = value.GetString()!.Trim();
            var characters = text.EnumerateRunes().Count();
            if (characters is 0 or > MaxBodyCharacters || text.Contains('\0', StringComparison.Ordinal))
            {
                return "Must hold 1 to 500 characters once trimmed, without the NUL character.";
            }

            body = text;
            return null;
        }
    }
}

/// <summary>Whether the schema script has run since the process started.</summary>
public sealed class SchemaState
{
    private volatile bool _isReady;

    public bool IsReady => _isReady;

    public void MarkReady() => _isReady = true;
}

/// <summary>Runs the idempotent schema script at start, under an advisory lock, until it succeeds.</summary>
public sealed class SchemaInitializer(NpgsqlDataSource db, SchemaState state, ILogger<SchemaInitializer> logger) : BackgroundService
{
    private const long AdvisoryLockKey = 0x5aa5_b2b0_0001;

    private static readonly string[] Statements =
    [
        "CREATE TABLE IF NOT EXISTS notes (id uuid PRIMARY KEY, owner text NOT NULL, body text NOT NULL, created_at timestamptz NOT NULL DEFAULT now())",
        "CREATE INDEX IF NOT EXISTS notes_owner_created_at_idx ON notes (owner, created_at DESC, id DESC)",
    ];

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        var delay = TimeSpan.FromSeconds(1);
        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await using var connection = await db.OpenConnectionAsync(stoppingToken);
                await using var transaction = await connection.BeginTransactionAsync(stoppingToken);
                await using (var lockCommand = new NpgsqlCommand("SELECT pg_advisory_xact_lock($1)", connection, transaction))
                {
                    lockCommand.Parameters.Add(new NpgsqlParameter<long> { TypedValue = AdvisoryLockKey });
                    await lockCommand.ExecuteNonQueryAsync(stoppingToken);
                }

                foreach (var statement in Statements)
                {
                    await using var command = new NpgsqlCommand(statement, connection, transaction);
                    await command.ExecuteNonQueryAsync(stoppingToken);
                }

                await transaction.CommitAsync(stoppingToken);
                state.MarkReady();
                logger.LogInformation("Schema of the notes table is ready.");
                return;
            }
            catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
            {
                return;
            }
            catch (Exception error)
            {
                logger.LogWarning("Schema script failed ({Reason}); next attempt in {Delay}.", error.GetType().Name, delay);
            }

            await Task.Delay(delay, stoppingToken).ConfigureAwait(ConfigureAwaitOptions.SuppressThrowing);
            delay = TimeSpan.FromTicks(Math.Min(delay.Ticks * 2, TimeSpan.FromSeconds(30).Ticks));
        }
    }
}
