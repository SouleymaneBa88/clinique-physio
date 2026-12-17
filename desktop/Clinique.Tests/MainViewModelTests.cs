using System.Globalization;
using Clinique.Core.Models;
using Clinique.Core.Services;
using Clinique.Core.ViewModels;

namespace Clinique.Tests;

public class MainViewModelTests
{
    // 2 h UTC le 2 mars : il est encore 21 h le 1er mars à Montréal.
    private readonly FakeTime _time = new(new DateTimeOffset(2026, 3, 2, 2, 0, 0, TimeSpan.Zero));
    private readonly FakeApi _api = new();
    private readonly IdleMonitor _idle;
    private readonly MainViewModel _main;

    public MainViewModelTests()
    {
        CultureInfo.CurrentUICulture = new CultureInfo("fr");
        _idle = new IdleMonitor(_time, TimeSpan.FromMinutes(15));
        _main = new MainViewModel(_api, new ClinicClock(_time), _idle);
    }

    [Theory]
    [InlineData("fr", true, "Connecté au serveur")]
    [InlineData("fr", false, "Serveur injoignable")]
    [InlineData("en", true, "Connected to the server")]
    public async Task Check_updates_the_status(string language, bool available, string expected)
    {
        CultureInfo.CurrentUICulture = new CultureInfo(language);
        _api.Available = available;

        await _main.CheckConnectionCommand.ExecuteAsync(null);

        Assert.Equal(expected, _main.ConnectionStatus);
    }

    [Fact]
    public async Task Login_then_code_opens_the_schedule_of_the_day_in_montreal()
    {
        _api.Appointments = [Appointment("confirmed")];

        var schedule = await OpenScheduleAsync();

        Assert.Equal(["login accueil@example.com", "account", "verify 123456", "schedule 2026-03-01"], _api.Calls);
        var row = Assert.Single(schedule.Rows!);
        Assert.Equal("09:00 - 09:45", row.Time);
        Assert.Equal("Physiothérapie", row.Service);
        Assert.Equal("Confirmé", row.Status);
    }

    [Fact]
    public async Task The_password_is_forgotten_after_login()
    {
        var login = Assert.IsType<LoginViewModel>(_main.Screen);

        await LogInAsync();

        Assert.Equal("", login.Password);
    }

    [Fact]
    public async Task First_login_shows_the_qr_code_right_away()
    {
        _api.Tokens = _api.Tokens with { MfaConfigured = false };

        await LogInAsync();

        var mfa = Assert.IsType<MfaViewModel>(_main.Screen);
        Assert.Equal(["login accueil@example.com", "account", "setup"], _api.Calls);
        Assert.True(mfa.CanEnterCode);
        Assert.False(mfa.CanRetrySetup);
        Assert.Equal("ABCD EFGH IJ", mfa.Secret);
        Assert.NotEmpty(mfa.QrCode!);
    }

    [Fact]
    public async Task A_failed_setup_can_be_retried()
    {
        _api.Tokens = _api.Tokens with { MfaConfigured = false };
        _api.SetupFailsWith = "network";
        await LogInAsync();
        var mfa = Assert.IsType<MfaViewModel>(_main.Screen);
        Assert.True(mfa.CanRetrySetup);
        Assert.False(mfa.CanEnterCode);

        _api.SetupFailsWith = null;
        await mfa.SetUpCommand.ExecuteAsync(null);

        Assert.False(mfa.CanRetrySetup);
        Assert.True(mfa.CanEnterCode);
    }

    [Fact]
    public async Task A_configured_account_goes_straight_to_the_code()
    {
        await LogInAsync();

        var mfa = Assert.IsType<MfaViewModel>(_main.Screen);
        Assert.DoesNotContain("setup", _api.Calls);
        Assert.True(mfa.CanEnterCode);
    }

    [Theory]
    [InlineData("12345", false)]
    [InlineData("12345a", false)]
    [InlineData("123 456", true)]
    public async Task A_code_has_six_digits(string code, bool accepted)
    {
        await LogInAsync();
        var mfa = Assert.IsType<MfaViewModel>(_main.Screen);

        mfa.Code = code;

        Assert.Equal(accepted, mfa.VerifyCommand.CanExecute(null));
    }

    [Theory]
    [InlineData("invalid_credentials", "Courriel ou mot de passe incorrect")]
    [InlineData("network", "Le serveur ne répond pas")]
    [InlineData("code_jamais_vu", "Une erreur est survenue")]
    public async Task A_refused_login_is_explained(string code, string expected)
    {
        _api.FailWith = code;

        await LogInAsync();

        Assert.StartsWith(expected, Assert.IsType<LoginViewModel>(_main.Screen).Error);
    }

    [Fact]
    public async Task Another_role_is_logged_out()
    {
        _api.Role = "patient";

        await LogInAsync();

        Assert.Contains("logout", _api.Calls);
        Assert.StartsWith("Cette application est réservée", Assert.IsType<LoginViewModel>(_main.Screen).Error);
    }

    [Fact]
    public async Task Fifteen_idle_minutes_close_the_session()
    {
        await OpenScheduleAsync();

        _time.Now += TimeSpan.FromMinutes(14);
        _idle.Check();
        Assert.IsType<ScheduleViewModel>(_main.Screen);

        _time.Now += TimeSpan.FromMinutes(1);
        _idle.Check();
        Assert.Equal("logout", _api.Calls[^1]);
        Assert.StartsWith("Session fermée", Assert.IsType<LoginViewModel>(_main.Screen).Error);
    }

    [Fact]
    public async Task Activity_postpones_the_lock()
    {
        await OpenScheduleAsync();

        _time.Now += TimeSpan.FromMinutes(14);
        _idle.Touch();
        _time.Now += TimeSpan.FromMinutes(14);
        _idle.Check();

        Assert.IsType<ScheduleViewModel>(_main.Screen);
    }

    [Fact]
    public async Task An_ended_session_returns_to_the_login()
    {
        var schedule = await OpenScheduleAsync();
        _api.FailWith = ApiException.SessionEnded;

        await schedule.LoadCommand.ExecuteAsync(null);

        Assert.StartsWith("Votre session est terminée", Assert.IsType<LoginViewModel>(_main.Screen).Error);
    }

    [Fact]
    public async Task Changing_the_day_never_leaves_the_previous_rows()
    {
        _api.Appointments = [Appointment("confirmed")];
        var schedule = await OpenScheduleAsync();
        _api.FailWith = ApiException.Network;

        await schedule.MoveCommand.ExecuteAsync("1");

        Assert.Equal(new DateOnly(2026, 3, 2), schedule.Day);
        Assert.Null(schedule.Rows);
        Assert.NotNull(schedule.Error);
    }

    [Theory]
    [InlineData("confirmed")]
    [InlineData("checked_in")]
    [InlineData("completed")]
    [InlineData("cancelled_by_patient")]
    [InlineData("cancelled_by_clinic")]
    [InlineData("no_show")]
    public void Every_status_has_a_label(string status) =>
        Assert.DoesNotContain("_", new ScheduleRow(Appointment(status)).Status);

    [Theory]
    [InlineData("{}")]
    [InlineData("""{"ApiBaseUrl": "http://api.example.com"}""")]
    public void Settings_without_a_safe_api_url_are_rejected(string json) =>
        Assert.Throws<InvalidOperationException>(() => AppSettings.Parse(json));

    private Task LogInAsync()
    {
        var login = Assert.IsType<LoginViewModel>(_main.Screen);
        login.Email = " accueil@example.com ";
        login.Password = "motdepasse";
        return login.LogInCommand.ExecuteAsync(null);
    }

    private async Task<ScheduleViewModel> OpenScheduleAsync()
    {
        await LogInAsync();
        var mfa = Assert.IsType<MfaViewModel>(_main.Screen);
        mfa.Code = "123456";
        await mfa.VerifyCommand.ExecuteAsync(null);
        return Assert.IsType<ScheduleViewModel>(_main.Screen);
    }

    private static DeskAppointment Appointment(string status)
    {
        var start = new DateTimeOffset(2026, 3, 1, 9, 0, 0, TimeSpan.FromHours(-5));
        return new DeskAppointment(
            Guid.NewGuid(), start, start.AddMinutes(45), status, "Alice Exemple", "514-555-0100",
            "Bruno Exemple", "Physiothérapie", "Physiotherapy", null);
    }
}
