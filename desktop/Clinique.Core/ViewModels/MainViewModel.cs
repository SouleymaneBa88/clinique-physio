using Clinique.Core.Models;
using Clinique.Core.Resources;
using Clinique.Core.Services;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;

namespace Clinique.Core.ViewModels;

/// <summary>Choisit l'écran affiché : connexion, second facteur, puis horaire.</summary>
public partial class MainViewModel : ObservableObject
{
    private const string DeskRole = "receptionist";

    private readonly IApiClient _api;
    private readonly ClinicClock _clock;

    [ObservableProperty]
    [NotifyPropertyChangedFor(nameof(IsLoggedIn))]
    private ObservableObject _screen;

    [ObservableProperty]
    private string _connectionStatus = Strings.StatusChecking;

    public MainViewModel(IApiClient api, ClinicClock clock, IdleMonitor idle)
    {
        _api = api;
        _clock = clock;
        _screen = NewLogin();
        idle.Expired += async (_, _) => await LockAsync();
    }

    /// <summary>Vrai dès que l'écran n'est plus celui de la connexion.</summary>
    public bool IsLoggedIn => Screen is not LoginViewModel;

    [RelayCommand]
    private async Task CheckConnectionAsync(CancellationToken cancellationToken)
    {
        ConnectionStatus = Strings.StatusChecking;
        var available = await _api.IsAvailableAsync(cancellationToken);
        ConnectionStatus = available ? Strings.StatusOnline : Strings.StatusOffline;
    }

    [RelayCommand]
    private Task LogOutAsync() => LeaveAsync(null);

    /// <summary>Inactivité : retour à la connexion avec le message « poste verrouillé ».</summary>
    private Task LockAsync() => IsLoggedIn ? LeaveAsync(Strings.Locked) : Task.CompletedTask;

    /// <summary>Déconnexion : l'écran change d'abord, puis la session est révoquée côté serveur.</summary>
    private async Task LeaveAsync(string? message)
    {
        // L'écran change avant l'appel : les noms des patients disparaissent tout de suite.
        Screen = NewLogin(message);
        try
        {
            await _api.LogOutAsync();
        }
        catch (ApiException)
        {
            // Serveur injoignable : la session expirera seule après 15 minutes.
        }
    }

    private LoginViewModel NewLogin(string? message = null) => new(_api, ContinueAsync) { Error = message };

    /// <summary>
    /// Après le mot de passe : refuse tout rôle autre que l'accueil, puis passe au code (MFA) ou à l'horaire.
    /// </summary>
    private async Task ContinueAsync(Tokens tokens)
    {
        var account = await _api.GetAccountAsync();
        if (account.Role != DeskRole)
        {
            await LeaveAsync(Strings.Error("wrong_role"));
            return;
        }

        if (tokens.MfaRequired)
        {
            var mfa = new MfaViewModel(_api, tokens.MfaConfigured, ShowScheduleAsync, EndSession);
            Screen = mfa;
            if (mfa.NeedsSetup)
            {
                // Première connexion : le code QR s'affiche tout de suite, sans bouton à cliquer.
                await mfa.SetUpCommand.ExecuteAsync(null);
            }
        }
        else
        {
            await ShowScheduleAsync();
        }
    }

    /// <summary>Affiche l'horaire du jour et le charge.</summary>
    private Task ShowScheduleAsync()
    {
        var schedule = new ScheduleViewModel(_api, _clock, EndSession);
        Screen = schedule;
        return schedule.LoadCommand.ExecuteAsync(null);
    }

    /// <summary>Session finie côté serveur : retour à la connexion avec un message.</summary>
    private void EndSession()
    {
        // Une réponse tardive ne doit pas effacer ce que l'agente est en train de saisir.
        if (IsLoggedIn)
        {
            Screen = NewLogin(Strings.Error(ApiException.SessionEnded));
        }
    }
}
