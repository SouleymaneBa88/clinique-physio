using Avalonia;
using Avalonia.Controls;
using Avalonia.Controls.ApplicationLifetimes;
using Avalonia.Input;
using Avalonia.Interactivity;
using Avalonia.Markup.Xaml;
using Avalonia.Threading;
using Clinique.Core.Services;
using Clinique.Core.ViewModels;
using Clinique.Desktop.Views;

namespace Clinique.Desktop;

/// <summary>
/// Application de bureau de l'accueil (rôle receptionist, Avalonia). Lit appsettings.json, crée le client de
/// l'API et la fenêtre, et verrouille le poste après 15 minutes sans activité.
/// </summary>
public partial class App : Application
{
    private static readonly TimeSpan IdleLimit = TimeSpan.FromMinutes(15);

    public override void Initialize() => AvaloniaXamlLoader.Load(this);

    /// <summary>
    /// Assemble l'application : réglages, HttpClient (délai de 90 s, l'API peut dormir), MainViewModel et
    /// vérification de la connexion au démarrage.
    /// </summary>
    public override void OnFrameworkInitializationCompleted()
    {
        if (ApplicationLifetime is IClassicDesktopStyleApplicationLifetime desktop)
        {
            var path = Path.Combine(AppContext.BaseDirectory, "appsettings.json");
            var settings = AppSettings.Parse(File.ReadAllText(path));
            var http = new HttpClient
            {
                BaseAddress = settings.ApiBaseUrl,
                // L'hébergement gratuit met l'API en veille : le premier appel est lent.
                Timeout = TimeSpan.FromSeconds(90),
            };

            var idle = new IdleMonitor(TimeProvider.System, IdleLimit);
            var viewModel = new MainViewModel(new ApiClient(http), new ClinicClock(TimeProvider.System), idle);
            var window = new MainWindow { DataContext = viewModel };
            WatchActivity(window, idle);

            desktop.MainWindow = window;
            viewModel.CheckConnectionCommand.Execute(null);
        }

        base.OnFrameworkInitializationCompleted();
    }

    /// <summary>
    /// Toute touche ou tout mouvement de la souris relance le compteur d'inactivité ; un minuteur le vérifie
    /// toutes les 10 secondes.
    /// </summary>
    private static void WatchActivity(Window window, IdleMonitor idle)
    {
        // Phase « tunnel », même si un contrôle a déjà traité l'événement : toute activité compte.
        const RoutingStrategies Tunnel = RoutingStrategies.Tunnel;
        window.AddHandler(InputElement.KeyDownEvent, (_, _) => idle.Touch(), Tunnel, handledEventsToo: true);
        window.AddHandler(InputElement.PointerMovedEvent, (_, _) => idle.Touch(), Tunnel, handledEventsToo: true);
        window.AddHandler(InputElement.PointerPressedEvent, (_, _) => idle.Touch(), Tunnel, handledEventsToo: true);

        var timer = new DispatcherTimer { Interval = TimeSpan.FromSeconds(10) };
        timer.Tick += (_, _) => idle.Check();
        timer.Start();
    }
}
