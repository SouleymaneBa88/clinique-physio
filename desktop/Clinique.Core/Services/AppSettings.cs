using System.Text.Json;

namespace Clinique.Core.Services;

public sealed record AppSettings(Uri ApiBaseUrl)
{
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
