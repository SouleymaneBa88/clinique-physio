using Clinique.Core.Resources;
using Clinique.Core.Services;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;

namespace Clinique.Core.ViewModels;

public partial class MainViewModel(IApiClient api) : ObservableObject
{
    [ObservableProperty]
    private string _connectionStatus = Strings.StatusChecking;

    [RelayCommand]
    private async Task CheckConnectionAsync(CancellationToken cancellationToken)
    {
        ConnectionStatus = Strings.StatusChecking;
        var available = await api.IsAvailableAsync(cancellationToken);
        ConnectionStatus = available ? Strings.StatusOnline : Strings.StatusOffline;
    }
}
