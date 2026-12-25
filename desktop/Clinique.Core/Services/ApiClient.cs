using System.Net;
using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Text.Json;
using Clinique.Core.Models;

namespace Clinique.Core.Services;

/// <summary>Les jetons restent en mémoire : l'agente se reconnecte à chaque ouverture (décision 0002).</summary>
public sealed class ApiClient(HttpClient http) : IApiClient
{
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web)
    {
        PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower,
    };

    // Un jeton de rafraîchissement ne sert qu'une fois : un seul renouvellement à la fois.
    private readonly SemaphoreSlim _refreshLock = new(1, 1);
    private Tokens? _tokens;

    /// <summary>GET /health : vrai si l'API répond.</summary>
    public async Task<bool> IsAvailableAsync(CancellationToken cancellationToken = default)
    {
        try
        {
            using var response = await SendOnceAsync(HttpMethod.Get, "health", null, cancellationToken);
            return response.IsSuccessStatusCode;
        }
        catch (ApiException)
        {
            return false;
        }
    }

    /// <summary>POST /auth/login avec client_app « desktop » ; les jetons reçus restent en mémoire.</summary>
    public async Task<Tokens> LogInAsync(
        string email, string password, CancellationToken cancellationToken = default)
    {
        _tokens = null;
        var body = new { email, password, client_app = "desktop" };
        _tokens = await SendAsync<Tokens>(HttpMethod.Post, "auth/login", body, cancellationToken);
        return _tokens;
    }

    /// <summary>GET /auth/me : courriel et rôle du compte connecté.</summary>
    public Task<Account> GetAccountAsync(CancellationToken cancellationToken = default) =>
        SendAsync<Account>(HttpMethod.Get, "auth/me", null, cancellationToken);

    /// <summary>
    /// POST /auth/mfa/setup : secret et adresse otpauth pour le code QR (première connexion).
    /// </summary>
    public Task<MfaSetup> SetUpMfaAsync(CancellationToken cancellationToken = default) =>
        SendAsync<MfaSetup>(HttpMethod.Post, "auth/mfa/setup", null, cancellationToken);

    /// <summary>POST /auth/mfa/verify : le code à 6 chiffres de l'application d'authentification.</summary>
    public async Task VerifyMfaAsync(string code, CancellationToken cancellationToken = default)
    {
        using var response =
            await SendWithRefreshAsync(HttpMethod.Post, "auth/mfa/verify", new { code }, cancellationToken);
    }

    /// <summary>
    /// GET /desk/schedule?date= : les rendez-vous du jour pour l'accueil (api/app/routers/desk.py).
    /// </summary>
    public Task<DeskSchedule> GetScheduleAsync(
        DateOnly day, CancellationToken cancellationToken = default) =>
        SendAsync<DeskSchedule>(
            HttpMethod.Get, $"desk/schedule?date={day:yyyy-MM-dd}", null, cancellationToken);

    /// <summary>
    /// POST /auth/logout : oublie d'abord les jetons, puis révoque la session côté serveur.
    /// </summary>
    public async Task LogOutAsync(CancellationToken cancellationToken = default)
    {
        if (_tokens is not { } tokens)
        {
            return;
        }

        // Oubliés d'abord : même si le serveur ne répond pas, ce poste n'a plus accès.
        _tokens = null;
        var body = new { refresh_token = tokens.RefreshToken };
        using var response = await SendOnceAsync(HttpMethod.Post, "auth/logout", body, cancellationToken);
    }

    /// <summary>Requête authentifiée dont la réponse JSON est lue en T.</summary>
    private async Task<T> SendAsync<T>(
        HttpMethod method, string path, object? body, CancellationToken cancellationToken)
    {
        using var response = await SendWithRefreshAsync(method, path, body, cancellationToken);
        return await ReadAsync<T>(response, cancellationToken);
    }

    /// <summary>
    /// Envoie la requête ; sur un 401, renouvelle les jetons une fois et la rejoue. Un refus devient
    /// ApiException.
    /// </summary>
    private async Task<HttpResponseMessage> SendWithRefreshAsync(
        HttpMethod method, string path, object? body, CancellationToken cancellationToken)
    {
        var used = _tokens;
        var response = await SendOnceAsync(method, path, body, cancellationToken);
        if (response.StatusCode == HttpStatusCode.Unauthorized && used is not null)
        {
            response.Dispose();
            await RefreshAsync(used, cancellationToken);
            response = await SendOnceAsync(method, path, body, cancellationToken);
        }

        if (response.IsSuccessStatusCode)
        {
            return response;
        }

        using (response)
        {
            throw new ApiException(await ReadErrorCodeAsync(response, cancellationToken));
        }
    }

    /// <summary>
    /// POST /auth/refresh, un seul à la fois. Si un autre appel a déjà renouvelé, ne refait rien ; un refus
    /// termine la session.
    /// </summary>
    private async Task RefreshAsync(Tokens used, CancellationToken cancellationToken)
    {
        await _refreshLock.WaitAsync(cancellationToken);
        try
        {
            if (_tokens is null)
            {
                throw new ApiException(ApiException.SessionEnded);
            }

            if (_tokens != used)
            {
                return; // Une autre demande vient de les renouveler.
            }

            var body = new { refresh_token = used.RefreshToken };
            using var response = await SendOnceAsync(HttpMethod.Post, "auth/refresh", body, cancellationToken);
            if (response.StatusCode == HttpStatusCode.Unauthorized)
            {
                _tokens = null;
                throw new ApiException(ApiException.SessionEnded);
            }

            if (!response.IsSuccessStatusCode)
            {
                throw new ApiException(await ReadErrorCodeAsync(response, cancellationToken));
            }

            var renewed = await ReadAsync<Tokens>(response, cancellationToken);
            if (_tokens != used)
            {
                // Déconnexion pendant l'attente : ne pas rouvrir la session.
                throw new ApiException(ApiException.SessionEnded);
            }

            _tokens = renewed;
        }
        finally
        {
            _refreshLock.Release();
        }
    }

    /// <summary>
    /// Un seul envoi, avec le jeton d'accès ; un délai dépassé ou un réseau absent devient ApiException.
    /// </summary>
    private async Task<HttpResponseMessage> SendOnceAsync(
        HttpMethod method, string path, object? body, CancellationToken cancellationToken)
    {
        using var request = new HttpRequestMessage(method, $"api/v1/{path}");
        if (body is not null)
        {
            request.Content = JsonContent.Create(body, options: Json);
        }

        if (_tokens is { } tokens)
        {
            request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", tokens.AccessToken);
        }

        try
        {
            return await http.SendAsync(request, cancellationToken);
        }
        catch (HttpRequestException error)
        {
            throw new ApiException(ApiException.Network, error);
        }
        catch (TaskCanceledException error) when (!cancellationToken.IsCancellationRequested)
        {
            // Délai d'attente dépassé, et non une annulation demandée par l'appelant.
            throw new ApiException(ApiException.Network, error);
        }
    }

    /// <summary>Lit le corps JSON (noms en snake_case) en T.</summary>
    private static async Task<T> ReadAsync<T>(
        HttpResponseMessage response, CancellationToken cancellationToken)
    {
        try
        {
            return await response.Content.ReadFromJsonAsync<T>(Json, cancellationToken)
                ?? throw new ApiException("unknown");
        }
        catch (JsonException error)
        {
            throw new ApiException("unknown", error);
        }
    }

    /// <summary>Code d'erreur stable de l'API (detail.code), ou « unknown ».</summary>
    private static async Task<string> ReadErrorCodeAsync(
        HttpResponseMessage response, CancellationToken cancellationToken)
    {
        try
        {
            using var json = JsonDocument.Parse(
                await response.Content.ReadAsStringAsync(cancellationToken));
            var detail = json.RootElement.GetProperty("detail");
            // Une saisie refusée donne une liste de champs au lieu d'un code.
            return detail.ValueKind == JsonValueKind.Array
                ? "invalid_input"
                : detail.GetProperty("code").GetString() ?? "unknown";
        }
        catch (Exception error) when (error is JsonException or KeyNotFoundException or InvalidOperationException)
        {
            return "unknown";
        }
    }
}
