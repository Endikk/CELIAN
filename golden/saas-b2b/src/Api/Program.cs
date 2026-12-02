// Example API of the SaaS B2B golden repo (spec 001, contracts/http-api.md).
// Errors leave as problem details, without stack trace nor database message:
// the image runs in the Production environment, where ASP.NET Core shows no
// exception detail (research RS-03). Every route asks for a valid token but the
// two health routes (ADR-019).
using Api;
using Api.Auth;
using Api.Health;
using Api.Notes;

var builder = WebApplication.CreateBuilder(args);
// The handler of JwtBearer logs the text of its validation errors, which can hold
// pieces of a token: the API writes its own, shorter line (ADR-019, condition 9).
builder.Logging.AddFilter(AuthServices.HandlerLogCategory, LogLevel.None);
builder.Services.AddProblemDetails();
builder.Services.AddExampleAuthentication();
builder.Services.AddExampleApi();

var app = builder.Build();
app.UseExceptionHandler();
app.UseStatusCodePages();
app.UseExampleAuthentication();
app.MapHealthEndpoints();
app.MapNotesEndpoints();
app.Run();

/// <summary>Entry point, public for the tests (WebApplicationFactory).</summary>
public partial class Program;
