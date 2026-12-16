using System.IO;
using System.Net.Http;
using System.Windows;
using Clinique.Core.Services;
using Clinique.Core.ViewModels;
using Clinique.Desktop.Views;

namespace Clinique.Desktop;

public partial class App : Application
{
    protected override void OnStartup(StartupEventArgs e)
    {
        base.OnStartup(e);

        var path = Path.Combine(AppContext.BaseDirectory, "appsettings.json");
        var settings = AppSettings.Parse(File.ReadAllText(path));
        var http = new HttpClient
        {
            BaseAddress = settings.ApiBaseUrl,
            Timeout = TimeSpan.FromSeconds(60),
        };

        var viewModel = new MainViewModel(new ApiClient(http));
        new MainWindow { DataContext = viewModel }.Show();
        viewModel.CheckConnectionCommand.Execute(null);
    }
}
