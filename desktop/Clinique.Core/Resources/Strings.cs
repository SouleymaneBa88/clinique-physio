using System.Resources;

namespace Clinique.Core.Resources;

/// <summary>Textes de l'interface : Strings.resx en français, Strings.en.resx en anglais.</summary>
public static class Strings
{
    private static readonly ResourceManager Manager =
        new("Clinique.Core.Resources.Strings", typeof(Strings).Assembly);

    public static string CheckConnection => Get(nameof(CheckConnection));
    public static string StatusChecking => Get(nameof(StatusChecking));
    public static string StatusOnline => Get(nameof(StatusOnline));
    public static string StatusOffline => Get(nameof(StatusOffline));
    public static string AppTitle => Get(nameof(AppTitle));
    public static string LoginTitle => Get(nameof(LoginTitle));
    public static string Email => Get(nameof(Email));
    public static string Password => Get(nameof(Password));
    public static string LogIn => Get(nameof(LogIn));
    public static string LogOut => Get(nameof(LogOut));
    public static string Locked => Get(nameof(Locked));
    public static string MfaTitle => Get(nameof(MfaTitle));
    public static string MfaIntro => Get(nameof(MfaIntro));
    public static string MfaRetry => Get(nameof(MfaRetry));
    public static string MfaScan => Get(nameof(MfaScan));
    public static string MfaCode => Get(nameof(MfaCode));
    public static string MfaVerify => Get(nameof(MfaVerify));
    public static string PreviousDay => Get(nameof(PreviousDay));
    public static string Today => Get(nameof(Today));
    public static string NextDay => Get(nameof(NextDay));
    public static string Reload => Get(nameof(Reload));
    public static string NoAppointment => Get(nameof(NoAppointment));
    public static string ColumnTime => Get(nameof(ColumnTime));
    public static string ColumnPatient => Get(nameof(ColumnPatient));
    public static string ColumnPhone => Get(nameof(ColumnPhone));
    public static string ColumnTherapist => Get(nameof(ColumnTherapist));
    public static string ColumnService => Get(nameof(ColumnService));
    public static string ColumnRoom => Get(nameof(ColumnRoom));
    public static string ColumnStatus => Get(nameof(ColumnStatus));

    /// <summary>Libellé traduit d'un état de rendez-vous (Status_confirmed, …).</summary>
    public static string Status(string status) => Get($"Status_{status}");

    /// <summary>Message traduit d'un code d'erreur de l'API ; celui de Error_unknown à défaut.</summary>
    public static string Error(string code) =>
        Manager.GetString($"Error_{code}") ?? Get("Error_unknown");

    private static string Get(string key) => Manager.GetString(key) ?? key;
}
