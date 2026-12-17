using System.Windows;
using System.Windows.Controls;
using Clinique.Core.ViewModels;

namespace Clinique.Desktop.Views;

public partial class LoginView : UserControl
{
    public LoginView()
    {
        InitializeComponent();
        Loaded += (_, _) => EmailBox.Focus();
    }

    // WPF interdit de lier PasswordBox.Password, pour ne pas garder le mot de passe en clair.
    private void OnPasswordChanged(object sender, RoutedEventArgs e)
    {
        if (DataContext is LoginViewModel viewModel)
        {
            viewModel.Password = PasswordInput.Password;
        }
    }
}
