using System.ComponentModel;
using Clinique.Core.Services;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using QRCoder;

namespace Clinique.Core.ViewModels;

/// <summary>
/// Second facteur, obligatoire pour le personnel (B-AUTH-04). À la première connexion, affiche le code QR à
/// scanner ; ensuite, demande le code à 6 chiffres.
/// </summary>
public partial class MfaViewModel(
    IApiClient api, bool isConfigured, Func<Task> onVerified, Action onSessionEnded) : FormViewModel
{
    [ObservableProperty]
    [NotifyPropertyChangedFor(nameof(CanEnterCode))]
    [NotifyPropertyChangedFor(nameof(CanRetrySetup))]
    private byte[]? _qrCode;

    [ObservableProperty]
    private string? _secret;

    [ObservableProperty]
    [NotifyCanExecuteChangedFor(nameof(VerifyCommand))]
    private string _code = "";

    /// <summary>Première connexion : il faut d'abord relier une application d'authentification.</summary>
    public bool NeedsSetup { get; } = !isConfigured;

    public bool CanEnterCode => !NeedsSetup || QrCode is not null;

    /// <summary>La création de la clé a échoué : un bouton permet de recommencer.</summary>
    public bool CanRetrySetup => NeedsSetup && QrCode is null && Error is not null;

    private string Digits => Code.Replace(" ", "");

    private bool CanVerify => Digits.Length == 6 && Digits.All(char.IsAsciiDigit);

    [RelayCommand]
    private Task SetUpAsync() => RunAsync(async () =>
    {
        var setup = await api.SetUpMfaAsync();
        Secret = string.Join(' ', setup.Secret.Chunk(4).Select(part => new string(part)));
        QrCode = PngByteQRCodeHelper.GetQRCode(setup.OtpauthUri, QRCodeGenerator.ECCLevel.M, 5);
    });

    [RelayCommand(CanExecute = nameof(CanVerify))]
    private Task VerifyAsync() => RunAsync(async () =>
    {
        await api.VerifyMfaAsync(Digits);
        await onVerified();
    });

    protected override void OnSessionEnded() => onSessionEnded();

    protected override void OnPropertyChanged(PropertyChangedEventArgs e)
    {
        base.OnPropertyChanged(e);
        if (e.PropertyName == nameof(Error))
        {
            OnPropertyChanged(nameof(CanRetrySetup));
        }
    }
}
