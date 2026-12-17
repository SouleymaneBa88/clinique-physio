using System.IO;
using System.Net.Http;
using System.Windows;
using System.Windows.Input;
using System.Windows.Threading;
using Clinique.Core.Services;
using Clinique.Core.ViewModels;
using Clinique.Desktop.Views;

namespace Clinique.Desktop;

public partial class App : Application
{
    private static readonly TimeSpan IdleLimit = TimeSpan.FromMinutes(15);

    protected override void OnStartup(StartupEventArgs e)
    {
        base.OnStartup(e);

        var path = Path.Combine(AppContext.BaseDirectory, "appsettings.json");
        var settings = AppSettings.Parse(File.ReadAllText(path));
        var http = new HttpClient
        {
            BaseAddress = settings.ApiBaseUrl,
            // L'hébergement gratuit met l'API en veille : le premier appel est lent.
            Timeout = TimeSpan.FromSeconds(90),
        };

        var idle = new IdleMonitor(TimeProvider.System, IdleLimit);
        WatchActivity(idle);

        var viewModel = new MainViewModel(new ApiClient(http), new ClinicClock(TimeProvider.System), idle);
        new MainWindow { DataContext = viewModel }.Show();
        viewModel.CheckConnectionCommand.Execute(null);
    }

    private static void WatchActivity(IdleMonitor idle)
    {
        InputManager.Current.PreProcessInput += (_, args) =>
        {
            if (args.StagingItem.Input is KeyboardEventArgs or MouseEventArgs or TouchEventArgs)
            {
                idle.Touch();
            }
        };
        var timer = new DispatcherTimer { Interval = TimeSpan.FromSeconds(10) };
        timer.Tick += (_, _) => idle.Check();
        timer.Start();
    }
}
