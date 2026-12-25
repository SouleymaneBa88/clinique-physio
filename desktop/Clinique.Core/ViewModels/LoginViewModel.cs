using Clinique.Core.Models;
using Clinique.Core.Services;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;

namespace Clinique.Core.ViewModels;

/// <summary>
/// Écran de connexion : courriel et mot de passe. Le mot de passe est effacé de la mémoire après une
/// connexion réussie.
/// </summary>
public partial class LoginViewModel(IApiClient api, Func<Tokens, Task> onLoggedIn) : FormViewModel
{
    [ObservableProperty]
    [NotifyCanExecuteChangedFor(nameof(LogInCommand))]
    private string _email = "";

    [ObservableProperty]
    [NotifyCanExecuteChangedFor(nameof(LogInCommand))]
    private string _password = "";

    private bool CanLogIn => Email.Length > 0 && Password.Length > 0;

    [RelayCommand(CanExecute = nameof(CanLogIn))]
    private Task LogInAsync() => RunAsync(async () =>
    {
        var tokens = await api.LogInAsync(Email.Trim(), Password);
        Password = "";
        await onLoggedIn(tokens);
    });
}
