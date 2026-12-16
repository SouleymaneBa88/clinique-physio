namespace Clinique.Core.Services;

public interface IApiClient
{
    Task<bool> IsAvailableAsync(CancellationToken cancellationToken = default);
}
