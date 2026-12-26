using System.Text.Json;

namespace Clinique.Core.Services;

/// <summary>Réglages lus dans appsettings.json, à côté de l'exécutable : l'adresse de l'API.</summary>
public sealed record AppSettings(Uri ApiBaseUrl)
{
    /// <summary>
    /// Lit les réglages ; refuse une adresse absente, relative, ou sans HTTPS (sauf localhost).
    /// </summary>
    public static AppSettings Parse(string json)
    {
        var settings = JsonSerializer.Deserialize<AppSettings>(json);
        if (settings?.ApiBaseUrl is not { IsAbsoluteUri: true } url)
        {
            throw new InvalidOperationException("ApiBaseUrl est absente ou invalide dans appsettings.json.");
        }

        // Sans HTTPS, le mot de passe et les noms des patients circuleraient en clair.
        if (url.Scheme != Uri.UriSchemeHttps && !url.IsLoopback)
        {
            throw new InvalidOperationException("ApiBaseUrl doit commencer par https://.");
        }

        return settings;
    }
}
