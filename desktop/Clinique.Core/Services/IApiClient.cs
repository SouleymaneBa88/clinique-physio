using Clinique.Core.Models;

namespace Clinique.Core.Services;

/// <summary>Appels à l'API. Chaque méthode lève <see cref="ApiException"/> en cas de refus.</summary>
public interface IApiClient
{
    Task<bool> IsAvailableAsync(CancellationToken cancellationToken = default);

    Task<Tokens> LogInAsync(string email, string password, CancellationToken cancellationToken = default);

    Task<Account> GetAccountAsync(CancellationToken cancellationToken = default);

    Task<MfaSetup> SetUpMfaAsync(CancellationToken cancellationToken = default);

    Task VerifyMfaAsync(string code, CancellationToken cancellationToken = default);

    /// <summary>Rendez-vous d'un jour, pour l'accueil.</summary>
    Task<DeskSchedule> GetScheduleAsync(DateOnly day, CancellationToken cancellationToken = default);

    Task LogOutAsync(CancellationToken cancellationToken = default);
}
