using System.Text.Json;

namespace Clinique.Core.Services;

public sealed record AppSettings(Uri ApiBaseUrl)
{
    public static AppSettings Parse(string json)
    {
        var settings = JsonSerializer.Deserialize<AppSettings>(json);
        if (settings?.ApiBaseUrl is not { IsAbsoluteUri: true })
        {
            throw new InvalidOperationException("ApiBaseUrl est absente ou invalide dans appsettings.json.");
        }

        return settings;
    }
}
