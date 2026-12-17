using Clinique.Core.Models;
using Clinique.Core.Services;

namespace Clinique.Tests;

/// <summary>API simulée : les réponses se règlent par propriété.</summary>
internal sealed class FakeApi : IApiClient
{
    public bool Available { get; set; } = true;
    public Tokens Tokens { get; set; } = new("acces", "renouvellement", true, true);
    public string Role { get; set; } = "receptionist";
    public string? FailWith { get; set; }
    public string? SetupFailsWith { get; set; }
    public IReadOnlyList<DeskAppointment> Appointments { get; set; } = [];
    public List<string> Calls { get; } = [];

    public Task<bool> IsAvailableAsync(CancellationToken cancellationToken = default) =>
        Task.FromResult(Available);

    public Task<Tokens> LogInAsync(string email, string password, CancellationToken cancellationToken = default) =>
        Answer($"login {email}", Tokens);

    public Task<Account> GetAccountAsync(CancellationToken cancellationToken = default) =>
        Answer("account", new Account("accueil@example.com", Role));

    public Task<MfaSetup> SetUpMfaAsync(CancellationToken cancellationToken = default) =>
        SetupFailsWith is { } code
            ? Task.FromException<MfaSetup>(new ApiException(code))
            : Answer("setup", new MfaSetup("ABCDEFGHIJ", "otpauth://totp/Clinique?secret=ABCDEFGHIJ"));

    public Task VerifyMfaAsync(string code, CancellationToken cancellationToken = default) =>
        Answer($"verify {code}", true);

    public Task<DeskSchedule> GetScheduleAsync(DateOnly day, CancellationToken cancellationToken = default) =>
        Answer($"schedule {day:yyyy-MM-dd}", new DeskSchedule(day, Appointments));

    public Task LogOutAsync(CancellationToken cancellationToken = default) => Answer("logout", true);

    private Task<T> Answer<T>(string call, T result)
    {
        Calls.Add(call);
        return FailWith is { } code ? Task.FromException<T>(new ApiException(code)) : Task.FromResult(result);
    }
}

internal sealed class FakeTime(DateTimeOffset now) : TimeProvider
{
    public DateTimeOffset Now { get; set; } = now;

    public override DateTimeOffset GetUtcNow() => Now;
}
