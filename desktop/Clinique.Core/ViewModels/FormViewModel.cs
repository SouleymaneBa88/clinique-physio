using Clinique.Core.Resources;
using Clinique.Core.Services;
using CommunityToolkit.Mvvm.ComponentModel;

namespace Clinique.Core.ViewModels;

/// <summary>Attente et message d'erreur, communs à tous les écrans.</summary>
public abstract partial class FormViewModel : ObservableObject
{
    [ObservableProperty]
    private string? _error;

    [ObservableProperty]
    [NotifyPropertyChangedFor(nameof(IsReady))]
    private bool _isBusy;

    public bool IsReady => !IsBusy;

    /// <summary>
    /// Lance une action de l'écran : occupé pendant l'appel, erreur traduite ; une session finie appelle
    /// OnSessionEnded.
    /// </summary>
    protected async Task RunAsync(Func<Task> action)
    {
        Error = null;
        IsBusy = true;
        try
        {
            await action();
        }
        catch (ApiException problem) when (problem.Code == ApiException.SessionEnded)
        {
            OnSessionEnded();
        }
        catch (ApiException problem)
        {
            Error = Strings.Error(problem.Code);
        }
        finally
        {
            IsBusy = false;
        }
    }

    protected virtual void OnSessionEnded() => Error = Strings.Error(ApiException.SessionEnded);
}
