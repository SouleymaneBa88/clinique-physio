using Avalonia;

namespace Clinique.Desktop;

/// <summary>Point d'entrée de l'application de bureau.</summary>
internal static class Program
{
    [STAThread]
    public static void Main(string[] args) =>
        BuildAvaloniaApp().StartWithClassicDesktopLifetime(args);

    // Utilisé aussi par l'aperçu XAML des éditeurs.
    public static AppBuilder BuildAvaloniaApp() =>
        AppBuilder.Configure<App>().UsePlatformDetect().WithInterFont().LogToTrace();
}
