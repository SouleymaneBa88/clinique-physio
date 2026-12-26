using Avalonia.Controls;
using Avalonia.Interactivity;

namespace Clinique.Desktop.Views;

public partial class LoginView : UserControl
{
    public LoginView() => InitializeComponent();

    /// <summary>Le curseur va directement dans le champ du courriel.</summary>
    protected override void OnLoaded(RoutedEventArgs e)
    {
        base.OnLoaded(e);
        EmailBox.Focus();
    }
}
