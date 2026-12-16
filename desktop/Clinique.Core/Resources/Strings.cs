using System.Resources;

namespace Clinique.Core.Resources;

/// <summary>Textes de l'interface : Strings.resx en français, Strings.en.resx en anglais.</summary>
public static class Strings
{
    private static readonly ResourceManager Manager =
        new("Clinique.Core.Resources.Strings", typeof(Strings).Assembly);

    public static string AppTitle => Get(nameof(AppTitle));
    public static string CheckConnection => Get(nameof(CheckConnection));
    public static string StatusChecking => Get(nameof(StatusChecking));
    public static string StatusOnline => Get(nameof(StatusOnline));
    public static string StatusOffline => Get(nameof(StatusOffline));

    private static string Get(string key) => Manager.GetString(key) ?? key;
}
