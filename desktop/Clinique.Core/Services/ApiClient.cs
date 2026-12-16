namespace Clinique.Core.Services;

public sealed class ApiClient(HttpClient http) : IApiClient
{
    public async Task<bool> IsAvailableAsync(CancellationToken cancellationToken = default)
    {
        try
        {
            using var response = await http.GetAsync("api/v1/health", cancellationToken);
            return response.IsSuccessStatusCode;
        }
        catch (HttpRequestException)
        {
            return false;
        }
        catch (TaskCanceledException) when (!cancellationToken.IsCancellationRequested)
        {
            // Délai d'attente dépassé, et non une annulation demandée par l'appelant.
            return false;
        }
    }
}
