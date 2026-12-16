using System.Globalization;
using Clinique.Core.Resources;
using Clinique.Core.Services;
using Clinique.Core.ViewModels;

namespace Clinique.Tests;

public class MainViewModelTests
{
    [Theory]
    [InlineData("fr", true, "Connecté au serveur")]
    [InlineData("fr", false, "Serveur injoignable")]
    [InlineData("en", true, "Connected to the server")]
    public async Task Check_updates_the_status(string language, bool available, string expected)
    {
        CultureInfo.CurrentUICulture = new CultureInfo(language);
        var viewModel = new MainViewModel(new FakeApi(available));

        await viewModel.CheckConnectionCommand.ExecuteAsync(null);

        Assert.Equal(expected, viewModel.ConnectionStatus);
    }

    [Fact]
    public void Settings_without_an_api_url_are_rejected() =>
        Assert.Throws<InvalidOperationException>(() => AppSettings.Parse("{}"));

    private sealed class FakeApi(bool available) : IApiClient
    {
        public Task<bool> IsAvailableAsync(CancellationToken cancellationToken = default) =>
            Task.FromResult(available);
    }
}
